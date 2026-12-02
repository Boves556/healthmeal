import argparse
import csv
import logging
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.database import database_url
from app.db_models import NUTRIENTS, MealRecord
from app.logging_config import configure_logging, log_event, sqlstate_of
from app.services.meal_repository import (
    BOOLEAN_COLUMNS,
    DATASET_PATH,
    LIST_COLUMNS,
    _split_list,
)

MEALS = MealRecord.__table__
FIELDS = tuple(MEALS.columns.keys())
logger = logging.getLogger("healthmeal.catalogue")


class CatalogueConflict(ValueError):
    pass


def parse_value(field: str, raw: str) -> object:
    if field in BOOLEAN_COLUMNS:
        if raw not in ("True", "False"):
            raise ValueError
        return raw == "True"
    if field in LIST_COLUMNS:
        parts = _split_list(raw)
        if (not parts and field != "allergens") or (raw and any(not part.strip() for part in raw.split("|"))):
            raise ValueError
        return parts
    if field in NUTRIENTS:
        number = Decimal(raw)
        if not number.is_finite() or not 0 <= number < 100000 or number != number.quantize(Decimal("0.001")):
            raise ValueError
        return number
    if field in ("meal_id", "calories", "preparation_time_minutes"):
        number = int(raw)
        if not (0 if field == "calories" else 1) <= number <= 2147483647:
            raise ValueError
        return number
    if not raw.strip() or (field == "meal_type" and raw not in ("breakfast", "lunch", "dinner", "snack")):
        raise ValueError
    return raw


def read_catalogue(path: Path) -> list[dict[str, object]]:
    rows = []
    seen = set()
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if len(reader.fieldnames or []) != len(FIELDS) or set(reader.fieldnames or []) != set(FIELDS):
            raise ValueError("CSV header does not match the meal catalogue schema.")
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(f"CSV record ending on line {reader.line_num} has the wrong number of fields.")
            row = {}
            for field in FIELDS:
                try:
                    if "\x00" in raw[field]:
                        raise ValueError
                    row[field] = parse_value(field, raw[field])
                except (ValueError, InvalidOperation):
                    raise ValueError(f"Invalid {field} on CSV line {reader.line_num}.") from None
            meal_id = row["meal_id"]
            if meal_id in seen:
                raise ValueError(f"Duplicate source meal ID {meal_id}.")
            seen.add(meal_id)
            rows.append(row)
    if not rows:
        raise ValueError("The catalogue contains no meal records.")
    return rows


def seed_catalogue(engine: Engine, path: Path = DATASET_PATH) -> tuple[int, int]:
    records = read_catalogue(path)
    with engine.begin() as connection:
        connection.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        connection.exec_driver_sql("LOCK TABLE healthmeal.meals IN SHARE ROW EXCLUSIVE MODE")
        existing = {
            row["meal_id"]: dict(row)
            for row in connection.execute(select(MEALS).where(MEALS.c.meal_id.in_([r["meal_id"] for r in records]))).mappings()
        }
        conflicts = [r["meal_id"] for r in records if r["meal_id"] in existing and r != existing[r["meal_id"]]]
        if conflicts:
            raise CatalogueConflict(f"Conflicting existing meal IDs: {', '.join(map(str, conflicts))}.")
        missing = [row for row in records if row["meal_id"] not in existing]
        if missing:
            connection.execute(MEALS.insert(), missing)
    return len(missing), len(existing)


def main() -> int:
    configure_logging("db-prepare")
    parser = argparse.ArgumentParser(description="Import meals into a migrated HealthMeal database.")
    parser.add_argument("--csv", type=Path, default=DATASET_PATH)
    args = parser.parse_args()
    engine = None
    try:
        engine = create_engine(database_url("migration"), hide_parameters=True, connect_args={"connect_timeout": 5})
        inserted, unchanged = seed_catalogue(engine, args.csv)
    except CatalogueConflict:
        log_event(logger, logging.ERROR, "catalogue.seed_failed", operation="seed", reason="catalogue_conflict")
        return 1
    except (OSError, ValueError, csv.Error):
        log_event(logger, logging.ERROR, "catalogue.seed_failed", operation="seed",
                  reason="invalid_configuration" if engine is None else "invalid_source")
        return 1
    except Exception as exc:
        log_event(logger, logging.ERROR, "catalogue.seed_failed", operation="seed",
                  reason="database_error" if isinstance(exc, SQLAlchemyError) else "internal_error", sqlstate=sqlstate_of(exc))
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    log_event(logger, logging.INFO, "catalogue.seeded", operation="seed", record_count=inserted,
              unchanged_count=unchanged)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
