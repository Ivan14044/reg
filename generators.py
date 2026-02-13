# -*- coding: utf-8 -*-
"""Генерация случайных данных для регистрации: имя, фамилия, пароль, дата рождения. Пол всегда женский."""

import random
from datetime import datetime, timedelta


# Списки женских имён и фамилий (латиница, подходят для Facebook)
FEMALE_FIRST_NAMES = [
    "Emma", "Olivia", "Ava", "Sophia", "Isabella", "Mia", "Charlotte", "Amelia",
    "Harper", "Evelyn", "Abigail", "Emily", "Ella", "Elizabeth", "Camila",
    "Luna", "Sofia", "Avery", "Mila", "Aria", "Scarlett", "Penelope", "Layla",
    "Chloe", "Victoria", "Madison", "Eleanor", "Grace", "Nora", "Riley",
]

FEMALE_LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
]


def random_first_name() -> str:
    """Случайное женское имя."""
    return random.choice(FEMALE_FIRST_NAMES)


def random_last_name() -> str:
    """Случайная фамилия."""
    return random.choice(FEMALE_LAST_NAMES)


def random_password(min_len: int = 10, max_len: int = 16) -> str:
    """Случайный пароль: буквы + цифры, минимум одна заглавная и цифра."""
    import string
    length = random.randint(min_len, max_len)
    alphabet = string.ascii_letters + string.digits
    pwd = [random.choice(string.ascii_uppercase), random.choice(string.digits)]
    pwd += [random.choice(alphabet) for _ in range(length - 2)]
    random.shuffle(pwd)
    return "".join(pwd)


def random_birthdate(min_age: int = 18, max_age: int = 50) -> tuple:
    """
    Случайная дата рождения (год назад от сегодня).
    Возвращает (day: int, month: int, year: int).
    """
    today = datetime.now()
    age = random.randint(min_age, max_age)
    birth = today - timedelta(days=365 * age + random.randint(0, 364))
    return birth.day, birth.month, birth.year


def generate_registration_data() -> dict:
    """
    Один набор данных для регистрации: имя, фамилия, пароль, дата (день, месяц, год).
    Пол не возвращаем — всегда женский в форме.
    """
    day, month, year = random_birthdate()
    return {
        "first_name": random_first_name(),
        "last_name": random_last_name(),
        "password": random_password(),
        "birth_day": day,
        "birth_month": month,
        "birth_year": year,
    }
