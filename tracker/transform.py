"""Transform: turn raw API data into clean rows with a severity. No network, no database."""
import re

from tracker.config import HUBS, WEATHER_LIMITS

RANK = {"low": 0, "medium": 1, "high": 2}
BLOCKED_LANES = {"SOME_LANES_CLOSED", "SINGLE_LANE_ALTERNATING"}
PLANNED = {"CONSTRUCTION", "SPECIAL_EVENT"}
DETOUR = re.compile(r"(?<!no )\bdetour", re.IGNORECASE)


def transform_weather(forecasts: list[dict]) -> list[dict]:
    """One row per hub per day."""
    rows = []
    for hub, forecast in zip(HUBS, forecasts, strict=True):
        daily = forecast["daily"]
        for i, day in enumerate(daily["time"]):
            values = {field: daily[field][i] for field in WEATHER_LIMITS}
            if all(value is None for value in values.values()):
                continue  # the API has no forecast for this day
            severity, reasons = _rate_weather(values)
            rows.append({
                "hub": hub,
                "forecast_date": day,
                "snow_cm": values["snowfall_sum"],
                "precipitation_mm": values["precipitation_sum"],
                "gust_kmh": values["wind_gusts_10m_max"],
                "severity": severity,
                "detail": ", ".join(reasons),
            })
    return rows


def _rate_weather(values: dict) -> tuple[str, list[str]]:
    """The worst single measurement decides the severity."""
    severity, reasons = "low", []
    for field, (label, unit, medium, high) in WEATHER_LIMITS.items():
        value = values[field]
        if value is None or value < medium:
            continue
        level = "high" if value >= high else "medium"
        severity = max(severity, level, key=RANK.get)
        reasons.append(f"{label} {value:g} {unit}")
    return severity, reasons


def transform_roads(events: list[dict]) -> list[dict]:
    """One row per road event."""
    rows = []
    for event in events:
        # The feed lists one road per event. If it ever lists more, prefer a highway.
        roads = sorted(event.get("roads") or [], key=lambda road: not _is_highway(road))
        road = roads[0] if roads else {"name": "Unknown road"}
        areas = event.get("areas") or []
        detail = event.get("description") or event.get("headline") or ""
        severity, summary = _rate_road(event["event_type"], road, detail)
        rows.append({
            "event_id": event["id"],
            "event_type": event["event_type"],
            "road": road["name"],
            "direction": road.get("direction") or "BOTH",
            "area": areas[0]["name"] if areas else "Unknown area",
            "severity": severity,
            "summary": summary,
            "detail": detail,
            "updated_at": event["updated"],
        })
    return rows


def _is_highway(road: dict) -> bool:
    return road["name"].startswith("Highway")


def _rate_road(event_type: str, road: dict, detail: str) -> tuple[str, str]:
    """Return (severity, short summary) for one road event."""
    state = road.get("state")
    if state == "CLOSED":
        has_detour = DETOUR.search(detail) is not None
        severity = "medium" if has_detour else "high"
        summary = "closed, detour available" if has_detour else "closed"
    elif state in BLOCKED_LANES:
        severity, summary = "medium", "some lanes blocked"
    elif event_type in PLANNED:
        severity, summary = "low", "planned work, lanes open"
    else:
        severity, summary = "medium", event_type.replace("_", " ").lower()
    # Trucks between cities use numbered highways, so side roads are always low
    return (severity if _is_highway(road) else "low"), summary
