# -*- coding: utf-8 -*-
"""Генерация случайных данных для регистрации: имя, фамилия, пароль, дата рождения. Пол всегда женский."""

import random
from datetime import datetime, timedelta


# Реальные английские (UK/US) женские имена. Большой пул для рандомизации.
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
    "Alexandra", "Isla", "Valentina", "Arya", "Clara", "Melanie", "Mackenzie",
    "Adalyn", "Lyla", "Alina", "Kylie", "Alyssa", "Margaret", "Jennifer",
    "Linda", "Barbara", "Susan", "Jessica", "Ashley", "Amanda", "Brittany",
    "Samantha", "Nicole", "Rachel", "Lauren", "Megan", "Stephanie", "Heather",
    "Christina", "Rebecca", "Michelle", "Kimberly", "Amy", "Angela", "Melissa",
    "Laura", "Kelly", "Mary", "Patricia", "Nancy", "Betty", "Helen", "Sandra",
    "Donna", "Carol", "Ruth", "Sharon", "Cynthia", "Kathleen", "Deborah",
    "Pamela", "Janet", "Diane", "Julie", "Joyce", "Gloria", "Jean", "Rose",
    "Catherine", "Ann", "Marie", "Frances", "Judy", "Joy", "Diana", "Judith",
    "Martha", "Christine", "Brenda", "Jane", "Kathryn", "Maria", "Teresa",
    "Sara", "Janice", "Doris", "Marilyn", "Andrea", "Cheryl", "Mildred",
    "Joan", "Virginia", "Lois", "Phyllis", "Norma", "Paula", "Annie",
    "Peggy", "Crystal", "Gladys", "Rita", "Dawn", "Connie", "Florence",
    "Tracy", "Edna", "Tiffany", "Carmen", "Rosa", "Cindy", "Wendy", "Edith",
    "Sherry", "Sylvia", "Thelma", "Shannon", "Sheila", "Ethel", "Ellen", "Marsha",
]

# Реальные английские (UK/US) фамилии. Большой пул без дубликатов.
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
    "Simmons", "Romero", "Jordan", "Alexander", "Riley", "Griffin", "Hayes",
    "Ford", "Hamilton", "Graham", "Wallace", "Woods", "Cole", "West", "Owens",
    "Reynolds", "Ellis", "Harrison", "Gibson", "McDonald", "Marshall", "Murray",
    "Freeman", "Wells", "Webb", "Simpson", "Stevens", "Tucker", "Porter",
    "Hunter", "Hicks", "Crawford", "Boyd", "Mason", "Holmes", "Palmer", "Duncan",
    "Burns", "Nicholson", "Fleming", "Barker", "Davidson", "Barber", "Lloyd",
    "Chambers", "Ferguson", "Barton", "Lambert", "Holland", "Fuller", "Sharp",
    "Burgess", "Lawson", "Cross", "Hopkins", "Newman", "Ball", "Berry",
    "Gregory", "Hunt", "Black", "Kennedy", "Stone", "Hawkins", "Dunn", "Perkins",
    "Hudson", "Spencer", "Gardner", "Stephens", "Payne", "Pierce", "Matthews",
    "Wagner", "Watkins", "Larson", "Carlson", "Harper", "George", "Greene",
    "Burke", "Guzman", "Morrison", "Munoz", "Jacobs", "Obrien", "Franklin",
    "Lynch", "Bishop", "Carr", "Salazar", "Austin", "Mendez", "Gilbert",
    "Jensen", "Williamson", "Montgomery", "Harvey", "Oliver", "Howell", "Dean",
    "Hanson", "Weber", "Garrett", "Sims", "Wheeler", "Lane", "Johnston",
    "Warren", "Banks", "Mills", "Owen", "Reeves", "Fox", "Holt", "Schultz",
    "McCarthy", "Curtis", "Briggs", "Parks", "Norris", "Brady", "Benson",
    "Bowen", "Cummings", "Hines", "Baldwin", "Griffith", "Valdez", "Hubbard",
    "Becker", "Todd", "Gallegos", "Acosta", "Luna", "Strickland", "Townsend",
    "Potter", "Goodwin", "Walton", "Rowe", "Hampton", "Ortega", "Patton",
    "Swanson", "Joseph", "Francis", "Goodman", "Maldonado", "Yates", "Beck",
    "Andersen", "Buckley",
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
