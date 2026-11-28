import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.concurrency import run_in_threadpool

from app.logging_config import JsonFormatter, configure_logging, log_event, log_level
from app.main import app
from app.request_logging import RequestLoggingMiddleware, request_id
from app.routes import api
from app.services.feedback_repository import FeedbackUnavailableError


MARKER = "synthetic_private_logging_marker"


def terminal_records(caplog):
    return [record for record in caplog.records if record.name == "healthmeal.http"]


def test_json_formatter_uses_utc_and_only_safe_fields():
    record = logging.LogRecord("healthmeal.http", logging.INFO, "", 0, MARKER, (), None)
    record.event = "request.completed"
    record.fields = {
        "status_code": 200, "duration_ms": 3.125, "reason": MARKER,
        "request_body": MARKER, "sqlstate": "08006",
    }
    record.exc_text = MARKER
    data = json.loads(JsonFormatter("backend").format(record))
    assert set(data) == {"timestamp", "level", "service", "logger", "event", "message", "status_code", "duration_ms", "sqlstate"}
    assert data["timestamp"].endswith("Z") and datetime.fromisoformat(data["timestamp"]).utcoffset().total_seconds() == 0
    assert data["status_code"] == 200 and data["duration_ms"] == 3.125
    assert MARKER not in json.dumps(data)


def test_log_level_validation(monkeypatch):
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    assert log_level() == logging.INFO
    monkeypatch.setenv("LOG_LEVEL", " debug ")
    assert log_level() == logging.DEBUG
    monkeypatch.setenv("LOG_LEVEL", MARKER)
    with pytest.raises(SystemExit) as failure:
        configure_logging()
    assert MARKER not in str(failure.value)


def test_configuration_filters_levels_and_has_no_duplicate_handlers(monkeypatch, capsys):
    names = ("healthmeal", "uvicorn", "uvicorn.error", "uvicorn.access", "uvicorn.asgi")
    for name in names:
        logger = logging.getLogger(name)
        monkeypatch.setattr(logger, "handlers", logger.handlers[:])
        monkeypatch.setattr(logger, "level", logger.level)
        monkeypatch.setattr(logger, "propagate", logger.propagate)
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    configure_logging()
    configure_logging()
    logger = logging.getLogger("healthmeal.test")
    log_event(logger, logging.INFO, "request.completed")
    log_event(logger, logging.WARNING, "request.failed")
    logging.getLogger("uvicorn.error").error("Exception in ASGI application\n", exc_info=True)
    logging.getLogger("uvicorn.error").error(MARKER)
    lines = capsys.readouterr().out.splitlines()
    assert [json.loads(line)["event"] for line in lines] == ["request.failed", "server.failed"]
    assert all(MARKER not in line for line in lines)


def test_request_outcomes_and_privacy(caplog, monkeypatch):
    monkeypatch.setenv("CATALOGUE_SOURCE", "csv")
    caplog.set_level(logging.DEBUG, logger="healthmeal.http")
    with TestClient(app) as client:
        responses = [
            client.get("/health", headers={"X-Request-ID": MARKER, "Authorization": MARKER, "Cookie": MARKER}),
            client.get(f"/meals?diet_type={MARKER}"),
            client.get(f"/{MARKER}"),
            client.post("/recommendations", json={"health_goal": "balanced", "max_preparation_time_minutes": 30}),
            client.post("/feedback", json={"meal_id": 1, "feedback_type": "like", "anonymous_session_id": MARKER}),
        ]
    assert [r.status_code for r in responses] == [200, 422, 404, 200, 201]
    ids = [r.headers["x-request-id"] for r in responses]
    assert len({UUID(value) for value in ids}) == len(responses)
    records = terminal_records(caplog)
    assert [r.event for r in records] == [
        "request.completed", "request.failed", "request.failed", "recommendation.completed", "feedback.recorded"
    ]
    assert records[0].levelno == logging.DEBUG
    for record, response in zip(records, responses, strict=True):
        assert record.fields["request_id"] == response.headers["x-request-id"]
        assert record.fields["status_code"] == response.status_code
        assert record.fields["duration_ms"] >= 0
        assert MARKER not in JsonFormatter("backend").format(record)
    assert records[1].fields["route"] == "/meals"
    assert records[2].fields["route"] == "unmatched"


def test_feedback_failure_has_safe_reason(caplog, monkeypatch):
    monkeypatch.setattr(api, "catalogue_source", lambda: "postgres")

    def unavailable(payload):
        raise FeedbackUnavailableError("08006")

    monkeypatch.setattr(api, "store_feedback", unavailable)
    with TestClient(app) as client:
        response = client.post("/feedback", json={"meal_id": 1, "feedback_type": "like"})
    assert response.status_code == 503
    record, = terminal_records(caplog)
    assert record.fields["request_id"] == response.headers["x-request-id"]
    assert record.fields["reason"] == "database_unavailable"
    assert record.fields["sqlstate"] == "08006"


def test_unexpected_error_preserves_response_and_correlation(caplog, monkeypatch):
    def fail(preferences):
        raise RuntimeError(MARKER)

    monkeypatch.setattr(api, "recommend", fail)
    payload = {"health_goal": "balanced", "max_preparation_time_minutes": 30}
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/recommendations", json=payload)
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected server error occurred."}
    record, = terminal_records(caplog)
    assert record.fields["request_id"] == response.headers["x-request-id"]
    assert record.fields["reason"] == "internal_error"
    assert MARKER not in JsonFormatter("backend").format(record)
    with TestClient(app) as client, pytest.raises(RuntimeError, match=MARKER):
        client.post("/recommendations", json=payload)


def test_concurrent_requests_and_worker_threads(caplog):
    inner = FastAPI()
    wrapped = RequestLoggingMiddleware(inner)
    barrier = Barrier(4, timeout=5)

    @inner.get("/worker/{item}")
    def worker(item: int):
        before = request_id.get()
        barrier.wait()
        return {"before": before, "after": request_id.get()}

    @inner.get("/thread")
    async def thread():
        return {"thread": await run_in_threadpool(request_id.get)}

    caplog.set_level(logging.INFO, logger="healthmeal.http")
    with TestClient(wrapped) as client, ThreadPoolExecutor(max_workers=4) as executor:
        responses = list(executor.map(lambda i: client.get(f"/worker/{i}"), range(4)))
        thread_response = client.get("/thread")
    ids = {r.headers["x-request-id"] for r in responses}
    assert len(ids) == 4
    for response in responses:
        value = response.headers["x-request-id"]
        assert response.json() == {"before": value, "after": value}
    assert thread_response.json() == {"thread": thread_response.headers["x-request-id"]}
    assert {r.fields["route"] for r in terminal_records(caplog)} == {"/worker/{item}", "/thread"}


@pytest.mark.parametrize("cancel", [True, False])
def test_interrupted_response_resets_context(caplog, cancel):
    async def exercise():
        async def handler(scope, receive, send):
            assert request_id.get() not in (None, "outer")
            await send({"type": "http.response.start", "status": 200, "headers": []})
            if cancel:
                raise asyncio.CancelledError

        async def receive():
            return {"type": "http.disconnect"}

        async def send(message):
            pass

        wrapped = RequestLoggingMiddleware(handler)
        token = request_id.set("outer")
        try:
            scope = {"type": "http", "method": "GET"}
            if cancel:
                with pytest.raises(asyncio.CancelledError):
                    await wrapped(scope, receive, send)
            else:
                await wrapped(scope, receive, send)
            assert request_id.get() == "outer"
        finally:
            request_id.reset(token)

    asyncio.run(exercise())
    record, = terminal_records(caplog)
    assert record.event == "request.interrupted"
    assert record.fields["reason"] == ("cancelled" if cancel else "response_incomplete")
