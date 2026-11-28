import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def required_setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Set {name} before using PostgreSQL.")
    return value


def database_url(role: str) -> URL:
    identities = {
        "admin": ("POSTGRES_USER", "healthmeal_admin", "POSTGRES_PASSWORD"),
        "migration": ("DB_MIGRATION_USER", "healthmeal_migrator", "DB_MIGRATION_PASSWORD"),
        "application": ("DB_APP_USER", "healthmeal_app", "DB_APP_PASSWORD"),
    }
    user_variable, default_user, password_variable = identities[role]
    try:
        port = int(os.environ.get("DB_PORT", "5432"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError("DB_PORT must be an integer between 1 and 65535.") from None
    return URL.create(
        "postgresql+psycopg",
        username=os.environ.get(user_variable) or default_user,
        password=required_setting(password_variable),
        host=os.environ.get("DB_HOST") or "db",
        port=port,
        database=os.environ.get("POSTGRES_DB") or "healthmeal",
    )


@lru_cache(maxsize=1)
def application_engine() -> Engine:
    return create_engine(
        database_url("application"),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
        pool_timeout=5,
        connect_args={
            "connect_timeout": 5,
            "options": "-c statement_timeout=15000",
            "keepalives_idle": 15,
            "keepalives_interval": 5,
            "keepalives_count": 3,
        },
        hide_parameters=True,
    )


@lru_cache(maxsize=1)
def application_sessions() -> sessionmaker[Session]:
    return sessionmaker(application_engine())


@contextmanager
def database_session() -> Iterator[Session]:
    with application_sessions().begin() as session:
        yield session


def dispose_application_pool() -> None:
    if application_engine.cache_info().currsize:
        application_engine().dispose()
