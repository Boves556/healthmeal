import logging

from alembic import command
from alembic.config import Config
from alembic.util import CommandError

from app.logging_config import configure_logging, log_event


logger = logging.getLogger("healthmeal.database")


def main() -> int:
    configure_logging("db-prepare")
    try:
        command.upgrade(Config("alembic.ini"), "head")
    except (CommandError, SystemExit):
        log_event(logger, logging.ERROR, "database.migration_failed", operation="migrate", reason="migration_error")
        return 1
    except Exception:
        log_event(logger, logging.ERROR, "database.migration_failed", operation="migrate", reason="internal_error")
        return 1
    log_event(logger, logging.INFO, "database.migrated", operation="migrate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
