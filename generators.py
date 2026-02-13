# -*- coding: utf-8 -*-
"""Генерация случайных данных для регистрации: имя, фамилия, пароль, дата рождения. Пол всегда женский."""

import random
from datetime import datetime, timedelta


# Списки женских имён и фамилий (латиница, подходят для Facebook). Расширенные пулы для рандомизации.
FEMALE_FIRST_NAMES = [
    "Emma", "Olivia", "Ava", "Sophia", "Isabella", "Mia", "Charlotte", "Amelia",
    "Harper", "Evelyn", "Abigail", "Emily", "Ella", "Elizabeth", "Camila",
    "Luna", "Sofia", "Avery", "Mila", "Aria", "Scarlett", "Penelope", "Layla",
    "Chloe", "Victoria", "Madison", "Eleanor", "Grace", "Nora", "Riley",
    "Zoey", "Hannah", "Hazel", "Lily", "Violet", "Lillian", "Zoe", "Stella",
    "Aurora", "Natalie", "Emilia", "Everly", "Leah", "Addison", "Lucy", "Anna",
    "Caroline", "Genesis", "Aaliyah", "Kennedy", "Kinsley", "Allison", "Maya",
    "Sarah", "Madelyn", "Adeline", "Alexa", "Ariana", "Elena", "Gabriella",
    "Naomi", "Alice", "Sadie", "Hailey", "Eva", "Emery", "Autumn", "Quinn",
    "Nevaeh", "Piper", "Ruby", "Serenity", "Willow", "Reese", "Eden", "Eliana",
    "Cora", "Lydia", "Aubrey", "Arianna", "Elise", "Peyton", "Claire", "Ivy",
    "Reagan", "Hadley", "Bella", "Skylar", "Paisley", "Ellie", "Katherine",
    "Sophie", "Josephine", "Emerson", "Adalynn", "Natalia", "Brooklyn", "Vivian",
    "Madeline", "Brielle", "Rylee", "Jade", "Athena", "Liliana", "Khloe",
    "Alexandra", "Isla", "Eden", "Valentina", "Arya", "Clara", "Melanie",
    "Mackenzie", "Reagan", "Adalyn", "Lyla", "Alina", "Kylie", "Alyssa",
]

FEMALE_LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
    "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen",
    "Hill", "Flores", "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera",
    "Campbell", "Mitchell", "Carter", "Roberts", "Gomez", "Phillips", "Evans",
    "Turner", "Diaz", "Parker", "Cruz", "Edwards", "Collins", "Reyes", "Stewart",
    "Morris", "Morales", "Murphy", "Cook", "Rogers", "Gutierrez", "Ortiz",
    "Morgan", "Cooper", "Peterson", "Bailey", "Reed", "Kelly", "Howard",
    "Ramos", "Kim", "Cox", "Ward", "Richardson", "Watson", "Brooks", "Chavez",
    "Wood", "James", "Bennett", "Gray", "Mendoza", "Ruiz", "Hughes", "Price",
    "Alvarez", "Castillo", "Sanders", "Patel", "Myers", "Long", "Ross", "Foster",
    "Jimenez", "Powell", "Jenkins", "Perry", "Russell", "Sullivan", "Bell",
    "Coleman", "Butler", "Henderson", "Barnes", "Gonzales", "Fisher", "Vasquez",
    "Simmons", "Romero", "Jordan", "Alexander", "Riley", "Griffin", "Diaz",
    "Hayes", "Myers", "Ford", "Hamilton", "Graham", "Sullivan", "Wallace",
    "Woods", "Cole", "West", "Jordan", "Owens", "Reynolds", "Fisher", "Ellis",
    "Harrison", "Gibson", "McDonald", "Cruz", "Marshall", "Ortiz", "Gomez",
    "Murray", "Freeman", "Wells", "Webb", "Simpson", "Stevens", "Tucker",
    "Porter", "Hunter", "Hicks", "Crawford", "Boyd", "Mason", "Morales",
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
