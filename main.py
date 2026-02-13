# -*- coding: utf-8 -*-
"""
Главный цикл: регистрация аккаунтов Facebook до ручной остановки.
Почта из AnyMessage API, случайные данные, сохранение в registered_accounts.txt,
при ошибке — лог и следующая попытка через 30 сек.
"""

import logging
import os
import random
import signal
import sys
import threading
import time

from dotenv import load_dotenv

# Загрузка .env из папки скрипта (ANYMESSAGE_TOKEN и др.)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

import config
import anymessage
import generators
import fb_registration

# Лог в консоль и при желании в файл (включаем логи из fb_registration)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logging.getLogger("fb_registration").setLevel(logging.INFO)
logging.getLogger("anymessage").setLevel(logging.INFO)
logger = logging.getLogger(__name__)

# Глобальный список прокси, если включено использование прокси
PROXIES: list[dict] = []

# Блокировка записи в файл при многопоточном режиме
_file_lock = threading.Lock()


def get_token():
    """Токен AnyMessage из переменной окружения."""
    token = os.environ.get(config.ANYMESSAGE_TOKEN_ENV)
    if not token:
        logger.error("Задайте переменную окружения %s", config.ANYMESSAGE_TOKEN_ENV)
        sys.exit(1)
    return token


def save_account(login: str, password: str, cookies: list):
    """Дописать одну строку в registered_accounts.txt: логин|пароль|куки_json. Потокобезопасно."""
    line = "{}|{}|{}\n".format(
        login,
        password,
        fb_registration.cookies_to_json_line(cookies),
    )
    with _file_lock:
        with open(config.REGISTERED_ACCOUNTS_FILE, "a", encoding="utf-8") as f:
            f.write(line)
    logger.info("Аккаунт сохранён: %s", login)


def run_one_attempt(token: str) -> bool:
    """
    Одна попытка регистрации: заказ почты, генерация данных, запуск браузера, форма, код, сохранение.
    Возвращает True при успехе, False при неудаче (логируем и выходим).
    """
    activation_id = None
    try:
        # Доступные домены для facebook.com, выбираем случайный с count > 0
        quantity = anymessage.get_quantity(token, site=config.ANYMESSAGE_SITE)
        domains = []
        for d, info in quantity.items():
            if isinstance(info, dict) and info.get("count", 0) > 0:
                domains.append(d)
            if isinstance(info, (int, float)) and info > 0:
                domains.append(d)
        # Если в окружении заданы домены — используем только их (пересечение с доступными)
        domains_env = os.environ.get(config.FB_EMAIL_DOMAINS_ENV, "").strip()
        if domains_env:
            user_domains = [s.strip() for s in domains_env.split(",") if s.strip()]
            if user_domains:
                domains = [d for d in domains if d in user_domains]
            if not domains:
                if user_domains:
                    logger.warning(
                        "AnyMessage: указанные домены недоступны или не найдены (задано: %s)",
                        domains_env[:80] + ("..." if len(domains_env) > 80 else ""),
                    )
                else:
                    logger.warning("AnyMessage: в списке доменов не указано ни одного имени")
                return False
        if not domains:
            logger.warning("AnyMessage: нет доступных доменов для %s", config.ANYMESSAGE_SITE)
            return False
        domain = random.choice(domains)
        logger.info("Выбран домен для почты: %s (всего доступных: %d)", domain, len(domains))
        activation_id, email = anymessage.order_email(token, site=config.ANYMESSAGE_SITE, domain=domain)
        logger.info("Почта заказана: %s (id=%s)", email, activation_id)
    except anymessage.AnyMessageError as e:
        logger.warning("AnyMessage: %s", e)
        return False

    data = generators.generate_registration_data()

    # Выбор прокси (если список PROXIES не пуст)
    proxy_cfg = None
    if PROXIES:
        proxy_cfg = random.choice(PROXIES)
        logger.info(
            "Используем прокси: %s:%s (user=%s)",
            proxy_cfg.get("host"),
            proxy_cfg.get("port"),
            proxy_cfg.get("user") or "-",
        )
    else:
        logger.info("Прокси не используется")

    def get_code():
        try:
            logger.info("Ждём письмо от AnyMessage для активации %s", activation_id)
            msg = anymessage.get_message(token, activation_id)
            logger.info("Письмо получено от AnyMessage (длина текста %d символов)", len(msg or ""))
            code = anymessage.extract_confirmation_code(msg)
            if not code:
                logger.warning("Не удалось извлечь код из письма AnyMessage")
            else:
                logger.info("Код из письма извлечён: %s", code)
            return code
        except anymessage.AnyMessageError as e:
            logger.warning("Получение кода из письма: %s", e)
            return ""

    driver = None
    try:
        driver = fb_registration.create_driver(proxy=proxy_cfg)
        result = fb_registration.register_facebook(
            driver,
            email=email,
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            birth_day=data["birth_day"],
            birth_month=data["birth_month"],
            birth_year=data["birth_year"],
            get_code_callback=get_code,
        )
        if result:
            save_account(result["email"], result["password"], result["cookies"])
            return True
        logger.warning("Регистрация не завершена (капча/блок/ошибка)")
        return False
    except Exception as e:
        logger.exception("Ошибка при регистрации: %s", e)
        return False
    finally:
        if driver:
            try:
                getattr(driver, "_proxy_bridge_stop", lambda: None)()
            except Exception:
                pass
            try:
                driver.quit()
            except Exception:
                pass


def _worker(token: str, stop_event: threading.Event) -> None:
    """Один поток: цикл попыток регистрации до остановки."""
    first = True
    while not stop_event.is_set():
        run_one_attempt(token)
        if first:
            first = False
            continue
        # Пауза между попытками, проверяем stop_event каждые 0.5 сек для быстрого выхода
        delay_sec = config.DELAY_BETWEEN_ATTEMPTS_SEC
        logger.info("Пауза %s сек.", delay_sec)
        elapsed = 0.0
        while elapsed < delay_sec and not stop_event.is_set():
            time.sleep(min(0.5, delay_sec - elapsed))
            elapsed += 0.5


def main():
    global PROXIES

    token = get_token()

    # Инициализация списка прокси по переменным окружения (если включено использование)
    use_proxy_env = os.environ.get(config.PROXY_USE_ENV, "").strip().lower()
    proxy_file = os.environ.get(config.PROXY_FILE_ENV, "").strip()
    use_proxy = use_proxy_env in ("1", "true", "yes")
    if use_proxy and proxy_file:
        try:
            path = proxy_file
            if not os.path.isabs(path):
                path = os.path.join(config.SCRIPT_DIR, path)
            if not os.path.exists(path):
                logger.warning("Прокси включены, но файл не найден: %s", path)
            else:
                proxies: list[dict] = []
                with open(path, "r", encoding="utf-8") as f:
                    for raw in f:
                        line = raw.strip()
                        if not line or line.startswith("#"):
                            continue
                        parts = line.split(":")
                        if len(parts) < 4:
                            logger.warning("Строка прокси пропущена (ожидается ip:port:login:password): %s", line)
                            continue
                        host = parts[0]
                        port = parts[1]
                        user = parts[2]
                        password = ":".join(parts[3:])
                        proxies.append(
                            {
                                "host": host,
                                "port": port,
                                "user": user,
                                "password": password,
                                "raw": line,
                            }
                        )
                if proxies:
                    PROXIES = proxies
                    logger.info("Загружено прокси: %d шт. из файла %s", len(PROXIES), path)
                else:
                    logger.warning("Файл прокси %s не содержит валидных записей, работаем без прокси", path)
        except Exception as e:
            logger.warning("Ошибка при загрузке списка прокси из файла %s: %s", proxy_file, e)
    else:
        if use_proxy and not proxy_file:
            logger.warning("Прокси включены (%s=%s), но путь к файлу не задан (%s)", config.PROXY_USE_ENV, use_proxy_env, config.PROXY_FILE_ENV)

    # Количество потоков из окружения (1–10)
    try:
        n_val = os.environ.get(config.FB_THREADS_ENV, "1") or "1"
        n_threads = max(config.FB_THREADS_MIN, min(config.FB_THREADS_MAX, int(n_val)))
    except (ValueError, TypeError):
        n_threads = 1
    logger.info(
        "Запуск. Потоков: %s. Остановка: Ctrl+C или кнопка. Пауза между попытками: %s сек.",
        n_threads,
        config.DELAY_BETWEEN_ATTEMPTS_SEC,
    )
    if n_threads == 1:
        try:
            first = True
            while True:
                run_one_attempt(token)
                if first:
                    first = False
                    continue
                logger.info("Пауза %s сек.", config.DELAY_BETWEEN_ATTEMPTS_SEC)
                time.sleep(config.DELAY_BETWEEN_ATTEMPTS_SEC)
        except KeyboardInterrupt:
            logger.info("Остановлено пользователем")
        return

    # Многопоточный режим: N воркеров, остановка по SIGTERM (кнопка в GUI)
    stop_event = threading.Event()

    def _on_stop(signum, frame):
        stop_event.set()
        logger.info("Получен сигнал остановки, завершаем потоки...")

    try:
        signal.signal(signal.SIGTERM, _on_stop)
    except (ValueError, OSError):
        pass  # SIGTERM может быть недоступен в некоторых окружениях (например Windows)
    try:
        signal.signal(signal.SIGINT, _on_stop)
    except (ValueError, OSError):
        pass

    threads = []
    for _ in range(n_threads):
        t = threading.Thread(target=_worker, args=(token, stop_event), daemon=False)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    logger.info("Все потоки завершены")


if __name__ == "__main__":
    main()
