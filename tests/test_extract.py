from unittest.mock import Mock

import pytest

from tracker import extract


def session_returning(*payloads):
    session = Mock()
    session.get.side_effect = [Mock(json=Mock(return_value=p)) for p in payloads]
    return session


def test_roads_reads_every_page_and_never_asks_past_the_end(monkeypatch):
    monkeypatch.setattr(extract, "PAGE_SIZE", 2)
    session = session_returning({"events": [{"id": "a"}, {"id": "b"}]}, {"events": [{"id": "c"}]})
    assert [e["id"] for e in extract.fetch_roads(session)] == ["a", "b", "c"]
    offsets = [call.kwargs["params"]["offset"] for call in session.get.call_args_list]
    assert offsets == [0, 2]


def test_roads_stops_if_pages_never_end(monkeypatch):
    monkeypatch.setattr(extract, "PAGE_SIZE", 1)
    monkeypatch.setattr(extract, "MAX_PAGES", 3)
    with pytest.raises(ValueError):
        extract.fetch_roads(session_returning(*[{"events": [{"id": "same"}]}] * 3))


def test_weather_returns_one_forecast_per_hub(forecasts):
    assert extract.fetch_weather(session_returning(forecasts)) == forecasts


def test_weather_rejects_incomplete_answer(forecasts):
    with pytest.raises(ValueError):
        extract.fetch_weather(session_returning(forecasts[:3]))
