# -*- coding: utf-8 -*-
"""
Автоматизация регистрации на Facebook: Chrome в режиме инкогнито, видимый.
Заполнение формы по порядку полей, с задержками и посимвольным вводом как у человека.
"""

import json
import random
import time
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.common.exceptions import TimeoutException, WebDriverException

import config


def _human_delay():
    """Случайная пауза между действиями (как человек)."""
    time.sleep(random.uniform(config.HUMAN_DELAY_MIN, config.HUMAN_DELAY_MAX))


def _human_type(driver: webdriver.Chrome, element, text: str):
    """Ввод текста посимвольно с паузой, скролл к полю и фокус."""
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(random.uniform(0.1, 0.25))
    element.click()
    element.clear()
    _human_delay()
    for ch in text:
        element.send_keys(ch)
        time.sleep(random.uniform(config.HUMAN_TYPE_DELAY_MIN, config.HUMAN_TYPE_DELAY_MAX))
    _human_delay()


# Зарезервировано на будущее: передача proxy в options
def create_driver(proxy: Optional[str] = None):
    """Создать Chrome в режиме инкогнито, видимый. proxy пока не используется."""
    opts = Options()
    opts.add_argument("--incognito")
    # Видимый режим — не headless
    # opts.add_argument("--headless")  # не добавляем
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    if proxy:
        opts.add_argument("--proxy-server={}".format(proxy))
    driver = webdriver.Chrome(options=opts)
    driver.implicitly_wait(3)
    return driver


def _find_input(driver, names: list, placeholders: list = None):
    """
    Найти поле ввода по одному из name или placeholder (разные локали: EN, RU и т.д.).
    names — список атрибутов name для проверки, placeholders — список текстов placeholder.
    """
    for name in names:
        try:
            return driver.find_element(By.NAME, name)
        except Exception:
            pass
    for ph in (placeholders or []):
        try:
            return driver.find_element(By.CSS_SELECTOR, "input[placeholder='{}']".format(ph.replace("'", "\\'")))
        except Exception:
            pass
    return None


# Аббревиатуры месяцев для select_by_visible_text (EN)
_MONTH_VISIBLE = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _select_birthday(driver: webdriver.Chrome, day: int, month: int, year: int):
    """Выбор даты рождения: day, month, year. Сначала birthday_*, потом day/month/year. Скролл и пауза."""
    # Порядок как на странице: день, месяц, год
    for by, val in [(By.NAME, "birthday_day"), (By.NAME, "day"), (By.ID, "day")]:
        try:
            el = driver.find_element(by, val)
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
            _human_delay()
            Select(el).select_by_value(str(day))
            break
        except Exception:
            pass
    _human_delay()
    for by, val in [(By.NAME, "birthday_month"), (By.NAME, "month"), (By.ID, "month")]:
        try:
            el = driver.find_element(by, val)
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
            sel = Select(el)
            try:
                sel.select_by_value(str(month))
            except Exception:
                sel.select_by_visible_text(_MONTH_VISIBLE[month - 1])
            break
        except Exception:
            pass
    _human_delay()
    for by, val in [(By.NAME, "birthday_year"), (By.NAME, "year"), (By.ID, "year")]:
        try:
            el = driver.find_element(by, val)
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
            Select(el).select_by_value(str(year))
            break
        except Exception:
            pass
    _human_delay()


def _select_female(driver: webdriver.Chrome):
    """Выбрать пол: Женский (Female / Женщина). Скролл к элементу, затем клик."""
    try:
        el = driver.find_element(By.CSS_SELECTOR, "input[type='radio'][value='1']")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
        _human_delay()
        el.click()
        return
    except Exception:
        pass
    try:
        for label in driver.find_elements(By.TAG_NAME, "label"):
            t = label.text.lower().strip()
            if "female" in t or "женск" in t or t == "женщина":
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", label)
                _human_delay()
                label.click()
                return
    except Exception:
        pass


def register_facebook(
    driver: webdriver.Chrome,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    birth_day: int,
    birth_month: int,
    birth_year: int,
    get_code_callback,
) -> Optional[dict]:
    """
    Выполнить регистрацию на Facebook.
    get_code_callback — функция без аргументов, возвращает код из письма (str).
    При успехе возвращает {"email": str, "password": str, "cookies": list}.
    При капче/блоке/ошибке — возвращает None (попытка считается неудачной).
    """
    try:
        driver.get(config.FB_SIGNUP_URL)
        wait = WebDriverWait(driver, config.ELEMENT_WAIT_TIMEOUT)
        _human_delay()

        # Порядок как у человека: имя → фамилия → дата рождения → пол → email → пароль

        # 1. Имя
        fn = _find_input(driver, ["firstname"], ["First name", "Имя"])
        if not fn:
            fn = wait.until(EC.presence_of_element_located((By.NAME, "firstname")))
        _human_type(driver, fn, first_name)

        # 2. Фамилия
        ln = _find_input(driver, ["lastname"], ["Last name", "Фамилия"])
        if not ln:
            ln = driver.find_element(By.NAME, "lastname")
        _human_type(driver, ln, last_name)

        # 3. Дата рождения (день, месяц, год)
        _select_birthday(driver, birth_day, birth_month, birth_year)

        # 4. Пол — женский
        _select_female(driver)
        _human_delay()

        # 5. Email / телефон
        reg_email = _find_input(
            driver,
            ["reg_email__"],
            ["Mobile number or email", "Номер мобильного телефона или эл. адрес", "Email or phone number"],
        )
        if not reg_email:
            reg_email = driver.find_element(By.NAME, "reg_email__")
        _human_type(driver, reg_email, email)

        # 6. Подтверждение email (если появилось поле)
        time.sleep(0.5)
        reg_conf = _find_input(driver, ["reg_email_confirmation__"], [])
        if reg_conf:
            _human_type(driver, reg_conf, email)

        # 7. Пароль — ждём появления и видимости поля (после почты форма может обновляться)
        pwd_el = None
        wait = WebDriverWait(driver, config.ELEMENT_WAIT_TIMEOUT)
        for by, val in [
            (By.ID, "password_step_input"),
            (By.NAME, "reg_passwd__"),
            (By.CSS_SELECTOR, "input[data-type='password'][name='reg_passwd__']"),
            (By.CSS_SELECTOR, "input[aria-label='Новый пароль']"),
        ]:
            try:
                pwd_el = wait.until(EC.visibility_of_element_located((by, val)))
                break
            except Exception:
                continue
        if not pwd_el:
            try:
                pwd_el = wait.until(EC.presence_of_element_located((By.NAME, "reg_passwd__")))
            except Exception:
                pass
        if not pwd_el:
            return None
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", pwd_el)
        time.sleep(0.3)
        pwd_el.click()
        _human_delay()
        pwd_el.clear()
        _human_delay()
        for ch in password:
            pwd_el.send_keys(ch)
            time.sleep(random.uniform(config.HUMAN_TYPE_DELAY_MIN, config.HUMAN_TYPE_DELAY_MAX))
        _human_delay()

        # Пауза 2–5 сек перед нажатием кнопки (как человек)
        time.sleep(random.uniform(config.PASSWORD_TO_SUBMIT_DELAY_MIN, config.PASSWORD_TO_SUBMIT_DELAY_MAX))

        # 8. Кнопка «Зарегистрироваться» — ждём кликабельности, клик или JS-клик
        btn = None
        for by, val in [
            (By.NAME, "websubmit"),
            (By.CSS_SELECTOR, "button[type='submit'][name='websubmit']"),
            (By.XPATH, "//button[contains(., 'Зарегистрироваться') or contains(., 'Sign Up')]"),
            (By.CSS_SELECTOR, "button[type='submit']"),
        ]:
            try:
                btn = wait.until(EC.element_to_be_clickable((by, val)))
                break
            except Exception:
                continue
        if not btn:
            return None
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
        _human_delay()
        try:
            btn.click()
        except Exception:
            driver.execute_script("arguments[0].click();", btn)

        # Ожидание 30 сек после отправки формы (далее — по твоим указаниям)
        time.sleep(config.AFTER_SUBMIT_WAIT_SEC)

        # Проверка на капчу / security check (EN и RU)
        page_lower = driver.page_source.lower()
        if any(
            s in page_lower for s in ("security check", "captcha", "проверка безопасности")
        ):
            return None

        # Ожидание шага с вводом кода
        code_input = None
        try:
            code_input = WebDriverWait(driver, config.EMAIL_CODE_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.NAME, "code"))
            )
        except TimeoutException:
            # Может быть другой селектор или уже залогинило
            try:
                code_input = driver.find_element(By.NAME, "code")
            except Exception:
                pass
        if code_input:
            code = get_code_callback()
            if not code:
                return None
            code_input.clear()
            code_input.send_keys(code)
            try:
                driver.find_element(By.NAME, "confirm").click()
            except Exception:
                driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(3)

        # Ещё раз проверка на капчу после кода
        if "security check" in driver.page_source.lower() or "проверка безопасности" in driver.page_source.lower():
            return None

        # Успех: собираем cookies
        time.sleep(1)
        cookies = driver.get_cookies()
        return {
            "email": email,
            "password": password,
            "cookies": cookies,
        }
    except (TimeoutException, WebDriverException, Exception):
        return None


def cookies_to_json_line(cookies: list) -> str:
    """Сериализовать список cookies в одну строку JSON (без переносов)."""
    return json.dumps(cookies, ensure_ascii=False)
