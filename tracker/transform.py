"""Transform: turn raw API data into clean rows with a severity. No network, no database."""
from tracker.config import HUBS, WEATHER_LIMITS

RANK = {"low": 0, "medium": 1, "high": 2}
BLOCKED_LANES = {"SOME_LANES_CLOSED", "SINGLE_LANE_ALTERNATING"}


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
        roads = event.get("roads") or []
        areas = event.get("areas") or []
        rows.append({
            "event_id": event["id"],
            "event_type": event["event_type"],
            "road": ", ".join(dict.fromkeys(r["name"] for r in roads)) or "Unknown road",
            "area": areas[0]["name"] if areas else "Unknown area",
            "severity": _rate_road(event["event_type"], roads),
            "detail": event.get("description") or event.get("headline") or "",
            "updated_at": event["updated"],
        })
    return rows


def _rate_road(event_type: str, roads: list[dict]) -> str:
    """Only numbered highways matter for freight, so side roads are always low."""
    states = {r.get("state") for r in roads if r["name"].startswith("Highway")}
    if not states:
        return "low"
    if "CLOSED" in states:
        return "high"
    if states & BLOCKED_LANES or event_type == "INCIDENT":
        return "medium"
    return "low"
