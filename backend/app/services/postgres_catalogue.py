from decimal import Decimal

import pandas as pd
from sqlalchemy import select

from app.database import database_session
from app.db_models import NUTRIENTS, MealRecord


def load_postgres_catalogue() -> pd.DataFrame:
    meals = MealRecord.__table__
    with database_session() as session:
        rows = [dict(row) for row in session.execute(select(meals).order_by(meals.c.meal_id)).mappings()]
    if not rows:
        raise ValueError("PostgreSQL meal catalogue is empty. Run the catalogue seed.")

    for row in rows:
        if any(value is None for value in row.values()):
            raise ValueError("PostgreSQL meal catalogue contains a null field.")
        for field in ("ingredients", "allergens", "tags"):
            values = row[field]
            if (
                not isinstance(values, list)
                or (not values and field != "allergens")
                or any(not isinstance(value, str) or not value.strip() for value in values)
            ):
                raise ValueError(f"PostgreSQL meal catalogue contains invalid {field}.")
    frame = pd.DataFrame.from_records(rows, columns=list(meals.columns.keys()))
    for field in NUTRIENTS:
        decimals = frame[field]
        if decimals.map(lambda value: value == value.to_integral_value()).all():
            frame[field] = decimals.astype("int64")
        else:
            numbers = decimals.astype("float64")
            if any(Decimal(str(number)) != exact for number, exact in zip(numbers, decimals)):
                raise ValueError(f"PostgreSQL meal catalogue cannot preserve {field} precision.")
            frame[field] = numbers
    return frame
