# -*- coding: utf-8 -*-
"""Конфигурация: пути, задержки, URL."""

import os

# Переменная окружения для токена AnyMessage Shop
ANYMESSAGE_TOKEN_ENV = "ANYMESSAGE_TOKEN"

# Файл для сохранения аккаунтов (в папке скрипта, дописывание в конец)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REGISTERED_ACCOUNTS_FILE = os.path.join(SCRIPT_DIR, "registered_accounts.txt")

# Пауза между попытками регистрации (секунды)
DELAY_BETWEEN_ATTEMPTS_SEC = 30

# Сайт для заказа почты в AnyMessage
ANYMESSAGE_SITE = "facebook.com"

# URL страницы регистрации Facebook (r.php — актуальная форма)
FB_SIGNUP_URL = "https://www.facebook.com/r.php?entry_point=login"

# Таймауты ожидания элементов (секунды)
ELEMENT_WAIT_TIMEOUT = 15
EMAIL_CODE_WAIT_TIMEOUT = 120
POLL_MESSAGE_INTERVAL = 5

# Задержки «как человек»: между полями и между нажатиями клавиш (секунды)
HUMAN_DELAY_MIN = 0.25
HUMAN_DELAY_MAX = 0.55
HUMAN_TYPE_DELAY_MIN = 0.04
HUMAN_TYPE_DELAY_MAX = 0.12
# Пауза после ввода пароля перед нажатием кнопки (сек)
PASSWORD_TO_SUBMIT_DELAY_MIN = 2
PASSWORD_TO_SUBMIT_DELAY_MAX = 5
# Ожидание после нажатия «Зарегистрироваться» перед следующими шагами (сек)
AFTER_SUBMIT_WAIT_SEC = 30

# Прокси
# Переменная окружения, включающая использование прокси (\"1\"/\"true\"/\"yes\")
PROXY_USE_ENV = "FB_USE_PROXY"
# Переменная окружения с путём к файлу списка прокси
PROXY_FILE_ENV = "FB_PROXY_FILE"
# Протокол для прокси (по ТЗ socks5)
PROXY_PROTOCOL = "socks5"

# Домены для почты: переменная окружения, список через запятую (пусто = все доступные)
FB_EMAIL_DOMAINS_ENV = "FB_EMAIL_DOMAINS"
