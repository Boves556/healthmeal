from __future__ import annotations

import json
import statistics
import time
from itertools import combinations
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import UserPreferences
from app.services.meal_repository import load_meals
from app.services.recommender import GOAL_COLUMN, recommend


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent
PROFILES_PATH = BACKEND_ROOT / "evaluation" / "profiles.json"
OUTPUT_DIR = PROJECT_ROOT / "research-paper" / "tables"
VARIANT_PREFIXES = ("Classic ", "Light ", "Protein Plus ", "Quick ")


def base_name(name: str) -> str:
    for prefix in VARIANT_PREFIXES:
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def ingredient_diversity(meals: list[dict[str, object]]) -> float:
    if len(meals) < 2:
        return 0.0
    distances = []
    for first, second in combinations(meals, 2):
        first_set = set(first["ingredients"])
        second_set = set(second["ingredients"])
        union = first_set | second_set
        similarity = len(first_set & second_set) / len(union) if union else 1.0
        distances.append(1.0 - similarity)
    return statistics.mean(distances)


def constraint_satisfied(meal: dict[str, object], preferences: dict[str, object]) -> bool:
    selected_allergies = set(preferences["allergies"])
    if not selected_allergies.isdisjoint(meal["allergens"]):
        return False
    diet = preferences["diet_type"]
    if diet != "omnivore" and not meal[diet]:
        return False
    if meal["preparation_time_minutes"] > preferences["max_preparation_time_minutes"]:
        return False
    if preferences["max_calories"] is not None and meal["calories"] > preferences["max_calories"]:
        return False
    return True


def relevant(meal: dict[str, object], relevance: dict[str, object]) -> bool:
    if not meal[relevance["required_goal_flag"]]:
        return False
    if relevance["minimum_protein_g"] is not None and meal["protein_g"] < relevance["minimum_protein_g"]:
        return False
    if relevance["required_meal_type"] is not None and meal["meal_type"] != relevance["required_meal_type"]:
        return False
    return True


def explanation_consistent(meal: dict[str, object], preferences: dict[str, object]) -> bool:
    features = meal["matching_features"]
    goal_label = str(preferences["health_goal"]).replace("_", "-") + " goal"
    if goal_label in features and not meal[GOAL_COLUMN[str(preferences["health_goal"])]]:
        return False
    diet = str(preferences["diet_type"])
    diet_label = diet.replace("_", "-") + " requirement"
    if diet_label in features and (diet == "omnivore" or not meal[diet]):
        return False
    meal_type = str(preferences["meal_type"])
    if f"{meal_type} meal type" in features and meal["meal_type"] != meal_type:
        return False
    if preferences["min_protein_g"] is not None:
        protein_feature = f"minimum protein preference ({meal['protein_g']:g} g)"
        if protein_feature in features and meal["protein_g"] < preferences["min_protein_g"]:
            return False
    if preferences["max_calories"] is not None:
        calorie_feature = f"calorie limit ({int(meal['calories'])} kcal)"
        if calorie_feature not in features or meal["calories"] > preferences["max_calories"]:
            return False
    preparation_feature = f"preparation-time limit ({int(meal['preparation_time_minutes'])} minutes)"
    if preparation_feature not in features or meal["preparation_time_minutes"] > preferences["max_preparation_time_minutes"]:
        return False
    return meal["explanation"].startswith("Recommended because it matches your ")


def percentile(values: list[float], proportion: float) -> float:
    ordered = sorted(values)
    index = min(round((len(ordered) - 1) * proportion), len(ordered) - 1)
    return ordered[index]


def endpoint_times(client: TestClient, preferences: dict[str, object], repetitions: int = 30) -> tuple[float, float]:
    warmup = client.post("/recommendations", json=preferences)
    warmup.raise_for_status()
    durations = []
    for _ in range(repetitions):
        started = time.perf_counter()
        response = client.post("/recommendations", json=preferences)
        durations.append((time.perf_counter() - started) * 1000)
        response.raise_for_status()
    return statistics.median(durations), percentile(durations, 0.95)


def run() -> None:
    profiles = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    client = TestClient(app)
    result_rows = []
    metric_rows = []
    covered_meal_ids = set()
    total_constraints = 0
    satisfied_constraints = 0
    total_explanations = 0
    consistent_explanations = 0
    total_relevant = 0
    total_returned = 0
    total_goal_relevant = 0

    for profile in profiles:
        preferences_data = profile["preferences"]
        response = recommend(UserPreferences(**preferences_data))
        meals = [meal.model_dump() for meal in response.recommendations]
        median_ms, p95_ms = endpoint_times(client, preferences_data)
        relevant_count = 0
        constraint_count = 0
        goal_count = 0
        explanation_count = 0

        for rank, meal in enumerate(meals, start=1):
            constraint_ok = constraint_satisfied(meal, preferences_data)
            relevance_ok = relevant(meal, profile["relevance"])
            goal_ok = bool(meal[profile["relevance"]["required_goal_flag"]])
            explanation_ok = explanation_consistent(meal, preferences_data)
            constraint_count += int(constraint_ok)
            relevant_count += int(relevance_ok)
            goal_count += int(goal_ok)
            explanation_count += int(explanation_ok)
            covered_meal_ids.add(meal["meal_id"])
            result_rows.append({
                "profile_id": profile["profile_id"],
                "profile_label": profile["label"],
                "rank": rank,
                "meal_id": meal["meal_id"],
                "meal_name": meal["name"],
                "meal_type": meal["meal_type"],
                "score": meal["recommendation_score"],
                "calories": meal["calories"],
                "protein_g": meal["protein_g"],
                "constraint_satisfied": constraint_ok,
                "predefined_relevant": relevance_ok,
                "goal_relevant": goal_ok,
                "explanation_consistent": explanation_ok,
                "allergens": "|".join(meal["allergens"]),
                "tags": "|".join(meal["tags"]),
                "explanation": meal["explanation"],
            })

        returned = len(meals)
        precision = relevant_count / returned if returned else 0.0
        constraint_rate = constraint_count / returned if returned else 1.0
        goal_rate = goal_count / returned if returned else 0.0
        explanation_rate = explanation_count / returned if returned else 1.0
        unique_base_meals = len({base_name(str(meal["name"])) for meal in meals})
        unique_meal_types = len({meal["meal_type"] for meal in meals})
        metric_rows.append({
            "profile_id": profile["profile_id"],
            "profile_label": profile["label"],
            "eligible_meal_count": response.eligible_meal_count,
            "returned_count": returned,
            "constraint_satisfaction": round(constraint_rate, 4),
            "precision_at_5": round(precision, 4),
            "goal_relevance": round(goal_rate, 4),
            "explanation_consistency": round(explanation_rate, 4),
            "unique_base_meals": unique_base_meals,
            "unique_meal_types": unique_meal_types,
            "ingredient_jaccard_diversity": round(ingredient_diversity(meals), 4),
            "endpoint_median_ms": round(median_ms, 3),
            "endpoint_p95_ms": round(p95_ms, 3),
        })
        total_constraints += returned
        satisfied_constraints += constraint_count
        total_explanations += returned
        consistent_explanations += explanation_count
        total_relevant += relevant_count
        total_returned += returned
        total_goal_relevant += goal_count

    dataset_size = len(load_meals())
    profile_metrics = pd.DataFrame(metric_rows)
    recommendation_results = pd.DataFrame(result_rows)
    summary = {
        "evaluation_profile_count": len(profiles),
        "dataset_size": dataset_size,
        "recommendations_returned": total_returned,
        "micro_constraint_satisfaction": round(satisfied_constraints / total_constraints, 4) if total_constraints else 1.0,
        "micro_precision_at_5": round(total_relevant / total_returned, 4) if total_returned else 0.0,
        "macro_precision_at_5": round(float(profile_metrics["precision_at_5"].mean()), 4),
        "micro_goal_relevance": round(total_goal_relevant / total_returned, 4) if total_returned else 0.0,
        "explanation_consistency": round(consistent_explanations / total_explanations, 4) if total_explanations else 1.0,
        "catalogue_coverage": round(len(covered_meal_ids) / dataset_size, 4),
        "covered_meal_count": len(covered_meal_ids),
        "mean_unique_base_meals_at_5": round(float(profile_metrics["unique_base_meals"].mean()), 3),
        "mean_ingredient_jaccard_diversity": round(float(profile_metrics["ingredient_jaccard_diversity"].mean()), 4),
        "mean_endpoint_median_ms": round(float(profile_metrics["endpoint_median_ms"].mean()), 3),
        "maximum_profile_p95_ms": round(float(profile_metrics["endpoint_p95_ms"].max()), 3),
        "timing_repetitions_per_profile": 30,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    recommendation_results.to_csv(OUTPUT_DIR / "evaluation-results.csv", index=False)
    profile_metrics.to_csv(OUTPUT_DIR / "evaluation-profile-metrics.csv", index=False)
    (OUTPUT_DIR / "evaluation-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run()
