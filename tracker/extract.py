"""Extract: download raw data from the public APIs."""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from tracker.config import HUBS, WEATHER_LIMITS

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
ROADS_URL = "https://api.open511.gov.bc.ca/events"
TIMEOUT = 30
PAGE_SIZE = 500  # the most the road API allows
MAX_PAGES = 20


def make_session() -> requests.Session:
    """A session that retries busy or broken servers, waiting longer each time."""
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "supply-chain-disruption-tracker"
    return session


def fetch_weather(session) -> list[dict]:
    """Return one 7-day forecast per hub, in the same order as HUBS."""
    response = session.get(
        WEATHER_URL,
        params={
            "latitude": ",".join(str(lat) for lat, _ in HUBS.values()),
            "longitude": ",".join(str(lon) for _, lon in HUBS.values()),
            "daily": ",".join(WEATHER_LIMITS),
            "timezone": "auto",
            "forecast_days": 7,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    forecasts = response.json()
    if not isinstance(forecasts, list) or len(forecasts) != len(HUBS):
        raise ValueError("Weather API did not return one forecast per hub")
    return forecasts


def fetch_roads(session) -> list[dict]:
    """Return every active major road event in British Columbia, page by page."""
    events = {}
    for page in range(MAX_PAGES):
        response = session.get(
            ROADS_URL,
            params={
                "format": "json",
                "status": "ACTIVE",
                "severity": "MAJOR",
                "limit": PAGE_SIZE,
                "offset": page * PAGE_SIZE,
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        batch = response.json()["events"]
        events.update({event["id"]: event for event in batch})
        # Stop at a short page: this API returns an error if asked for a page past the end
        if len(batch) < PAGE_SIZE:
            return list(events.values())
    raise ValueError(f"Road API returned more than {MAX_PAGES} pages")
