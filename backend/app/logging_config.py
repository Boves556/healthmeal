import json
import logging
import os
import re
import sys
from datetime import datetime, timezone


EVENTS = {
    "application.started": "Application started",
    "application.stopped": "Application stopped",
    "catalogue.loaded": "Catalogue snapshot loaded",
    "catalogue.load_failed": "Catalogue startup failed",
    "recommendation.completed": "Recommendation request completed",
    "feedback.persisted": "Feedback committed",
    "feedback.recorded": "Feedback recorded in memory",
    "request.completed": "Request completed",
    "request.failed": "Request failed",
    "request.interrupted": "Response did not complete",
    "database.provisioned": "Database roles ready",
    "database.provision_failed": "Database role provisioning failed",
    "database.migrated": "Database migrations applied",
    "database.migration_failed": "Database migration failed",
    "catalogue.seeded": "Catalogue seed completed",
    "catalogue.seed_failed": "Catalogue seed failed",
    "server.lifecycle": "Server lifecycle event",
    "server.failed": "Server reported a failure",
    "server.warning": "Server reported a warning",
}

SAFE_VALUES = {
    "catalogue_source": {"csv", "postgres"},
    "operation": {"provision", "migrate", "seed", "load_catalogue", "store_feedback"},
    "reason": {
        "invalid_configuration", "database_unavailable", "invalid_catalogue",
        "database_error", "migration_error", "invalid_source", "catalogue_conflict",
        "validation_error", "not_found", "request_rejected", "internal_error",
        "response_incomplete", "cancelled", "client_disconnected",
    },
}


def validated_sqlstate(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z0-9]{5}", value) else None


def sqlstate_of(error: BaseException) -> str | None:
    return validated_sqlstate(getattr(getattr(error, "orig", error), "sqlstate", None))


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str):
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        event = getattr(record, "event", None)
        if not isinstance(event, str) or event not in EVENTS:
            event = (
                "server.failed" if record.levelno >= logging.ERROR else
                "server.warning" if record.levelno >= logging.WARNING else "server.lifecycle"
            )
        data = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "service": self.service,
            "logger": record.name,
            "event": event,
            "message": EVENTS[event],
        }
        fields = getattr(record, "fields", {})
        if not isinstance(fields, dict):
            fields = {}
        for key in ("request_id", "method", "route"):
            if isinstance(fields.get(key), str):
                data[key] = fields[key]
        for key in ("status_code", "record_count", "unchanged_count"):
            if type(fields.get(key)) is int:
                data[key] = fields[key]
        if type(fields.get("duration_ms")) in (int, float):
            data["duration_ms"] = fields["duration_ms"]
        for key, allowed in SAFE_VALUES.items():
            if isinstance(fields.get(key), str) and fields[key] in allowed:
                data[key] = fields[key]
        if state := validated_sqlstate(fields.get("sqlstate")):
            data["sqlstate"] = state
        return json.dumps(data, ensure_ascii=True)


def log_event(logger: logging.Logger, level: int, event: str, **fields: object) -> None:
    logger.log(level, EVENTS[event], extra={"event": event, "fields": fields})


def log_level() -> int:
    value = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    levels = {name: getattr(logging, name) for name in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")}
    if value not in levels:
        raise ValueError("LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL.")
    return levels[value]


class OperationalHandler(logging.StreamHandler):
    def filter(self, record: logging.LogRecord) -> bool:
        return not (record.name == "uvicorn.error" and record.msg == "Exception in ASGI application\n")


def configure_logging(service: str = "backend") -> None:
    try:
        level = log_level()
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    handler = OperationalHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    for name in ("healthmeal", "uvicorn"):
        logger = logging.getLogger(name)
        for old_handler in logger.handlers[:]:
            logger.removeHandler(old_handler)
            if isinstance(old_handler, OperationalHandler):
                old_handler.close()
        logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False
    for name in ("uvicorn.error", "uvicorn.asgi"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.setLevel(logging.NOTSET)
        logger.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False
