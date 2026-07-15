from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

import pandas as pd

from app.models.schemas import Meal


DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "meals.csv"
LIST_COLUMNS = ("ingredients", "allergens", "tags")
BOOLEAN_COLUMNS = (
    "vegetarian", "vegan", "gluten_free", "lactose_free", "nut_free",
    "low_sugar", "high_protein", "weight_loss_friendly", "balanced",
)


def _split_list(value: object) -> list[str]:
    if pd.isna(value) or value == "":
        return []
    return [part.strip() for part in str(value).split("|") if part.strip()]


@lru_cache(maxsize=1)
def load_meals() -> pd.DataFrame:
    frame = pd.read_csv(DATASET_PATH)
    for column in LIST_COLUMNS:
        frame[column] = frame[column].apply(_split_list)
    for column in BOOLEAN_COLUMNS:
        if frame[column].dtype != bool:
            frame[column] = frame[column].map({"True": True, "False": False})
    return frame


def row_to_meal(row: pd.Series) -> Meal:
    return Meal(**row.to_dict())


def list_meals(meal_type: Optional[str] = None, diet_type: Optional[str] = None) -> list[Meal]:
    frame = load_meals().copy()
    if meal_type:
        frame = frame[frame["meal_type"] == meal_type]
    if diet_type and diet_type != "omnivore":
        frame = frame[frame[diet_type].astype(bool)]
    return [row_to_meal(row) for _, row in frame.iterrows()]


def meal_exists(meal_id: int) -> bool:
    return bool((load_meals()["meal_id"] == meal_id).any())
