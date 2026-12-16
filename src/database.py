"""PostgreSQL connections for the reception API."""

import os
from functools import cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session


@cache
def get_engine():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    url = os.getenv("DATABASE_URL")
    if not url:
        password = os.getenv("DB_PASSWORD")
        if not password:
            raise RuntimeError("Missing database configuration.")
        url = URL.create(
            "postgresql+psycopg",
            username=os.getenv("DB_USER", "hospital_app"),
            password=password,
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "hospital_db"),
        )
    return create_engine(
        url, pool_pre_ping=True, pool_timeout=5, pool_size=5, max_overflow=3,
        connect_args={"connect_timeout": 5, "options": "-c statement_timeout=30000 -c lock_timeout=5000"},
        hide_parameters=True
    )


def get_db():
    """Give one request a session and release it even if a query fails."""
    with Session(get_engine()) as session:
        yield session
