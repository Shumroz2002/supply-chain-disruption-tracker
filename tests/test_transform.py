import pytest

from tracker.transform import transform_roads, transform_weather


def test_real_forecast_becomes_one_row_per_hub_and_day(forecasts):
    rows = transform_weather(forecasts)
    assert len(rows) == 10 * 3
    assert rows[0]["hub"] == "Vancouver"
    assert rows[0]["gust_kmh"] == 64.4
    assert {row["severity"] for row in rows} == {"low"}


@pytest.mark.parametrize("snow, expected", [(4.9, "low"), (5, "medium"), (14.9, "medium"), (15, "high")])
def test_snow_limits(forecasts, snow, expected):
    forecasts[0]["daily"]["snowfall_sum"][0] = snow
    assert transform_weather(forecasts)[0]["severity"] == expected


def test_worst_measurement_wins_and_all_reasons_are_kept(forecasts):
    forecasts[0]["daily"]["snowfall_sum"][0] = 20
    forecasts[0]["daily"]["wind_gusts_10m_max"][0] = 75
    row = transform_weather(forecasts)[0]
    assert row["severity"] == "high"
    assert row["detail"] == "Snow 20 cm, Wind gusts 75 km/h"


def test_missing_values(forecasts):
    daily = forecasts[0]["daily"]
    daily["snowfall_sum"][0] = None
    for field in ("snowfall_sum", "precipitation_sum", "wind_gusts_10m_max"):
        daily[field][1] = None
    rows = [row for row in transform_weather(forecasts) if row["hub"] == "Vancouver"]
    assert [row["forecast_date"] for row in rows] == ["2026-12-25", "2026-12-27"]
    assert rows[0]["snow_cm"] is None


def test_wrong_number_of_forecasts_is_an_error(forecasts):
    with pytest.raises(ValueError):
        transform_weather(forecasts[:-1])


def test_real_road_events(road_events):
    construction, side_road, incident, closure = transform_roads(road_events)
    assert construction["severity"] == "low"  # all lanes open
    assert side_road["severity"] == "low"  # closed, but not a highway
    assert incident["severity"] == "medium"
    assert closure["severity"] == "medium"  # closed, but the notice gives a detour
    assert (closure["direction"], closure["summary"]) == ("E", "closed, detour available")
    assert incident["road"] == "Highway 16"
    assert incident["area"] == "Skeena District"


@pytest.mark.parametrize("state, expected", [("CLOSED", "high"), ("SINGLE_LANE_ALTERNATING", "medium")])
def test_highway_state_sets_severity(road_events, state, expected):
    road_events[0]["roads"][0]["state"] = state
    assert transform_roads(road_events)[0]["severity"] == expected


def test_event_without_roads_or_area(road_events):
    del road_events[0]["roads"], road_events[0]["areas"]
    row = transform_roads(road_events)[0]
    assert (row["road"], row["area"], row["severity"]) == ("Unknown road", "Unknown area", "low")


@pytest.mark.parametrize("text, expected", [
    ("Closed.", "high"), ("Closed. No detour.", "high"), ("Closed. Detour via Highway 7.", "medium"),
])
def test_detour_lowers_a_closure(road_events, text, expected):
    road_events[3]["description"] = text
    assert transform_roads(road_events)[3]["severity"] == expected


def test_major_road_condition_is_not_ignored(road_events):
    road_events[0]["event_type"] = "ROAD_CONDITION"
    row = transform_roads(road_events)[0]
    assert (row["severity"], row["summary"]) == ("medium", "road condition")
