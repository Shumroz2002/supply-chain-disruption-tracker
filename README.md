# Supply Chain Disruption Tracker

**Which deliveries are likely to be late this week, and why?**

A data pipeline that rates the delay risk on 9 Canadian freight routes, such as Vancouver to
Calgary. It collects storm forecasts for 10 cities and major highway events in British
Columbia, stores them in PostgreSQL, and uses SQL to link each problem to the routes it hits.

**[See today's live report](reports/latest.md)**, refreshed every day by GitHub Actions.

## How it works

```
Open-Meteo API ─┐
                ├─► extract.py ─► transform.py ─► load.py ─► PostgreSQL ─► report.py
DriveBC API ────┘   retries,      clean rows,     upserts    routes and    Markdown
                    paging        severity                   SQL views
```

## Run it

With Docker, this starts PostgreSQL and runs the pipeline every hour:

```bash
docker compose up --build
```

Then look at the data from a second terminal:

```bash
docker compose exec db psql -U tracker -c "SELECT name, risk, reasons FROM route_risks"
```

Without Docker, point it at any PostgreSQL database (Python 3.12 or newer):

```bash
pip install -r requirements.txt
export DATABASE_URL=postgresql://user:password@localhost:5432/dbname
python -m tracker run
```

## How a route gets its risk

A route takes the level of its worst problem in the next 7 days:

- **Weather** counts if the storm is in a city on the route.
- **A highway problem** counts if it is on a highway the route uses, in the right district, and
  in the direction of travel. An eastbound closure affects Vancouver to Calgary, not the way back.

## Severity rules

| | Medium | High |
|---|---|---|
| Snow in a day | 5 cm | 15 cm |
| Precipitation in a day | 25 mm | 50 mm |
| Wind gusts | 70 km/h | 90 km/h |
| Highway | incident, blocked lanes, or closed with a detour | closed, no detour |

These limits are starting points set in `tracker/config.py`, not an industry standard.

## Design choices

- **Running twice is safe.** Rows are upserted by key, so a rerun never creates duplicates.
- **One broken API does not stop the other.** Each source loads in its own transaction. A
  failure is rolled back, recorded in `pipeline_runs`, and the last good data stays.
- **Finished events are kept.** An event that leaves the feed is marked inactive instead of
  deleted, so the history can be analysed later.
- **Transform has no network or database code**, so its rules are easy to test.

## Tests

```bash
pip install -r requirements-dev.txt
export TEST_DATABASE_URL=postgresql://user:password@localhost:5432/dbname
pytest
```

The tests use shortened real API answers and a real PostgreSQL database.

## Limitations

- The routes are examples chosen for this project, not a real company's network.
- Weather is checked in the cities on a route, not on the road between them.
- Roads are matched by highway and district, so a problem on another stretch of the same
  highway in that district can also count.
- Road events cover British Columbia only. Ontario's 511 feed needs an API key.
- The daily GitHub report starts with an empty database each time. History builds up only
  when you run the Docker version.

## Data

Weather by [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Road events by
[DriveBC](https://www.drivebc.ca/) (Open Government Licence - British Columbia).
