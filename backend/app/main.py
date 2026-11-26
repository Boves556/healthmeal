from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.routes.api import router
from app.services.meal_repository import catalogue_source, set_postgres_snapshot
from app.services.postgres_catalogue import load_postgres_catalogue


@asynccontextmanager
async def lifespan(app: FastAPI):
    if catalogue_source() == "postgres":
        try:
            snapshot = await run_in_threadpool(load_postgres_catalogue)
        except SQLAlchemyError as exc:
            state = getattr(getattr(exc, "orig", None), "sqlstate", None)
            raise RuntimeError(
                f"PostgreSQL catalogue startup failed (SQLSTATE {state or 'unavailable'}). "
                "Check database availability, application credentials and migrations."
            ) from None
        set_postgres_snapshot(snapshot)
    try:
        yield
    finally:
        set_postgres_snapshot(None)


app = FastAPI(
    title="HealthMeal Recommender API",
    description="Educational wellness meal recommendations based on synthetic data.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(router)


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred."},
    )
