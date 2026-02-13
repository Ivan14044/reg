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

# Задержки «как человек»: между действиями и между нажатиями клавиш (секунды)
HUMAN_DELAY_MIN = 0.2
HUMAN_DELAY_MAX = 0.8
HUMAN_TYPE_DELAY_MIN = 0.03
HUMAN_TYPE_DELAY_MAX = 0.15
# Пауза перед каждым новым полем (рандомизация порядка заполнения)
DELAY_BETWEEN_FIELDS_MIN = 0.4
DELAY_BETWEEN_FIELDS_MAX = 1.8
# Изредка «думающая» пауза между полями (сек) и вероятность (0–1)
DELAY_OCCASIONAL_THINK_MIN = 1.0
DELAY_OCCASIONAL_THINK_MAX = 3.0
DELAY_OCCASIONAL_THINK_PROB = 0.15
# Пауза перед нажатием кнопки «Зарегистрироваться» (сек)
PASSWORD_TO_SUBMIT_DELAY_MIN = 2
PASSWORD_TO_SUBMIT_DELAY_MAX = 5
# Ожидание после нажатия «Зарегистрироваться» перед следующими шагами (сек)
AFTER_SUBMIT_WAIT_SEC = 30

# Имитация опечаток при вводе (соседняя клавиша → пауза → Backspace → правильный символ)
TYPOS_ENABLED = True
TYPOS_PROBABILITY_PER_CHAR = 0.015
TYPOS_PAUSE_AFTER_MISTAKE_MIN = 0.2
TYPOS_PAUSE_AFTER_MISTAKE_MAX = 0.6

# Прокси
# Переменная окружения, включающая использование прокси (\"1\"/\"true\"/\"yes\")
PROXY_USE_ENV = "FB_USE_PROXY"
# Переменная окружения с путём к файлу списка прокси
PROXY_FILE_ENV = "FB_PROXY_FILE"
# Протокол для прокси (по ТЗ socks5)
PROXY_PROTOCOL = "socks5"

# Домены для почты: переменная окружения, список через запятую (пусто = все доступные)
FB_EMAIL_DOMAINS_ENV = "FB_EMAIL_DOMAINS"

# Количество одновременных потоков регистрации (1–10), переменная окружения
FB_THREADS_ENV = "FB_THREADS"
FB_THREADS_MIN = 1
FB_THREADS_MAX = 10
