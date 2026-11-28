from __future__ import annotations

from functools import lru_cache
import logging
import os
from pathlib import Path
from typing import Optional

import pandas as pd

from app.logging_config import log_event
from app.models.schemas import Meal


DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "meals.csv"
LIST_COLUMNS = ("ingredients", "allergens", "tags")
BOOLEAN_COLUMNS = (
    "vegetarian", "vegan", "gluten_free", "lactose_free", "nut_free",
    "low_sugar", "high_protein", "weight_loss_friendly", "balanced",
)
_postgres_snapshot: pd.DataFrame | None = None
logger = logging.getLogger("healthmeal.catalogue")


def catalogue_source() -> str:
    source = os.environ.get("CATALOGUE_SOURCE", "csv")
    if source not in ("csv", "postgres"):
        raise ValueError("CATALOGUE_SOURCE must be csv or postgres.")
    return source


def set_postgres_snapshot(frame: pd.DataFrame | None) -> None:
    global _postgres_snapshot
    _postgres_snapshot = frame


def _split_list(value: object) -> list[str]:
    if pd.isna(value) or value == "":
        return []
    return [part.strip() for part in str(value).split("|") if part.strip()]


@lru_cache(maxsize=1)
def load_csv_catalogue() -> pd.DataFrame:
    try:
        frame = pd.read_csv(DATASET_PATH)
        for column in LIST_COLUMNS:
            frame[column] = frame[column].apply(_split_list)
        for column in BOOLEAN_COLUMNS:
            if frame[column].dtype != bool:
                frame[column] = frame[column].map({"True": True, "False": False})
    except Exception:
        log_event(logger, logging.ERROR, "catalogue.load_failed", catalogue_source="csv", operation="load_catalogue", reason="invalid_catalogue")
        raise
    log_event(logger, logging.INFO, "catalogue.loaded", catalogue_source="csv", record_count=len(frame))
    return frame


def load_meals() -> pd.DataFrame:
    if catalogue_source() == "csv":
        return load_csv_catalogue()
    if _postgres_snapshot is None:
        raise RuntimeError("PostgreSQL catalogue has not been loaded.")
    frame = _postgres_snapshot.copy(deep=True)
    for column in LIST_COLUMNS:
        frame[column] = frame[column].map(list)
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
