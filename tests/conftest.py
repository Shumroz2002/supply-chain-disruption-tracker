import copy
import json
import os
from pathlib import Path

import psycopg
import pytest

from tracker.config import HUBS
from tracker.load import create_schema, load_routes

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def forecasts():
    """A real API answer for one city, repeated for every hub."""
    one = json.loads((FIXTURES / "weather.json").read_text())
    return [copy.deepcopy(one) for _ in HUBS]


@pytest.fixture
def road_events():
    """Four real DriveBC events, shortened."""
    return json.loads((FIXTURES / "roads.json").read_text())["events"]


@pytest.fixture
def conn():
    """A real PostgreSQL connection with its own empty, temporary schema."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    with psycopg.connect(url) as connection:
        connection.execute("DROP SCHEMA IF EXISTS tracker_test CASCADE")
        connection.execute("CREATE SCHEMA tracker_test")
        connection.execute("SET search_path TO tracker_test")
        connection.commit()
        create_schema(connection)
        load_routes(connection)
        yield connection
        connection.rollback()
        connection.execute("DROP SCHEMA tracker_test CASCADE")
