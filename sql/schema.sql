-- Safe to run every time: nothing here deletes data.
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source      TEXT NOT NULL,
    started_at  TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    status      TEXT NOT NULL CHECK (status IN ('success', 'failed')),
    row_count   INTEGER NOT NULL,
    error       TEXT
);

CREATE TABLE IF NOT EXISTS weather_forecasts (
    hub              TEXT NOT NULL,
    forecast_date    DATE NOT NULL,
    snow_cm          REAL,
    precipitation_mm REAL,
    gust_kmh         REAL,
    severity         TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    detail           TEXT NOT NULL,
    loaded_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (hub, forecast_date)
);

CREATE TABLE IF NOT EXISTS road_events (
    event_id   TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    road       TEXT NOT NULL,
    direction  TEXT NOT NULL,
    area       TEXT NOT NULL,
    severity   TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    summary    TEXT NOT NULL,
    detail     TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active  BOOLEAN NOT NULL DEFAULT TRUE
);

-- Databases made by the first version do not have these two columns yet.
ALTER TABLE road_events ADD COLUMN IF NOT EXISTS direction TEXT NOT NULL DEFAULT 'BOTH';
ALTER TABLE road_events ADD COLUMN IF NOT EXISTS summary TEXT NOT NULL DEFAULT '';

-- Freight routes, copied from tracker/config.py at the start of every run.
CREATE TABLE IF NOT EXISTS routes (
    route_id   INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,
    directions TEXT[] NOT NULL
);

CREATE TABLE IF NOT EXISTS route_stops (
    route_id INTEGER NOT NULL REFERENCES routes ON DELETE CASCADE,
    hub      TEXT NOT NULL,
    PRIMARY KEY (route_id, hub)
);

CREATE TABLE IF NOT EXISTS route_highways (
    route_id INTEGER NOT NULL REFERENCES routes ON DELETE CASCADE,
    road     TEXT NOT NULL,
    area     TEXT NOT NULL,
    PRIMARY KEY (route_id, road, area)
);

-- Everything that is a problem now or in the coming week, from both sources.
CREATE OR REPLACE VIEW current_disruptions AS
SELECT 'weather' AS kind, severity, hub AS place, detail,
       forecast_date AS on_date
FROM weather_forecasts
WHERE severity <> 'low'
  AND forecast_date >= (now() AT TIME ZONE 'America/Toronto')::date
UNION ALL
SELECT 'road', severity, road || ' (' || area || ')', detail,
       (updated_at AT TIME ZONE 'America/Toronto')::date
FROM road_events
WHERE severity <> 'low' AND is_active;

-- The most recent run of each source, plus when it last worked.
CREATE OR REPLACE VIEW source_health AS
SELECT DISTINCT ON (source)
       source, status, row_count, finished_at, error,
       MAX(finished_at) FILTER (WHERE status = 'success')
           OVER (PARTITION BY source) AS last_success
FROM pipeline_runs
ORDER BY source, run_id DESC;

-- One row for every problem on every route.
CREATE OR REPLACE VIEW route_problems AS
SELECT s.route_id, w.severity, w.forecast_date AS on_date,
       w.hub || ' ' || to_char(w.forecast_date, 'Mon DD') || ': ' || w.detail AS reason
FROM route_stops AS s
JOIN weather_forecasts AS w ON w.hub = s.hub
WHERE w.severity <> 'low'
  AND w.forecast_date >= (now() AT TIME ZONE 'America/Toronto')::date
UNION ALL
SELECT h.route_id, e.severity, NULL,
       e.road || ' (' || e.area || '): ' || e.summary
FROM route_highways AS h
JOIN routes AS r ON r.route_id = h.route_id
JOIN road_events AS e ON e.road = h.road AND e.area = h.area
WHERE e.severity <> 'low'
  AND e.is_active
  -- A closure on the other side of the highway does not slow this route down
  AND (e.direction NOT IN ('N', 'S', 'E', 'W') OR e.direction = ANY (r.directions));

-- One row per route: its worst problem sets the risk. LEFT JOIN keeps the clear routes.
CREATE OR REPLACE VIEW route_risks AS
SELECT r.route_id, r.name,
       CASE WHEN bool_or(p.severity = 'high') THEN 'high'
            WHEN COUNT(p.severity) > 0 THEN 'medium'
            ELSE 'low' END AS risk,
       string_agg(p.reason, '; ' ORDER BY p.severity = 'high' DESC, p.on_date NULLS FIRST,
                  p.reason) AS reasons
FROM routes AS r
LEFT JOIN route_problems AS p ON p.route_id = r.route_id
GROUP BY r.route_id, r.name;
