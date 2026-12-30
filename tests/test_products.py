import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from weather_common import client, products

START = datetime(2026, 12, 29)


def fake_api(url, timeout):
    """Udaje API: każda zmienna rośnie o 1 na godzinę."""
    query = client.urllib.parse.parse_qs(client.urllib.parse.urlparse(url).query)
    count = len(query["latitude"][0].split(","))
    times = [(START + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(192)]
    hourly = {"time": times, **{k: list(range(192)) for k in query["hourly"][0].split(",")}}
    return [{"hourly": hourly} for _ in range(count)]


def test_grid_layout(monkeypatch):
    monkeypatch.setattr(client, "_get_json", fake_api)
    grid = products.build_grid("t")
    points = len(grid["latitudes"]) * len(grid["longitudes"])
    for name in products.GRID_HOURLY + products.GRID_DERIVED:
        assert len(grid["fields"][name]) == points
        assert all(len(row) == len(grid["times"]) for row in grid["fields"][name])
    assert grid["fields"]["temperature_2m_delta_24h"][0][30] == 24


def test_cities_contract(monkeypatch):
    monkeypatch.setattr(client, "_get_json", fake_api)
    data = products.build_cities("t")
    assert len(data["voivodeships"]) == 16
    hour = data["voivodeships"]["Mazowieckie"]["hourly"][30]
    assert {"time_of_day", "pressure_trend_12h", "moon_phase_category", *products.CITY_HOURLY} <= hour.keys()


def test_incomplete_answer_stops_everything(monkeypatch):
    def broken(url, timeout):
        payload = fake_api(url, timeout)
        payload[-1]["hourly"] = {**payload[-1]["hourly"], "weather_code": None}
        return payload

    monkeypatch.setattr(client, "_get_json", broken)
    with pytest.raises(RuntimeError, match="weather_code"):
        products.build_grid("t")
