from app.models.schemas import UserPreferences
from app.services.recommender import recommend


def preferences(**overrides: object) -> UserPreferences:
    values: dict[str, object] = {
        "health_goal": "balanced",
        "diet_type": "omnivore",
        "allergies": [],
        "meal_type": "any",
        "max_preparation_time_minutes": 60,
    }
    values.update(overrides)
    return UserPreferences(**values)


def test_allergy_filtering_removes_fish() -> None:
    result = recommend(preferences(allergies=["fish"]))
    assert result.recommendations
    assert all("fish" not in meal.allergens for meal in result.recommendations)


def test_vegan_filtering_returns_only_vegan_meals() -> None:
    result = recommend(preferences(diet_type="vegan"))
    assert result.recommendations
    assert all(meal.vegan for meal in result.recommendations)


def test_vegetarian_filtering_returns_only_vegetarian_meals() -> None:
    result = recommend(preferences(diet_type="vegetarian"))
    assert result.recommendations
    assert all(meal.vegetarian for meal in result.recommendations)


def test_preparation_time_filtering_is_hard_constraint() -> None:
    result = recommend(preferences(max_preparation_time_minutes=10))
    assert result.recommendations
    assert all(meal.preparation_time_minutes <= 10 for meal in result.recommendations)


def test_calorie_filtering_is_hard_constraint() -> None:
    result = recommend(preferences(max_calories=330))
    assert result.recommendations
    assert all(meal.calories <= 330 for meal in result.recommendations)


def test_recommendations_are_ordered_by_score() -> None:
    result = recommend(preferences(health_goal="high_protein", min_protein_g=30))
    scores = [meal.recommendation_score for meal in result.recommendations]
    assert scores == sorted(scores, reverse=True)


def test_results_are_deterministic() -> None:
    profile = preferences(health_goal="low_sugar", meal_type="lunch")
    first = recommend(profile)
    second = recommend(profile)
    assert [meal.meal_id for meal in first.recommendations] == [meal.meal_id for meal in second.recommendations]
    assert [meal.recommendation_score for meal in first.recommendations] == [meal.recommendation_score for meal in second.recommendations]


def test_explanations_refer_to_actual_features() -> None:
    result = recommend(preferences(
        health_goal="high_protein",
        diet_type="vegetarian",
        meal_type="breakfast",
        min_protein_g=20,
    ))
    assert result.recommendations
    for meal in result.recommendations:
        assert meal.explanation.startswith("Recommended because")
        assert f"preparation-time limit ({meal.preparation_time_minutes} minutes)" in meal.matching_features
        if "minimum protein preference" in " ".join(meal.matching_features):
            assert meal.protein_g >= 20


def test_no_result_handling_does_not_relax_constraints() -> None:
    result = recommend(preferences(diet_type="vegan", max_calories=100))
    assert result.recommendations == []
    assert result.eligible_meal_count == 0
    assert "No meals satisfy" in result.message

