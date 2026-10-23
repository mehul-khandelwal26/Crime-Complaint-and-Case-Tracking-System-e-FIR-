import os

import bcrypt
import pymysql
from dotenv import load_dotenv

load_dotenv()

DB = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "efir_db"),
)

DEMO_PASSWORD = "demo123"

ACCOUNTS = [
    # station heads (admins)
    ("sho_adajan",   "ADMIN",   None, 1),
    ("sho_varachha", "ADMIN",   None, 4),
    ("sho_athwa",    "ADMIN",   None, 7),
    # officers
    ("meena",   "OFFICER", None, 2),
    ("kiran",   "OFFICER", None, 3),
    ("anita",   "OFFICER", None, 5),
    ("vikram",  "OFFICER", None, 6),
    ("pooja",   "OFFICER", None, 8),
    ("ravi",    "OFFICER", None, 9),
    # citizens
    ("amit",    "CITIZEN", 1, None),
    ("priya",   "CITIZEN", 2, None),
    ("rohan",   "CITIZEN", 3, None),
    ("sneha",   "CITIZEN", 4, None),
    ("iqbal",   "CITIZEN", 5, None),
    ("kavita",  "CITIZEN", 6, None),
]


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


conn = pymysql.connect(**DB)
try:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM user_account")
        pw_hash = hash_password(DEMO_PASSWORD)
        for username, role, person_id, officer_id in ACCOUNTS:
            cur.execute(
                "INSERT INTO user_account (username, password_hash, role, person_id, officer_id) "
                "VALUES (%s, %s, %s, %s, %s)",
                (username, pw_hash, role, person_id, officer_id),
            )
    conn.commit()
    print(f"Created {len(ACCOUNTS)} accounts. Password for all: {DEMO_PASSWORD}")
finally:
    conn.close()