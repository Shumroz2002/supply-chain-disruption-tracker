"""Which problems reach which route? These rules live in SQL, so they need a real database."""
from tracker.config import HUBS, ROUTES
from tracker.load import create_schema, load_roads, load_routes, load_weather
from tracker.pipeline import SOURCES, run_pipeline
from tracker.report import build_report
from tracker.transform import transform_roads, transform_weather


def risks(conn):
    rows = conn.execute("SELECT name, risk, reasons FROM route_risks").fetchall()
    return {name: (risk, reasons) for name, risk, reasons in rows}


def test_every_stop_is_a_known_hub():
    assert {hub for stops, _, _ in ROUTES for hub in stops} <= set(HUBS)


def test_all_routes_are_low_without_problems(conn):
    assert {risk for risk, _ in risks(conn).values()} == {"low"}
    assert len(risks(conn)) == len(ROUTES)


def test_eastbound_closure_only_hits_eastbound_routes(conn, road_events):
    load_roads(conn, transform_roads(road_events))
    result = risks(conn)
    assert result["Vancouver → Calgary"] == (
        "medium", "Highway 1 (Lower Mainland District): closed, detour available")
    assert result["Calgary → Vancouver"][0] == "low"
    assert result["Brampton → Montreal"][0] == "low"


def test_same_highway_in_another_district_is_ignored(conn, road_events):
    road_events[0]["roads"][0]["state"] = "CLOSED"  # Highway 1 on Vancouver Island
    load_roads(conn, transform_roads(road_events[:1]))
    assert risks(conn)["Vancouver → Calgary"][0] == "low"


def test_finished_closure_stops_counting(conn, road_events):
    load_roads(conn, transform_roads(road_events))
    load_roads(conn, [])
    assert risks(conn)["Vancouver → Calgary"][0] == "low"


def test_storm_at_a_middle_stop_hits_the_route(conn, forecasts):
    daily = forecasts[list(HUBS).index("Thunder Bay")]["daily"]
    daily["time"] = ["2099-01-01", "2099-01-02", "2099-01-03"]
    daily["snowfall_sum"] = [6, 20, 0]
    load_weather(conn, transform_weather(forecasts))
    result = risks(conn)
    assert result["Winnipeg → Thunder Bay → Brampton"] == (
        "high", "Thunder Bay Jan 02: Snow 20 cm; Thunder Bay Jan 01: Snow 6 cm")
    assert result["Calgary → Regina → Winnipeg"][0] == "low"


def test_loading_routes_twice_keeps_one_copy(conn):
    load_routes(conn)
    assert len(risks(conn)) == len(ROUTES)


def test_database_from_the_first_version_is_upgraded(conn, road_events):
    conn.execute("DROP VIEW route_risks, route_problems")
    conn.execute("ALTER TABLE road_events DROP COLUMN direction, DROP COLUMN summary")
    create_schema(conn)
    load_roads(conn, transform_roads(road_events))
    assert risks(conn)["Vancouver → Calgary"][0] == "medium"


def test_report_warns_when_a_source_is_down(conn, monkeypatch, forecasts):
    def broken(session):
        raise ConnectionError("API is down")

    monkeypatch.setitem(SOURCES, "weather", (lambda session: forecasts, *SOURCES["weather"][1:]))
    monkeypatch.setitem(SOURCES, "roads", (broken, *SOURCES["roads"][1:]))
    assert run_pipeline(conn, None) is False
    assert "Could not update: roads" in build_report(conn)
