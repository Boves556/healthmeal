from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.exc import SQLAlchemyError

from app.database import database_url
from app.db_models import Base


def include_name(name, object_type, parent_names):
    return object_type != "schema" or name == "healthmeal"


def migrate() -> None:
    if context.is_offline_mode():
        raise SystemExit("HealthMeal migrations require an online PostgreSQL connection.")
    engine = create_engine(
        database_url("migration"), poolclass=pool.NullPool,
        connect_args={"connect_timeout": 5}, hide_parameters=True,
    )
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection, target_metadata=Base.metadata,
                include_schemas=True, include_name=include_name,
                version_table_schema="healthmeal", compare_server_default=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    except SQLAlchemyError as exc:
        state = getattr(getattr(exc, "orig", None), "sqlstate", None)
        raise SystemExit(f"Migration command failed (SQLSTATE {state or 'unavailable'}). Check the migration role, database and revision.") from None
    finally:
        engine.dispose()


migrate()
