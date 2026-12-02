import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert, select
from sqlalchemy.exc import OperationalError, ProgrammingError, TimeoutError

from app import main
from app.database import application_engine, database_session, database_url
from app.db_models import FeedbackRecord
from app.main import app
from app.services import feedback_repository
from app.services.meal_repository import load_csv_catalogue


@pytest.mark.skipif(os.environ.get("HEALTHMEAL_FEEDBACK_DB_TEST") != "1", reason="Requires a seeded isolated PostgreSQL test database")
def test_failed_feedback_transaction_rolls_back_and_releases_connection(require_test_database):
    require_test_database("migration", "application")
    marker = f"rollback-{uuid4().hex}"
    engine = application_engine()
    with pytest.raises(RuntimeError, match="abort feedback"):
        with database_session() as session:
            session.execute(insert(FeedbackRecord.__table__).values(meal_id=1, feedback_type="like", anonymous_session_id=marker))
            raise RuntimeError("abort feedback")
    assert engine.pool.checkedout() == 0

    reader = create_engine(database_url("migration"), hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        with reader.connect() as connection:
            statement = select(FeedbackRecord.feedback_id).where(FeedbackRecord.anonymous_session_id == marker)
            assert connection.execute(statement).scalar_one_or_none() is None
    finally:
        reader.dispose()


@pytest.mark.parametrize(("error", "status", "detail"), [
    (OperationalError(None, None, Exception("private diagnostic")), 503, "Feedback storage is temporarily unavailable."),
    (TimeoutError("private diagnostic"), 503, "Feedback storage is temporarily unavailable."),
    (ProgrammingError(None, None, Exception("private diagnostic")), 500, "An unexpected server error occurred."),
])
def test_postgres_commit_failure_is_not_reported_as_success(monkeypatch, error, status, detail):
    events = []

    @contextmanager
    def session():
        def execute(statement):
            events.append(statement.is_insert)
            return SimpleNamespace(scalar_one=lambda: 1)

        yield SimpleNamespace(execute=execute)
        raise error

    monkeypatch.setenv("CATALOGUE_SOURCE", "postgres")
    monkeypatch.setattr(main, "load_postgres_catalogue", load_csv_catalogue)
    monkeypatch.setattr(feedback_repository, "database_session", session)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/feedback", json={"meal_id": 1, "feedback_type": "like"})
    assert events == [True, False]
    assert response.status_code == status
    assert response.json() == {"detail": detail}


@pytest.mark.skipif(os.environ.get("HEALTHMEAL_FEEDBACK_DB_TEST") != "1", reason="Requires a seeded isolated PostgreSQL test database")
def test_concurrent_postgres_feedback(monkeypatch, require_test_database):
    require_test_database("migration", "application")
    url = database_url("migration")
    assert url.database and url.database.endswith("_test")
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    table = FeedbackRecord.__table__

    def read_rows():
        with engine.connect() as connection:
            return connection.execute(select(table).order_by(table.c.feedback_id)).mappings().all()

    try:
        before = read_rows()
        monkeypatch.setenv("CATALOGUE_SOURCE", "postgres")
        payloads = [
            {"meal_id": 1, "feedback_type": kind, "anonymous_session_id": None if index == 0 else f"test-{index}"}
            for index, kind in enumerate(("like", "dislike", "not_relevant") * 4)
        ]
        with TestClient(app) as client:
            runtime_engine = application_engine()
            assert runtime_engine.pool.checkedout() == 0
            with ThreadPoolExecutor(max_workers=5) as pool:
                responses = list(pool.map(lambda payload: client.post("/feedback", json=payload), payloads))
            for response in responses:
                assert response.status_code == 201
                assert response.json()["status"] == "stored_in_database"
            assert runtime_engine.pool.checkedout() == 0
            for payload, status in (
                ({"meal_id": 999999, "feedback_type": "like"}, 404),
                ({"meal_id": 2147483648, "feedback_type": "like"}, 404),
                ({"meal_id": 1, "feedback_type": "unknown"}, 422),
                ({"meal_id": 1, "feedback_type": "like", "anonymous_session_id": "x" * 101}, 422),
            ):
                assert client.post("/feedback", json=payload).status_code == status
                assert runtime_engine.pool.checkedout() == 0
            assert client.post("/feedback", json={"meal_id": 1, "feedback_type": "like"}).status_code == 201
            assert application_engine() is runtime_engine
            assert runtime_engine.pool.checkedout() == 0
        after = read_rows()
        added = after[len(before):]
        assert after[:len(before)] == before
        assert len({row["feedback_id"] for row in added}) == len(added) == 13
        assert all(row["created_at"].utcoffset() is not None for row in added)
        assert {row["feedback_type"] for row in added} == {"like", "dislike", "not_relevant"}
        assert {row["anonymous_session_id"] for row in added} == {p["anonymous_session_id"] for p in payloads}
    finally:
        engine.dispose()
