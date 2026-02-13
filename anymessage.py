# -*- coding: utf-8 -*-
"""Клиент API AnyMessage Shop: заказ почты и получение сообщения (код подтверждения)."""

import logging
import os
import re
import time
import requests

import config

logger = logging.getLogger(__name__)


class AnyMessageError(Exception):
    """Ошибка при работе с API AnyMessage."""
    pass


def _get_token():
    """Токен из переменной окружения."""
    token = os.environ.get(config.ANYMESSAGE_TOKEN_ENV)
    if not token:
        raise AnyMessageError("Переменная окружения {} не задана".format(config.ANYMESSAGE_TOKEN_ENV))
    return token


def get_balance(token: str) -> float:
    """Получить баланс. GET .../user/balance?token=..."""
    r = requests.get(
        "https://api.anymessage.shop/user/balance",
        params={"token": token},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("status") == "error":
        raise AnyMessageError("balance: " + str(data.get("value", data)))
    return float(data.get("balance", 0))


def get_quantity(token: str, site: str = config.ANYMESSAGE_SITE) -> dict:
    """
    Список доступных доменов для сайта. GET .../email/quantity?token=...&site=...
    Возвращает dict вида {"gmx.com": {"count": N, "price": P}, ...}.
    """
    r = requests.get(
        "https://api.anymessage.shop/email/quantity",
        params={"token": token, "site": site},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("status") == "error":
        raise AnyMessageError("quantity: " + str(data.get("value", data)))
    return data.get("data", {})


def order_email(token: str, site: str = config.ANYMESSAGE_SITE, domain: str = None) -> tuple:
    """
    Заказать почту для сайта. Параметр domain обязателен (например gmx.com).
    Возвращает (id активации, email).
    """
    params = {"token": token, "site": site}
    if domain:
        params["domain"] = domain
    r = requests.get(
        "https://api.anymessage.shop/email/order",
        params=params,
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("status") == "error":
        raise AnyMessageError("order: " + str(data.get("value", data)))
    return data["id"], data["email"]


def get_message(token: str, activation_id: str, timeout_sec: int = None) -> str:
    """
    Получить сообщение по id активации. Ждёт появления письма с опросом.
    Возвращает тело сообщения (HTML или текст). Если письмо не пришло за timeout_sec — AnyMessageError.
    """
    timeout_sec = timeout_sec or config.EMAIL_CODE_WAIT_TIMEOUT
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        r = requests.get(
            "https://api.anymessage.shop/email/getmessage",
            params={"token": token, "id": activation_id},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        if data.get("status") == "success":
            value = data.get("value", "")
            message = data.get("message", "")
            logger.info(
                "Ответ AnyMessage getmessage: status=success, value=%r, len(message)=%d",
                value,
                len(message or ""),
            )
            return (message or "") or value
        if data.get("value") != "wait message":
            logger.warning("Ответ AnyMessage getmessage: status=error, value=%r, data=%s", data.get("value"), data)
            raise AnyMessageError("getmessage: " + str(data.get("value", data)))
        time.sleep(config.POLL_MESSAGE_INTERVAL)
    raise AnyMessageError("getmessage: таймаут, письмо не пришло")


def extract_confirmation_code(html_or_text: str) -> str:
    """
    Извлечь код подтверждения Facebook из текста/HTML письма.
    Поддерживает: FB-12345 (5 цифр), просто 5–8 цифр, код в ссылке.
    Поле ввода принимает 5 символов (maxlength=5), вводим только цифры без префикса FB-.
    """
    text = re.sub(r"<[^>]+>", " ", html_or_text)
    text = re.sub(r"\s+", " ", text).strip()
    # Код формата FB-12345 (5 цифр) — вводим только 5 цифр
    match = re.search(r"FB-(\d{5})\b", html_or_text + " " + text, re.I)
    if match:
        return match.group(1)
    # Просто 5 цифр (типичный код подтверждения)
    match = re.search(r"\b(\d{5})\b", text)
    if match:
        return match.group(1)
    match = re.search(r"\b(\d{5,8})\b", text)
    if match:
        return match.group(1)[:5]
    match = re.search(r"code=(\d{5,8})", html_or_text, re.I)
    if match:
        return match.group(1)[:5]
    return ""
