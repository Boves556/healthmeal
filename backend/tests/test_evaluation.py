import json
from pathlib import Path

import pandas as pd

from app.models.schemas import UserPreferences
from app.services.recommender import recommend
from app.utils.run_evaluation import constraint_satisfied, explanation_consistent


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
PROFILES_PATH = BACKEND_ROOT / "evaluation" / "profiles.json"


def load_profiles() -> list[dict[str, object]]:
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def test_evaluation_profiles_are_frozen_and_unique() -> None:
    profiles = load_profiles()
    assert len(profiles) == 10
    assert len({profile["profile_id"] for profile in profiles}) == 10


def test_all_evaluation_recommendations_satisfy_hard_constraints() -> None:
    for profile in load_profiles():
        preferences = profile["preferences"]
        result = recommend(UserPreferences(**preferences))
        assert all(constraint_satisfied(meal.model_dump(), preferences) for meal in result.recommendations)


def test_all_evaluation_explanations_are_field_consistent() -> None:
    for profile in load_profiles():
        preferences = profile["preferences"]
        result = recommend(UserPreferences(**preferences))
        assert all(explanation_consistent(meal.model_dump(), preferences) for meal in result.recommendations)


def test_saved_evaluation_outputs_match_summary_counts() -> None:
    results = pd.read_csv(PROJECT_ROOT / "research-paper" / "tables" / "evaluation-results.csv")
    summary = json.loads((PROJECT_ROOT / "research-paper" / "tables" / "evaluation-summary.json").read_text(encoding="utf-8"))
    assert len(results) == summary["recommendations_returned"]
    assert results["meal_id"].nunique() == summary["covered_meal_count"]
    assert round(results["constraint_satisfied"].mean(), 4) == summary["micro_constraint_satisfaction"]
    assert round(results["explanation_consistent"].mean(), 4) == summary["explanation_consistency"]
