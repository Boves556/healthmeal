from fastapi.testclient import TestClient

from app.main import app
from app.routes import api


client = TestClient(app)


VALID_PROFILE = {
    "health_goal": "balanced",
    "diet_type": "omnivore",
    "allergies": [],
    "meal_type": "lunch",
    "max_preparation_time_minutes": 45,
}


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_meals_endpoint_can_filter() -> None:
    response = client.get("/meals", params={"meal_type": "breakfast", "diet_type": "vegan"})
    assert response.status_code == 200
    meals = response.json()
    assert meals
    assert all(meal["meal_type"] == "breakfast" and meal["vegan"] for meal in meals)


def test_recommendations_endpoint_returns_ranked_results() -> None:
    response = client.post("/recommendations", json=VALID_PROFILE)
    assert response.status_code == 200
    body = response.json()
    assert 1 <= len(body["recommendations"]) <= 5
    assert all("explanation" in meal for meal in body["recommendations"])


def test_invalid_request_returns_422() -> None:
    invalid = {**VALID_PROFILE, "max_preparation_time_minutes": 2}
    response = client.post("/recommendations", json=invalid)
    assert response.status_code == 422


def test_malformed_request_returns_422() -> None:
    response = client.post("/recommendations", content="not-json", headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_unavailable_feedback_meal_returns_404() -> None:
    response = client.post("/feedback", json={"meal_id": 9999, "feedback_type": "like"})
    assert response.status_code == 404


def test_feedback_for_available_meal_is_stored_in_memory() -> None:
    response = client.post("/feedback", json={"meal_id": 1, "feedback_type": "not_relevant", "anonymous_session_id": "test-session"})
    assert response.status_code == 201
    assert response.json()["status"] == "stored_in_memory"


def test_metadata_endpoint_lists_supported_values() -> None:
    response = client.get("/metadata")
    assert response.status_code == 200
    body = response.json()
    assert "high_protein" in body["health_goals"]
    assert "vegan" in body["diet_types"]
    assert "shellfish" in body["allergy_options"]


def test_unexpected_server_error_returns_safe_message(monkeypatch) -> None:
    def fail_safely(*args, **kwargs):
        raise RuntimeError("internal test detail")

    monkeypatch.setattr(api, "recommend", fail_safely)
    safe_client = TestClient(app, raise_server_exceptions=False)
    response = safe_client.post("/recommendations", json=VALID_PROFILE)
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected server error occurred."}
    assert "internal test detail" not in response.text
