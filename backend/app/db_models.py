from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NUTRIENTS = ("protein_g", "carbohydrates_g", "fat_g", "fibre_g", "sugar_g")


class Base(DeclarativeBase):
    metadata = MetaData(schema="healthmeal")


class MealRecord(Base):
    __tablename__ = "meals"
    __table_args__ = (
        CheckConstraint("meal_id > 0", name="meal_id_positive"),
        CheckConstraint("length(btrim(name)) > 0 AND length(btrim(description)) > 0", name="meal_text_nonblank"),
        CheckConstraint("meal_type IN ('breakfast', 'lunch', 'dinner', 'snack')", name="meal_type_valid"),
        CheckConstraint("calories >= 0", name="meal_calories_nonnegative"),
        CheckConstraint("preparation_time_minutes > 0", name="meal_preparation_positive"),
        *(CheckConstraint(f"{field} >= 0 AND {field} <> 'NaN'::numeric", name=f"meal_{field}_nonnegative") for field in NUTRIENTS),
    )

    meal_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    meal_type: Mapped[str] = mapped_column(Text)
    calories: Mapped[int] = mapped_column(Integer)
    protein_g: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    carbohydrates_g: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    fat_g: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    fibre_g: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    sugar_g: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    preparation_time_minutes: Mapped[int] = mapped_column(Integer)
    vegetarian: Mapped[bool] = mapped_column(Boolean)
    vegan: Mapped[bool] = mapped_column(Boolean)
    gluten_free: Mapped[bool] = mapped_column(Boolean)
    lactose_free: Mapped[bool] = mapped_column(Boolean)
    nut_free: Mapped[bool] = mapped_column(Boolean)
    low_sugar: Mapped[bool] = mapped_column(Boolean)
    high_protein: Mapped[bool] = mapped_column(Boolean)
    weight_loss_friendly: Mapped[bool] = mapped_column(Boolean)
    balanced: Mapped[bool] = mapped_column(Boolean)
    ingredients: Mapped[list[str]] = mapped_column(ARRAY(Text, dimensions=1))
    allergens: Mapped[list[str]] = mapped_column(ARRAY(Text, dimensions=1))
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text, dimensions=1))


class FeedbackRecord(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("feedback_type IN ('like', 'dislike', 'not_relevant')", name="feedback_type_valid"),
    )

    feedback_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    meal_id: Mapped[int] = mapped_column(ForeignKey("healthmeal.meals.meal_id", ondelete="RESTRICT"), index=True)
    feedback_type: Mapped[str] = mapped_column(Text)
    anonymous_session_id: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.current_timestamp())
