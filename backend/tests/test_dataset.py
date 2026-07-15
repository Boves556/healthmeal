from app.services.meal_repository import load_meals


def test_dataset_has_expected_size_and_unique_ids() -> None:
    meals = load_meals()
    assert len(meals) == 80
    assert meals["meal_id"].is_unique
    assert meals["meal_id"].notna().all()


def test_dataset_diet_flags_are_consistent() -> None:
    meals = load_meals()
    vegan = meals[meals["vegan"]]
    assert vegan["vegetarian"].all()
    assert vegan["lactose_free"].all()


def test_dataset_required_text_lists_are_parsed() -> None:
    meals = load_meals()
    assert meals["ingredients"].apply(lambda value: isinstance(value, list) and len(value) > 0).all()
    assert meals["allergens"].apply(lambda value: isinstance(value, list)).all()
    assert meals["tags"].apply(lambda value: isinstance(value, list) and len(value) > 0).all()

