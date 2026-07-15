from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import MinMaxScaler

from app.models.schemas import Recommendation, RecommendationResponse, UserPreferences
from app.services.meal_repository import load_meals


GOAL_COLUMN = {
    "weight_loss": "weight_loss_friendly",
    "balanced": "balanced",
    "high_protein": "high_protein",
    "low_sugar": "low_sugar",
}

FEATURE_COLUMNS = [
    "weight_loss_friendly", "balanced", "high_protein", "low_sugar",
    "vegetarian", "vegan", "gluten_free", "lactose_free",
    "breakfast", "lunch", "dinner", "snack",
]

SCORE_WEIGHTS = {
    "cosine_similarity": 0.55,
    "goal_match": 0.20,
    "meal_type_match": 0.10,
    "protein_preference": 0.07,
    "calorie_preference": 0.04,
    "preparation_time": 0.04,
}


def _apply_hard_filters(frame: pd.DataFrame, preferences: UserPreferences) -> pd.DataFrame:
    eligible = frame.copy()
    selected_allergies = {item.value for item in preferences.allergies}
    if selected_allergies:
        eligible = eligible[
            eligible["allergens"].apply(lambda allergens: selected_allergies.isdisjoint(allergens))
        ]

    diet = preferences.diet_type.value
    if diet != "omnivore":
        eligible = eligible[eligible[diet].astype(bool)]

    eligible = eligible[
        eligible["preparation_time_minutes"] <= preferences.max_preparation_time_minutes
    ]
    if preferences.max_calories is not None:
        eligible = eligible[eligible["calories"] <= preferences.max_calories]
    return eligible.copy()


def _feature_matrix(frame: pd.DataFrame, preferences: UserPreferences) -> tuple[np.ndarray, np.ndarray]:
    categorical = pd.DataFrame(index=frame.index)
    for column in FEATURE_COLUMNS[:8]:
        categorical[column] = frame[column].astype(float)
    for meal_type in ("breakfast", "lunch", "dinner", "snack"):
        categorical[meal_type] = (frame["meal_type"] == meal_type).astype(float)

    numeric_columns = ["calories", "protein_g", "preparation_time_minutes"]
    full_numeric = load_meals()[numeric_columns].astype(float)
    scaler = MinMaxScaler().fit(full_numeric)
    numeric_items = scaler.transform(frame[numeric_columns].astype(float))

    user_categorical = np.zeros(len(FEATURE_COLUMNS), dtype=float)
    user_categorical[FEATURE_COLUMNS.index(GOAL_COLUMN[preferences.health_goal.value])] = 1.0
    if preferences.diet_type.value != "omnivore":
        user_categorical[FEATURE_COLUMNS.index(preferences.diet_type.value)] = 1.0
    if preferences.meal_type.value != "any":
        user_categorical[FEATURE_COLUMNS.index(preferences.meal_type.value)] = 1.0

    median_calories = float(full_numeric["calories"].median())
    default_protein = 30.0 if preferences.health_goal.value == "high_protein" else float(full_numeric["protein_g"].median())
    user_numeric_raw = pd.DataFrame([{
        "calories": preferences.max_calories or median_calories,
        "protein_g": preferences.min_protein_g if preferences.min_protein_g is not None else default_protein,
        "preparation_time_minutes": preferences.max_preparation_time_minutes,
    }])
    user_numeric = scaler.transform(user_numeric_raw)[0]

    item_vectors = np.column_stack([categorical.to_numpy(), numeric_items])
    user_vector = np.concatenate([user_categorical, user_numeric])
    return item_vectors, user_vector


def _preference_scores(row: pd.Series, preferences: UserPreferences) -> dict[str, float]:
    goal_match = float(bool(row[GOAL_COLUMN[preferences.health_goal.value]]))
    if preferences.meal_type.value == "any":
        meal_type_match = 1.0
    else:
        meal_type_match = float(row["meal_type"] == preferences.meal_type.value)

    if preferences.min_protein_g is None:
        protein_score = 1.0 if preferences.health_goal.value != "high_protein" else min(float(row["protein_g"]) / 30.0, 1.0)
    else:
        protein_score = min(float(row["protein_g"]) / max(preferences.min_protein_g, 1.0), 1.0)

    if preferences.max_calories is None:
        calorie_score = 1.0
    else:
        calorie_score = max(0.0, 1.0 - (float(row["calories"]) / preferences.max_calories) * 0.25)

    prep_score = max(
        0.0,
        1.0 - float(row["preparation_time_minutes"]) / preferences.max_preparation_time_minutes * 0.25,
    )
    return {
        "goal_match": goal_match,
        "meal_type_match": meal_type_match,
        "protein_preference": protein_score,
        "calorie_preference": calorie_score,
        "preparation_time": prep_score,
    }


def _explanation(row: pd.Series, preferences: UserPreferences) -> tuple[str, list[str]]:
    matches: list[str] = []
    goal_label = preferences.health_goal.value.replace("_", "-")
    if bool(row[GOAL_COLUMN[preferences.health_goal.value]]):
        matches.append(f"{goal_label} goal")
    if preferences.diet_type.value != "omnivore":
        matches.append(f"{preferences.diet_type.value.replace('_', '-')} requirement")
    if preferences.meal_type.value != "any" and row["meal_type"] == preferences.meal_type.value:
        matches.append(f"{preferences.meal_type.value} meal type")
    if preferences.min_protein_g is not None and row["protein_g"] >= preferences.min_protein_g:
        matches.append(f"minimum protein preference ({row['protein_g']:g} g)")
    if preferences.max_calories is not None:
        matches.append(f"calorie limit ({int(row['calories'])} kcal)")
    matches.append(f"preparation-time limit ({int(row['preparation_time_minutes'])} minutes)")
    strongest = matches[:3]
    return "Recommended because it matches your " + ", ".join(strongest) + ".", matches


def recommend(preferences: UserPreferences, limit: int = 5) -> RecommendationResponse:
    eligible = _apply_hard_filters(load_meals(), preferences)
    if eligible.empty:
        return RecommendationResponse(
            recommendations=[],
            eligible_meal_count=0,
            message="No meals satisfy all selected hard constraints. Modify the preferences and try again.",
        )

    item_vectors, user_vector = _feature_matrix(eligible, preferences)
    similarities = cosine_similarity(item_vectors, user_vector.reshape(1, -1)).ravel()
    scored_rows: list[tuple[float, int, pd.Series, str, list[str]]] = []
    for position, (_, row) in enumerate(eligible.iterrows()):
        parts = _preference_scores(row, preferences)
        score = SCORE_WEIGHTS["cosine_similarity"] * float(similarities[position])
        score += sum(SCORE_WEIGHTS[key] * value for key, value in parts.items())
        explanation, matching_features = _explanation(row, preferences)
        scored_rows.append((min(max(score, 0.0), 1.0), int(row["meal_id"]), row, explanation, matching_features))

    scored_rows.sort(key=lambda item: (-item[0], item[1]))
    recommendations: list[Recommendation] = []
    for score, _, row, explanation, matching_features in scored_rows[:limit]:
        recommendations.append(Recommendation(
            **row.to_dict(),
            recommendation_score=round(score, 4),
            explanation=explanation,
            matching_features=matching_features,
        ))

    returned = len(recommendations)
    message = f"Returned {returned} recommendation{'s' if returned != 1 else ''} from {len(eligible)} eligible meals."
    return RecommendationResponse(
        recommendations=recommendations,
        eligible_meal_count=len(eligible),
        message=message,
    )

