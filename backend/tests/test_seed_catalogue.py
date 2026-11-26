import csv
import os
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError

from app.database import database_url
from app.db_models import FeedbackRecord
from app.services.meal_repository import DATASET_PATH, load_meals
from app.utils.seed_catalogue import FIELDS, MEALS, read_catalogue, seed_catalogue


def source_rows():
    with DATASET_PATH.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_catalogue_parses_all_records():
    rows = read_catalogue(DATASET_PATH)
    assert len(rows) == len({row["meal_id"] for row in rows}) == 80
    assert sum(row["allergens"] == [] for row in rows) == 24
    assert rows == load_meals().to_dict("records")


def test_duplicate_ids_are_rejected(tmp_path):
    row = source_rows()[0]
    with pytest.raises(ValueError, match="Duplicate source meal ID"):
        read_catalogue(write_rows(tmp_path / "duplicate.csv", [row, row]))


@pytest.mark.parametrize(("field", "value"), [
    ("meal_id", "0"),
    ("protein_g", "NaN"),
    ("protein_g", "3.1251"),
    ("calories", "-1"),
    ("vegan", "maybe"),
    ("ingredients", "first||last"),
    ("meal_type", "unknown"),
    ("description", ""),
])
def test_invalid_record_is_rejected_before_connection(tmp_path, field, value):
    path = write_rows(tmp_path / "invalid.csv", [source_rows()[0], dict(source_rows()[1], **{field: value})])
    with pytest.raises(ValueError, match=f"Invalid {field}"):
        seed_catalogue(None, path)


def test_exact_decimal_and_list_order(tmp_path):
    row = dict(source_rows()[0], protein_g="3.125", ingredients="second|first", allergens="")
    parsed, = read_catalogue(write_rows(tmp_path / "precision.csv", [row]))
    assert isinstance(parsed["protein_g"], Decimal)
    assert parsed["protein_g"] == Decimal("3.125")
    assert parsed["ingredients"] == ["second", "first"]
    assert parsed["allergens"] == []


@pytest.mark.skipif(os.environ.get("HEALTHMEAL_SEED_DB_TEST") != "1", reason="Requires a fresh migrated test database")
def test_postgresql_seed_lifecycle(tmp_path, require_test_database):
    require_test_database("migration")
    url = database_url("migration")
    assert url.database and url.database.endswith("_test")
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    feedback = FeedbackRecord.__table__
    try:
        with engine.connect() as db:
            assert db.scalar(text("select current_database()")) == url.database
            assert db.scalar(select(func.count()).select_from(MEALS)) == 0
            assert db.scalar(select(func.count()).select_from(feedback)) == 0
        assert seed_catalogue(engine) == (80, 0)
        with engine.begin() as db:
            before = db.execute(select(MEALS).order_by(MEALS.c.meal_id)).mappings().all()
            db.execute(feedback.insert().values(meal_id=1, feedback_type="like"))
            feedback_before = db.execute(select(feedback)).mappings().all()
        assert list(map(dict, before)) == sorted(read_catalogue(DATASET_PATH), key=lambda row: row["meal_id"])
        assert sum(row["allergens"] == [] for row in before) == 24
        assert all(value is not None for row in before for value in row.values())
        assert seed_catalogue(engine) == (0, 80)

        row = source_rows()[0]
        fresh = dict(row, meal_id="9001", protein_g="3.125")
        conflicting = dict(row, name="Conflicting name")
        with pytest.raises(ValueError, match="Conflicting existing meal IDs"):
            seed_catalogue(engine, write_rows(tmp_path / "conflict.csv", [fresh, conflicting]))
        with pytest.raises(ValueError, match="Invalid calories"):
            seed_catalogue(engine, write_rows(tmp_path / "bad.csv", [fresh, dict(fresh, meal_id="9002", calories="-1")]))
        with engine.begin() as db:
            db.exec_driver_sql("ALTER TABLE healthmeal.meals ADD CONSTRAINT seed_test_failure CHECK (meal_id <> 9002)")
        try:
            with pytest.raises(DBAPIError) as error:
                seed_catalogue(engine, write_rows(tmp_path / "rollback.csv", [fresh, dict(fresh, meal_id="9002")]))
            assert error.value.orig.sqlstate == "23514"
        finally:
            with engine.begin() as db:
                db.exec_driver_sql("ALTER TABLE healthmeal.meals DROP CONSTRAINT seed_test_failure")
        with engine.connect() as db:
            assert db.execute(select(MEALS).order_by(MEALS.c.meal_id)).mappings().all() == before
            assert db.execute(select(feedback)).mappings().all() == feedback_before
        assert seed_catalogue(engine, write_rows(tmp_path / "precision.csv", [fresh])) == (1, 0)
        with engine.begin() as db:
            assert db.scalar(select(MEALS.c.protein_g).where(MEALS.c.meal_id == 9001)) == Decimal("3.125")
            db.execute(MEALS.delete().where(MEALS.c.meal_id == 9001))
    finally:
        engine.dispose()
