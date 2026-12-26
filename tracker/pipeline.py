"""Run every source: extract, transform, load, and record the result."""
import logging
from datetime import datetime, timezone

from tracker import extract, load, transform

logger = logging.getLogger(__name__)

# name -> (extract, transform, load)
SOURCES = {
    "weather": (extract.fetch_weather, transform.transform_weather, load.load_weather),
    "roads": (extract.fetch_roads, transform.transform_roads, load.load_roads),
}


def run_pipeline(conn, session) -> bool:
    """Run all sources. One failing source does not stop the others."""
    all_ok = True
    for name, (fetch, clean, save) in SOURCES.items():
        started_at = datetime.now(timezone.utc)
        try:
            rows = clean(fetch(session))
            save(conn, rows)
            load.log_run(conn, name, started_at, "success", len(rows))
            conn.commit()
            logger.info("%s: %d rows loaded", name, len(rows))
        except Exception as err:  # any failure must be recorded, whatever it was
            conn.rollback()  # drop half-saved rows, keep yesterday's good data
            load.log_run(conn, name, started_at, "failed", 0, f"{type(err).__name__}: {err}")
            conn.commit()
            logger.exception("%s failed", name)
            all_ok = False
    return all_ok
