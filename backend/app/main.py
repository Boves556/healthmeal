import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.database import dispose_application_pool
from app.logging_config import configure_logging, log_event, sqlstate_of
from app.request_logging import RequestLoggingMiddleware
from app.routes.api import router
from app.services.meal_repository import catalogue_source, set_postgres_snapshot
from app.services.postgres_catalogue import load_postgres_catalogue


logger = logging.getLogger("healthmeal.application")


@asynccontextmanager
async def lifespan(app: FastAPI):
    source = None
    app.state.active_catalogue_source = None
    try:
        source = catalogue_source()
        if source == "postgres":
            snapshot = await run_in_threadpool(load_postgres_catalogue)
            set_postgres_snapshot(snapshot)
            log_event(logger, logging.INFO, "catalogue.loaded", catalogue_source=source, record_count=len(snapshot))
    except SQLAlchemyError as exc:
        state = sqlstate_of(exc)
        log_event(logger, logging.ERROR, "catalogue.load_failed", catalogue_source=source, operation="load_catalogue", reason="database_error", sqlstate=state)
        raise RuntimeError(
            f"PostgreSQL catalogue startup failed (SQLSTATE {state or 'unavailable'}). "
            "Check database availability, application credentials and migrations."
        ) from None
    except Exception:
        log_event(logger, logging.ERROR, "catalogue.load_failed", catalogue_source=source, operation="load_catalogue",
                  reason="invalid_configuration" if source is None else "invalid_catalogue")
        raise
    app.state.active_catalogue_source = source
    log_event(logger, logging.INFO, "application.started", catalogue_source=source)
    try:
        yield
    finally:
        app.state.active_catalogue_source = None
        set_postgres_snapshot(None)
        if source == "postgres":
            await run_in_threadpool(dispose_application_pool)
        log_event(logger, logging.INFO, "application.stopped", catalogue_source=source)


docs_enabled = os.getenv("API_DOCS", "1") == "1"
api = FastAPI(
    title="HealthMeal Recommender API",
    description="Educational wellness meal recommendations based on synthetic data.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
)

api.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
api.include_router(router)


@api.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred."},
    )


app = RequestLoggingMiddleware(api)


def create_app() -> RequestLoggingMiddleware:
    configure_logging()
    return app
