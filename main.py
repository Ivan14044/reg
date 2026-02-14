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
import grizzly_sms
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
logging.getLogger("grizzly_sms").setLevel(logging.INFO)
logger = logging.getLogger(__name__)

# Глобальный список прокси, если включено использование прокси
PROXIES: list[dict] = []

# Блокировка записи в файл при многопоточном режиме
_file_lock = threading.Lock()

# Счётчики для GUI: успешно, неуспешно, код не пришёл, номер связан с другим аккаунтом
_stats_lock = threading.Lock()
_stats_success = 0
_stats_fail = 0
_stats_code_not_received = 0
_stats_number_linked = 0

# Возвраты run_one_attempt — не считаем в неудачи
CODE_NOT_RECEIVED = "code_not_received"
NUMBER_LINKED_TO_OTHER = "number_linked_to_other_account"


def _emit_stats():
    """Вывести счётчики в stdout для парсинга в GUI (успешно, неуспешно, код не пришёл, номер занят)."""
    with _stats_lock:
        print(
            f"{config.FB_STATS_PREFIX} {_stats_success} {_stats_fail} {_stats_code_not_received} {_stats_number_linked}",
            flush=True,
        )


def get_token():
    """Токен AnyMessage из переменной окружения (режим email)."""
    token = os.environ.get(config.ANYMESSAGE_TOKEN_ENV)
    if not token:
        logger.error("Задайте переменную окружения %s", config.ANYMESSAGE_TOKEN_ENV)
        sys.exit(1)
    return token


def get_token_or_grizzly_key():
    """В зависимости от FB_REG_MODE вернуть AnyMessage token (email) или Grizzly API key (phone)."""
    mode = os.environ.get(config.FB_REG_MODE_ENV, "email").strip().lower()
    if mode == "phone":
        key = os.environ.get(config.GRIZZLY_API_KEY_ENV)
        if not key:
            logger.error("Режим phone: задайте переменную окружения %s", config.GRIZZLY_API_KEY_ENV)
            sys.exit(1)
        return key
    return get_token()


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


def run_one_attempt(token: str, fingerprint_profile: dict | None = None) -> bool:
    """
    Одна попытка регистрации: контакт (почта или номер), генерация данных, браузер, форма, код, сохранение.
    token — AnyMessage token (режим email) или Grizzly API key (режим phone).
    fingerprint_profile — словарь user_agent, timezone_id, window_size для подмены отпечатка.
    Возвращает True при успехе, False при неудаче.
    """
    mode = os.environ.get(config.FB_REG_MODE_ENV, "email").strip().lower()
    contact = None
    get_code = None

    if mode == "phone":
        # Grizzly SMS: заказ номера; при отсутствии номеров — одна повторная попытка через 5 сек
        country = os.environ.get(config.FB_PHONE_COUNTRY_ENV, "any").strip() or "any"
        max_price_raw = os.environ.get(config.FB_PHONE_MAX_PRICE_ENV, "").strip()
        max_price = max_price_raw if max_price_raw else None
        activation_id, phone_number = grizzly_sms.get_number(
            token, service=config.GRIZZLY_SERVICE_FB, country=country, max_price=max_price
        )
        if not activation_id or not phone_number:
            delay = config.GRIZZLY_GET_NUMBER_RETRY_DELAY_SEC
            logger.info("Grizzly: номеров нет, повторная попытка через %s сек.", delay)
            time.sleep(delay)
            activation_id, phone_number = grizzly_sms.get_number(
                token, service=config.GRIZZLY_SERVICE_FB, country=country, max_price=max_price
            )
        if not activation_id or not phone_number:
            logger.warning("Grizzly: не удалось заказать номер (страна=%s, max_price=%s)", country, max_price)
            return False
        contact = phone_number
        logger.info("Номер заказан: %s (id=%s)", phone_number, activation_id)

        def get_code():
            logger.info("Ждём SMS от Grizzly для активации %s", activation_id)
            code = grizzly_sms.wait_for_code(token, activation_id)
            if code:
                logger.info("Код из SMS извлечён: %s", code)
            else:
                logger.warning("Не удалось получить код из SMS Grizzly")
            return code

    else:
        # Режим email: AnyMessage
        try:
            quantity = anymessage.get_quantity(token, site=config.ANYMESSAGE_SITE)
            domains = []
            for d, info in quantity.items():
                if isinstance(info, dict) and info.get("count", 0) > 0:
                    domains.append(d)
                if isinstance(info, (int, float)) and info > 0:
                    domains.append(d)
            domains_env = os.environ.get(config.FB_EMAIL_DOMAINS_ENV, "").strip()
            if domains_env:
                user_domains = [s.strip() for s in domains_env.split(",") if s.strip()]
                if user_domains:
                    domains = [d for d in domains if d in user_domains]
                if not domains:
                    if user_domains:
                        logger.warning(
                            "AnyMessage: указанные домены недоступны (задано: %s)",
                            domains_env[:80] + ("..." if len(domains_env) > 80 else ""),
                        )
                    else:
                        logger.warning("AnyMessage: в списке доменов не указано ни одного имени")
                    return False
            if not domains:
                logger.warning("AnyMessage: нет доступных доменов для %s", config.ANYMESSAGE_SITE)
                return False
            domain = random.choice(domains)
            logger.info("Выбран домен для почты: %s (всего: %d)", domain, len(domains))
            activation_id, email = anymessage.order_email(token, site=config.ANYMESSAGE_SITE, domain=domain)
            logger.info("Почта заказана: %s (id=%s)", email, activation_id)
            contact = email
        except anymessage.AnyMessageError as e:
            logger.warning("AnyMessage: %s", e)
            return False

        def get_code():
            try:
                logger.info("Ждём письмо от AnyMessage для активации %s", activation_id)
                msg = anymessage.get_message(token, activation_id)
                logger.info("Письмо получено от AnyMessage (длина %d символов)", len(msg or ""))
                code = anymessage.extract_confirmation_code(msg)
                if not code:
                    logger.warning("Не удалось извлечь код из письма AnyMessage")
                else:
                    logger.info("Код из письма извлечён: %s", code)
                return code
            except anymessage.AnyMessageError as e:
                logger.warning("Получение кода из письма: %s", e)
                return ""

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

    user_agent = fingerprint_profile.get("user_agent") if fingerprint_profile else None
    timezone_id = fingerprint_profile.get("timezone_id") if fingerprint_profile else None
    window_size = fingerprint_profile.get("window_size") if fingerprint_profile else None
    driver = None
    try:
        driver = fb_registration.create_driver(
            proxy=proxy_cfg,
            user_agent=user_agent,
            timezone_id=timezone_id,
            window_size=window_size,
        )
        result = fb_registration.register_facebook(
            driver,
            email=contact,
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            birth_day=data["birth_day"],
            birth_month=data["birth_month"],
            birth_year=data["birth_year"],
            get_code_callback=get_code,
        )
        if isinstance(result, dict) and result.get("error") == "code_not_received":
            return CODE_NOT_RECEIVED
        if isinstance(result, dict) and result.get("error") == "number_linked_to_other_account":
            return NUMBER_LINKED_TO_OTHER
        if result and isinstance(result, dict) and "email" in result:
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


def _worker(token: str, stop_event: threading.Event, fingerprint_profile: dict | None = None) -> None:
    """Один поток: цикл попыток регистрации до остановки. fingerprint_profile — UA, timezone_id, window_size для этого потока."""
    global _stats_success, _stats_fail, _stats_code_not_received, _stats_number_linked
    first = True
    while not stop_event.is_set():
        result = run_one_attempt(token, fingerprint_profile=fingerprint_profile)
        with _stats_lock:
            if result is True:
                _stats_success += 1
            elif result == CODE_NOT_RECEIVED:
                _stats_code_not_received += 1
            elif result == NUMBER_LINKED_TO_OTHER:
                _stats_number_linked += 1
            else:
                _stats_fail += 1
        _emit_stats()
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
    global PROXIES, _stats_success, _stats_fail, _stats_code_not_received, _stats_number_linked
    _stats_success = 0
    _stats_fail = 0
    _stats_code_not_received = 0
    _stats_number_linked = 0
    token = get_token_or_grizzly_key()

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
    # Уникальное разрешение окна на поток (fingerprint): каждому потоку — свой размер
    pool = list(config.FB_WINDOW_SIZES)
    random.shuffle(pool)
    window_sizes = (
        pool[:n_threads]
        if n_threads <= len(pool)
        else pool + random.choices(pool, k=n_threads - len(pool))
    )
    # Профили fingerprint: UA + таймзона + размер окна на поток (язык не меняем)
    bases = list(config.FB_FINGERPRINT_PROFILES)
    random.shuffle(bases)
    profiles = [
        {
            "user_agent": bases[i % len(bases)]["user_agent"],
            "timezone_id": bases[i % len(bases)]["timezone_id"],
            "window_size": window_sizes[i],
        }
        for i in range(n_threads)
    ]
    if n_threads == 1:
        try:
            first = True
            while True:
                result = run_one_attempt(token, fingerprint_profile=profiles[0])
                with _stats_lock:
                    if result is True:
                        _stats_success += 1
                    elif result == CODE_NOT_RECEIVED:
                        _stats_code_not_received += 1
                    elif result == NUMBER_LINKED_TO_OTHER:
                        _stats_number_linked += 1
                    else:
                        _stats_fail += 1
                _emit_stats()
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
    for i in range(n_threads):
        t = threading.Thread(
            target=_worker,
            args=(token, stop_event, profiles[i]),
            daemon=False,
        )
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    logger.info("Все потоки завершены")


if __name__ == "__main__":
    main()
