# -*- coding: utf-8 -*-
"""
Автоматизация регистрации на Facebook: Chrome в режиме инкогнито, видимый.
Заполнение формы по порядку полей, с задержками и посимвольным вводом как у человека.
"""

import json
import logging
import random
import time
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.common.exceptions import TimeoutException, WebDriverException

import config
from proxy_bridge import start_bridge

logger = logging.getLogger(__name__)


def _human_delay():
    """Случайная пауза между действиями (как человек)."""
    time.sleep(random.uniform(config.HUMAN_DELAY_MIN, config.HUMAN_DELAY_MAX))


# Соседи клавиш на QWERTY (латиница, для имитации опечаток)
_KEYBOARD_NEIGHBORS = {
    "q": "wa", "w": "qeas", "e": "wrsd", "r": "etdf", "t": "ryfg", "y": "tugh", "u": "yihj", "i": "uojk", "o": "ipkl", "p": "ol",
    "a": "qwsx", "s": "weadxz", "d": "ersfc", "f": "rtdgv", "g": "tyfhvb", "h": "yugjbn", "j": "uihknm", "k": "iojlm", "l": "opk",
    "z": "asx", "x": "sdzc", "c": "dfxv", "v": "fgcb", "b": "ghvn", "n": "hjbm", "m": "jkn",
}


def _human_type(driver: webdriver.Chrome, element, text: str):
    """Ввод текста посимвольно с паузой, скролл к полю и фокус. При TYPOS_ENABLED — изредка имитация опечатки."""
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(random.uniform(0.1, 0.25))
    element.click()
    element.clear()
    _human_delay()
    if config.TYPOS_ENABLED:
        typo_prob = getattr(config, "TYPOS_PROBABILITY_PER_CHAR", 0.015)
        pause_min = getattr(config, "TYPOS_PAUSE_AFTER_MISTAKE_MIN", 0.2)
        pause_max = getattr(config, "TYPOS_PAUSE_AFTER_MISTAKE_MAX", 0.6)
        for ch in text:
            neighbors = _KEYBOARD_NEIGHBORS.get(ch.lower())
            if neighbors and random.random() < typo_prob:
                wrong = random.choice(neighbors)
                if ch.isupper():
                    wrong = wrong.upper()
                element.send_keys(wrong)
                time.sleep(random.uniform(pause_min, pause_max))
                element.send_keys(Keys.BACKSPACE)
                element.send_keys(ch)
            else:
                element.send_keys(ch)
            time.sleep(random.uniform(config.HUMAN_TYPE_DELAY_MIN, config.HUMAN_TYPE_DELAY_MAX))
    else:
        for ch in text:
            element.send_keys(ch)
            time.sleep(random.uniform(config.HUMAN_TYPE_DELAY_MIN, config.HUMAN_TYPE_DELAY_MAX))
    _human_delay()


def create_driver(
    proxy: Optional[dict] = None,
    window_size: Optional[tuple[int, int]] = None,
    user_agent: Optional[str] = None,
    timezone_id: Optional[str] = None,
):
    """Создать Chrome в режиме инкогнито, видимый.

    proxy — dict с полями host/port/user/password или None.
    Если есть user и password — запускается локальный мост (pproxy), Chrome подключается к 127.0.0.1.
    Иначе — прямой --proxy-server=socks5://host:port. Протокол в config.PROXY_PROTOCOL.
    window_size — (width, height) для уникального fingerprint потока; если задано — --window-size=w,h.
    user_agent — строка User-Agent для подмены отпечатка (язык интерфейса не меняем).
    timezone_id — IANA таймзона (CDP Emulation.setTimezoneOverride); при ошибке CDP логируем и продолжаем.
    """
    opts = Options()
    opts.add_argument("--incognito")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    if window_size:
        w, h = window_size
        opts.add_argument(f"--window-size={w},{h}")
    if user_agent:
        opts.add_argument("--user-agent=" + user_agent)

    bridge_stop = None
    if proxy:
        host = proxy.get("host")
        port = proxy.get("port")
        user = proxy.get("user") or ""
        password = proxy.get("password") or ""
        # Прокси с авторизацией — поднимаем локальный мост
        if user and password and host and port:
            local_port, bridge_stop = start_bridge(proxy)
            opts.add_argument(f"--proxy-server={config.PROXY_PROTOCOL}://127.0.0.1:{local_port}")
        elif host and port:
            opts.add_argument(f"--proxy-server={config.PROXY_PROTOCOL}://{host}:{port}")

    driver = webdriver.Chrome(options=opts)
    driver.implicitly_wait(3)
    if timezone_id:
        try:
            driver.execute_cdp_cmd("Emulation.setTimezoneOverride", {"timezoneId": timezone_id})
        except Exception as e:
            logger.warning("Не удалось задать таймзону %s через CDP: %s", timezone_id, e)
    if bridge_stop is not None:
        driver._proxy_bridge_stop = bridge_stop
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


def _wait_page_ready(driver: webdriver.Chrome, timeout: int = 15) -> None:
    """Дождаться готовности страницы (document.readyState == complete) и короткой паузы для динамического контента."""
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
    except TimeoutException:
        pass
    _human_delay()


def _dismiss_cookie_consent(driver: webdriver.Chrome) -> None:
    """Если на странице есть баннер «Разрешить все cookie» — кликнуть по нему; иначе ничего не делать."""
    # Сначала даём странице и баннеру время отрендериться
    page_wait = getattr(config, "COOKIE_CONSENT_PAGE_WAIT_SEC", 2)
    time.sleep(page_wait)
    # Варианты селектора: точный текст и варианты с contains (на случай разного форматирования)
    xpaths = [
        '//span[normalize-space(.)="Разрешить все cookie"]',
        '//*[normalize-space(.)="Разрешить все cookie"]',
        '//span[contains(text(), "Разрешить все cookie")]',
        '//*[contains(text(), "Разрешить все cookie")]',
    ]
    timeout = config.COOKIE_CONSENT_WAIT_TIMEOUT
    deadline = time.time() + timeout
    el = None
    while time.time() < deadline:
        for xpath in xpaths:
            try:
                candidates = driver.find_elements(By.XPATH, xpath)
                for c in candidates:
                    if c.is_displayed():
                        el = c
                        break
                if el:
                    break
            except Exception:
                pass
        if el:
            break
        time.sleep(0.5)
    if not el or not el.is_displayed():
        return
    # Кликабельный элемент: сам span или родитель (кнопка/ссылка)
    click_target = el
    try:
        parent = el.find_element(By.XPATH, "..")
        if parent.is_displayed():
            tag = parent.tag_name.lower()
            role = parent.get_attribute("role") or ""
            if tag in ("button", "a") or role == "button":
                click_target = parent
    except Exception:
        pass
    try:
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", click_target)
        time.sleep(random.uniform(0.3, 0.7))
        try:
            click_target.click()
        except Exception:
            driver.execute_script("arguments[0].click();", click_target)
        logger.info("Клик по «Разрешить все cookie»")
        _human_delay()
    except Exception as e:
        logger.debug("Клик по баннеру cookie не удался: %s", e)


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


def _delay_between_fields():
    """Пауза перед следующим полем; изредка — длинная «думающая» пауза."""
    time.sleep(random.uniform(config.DELAY_BETWEEN_FIELDS_MIN, config.DELAY_BETWEEN_FIELDS_MAX))
    if random.random() < getattr(config, "DELAY_OCCASIONAL_THINK_PROB", 0.15):
        time.sleep(random.uniform(config.DELAY_OCCASIONAL_THINK_MIN, config.DELAY_OCCASIONAL_THINK_MAX))


def _step_firstname(driver, data, wait) -> bool:
    """Шаг: ввод имени."""
    fn = _find_input(driver, ["firstname"], ["First name", "Имя"])
    if not fn:
        fn = wait.until(EC.presence_of_element_located((By.NAME, "firstname")))
    _human_type(driver, fn, data["first_name"])
    logger.info("Имя введено")
    return True


def _step_lastname(driver, data, wait) -> bool:
    """Шаг: ввод фамилии."""
    ln = _find_input(driver, ["lastname"], ["Last name", "Фамилия"])
    if not ln:
        ln = driver.find_element(By.NAME, "lastname")
    _human_type(driver, ln, data["last_name"])
    logger.info("Фамилия введена")
    return True


def _step_birthday(driver, data, wait) -> bool:
    """Шаг: выбор даты рождения."""
    _select_birthday(driver, data["birth_day"], data["birth_month"], data["birth_year"])
    logger.info("Дата рождения выбрана")
    return True


def _step_gender(driver, data, wait) -> bool:
    """Шаг: выбор пола (женский)."""
    _select_female(driver)
    _human_delay()
    logger.info("Пол выбран")
    return True


def _step_password(driver, data, wait) -> bool:
    """Шаг: ввод пароля."""
    time.sleep(0.5)
    pwd_el = None
    pwd_selector_used = None
    selectors = [
        (By.XPATH, "//form[@id='reg']//input[@name='reg_passwd__']", "form#reg input[name=reg_passwd__]"),
        (By.XPATH, "//form[@id='reg']//input[@type='password']", "form#reg input[type=password]"),
        (By.XPATH, "//form[@id='reg']//input[@id='password_step_input']", "form#reg #password_step_input"),
        (By.CSS_SELECTOR, "form#reg input#password_step_input", "#password_step_input в form#reg"),
        (By.CSS_SELECTOR, "form#reg input[name=reg_passwd__]", "form#reg input reg_passwd__"),
        (By.ID, "password_step_input", "id=password_step_input"),
        (By.NAME, "reg_passwd__", "name=reg_passwd__"),
    ]
    for by, val, desc in selectors:
        try:
            if by in (By.XPATH, By.CSS_SELECTOR):
                elements = driver.find_elements(by, val)
            else:
                elements = [driver.find_element(by, val)] if driver.find_elements(by, val) else []
            for el in elements:
                try:
                    if el.is_displayed():
                        pwd_el = el
                        pwd_selector_used = desc
                        break
                except Exception:
                    continue
                if pwd_el:
                    break
            if pwd_el:
                break
        except Exception:
            continue
    if not pwd_el:
        logger.warning("Завершаем поток: поле пароля не найдено ни одним селектором (form#reg и др.)")
        return False
    logger.info("Поле пароля найдено: %s", pwd_selector_used)
    _human_type(driver, pwd_el, data["password"])
    try:
        driver.execute_script(
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
            "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
            pwd_el,
        )
    except Exception:
        pass
    logger.info("Пароль введён")
    return True


def _step_email(driver, data, wait) -> bool:
    """Шаг: ввод email и при наличии — подтверждение email."""
    reg_email = _find_input(
        driver,
        ["reg_email__"],
        ["Mobile number or email", "Номер мобильного телефона или эл. адрес", "Email or phone number"],
    )
    if not reg_email:
        reg_email = driver.find_element(By.NAME, "reg_email__")
    _human_type(driver, reg_email, data["email"])
    logger.info("Email введён")
    time.sleep(0.5)
    try:
        reg_conf = _find_input(driver, ["reg_email_confirmation__"], [])
        if reg_conf and reg_conf.is_displayed():
            _human_type(driver, reg_conf, data["email"])
    except Exception:
        pass
    return True


# Шаги заполнения формы (порядок рандомизируется, кнопка — всегда последняя)
_ORDERABLE_STEPS = [_step_firstname, _step_lastname, _step_birthday, _step_gender, _step_password, _step_email]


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
        # Дождаться полной загрузки страницы перед поиском баннера и полей формы
        _wait_page_ready(driver, timeout=config.ELEMENT_WAIT_TIMEOUT)
        wait = WebDriverWait(driver, config.ELEMENT_WAIT_TIMEOUT)
        # Закрытие баннера cookie, если он появился (внутри — доп. пауза и ожидание до 10 сек)
        _dismiss_cookie_consent(driver)
        logger.info("Форма регистрации открыта, начинаем заполнение")

        data = {
            "first_name": first_name,
            "last_name": last_name,
            "birth_day": birth_day,
            "birth_month": birth_month,
            "birth_year": birth_year,
            "password": password,
            "email": email,
        }

        # Рандомный порядок полей: перемешиваем шаги, кнопка — всегда в конце
        steps = list(_ORDERABLE_STEPS)
        random.shuffle(steps)
        for i, step_fn in enumerate(steps):
            if i > 0:
                _delay_between_fields()
            try:
                if not step_fn(driver, data, wait):
                    return None
            except Exception as e:
                logger.exception("Шаг заполнения завершился ошибкой: %s", e)
                return None

        # Пауза перед нажатием кнопки (как человек)
        time.sleep(random.uniform(config.PASSWORD_TO_SUBMIT_DELAY_MIN, config.PASSWORD_TO_SUBMIT_DELAY_MAX))

        # Кнопка «Зарегистрироваться» (form#reg button[name=websubmit])
        logger.info("Ищем кнопку отправки в form#reg...")
        btn = None
        for by, val in [
            (By.XPATH, "//form[@id='reg']//button[@name='websubmit']"),
            (By.CSS_SELECTOR, "form#reg button[name=websubmit]"),
            (By.XPATH, "//form[@id='reg']//button[@type='submit']"),
            (By.NAME, "websubmit"),
            (By.CSS_SELECTOR, "button[type='submit'][name='websubmit']"),
        ]:
            try:
                candidates = driver.find_elements(by, val)
                for b in candidates:
                    try:
                        if b.is_displayed() and b.is_enabled():
                            btn = b
                            break
                    except Exception:
                        continue
                if btn:
                    break
            except Exception:
                continue
        if not btn:
            logger.warning("Завершаем поток: кнопка «Зарегистрироваться» не найдена в form#reg")
            return None
        logger.info("Кнопка найдена, клик через JS...")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
        _human_delay()
        try:
            driver.execute_script("arguments[0].click();", btn)
        except Exception:
            try:
                btn.click()
            except Exception:
                driver.execute_script("arguments[0].click();", btn)
        logger.info("Кнопка нажата")

        # Ожидание 30 сек — смотрим, пропустил ли FB регистрацию или просит код
        logger.info("Ждём %s сек, проверяем страницу...", config.AFTER_SUBMIT_WAIT_SEC)
        time.sleep(config.AFTER_SUBMIT_WAIT_SEC)

        current_url = driver.current_url
        current_url_lower = current_url.lower()
        logger.info("Текущий URL после ожидания: %s", current_url)

        # Если увидели checkpoint в URL — сразу считаем попытку неуспешной
        if "checkpoint" in current_url_lower:
            logger.warning(
                "Завершаем поток: в URL обнаружен checkpoint (FB требует доп. проверку / блок). URL: %s",
                current_url,
            )
            return None

        # Проверка текста на странице после нажатия «Зарегистрироваться»
        try:
            page_text = driver.find_element(By.TAG_NAME, "body").text
            if "Попробуйте другой или используйте для регистрации" in page_text:
                logger.warning(
                    "Завершаем поток: на странице обнаружен текст «Попробуйте другой или используйте для регистрации»"
                )
                return None
            if "Этот номер связан с другим аккаунтом" in page_text:
                logger.warning(
                    "Завершаем поток: на странице обнаружен текст «Этот номер связан с другим аккаунтом»"
                )
                return {"error": "number_linked_to_other_account"}
        except Exception:
            pass

        # confirmemail в URL в любом виде (confirmemail.php или путь с confirmemail)
        has_confirmemail = "confirmemail" in current_url_lower
        logger.info("confirmemail в URL: %s", "да" if has_confirmemail else "нет")

        # Если в URL confirmemail — FB пропустил регистрацию и просит код с почты
        if has_confirmemail:
            logger.info("Ветка confirmemail: начинаем получение кода с почты")
            logger.info(
                "Ветка confirmemail: дополнительно ждём %s сек перед запросом письма",
                config.AFTER_SUBMIT_WAIT_SEC,
            )
            time.sleep(config.AFTER_SUBMIT_WAIT_SEC)
            logger.info("Ветка confirmemail: вызываем get_code_callback()...")
            code = get_code_callback()
            if not code:
                logger.warning("Завершаем поток: код (SMS/почта) не получен (get_code_callback вернул пусто)")
                return {"error": "code_not_received"}
            logger.info("Ветка confirmemail: код получен (%s символов), ищем поле ввода", len(code))
            # Поле ввода кода: id=code_in_cliff, name=code, maxlength=5, префикс FB-
            code_input = None
            for by, val in [
                (By.ID, "code_in_cliff"),
                (By.NAME, "code"),
                (By.CSS_SELECTOR, "input[aria-label*='FB-'][name='code']"),
                (By.CSS_SELECTOR, "input#code_in_cliff"),
            ]:
                try:
                    el = driver.find_element(by, val)
                    if el.is_displayed():
                        code_input = el
                        logger.info("Ветка confirmemail: поле ввода кода найдено (селектор %s)", val)
                        break
                except Exception:
                    continue
            if not code_input:
                logger.warning("Завершаем поток: поле ввода кода (code_in_cliff) не найдено на странице")
                return None
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", code_input)
            _human_delay()
            code_input.clear()
            code_input.send_keys(code[:5])
            _human_delay()
            logger.info("Ветка confirmemail: код введён в поле, ищем кнопку «Продолжить»")
            # Кнопка «Продолжить»: name=confirm, type=submit
            try:
                confirm_btn = driver.find_element(By.NAME, "confirm")
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", confirm_btn)
                _human_delay()
                driver.execute_script("arguments[0].click();", confirm_btn)
                logger.info("Ветка confirmemail: кнопка «Продолжить» нажата")
            except Exception as e:
                logger.warning("Ветка confirmemail: клик по name=confirm не удался (%s), пробуем submit", e)
                try:
                    driver.find_element(By.CSS_SELECTOR, "button[type='submit'][name='confirm']").click()
                    logger.info("Ветка confirmemail: кнопка нажата через submit")
                except Exception:
                    pass
            logger.info("Ветка confirmemail: ждём %s сек, затем сохраняем аккаунт", config.AFTER_SUBMIT_WAIT_SEC)
            time.sleep(config.AFTER_SUBMIT_WAIT_SEC)
        else:
            logger.warning(
                "Завершаем поток: в URL нет confirmemail (FB не пропустил регистрацию). URL был: %s",
                current_url,
            )
            return None

        # Успех: собираем cookies и сохраняем аккаунт
        logger.info("Регистрация успешна, собираем cookies")
        time.sleep(1)
        cookies = driver.get_cookies()
        return {
            "email": email,
            "password": password,
            "cookies": cookies,
        }
    except (TimeoutException, WebDriverException, Exception) as e:
        logger.exception("Завершаем поток: исключение при регистрации: %s", e)
        return None


def cookies_to_json_line(cookies: list) -> str:
    """Сериализовать список cookies в одну строку JSON (без переносов)."""
    return json.dumps(cookies, ensure_ascii=False)
