import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.database import database_url


@pytest.mark.skipif(os.environ.get("HEALTHMEAL_MIGRATION_DB_TEST") != "1", reason="Requires a fresh disposable PostgreSQL test database")
def test_initial_migration_round_trip(require_test_database):
    require_test_database("migration")
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = create_engine(database_url("migration"), hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        assert inspect(engine).get_table_names(schema="healthmeal") == []
        command.upgrade(config, "head")
        command.upgrade(config, "head")
        command.check(config)
        assert set(inspect(engine).get_table_names(schema="healthmeal")) == {"meals", "feedback", "alembic_version"}
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT version_num FROM healthmeal.alembic_version")) == "0001_meals_feedback"
            assert connection.scalar(text("SELECT count(*) FROM healthmeal.meals")) == 0
            assert connection.scalar(text("SELECT count(*) FROM healthmeal.feedback")) == 0
        command.downgrade(config, "base")
        assert inspect(engine).get_table_names(schema="healthmeal") == ["alembic_version"]
        command.upgrade(config, "head")
        command.check(config)
    finally:
        engine.dispose()
