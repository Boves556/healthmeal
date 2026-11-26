import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture
def require_test_database():
    from app.database import database_url

    def verify(*roles):
        expected = os.environ.get("HEALTHMEAL_TEST_DB_NAME", "")
        if not expected.endswith("_test"):
            pytest.fail("Set HEALTHMEAL_TEST_DB_NAME to a dedicated database ending in _test.")
        for role in roles:
            url = database_url(role)
            if url.database != expected:
                pytest.fail("Configured database differs from HEALTHMEAL_TEST_DB_NAME.")
            engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
            try:
                with engine.connect() as connection:
                    actual = connection.execute(text("SELECT current_database(), current_user")).one()
                    assert tuple(actual) == (expected, url.username)
            finally:
                engine.dispose()
        return expected

    return verify

