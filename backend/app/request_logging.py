import asyncio
import logging
from contextvars import ContextVar
from time import perf_counter
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.logging_config import log_event


request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
logger = logging.getLogger("healthmeal.http")
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD", "CONNECT", "TRACE"}


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation_id = str(uuid4())
        token = request_id.set(correlation_id)
        started = perf_counter()
        finished = None
        status = None
        failure = None
        disconnected = False
        state = scope.setdefault("state", {})

        async def receive_with_disconnect() -> Message:
            nonlocal disconnected
            message = await receive()
            if finished is None and message["type"] == "http.disconnect":
                disconnected = True
            return message

        async def send_with_id(message: Message) -> None:
            nonlocal status, finished
            if message["type"] == "http.response.start":
                headers = [(key, value) for key, value in message.get("headers", []) if key.lower() != b"x-request-id"]
                message = {**message, "headers": [*headers, (b"x-request-id", correlation_id.encode("ascii"))]}
            await send(message)
            if message["type"] == "http.response.start":
                status = message["status"]
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                finished = perf_counter()

        try:
            await self.app(scope, receive_with_disconnect, send_with_id)
        except asyncio.CancelledError:
            failure = "cancelled"
            raise
        except Exception:
            failure = "internal_error"
            raise
        finally:
            try:
                route = getattr(scope.get("route"), "path", "unmatched")
                method = scope.get("method")
                fields = {
                    "request_id": correlation_id, "route": route,
                    "method": method if method in METHODS else "OTHER",
                    "status_code": status,
                    "duration_ms": round(((finished if finished is not None else perf_counter()) - started) * 1000, 3),
                }
                if finished is None or status is None or disconnected or failure == "cancelled":
                    event, level = "request.interrupted", logging.WARNING
                    fields["reason"] = failure or ("client_disconnected" if disconnected else "response_incomplete")
                elif failure or status >= 400:
                    event = "request.failed"
                    level = logging.ERROR if failure or status >= 500 and status != 503 else logging.WARNING
                    default_reason = {404: "not_found", 422: "validation_error"}.get(status, "request_rejected")
                    fields["reason"] = failure or state.get("log_reason") or ("internal_error" if status >= 500 else default_reason)
                    fields["operation"] = state.get("log_operation")
                    fields["sqlstate"] = state.get("log_sqlstate")
                else:
                    event = state.get("log_event", "request.completed")
                    level = logging.DEBUG if route in {"/health", "/ready"} else logging.INFO
                log_event(logger, level, event, **fields)
            finally:
                request_id.reset(token)
