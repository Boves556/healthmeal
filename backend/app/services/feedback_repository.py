from sqlalchemy import func, insert, select
from sqlalchemy.exc import DBAPIError, OperationalError, TimeoutError

from app.database import database_session
from app.db_models import FeedbackRecord
from app.logging_config import sqlstate_of
from app.models.schemas import FeedbackRequest


class UnknownMealError(Exception):
    pass


class FeedbackUnavailableError(Exception):
    pass


def store_feedback(request: FeedbackRequest) -> int:
    if request.meal_id > 2147483647:
        raise UnknownMealError
    table = FeedbackRecord.__table__
    try:
        with database_session() as session:
            session.execute(insert(table).values(**request.model_dump()))
            count = session.execute(select(func.count(table.c.feedback_id))).scalar_one()
    except TimeoutError:
        raise FeedbackUnavailableError from None
    except DBAPIError as exc:
        state = sqlstate_of(exc)
        if state == "23503":
            raise UnknownMealError from None
        if (
            exc.connection_invalidated
            or (state and (state.startswith("08") or state in {"57014", "57P01", "57P02", "57P03"}))
            or (state is None and isinstance(exc, OperationalError))
        ):
            raise FeedbackUnavailableError(state) from None
        raise RuntimeError("Unexpected PostgreSQL feedback error.") from None
    return count
