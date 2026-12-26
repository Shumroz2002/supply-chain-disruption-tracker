"""Load: save clean rows to PostgreSQL. Loading the same data twice changes nothing."""
from pathlib import Path

from tracker.config import ROUTES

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
INSERT INTO road_events
    (event_id, event_type, road, direction, area, severity, summary, detail, updated_at)
VALUES
    (%(event_id)s, %(event_type)s, %(road)s, %(direction)s, %(area)s, %(severity)s,
     %(summary)s, %(detail)s, %(updated_at)s)
ON CONFLICT (event_id) DO UPDATE SET
    event_type = EXCLUDED.event_type,
    road = EXCLUDED.road,
    direction = EXCLUDED.direction,
    area = EXCLUDED.area,
    severity = EXCLUDED.severity,
    summary = EXCLUDED.summary,
    detail = EXCLUDED.detail,
    updated_at = EXCLUDED.updated_at,
    last_seen = now(),
    is_active = TRUE
"""


def create_schema(conn) -> None:
    """Create the tables and views if they are missing."""
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
    conn.commit()


def load_routes(conn) -> None:
    """Replace the saved routes with the ones in config.py."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM routes")  # also clears stops and highways (ON DELETE CASCADE)
        for route_id, (stops, highways, directions) in enumerate(ROUTES, start=1):
            cur.execute("INSERT INTO routes VALUES (%s, %s, %s)",
                        (route_id, " → ".join(stops), directions))
            cur.executemany("INSERT INTO route_stops VALUES (%s, %s)",
                            [(route_id, hub) for hub in stops])
            cur.executemany("INSERT INTO route_highways VALUES (%s, %s, %s)",
                            [(route_id, road, area) for road, area in highways])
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
