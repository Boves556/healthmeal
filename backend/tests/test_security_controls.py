import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize(
    "origin,expected",
    [("http://127.0.0.1:5173", 200), ("http://localhost:5173", 200), ("https://example.invalid", 400)],
)
def test_local_cors_allowlist(origin, expected):
    with TestClient(app) as client:
        response = client.options("/recommendations", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
    assert response.status_code == expected
    assert response.headers.get("access-control-allow-origin") == (origin if expected == 200 else None)
    assert "access-control-allow-credentials" not in response.headers


@pytest.mark.parametrize(
    "override",
    [
        {"health_goal": "not-a-goal"}, {"allergies": "not-an-array"},
        {"allergies": ["nuts"] * 15}, {"max_preparation_time_minutes": 121},
        {"min_protein_g": "Infinity"}, {"max_calories": {"value": 700}},
    ],
)
def test_invalid_preferences_are_rejected(override):
    with TestClient(app) as client:
        response = client.post("/recommendations", json={
            "health_goal": "balanced", "max_preparation_time_minutes": 30, **override,
        })
    assert response.status_code == 422
    assert response.headers.get("x-request-id")


def test_extra_profile_fields_do_not_affect_recommendations():
    profile = {"health_goal": "balanced", "max_preparation_time_minutes": 30}
    with TestClient(app) as client:
        regular = client.post("/recommendations", json=profile)
        extra = client.post("/recommendations", json={**profile, "is_admin": True})
    assert regular.status_code == extra.status_code == 200
    assert regular.json() == extra.json()


def test_feedback_rejects_oversized_session():
    with TestClient(app) as client:
        response = client.post("/feedback", json={
            "meal_id": 1, "feedback_type": "like", "anonymous_session_id": "z" * 101,
        })
    assert response.status_code == 422
