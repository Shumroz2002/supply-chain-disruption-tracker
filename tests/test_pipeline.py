from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from tracker import pipeline
from tracker.__main__ import main
from tracker.load import load_roads, load_weather
from tracker.report import build_report
from tracker.transform import transform_roads, transform_weather


@pytest.fixture
def fake_sources(monkeypatch, forecasts, road_events):
    """Replace only the download step. Everything after it is real."""
    def set_source(name, fetch):
        _, clean, save = pipeline.SOURCES[name]
        monkeypatch.setitem(pipeline.SOURCES, name, (fetch, clean, save))

    set_source("weather", lambda session: forecasts)
    set_source("roads", lambda session: road_events)
    return set_source


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_running_twice_does_not_duplicate(conn, fake_sources):
    assert pipeline.run_pipeline(conn, None)
    assert pipeline.run_pipeline(conn, None)
    assert count(conn, "weather_forecasts") == 30
    assert count(conn, "road_events") == 4
    assert count(conn, "pipeline_runs") == 4


def test_new_forecast_replaces_old_one(conn, forecasts):
    load_weather(conn, transform_weather(forecasts))
    forecasts[0]["daily"]["snowfall_sum"][0] = 20
    load_weather(conn, transform_weather(forecasts))
    row = conn.execute("SELECT severity FROM weather_forecasts "
                       "WHERE hub = 'Vancouver' AND forecast_date = '2026-12-25'").fetchone()
    assert row == ("high",)


def test_event_closes_and_reopens(conn, road_events):
    rows = transform_roads(road_events)
    active = "SELECT COUNT(*) FROM road_events WHERE is_active"
    load_roads(conn, rows)
    load_roads(conn, rows[:2])
    assert conn.execute(active).fetchone()[0] == 2
    load_roads(conn, rows)
    assert conn.execute(active).fetchone()[0] == 4
    load_roads(conn, [])
    assert conn.execute(active).fetchone()[0] == 0


def test_one_broken_source_does_not_stop_the_other(conn, fake_sources):
    pipeline.run_pipeline(conn, None)

    def broken(session):
        raise ConnectionError("API is down")

    fake_sources("weather", broken)
    assert pipeline.run_pipeline(conn, None) is False
    health = dict(conn.execute("SELECT source, status FROM source_health").fetchall())
    assert health == {"weather": "failed", "roads": "success"}
    assert count(conn, "weather_forecasts") == 30  # old data is kept
    assert conn.execute("SELECT error, last_success IS NOT NULL FROM source_health "
                        "WHERE source = 'weather'").fetchone() == ("ConnectionError: API is down", True)


def test_failed_load_saves_nothing_from_that_source(conn, fake_sources, road_events):
    road_events[2]["updated"] = "not a date"
    assert pipeline.run_pipeline(conn, None) is False
    assert count(conn, "road_events") == 0
    assert count(conn, "weather_forecasts") == 30


def test_report_lists_current_problems_only(conn, fake_sources, forecasts):
    today = datetime.now(ZoneInfo("America/Toronto")).date().isoformat()
    forecasts[0]["daily"]["time"] = ["2020-01-01", today, "2099-01-01"]
    forecasts[0]["daily"]["snowfall_sum"] = [40, 20, 0]
    pipeline.run_pipeline(conn, None)
    report = build_report(conn)
    assert "| Vancouver → Calgary | 🔴 High | Vancouver " in report
    assert "| Windsor → Brampton | 🟢 Low | No problems found |" in report
    assert f"| high | weather | Vancouver | {today} | Snow 20 cm |" in report
    assert "Highway 16 (Skeena District)" in report
    assert "2020-01-01" not in report
    assert "| roads | success | 4 |" in report
    assert "Could not update" not in report


def test_missing_database_url(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert main(["run"]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err
