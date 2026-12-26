"""Load: save clean rows to PostgreSQL. Loading the same data twice changes nothing."""
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"

WEATHER_UPSERT = """
INSERT INTO weather_forecasts
    (hub, forecast_date, snow_cm, precipitation_mm, gust_kmh, severity, detail)
VALUES
    (%(hub)s, %(forecast_date)s, %(snow_cm)s, %(precipitation_mm)s, %(gust_kmh)s,
     %(severity)s, %(detail)s)
ON CONFLICT (hub, forecast_date) DO UPDATE SET
    snow_cm = EXCLUDED.snow_cm,
    precipitation_mm = EXCLUDED.precipitation_mm,
    gust_kmh = EXCLUDED.gust_kmh,
    severity = EXCLUDED.severity,
    detail = EXCLUDED.detail,
    loaded_at = now()
"""

# first_seen is left alone on conflict, so it keeps the time we first saw the event
ROAD_UPSERT = """
INSERT INTO road_events (event_id, event_type, road, area, severity, detail, updated_at)
VALUES (%(event_id)s, %(event_type)s, %(road)s, %(area)s, %(severity)s, %(detail)s,
        %(updated_at)s)
ON CONFLICT (event_id) DO UPDATE SET
    event_type = EXCLUDED.event_type,
    road = EXCLUDED.road,
    area = EXCLUDED.area,
    severity = EXCLUDED.severity,
    detail = EXCLUDED.detail,
    updated_at = EXCLUDED.updated_at,
    last_seen = now(),
    is_active = TRUE
"""


def create_schema(conn) -> None:
    """Create the tables and views if they are missing."""
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
    conn.commit()


def load_weather(conn, rows: list[dict]) -> None:
    """Insert new forecasts and refresh existing ones."""
    with conn.cursor() as cur:
        cur.executemany(WEATHER_UPSERT, rows)


def load_roads(conn, rows: list[dict]) -> None:
    """Save current events, and mark events that left the feed as finished."""
    with conn.cursor() as cur:
        cur.executemany(ROAD_UPSERT, rows)
        cur.execute(
            "UPDATE road_events SET is_active = FALSE "
            "WHERE is_active AND NOT (event_id = ANY(%s))",
            ([row["event_id"] for row in rows],),
        )


def log_run(conn, source, started_at, status, row_count, error=None) -> None:
    """Record how one source did in this run."""
    conn.execute(
        "INSERT INTO pipeline_runs (source, started_at, status, row_count, error) "
        "VALUES (%s, %s, %s, %s, %s)",
        (source, started_at, status, row_count, error),
    )
