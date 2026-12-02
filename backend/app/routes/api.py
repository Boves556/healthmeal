from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.models.schemas import (
    Allergy,
    DietType,
    FeedbackRequest,
    FeedbackResponse,
    HealthGoal,
    Meal,
    MealType,
    MetadataResponse,
    RecommendationResponse,
    UserPreferences,
)
from app.services.feedback_repository import (
    FeedbackUnavailableError,
    UnknownMealError,
    store_feedback,
)
from app.services.meal_repository import (
    catalogue_source,
    list_meals,
    load_csv_catalogue,
    meal_exists,
)
from app.services.readiness import database_ready
from app.services.recommender import recommend

router = APIRouter()
feedback_store: list[FeedbackRequest] = []


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "application": "HealthMeal Recommender"}


@router.get("/ready", responses={503: {"description": "Service not ready"}})
async def ready(request: Request) -> JSONResponse:
    source = getattr(request.app.state, "active_catalogue_source", None)
    available = False
    if source == "postgres":
        available = await database_ready()
        if not available:
            request.state.log_reason = "database_unavailable"
    elif source == "csv":
        try:
            available = not (await run_in_threadpool(load_csv_catalogue)).empty
        except (OSError, ValueError, KeyError):
            available = False
    return JSONResponse({"status": "ready" if available else "not_ready"}, status_code=200 if available else 503)


@router.get("/meals", response_model=list[Meal])
def meals(
    meal_type: Optional[str] = Query(default=None, pattern="^(breakfast|lunch|dinner|snack)$"),
    diet_type: Optional[str] = Query(default=None, pattern="^(omnivore|vegetarian|vegan|gluten_free|lactose_free)$"),
) -> list[Meal]:
    return list_meals(meal_type=meal_type, diet_type=diet_type)


@router.post("/recommendations", response_model=RecommendationResponse)
def recommendations(preferences: UserPreferences, request: Request) -> RecommendationResponse:
    result = recommend(preferences)
    request.state.log_event = "recommendation.completed"
    return result


@router.post("/feedback", response_model=FeedbackResponse, status_code=201)
def feedback(request: FeedbackRequest, http_request: Request) -> FeedbackResponse:
    if catalogue_source() == "postgres":
        try:
            count = store_feedback(request)
        except UnknownMealError:
            raise HTTPException(status_code=404, detail="Meal ID is unavailable") from None
        except FeedbackUnavailableError as exc:
            http_request.state.log_reason = "database_unavailable"
            http_request.state.log_operation = "store_feedback"
            http_request.state.log_sqlstate = exc.args[0] if exc.args else None
            raise HTTPException(status_code=503, detail="Feedback storage is temporarily unavailable.") from None
        http_request.state.log_event = "feedback.persisted"
        return FeedbackResponse(status="stored_in_database", stored_feedback_count=count)
    if not meal_exists(request.meal_id):
        raise HTTPException(status_code=404, detail="Meal ID is unavailable")
    feedback_store.append(request)
    http_request.state.log_event = "feedback.recorded"
    return FeedbackResponse(status="stored_in_memory", stored_feedback_count=len(feedback_store))


@router.get("/metadata", response_model=MetadataResponse)
def metadata() -> MetadataResponse:
    return MetadataResponse(
        health_goals=[item.value for item in HealthGoal],
        diet_types=[item.value for item in DietType],
        meal_types=[item.value for item in MealType],
        allergy_options=[item.value for item in Allergy],
    )
