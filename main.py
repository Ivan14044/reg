# -*- coding: utf-8 -*-
"""
Главный цикл: регистрация аккаунтов Facebook до ручной остановки.
Почта из AnyMessage API, случайные данные, сохранение в registered_accounts.txt,
при ошибке — лог и следующая попытка через 30 сек.
"""

import logging
import os
import random
import sys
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


def get_token():
    """Токен AnyMessage из переменной окружения."""
    token = os.environ.get(config.ANYMESSAGE_TOKEN_ENV)
    if not token:
        logger.error("Задайте переменную окружения %s", config.ANYMESSAGE_TOKEN_ENV)
        sys.exit(1)
    return token


def save_account(login: str, password: str, cookies: list):
    """Дописать одну строку в registered_accounts.txt: логин|пароль|куки_json."""
    line = "{}|{}|{}\n".format(
        login,
        password,
        fb_registration.cookies_to_json_line(cookies),
    )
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
        driver = fb_registration.create_driver(proxy=None)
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
                driver.quit()
            except Exception:
                pass


def main():
    token = get_token()
    logger.info("Запуск. Остановка: Ctrl+C. Пауза между попытками: %s сек.", config.DELAY_BETWEEN_ATTEMPTS_SEC)
    try:
        first = True  # после первой попытки паузу не делаем
        while True:
            run_one_attempt(token)
            if first:
                first = False
                continue
            logger.info("Пауза %s сек.", config.DELAY_BETWEEN_ATTEMPTS_SEC)
            time.sleep(config.DELAY_BETWEEN_ATTEMPTS_SEC)
    except KeyboardInterrupt:
        logger.info("Остановлено пользователем")


if __name__ == "__main__":
    main()
