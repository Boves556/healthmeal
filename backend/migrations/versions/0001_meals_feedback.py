import os

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY


revision = "0001_meals_feedback"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    nutrients = ("protein_g", "carbohydrates_g", "fat_g", "fibre_g", "sugar_g")
    flags = (
        "vegetarian", "vegan", "gluten_free", "lactose_free", "nut_free",
        "low_sugar", "high_protein", "weight_loss_friendly", "balanced",
    )
    op.create_table(
        "meals",
        sa.Column("meal_id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("meal_type", sa.Text, nullable=False),
        sa.Column("calories", sa.Integer, nullable=False),
        *(sa.Column(field, sa.Numeric(8, 3), nullable=False) for field in nutrients),
        sa.Column("preparation_time_minutes", sa.Integer, nullable=False),
        *(sa.Column(field, sa.Boolean, nullable=False) for field in flags),
        *(sa.Column(field, ARRAY(sa.Text, dimensions=1), nullable=False) for field in ("ingredients", "allergens", "tags")),
        sa.CheckConstraint("meal_id > 0", name="meal_id_positive"),
        sa.CheckConstraint("length(btrim(name)) > 0 AND length(btrim(description)) > 0", name="meal_text_nonblank"),
        sa.CheckConstraint("meal_type IN ('breakfast', 'lunch', 'dinner', 'snack')", name="meal_type_valid"),
        sa.CheckConstraint("calories >= 0", name="meal_calories_nonnegative"),
        sa.CheckConstraint("preparation_time_minutes > 0", name="meal_preparation_positive"),
        *(sa.CheckConstraint(f"{field} >= 0 AND {field} <> 'NaN'::numeric", name=f"meal_{field}_nonnegative") for field in nutrients),
        schema="healthmeal",
    )
    op.create_table(
        "feedback",
        sa.Column("feedback_id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("meal_id", sa.Integer, sa.ForeignKey("healthmeal.meals.meal_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("feedback_type", sa.Text, nullable=False),
        sa.Column("anonymous_session_id", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.CheckConstraint("feedback_type IN ('like', 'dislike', 'not_relevant')", name="feedback_type_valid"),
        schema="healthmeal",
    )
    op.create_index("ix_healthmeal_feedback_meal_id", "feedback", ["meal_id"], schema="healthmeal")
    connection = op.get_bind()
    role = connection.dialect.identifier_preparer.quote_identifier(os.environ.get("DB_APP_USER") or "healthmeal_app")
    connection.exec_driver_sql(f"GRANT SELECT ON healthmeal.meals TO {role}")
    connection.exec_driver_sql(f"GRANT INSERT (meal_id, feedback_type, anonymous_session_id), SELECT (feedback_id) ON healthmeal.feedback TO {role}")


def downgrade() -> None:
    op.drop_table("feedback", schema="healthmeal")
    op.drop_table("meals", schema="healthmeal")
