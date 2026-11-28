import asyncio
import os
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import main
from app.database import application_engine
from app.routes import api
from app.services import readiness
from app.services.meal_repository import load_csv_catalogue


def test_liveness_contract_and_startup_gate(monkeypatch):
    monkeypatch.setenv("CATALOGUE_SOURCE", "csv")
    client = TestClient(main.app)
    assert client.get("/health").json() == {"status": "ok", "application": "HealthMeal Recommender"}
    assert client.get("/ready").status_code == 503
    with client:
        assert client.get("/ready").status_code == 200
        assert client.get("/ready").json() == {"status": "ready"}
    assert client.get("/ready").status_code == 503


def test_csv_does_not_probe_postgres(monkeypatch):
    monkeypatch.setenv("CATALOGUE_SOURCE", "csv")

    async def unexpected_probe():
        pytest.fail("CSV readiness must not open a database connection")

    monkeypatch.setattr(api, "database_ready", unexpected_probe)
    with TestClient(main.app) as client:
        assert client.get("/ready").status_code == 200


def test_postgres_readiness_recovery_and_shutdown(monkeypatch):
    monkeypatch.setenv("CATALOGUE_SOURCE", "postgres")
    monkeypatch.setattr(main, "load_postgres_catalogue", load_csv_catalogue)
    outcomes = iter((True, False, True))
    disposed = []

    async def probe():
        return next(outcomes)

    monkeypatch.setattr(api, "database_ready", probe)
    monkeypatch.setattr(main, "dispose_application_pool", lambda: disposed.append(True))
    with TestClient(main.app) as client:
        assert client.get("/ready").status_code == 200
        failure = client.get("/ready")
        assert failure.status_code == 503
        assert failure.json() == {"status": "not_ready"}
        assert UUID(failure.headers["x-request-id"]).version == 4
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 200
    assert disposed == [True]


def test_probe_timeout_releases_connection(monkeypatch):
    monkeypatch.setenv("DB_APP_PASSWORD", "synthetic-test-value")
    monkeypatch.setattr(readiness, "DATABASE_PROBE_TIMEOUT_SECONDS", 0.01)
    closed = []

    class StalledConnection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            closed.append(True)

        async def execute(self, statement):
            assert statement == "SELECT 1"
            await asyncio.Event().wait()

    async def connect(**kwargs):
        assert kwargs["autocommit"]
        return StalledConnection()

    monkeypatch.setattr(readiness.psycopg.AsyncConnection, "connect", connect)
    assert asyncio.run(readiness.database_ready()) is False
    assert closed == [True]


@pytest.mark.skipif(os.environ.get("HEALTHMEAL_CATALOGUE_DB_TEST") != "1", reason="Requires a seeded isolated PostgreSQL test database")
def test_authenticated_postgres_readiness_does_not_pin_pool_connections(monkeypatch, require_test_database):
    require_test_database("application")
    monkeypatch.setenv("CATALOGUE_SOURCE", "postgres")
    with TestClient(main.app) as client:
        engine = application_engine()
        for _ in range(3):
            assert client.get("/ready").status_code == 200
        assert engine.pool.checkedout() == 0
    assert engine.pool.checkedin() == 0
