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
    area       TEXT NOT NULL,
    severity   TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    detail     TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active  BOOLEAN NOT NULL DEFAULT TRUE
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
