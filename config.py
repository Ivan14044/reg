# -*- coding: utf-8 -*-
"""Конфигурация: пути, задержки, URL."""

import os

# Переменная окружения для токена AnyMessage Shop
ANYMESSAGE_TOKEN_ENV = "ANYMESSAGE_TOKEN"

# Файл для сохранения аккаунтов (в папке скрипта, дописывание в конец)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REGISTERED_ACCOUNTS_FILE = os.path.join(SCRIPT_DIR, "registered_accounts.txt")

# GUI: интервал автосохранения настроек (сек); сохраняет даже при остановке без закрытия окна
GUI_SETTINGS_AUTOSAVE_INTERVAL_SEC = 30

# Пауза между попытками регистрации (секунды)
DELAY_BETWEEN_ATTEMPTS_SEC = 30

# Сайт для заказа почты в AnyMessage
ANYMESSAGE_SITE = "facebook.com"

# URL страницы регистрации Facebook (r.php — актуальная форма)
FB_SIGNUP_URL = "https://www.facebook.com/r.php?entry_point=login"

# Таймауты ожидания элементов (секунды)
ELEMENT_WAIT_TIMEOUT = 15
# Пауза после загрузки r.php перед поиском баннера cookie (сек) — дать время отрендерить страницу и баннер
COOKIE_CONSENT_PAGE_WAIT_SEC = 2
# Ожидание появления баннера cookie (сек); если не появился — продолжаем без клика
COOKIE_CONSENT_WAIT_TIMEOUT = 10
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

# Режим регистрации: email (AnyMessage) | phone (Grizzly SMS)
FB_REG_MODE_ENV = "FB_REG_MODE"

# Grizzly SMS API (регистрация по номеру)
GRIZZLY_API_KEY_ENV = "GRIZZLY_API_KEY"
GRIZZLY_BASE_URL = "https://api.grizzlysms.com/stubs/handler_api.php"
GRIZZLY_SERVICE_FB = "fb"
# Переменные окружения для номера: страна (код или "any"), макс. цена
FB_PHONE_COUNTRY_ENV = "FB_PHONE_COUNTRY"
FB_PHONE_MAX_PRICE_ENV = "FB_PHONE_MAX_PRICE"
# Таймаут ожидания SMS и интервал опроса getStatus (секунды)
SMS_CODE_WAIT_TIMEOUT = 120
SMS_POLL_INTERVAL = 5
# При отсутствии номеров (NO_NUMBERS): пауза перед повторной попыткой getNumber (секунды)
GRIZZLY_GET_NUMBER_RETRY_DELAY_SEC = 5

# Домены для почты: переменная окружения, список через запятую (пусто = все доступные)
FB_EMAIL_DOMAINS_ENV = "FB_EMAIL_DOMAINS"

# Количество одновременных потоков регистрации (1–10), переменная окружения
FB_THREADS_ENV = "FB_THREADS"
FB_THREADS_MIN = 1
FB_THREADS_MAX = 10

# Префикс строки в stdout для передачи счётчиков в GUI (успешно/неуспешно)
FB_STATS_PREFIX = "[FB_STATS]"

# Уникальное разрешение окна на поток (fingerprint): список (width, height) для выбора N разных
# Каждый поток получает одно закреплённое разрешение на все свои попытки
FB_WINDOW_SIZES = [
    (1280, 720),
    (1366, 768),
    (1440, 900),
    (1536, 864),
    (1400, 900),
    (1600, 900),
    (1280, 800),
    (1920, 1080),
    (1200, 800),
    (1512, 982),
]

# Профили fingerprint на поток: UA + таймзона (язык не меняем — скрипт завязан на RU/EN интерфейсе)
# Размер окна подставляется из FB_WINDOW_SIZES по индексу потока при сборке profiles в main
FB_FINGERPRINT_PROFILES = [
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "timezone_id": "America/New_York",
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "timezone_id": "Europe/London",
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "timezone_id": "Europe/Berlin",
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "timezone_id": "Europe/Moscow",
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
        "timezone_id": "America/Chicago",
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
        "timezone_id": "Asia/Tokyo",
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "timezone_id": "Europe/Paris",
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "timezone_id": "Australia/Sydney",
    },
]
