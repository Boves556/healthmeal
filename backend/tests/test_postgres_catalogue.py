import csv
import json
import os
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import app
from app.services import postgres_catalogue
from app.services.meal_repository import (
    catalogue_source,
    load_csv_catalogue,
    load_meals,
)


def test_catalogue_source_defaults_to_csv(monkeypatch):
    monkeypatch.delenv("CATALOGUE_SOURCE", raising=False)
    assert catalogue_source() == "csv"
    assert len(load_meals()) == 80


def test_unknown_source_is_rejected(monkeypatch):
    monkeypatch.setenv("CATALOGUE_SOURCE", "unknown")
    with pytest.raises(ValueError, match="CATALOGUE_SOURCE"):
        with TestClient(app):
            pytest.fail("Startup should have rejected the configuration")


def test_empty_catalogue_is_rejected(monkeypatch):
    @contextmanager
    def empty_session():
        yield SimpleNamespace(execute=lambda _: SimpleNamespace(mappings=lambda: []))

    monkeypatch.setattr(postgres_catalogue, "database_session", empty_session)
    with pytest.raises(ValueError, match="catalogue is empty"):
        postgres_catalogue.load_postgres_catalogue()


def test_database_failure_does_not_fall_back(monkeypatch):
    @contextmanager
    def unavailable_session():
        raise OperationalError(None, None, Exception("private diagnostic"))
        yield

    monkeypatch.setenv("CATALOGUE_SOURCE", "postgres")
    monkeypatch.setattr(postgres_catalogue, "database_session", unavailable_session)
    with pytest.raises(RuntimeError, match="PostgreSQL catalogue startup failed") as failure:
        with TestClient(app):
            pytest.fail("Startup should have failed")
    assert "private diagnostic" not in str(failure.value)
    with pytest.raises(RuntimeError, match="not been loaded"):
        load_meals()


@pytest.mark.skipif(os.environ.get("HEALTHMEAL_CATALOGUE_DB_TEST") != "1", reason="Requires a seeded isolated PostgreSQL test database")
def test_postgres_snapshot_and_recommendation_parity(monkeypatch, require_test_database):
    require_test_database("application")
    assert os.environ.get("POSTGRES_DB", "").endswith("_test")
    frame = postgres_catalogue.load_postgres_catalogue()
    pd.testing.assert_frame_equal(frame, load_csv_catalogue(), check_exact=True)
    assert frame["meal_id"].is_monotonic_increasing
    assert sum(frame["allergens"].map(lambda values: values == [])) == 24
    assert not frame.isna().any().any()

    backend = Path(__file__).resolve().parents[1]
    profiles = json.loads((backend / "evaluation/profiles.json").read_text())
    with (backend / "tests/fixtures/evaluation-results.csv").open(newline="") as source:
        expected = list(csv.DictReader(source))
    with TestClient(app) as client:
        csv_results = [client.post("/recommendations", json=p["preferences"]).json() for p in profiles]
    monkeypatch.setenv("CATALOGUE_SOURCE", "postgres")
    with TestClient(app) as client:
        copy = load_meals()
        copy.at[0, "ingredients"].append("temporary mutation")
        copy.at[0, "calories"] = -1
        pd.testing.assert_frame_equal(load_meals(), frame, check_exact=True)
        for profile, baseline in zip(profiles, csv_results):
            response = client.post("/recommendations", json=profile["preferences"])
            assert response.status_code == 200 and response.json() == baseline
            actual = [(m["meal_id"], m["recommendation_score"], m["explanation"]) for m in baseline["recommendations"]]
            assert actual == [(int(m["meal_id"]), float(m["score"]), m["explanation"]) for m in expected if m["profile_id"] == profile["profile_id"]]
