import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

DB_URL = URL.create(
    "mysql+pymysql",
    username=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "efir_db"),
)

engine = create_engine(DB_URL, pool_pre_ping=True)


def fetch_all(sql: str, params: dict | None = None) -> list[dict]:
    """Run a SELECT and return all rows as a list of dicts."""
    with engine.connect() as conn:
        rows = conn.execute(text(sql), params or {}).mappings().all()
        return [dict(r) for r in rows]


def fetch_one(sql: str, params: dict | None = None) -> dict | None:
    """Run a SELECT and return the first row (or None)."""
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: dict | None = None) -> int:
    """Run an INSERT/UPDATE/DELETE in its own transaction. Returns the new id for inserts."""
    with engine.begin() as conn:
        result = conn.execute(text(sql), params or {})
        return result.lastrowid