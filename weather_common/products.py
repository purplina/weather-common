"""Dwa pliki wynikowe. Ich format jest kontraktem z serwisami (patrz README)."""

from __future__ import annotations

from typing import Any

from .client import TIMEZONE, fetch_points
from .enrich import build_rows, enrich_hourly
from .regions import VOIVODESHIP_CAPITALS

FORECAST_DAYS = 7

CITY_HOURLY = [
    "temperature_2m",
    "relative_humidity_2m",
    "cloud_cover",
    "precipitation_probability",
    "precipitation",
    "pressure_msl",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
    "weather_code",
]
CITY_DAILY = ["sunrise", "sunset", "moon_phase", "moonrise", "moonset"]

# Siatka obejmuje Polskę z zapasem; oczko ma ok. 55 x 50 km.
GRID_LATITUDES = [49.0 + 0.5 * i for i in range(13)]
GRID_LONGITUDES = [14.0 + 0.75 * i for i in range(15)]
GRID_HOURLY = [
    "temperature_2m",
    "apparent_temperature",
    "dew_point_2m",
    "pressure_msl",
    "wind_speed_10m",
    "weather_code",
]
GRID_DERIVED = ["pressure_trend_12h", "temperature_2m_delta_24h"]


def build_cities(fetched_at: str) -> dict[str, Any]:
    """weather.json: 16 stolic województw, wiersz na godzinę."""
    names = sorted(VOIVODESHIP_CAPITALS)
    capitals = [VOIVODESHIP_CAPITALS[name] for name in names]
    payloads = fetch_points(
        [(c["latitude"], c["longitude"]) for c in capitals],
        hourly=CITY_HOURLY,
        daily=CITY_DAILY,
        forecast_days=FORECAST_DAYS,
    )
    return {
        "fetched_at": fetched_at,
        "timezone": TIMEZONE,
        "forecast_days": FORECAST_DAYS,
        "variables": CITY_HOURLY,
        "voivodeships": {
            name: {"voivodeship": name, **capital, "hourly": build_rows(payload, CITY_HOURLY)}
            for name, capital, payload in zip(names, capitals, payloads)
        },
    }


def build_grid(fetched_at: str) -> dict[str, Any]:
    """grid.json: równomierna siatka do rysowania map, kolumna na pole.

    fields[pole][punkt][godzina]; punkt = indeks_szerokości * liczba_długości
    + indeks_długości, szerokości rosną z południa na północ.
    """
    points = [(lat, lon) for lat in GRID_LATITUDES for lon in GRID_LONGITUDES]
    payloads = fetch_points(points, hourly=GRID_HOURLY, forecast_days=FORECAST_DAYS)
    times = payloads[0]["hourly"]["time"]

    names = GRID_HOURLY + GRID_DERIVED
    fields: dict[str, list[list[float | None]]] = {name: [] for name in names}
    for payload in payloads:
        hourly = payload["hourly"]
        if hourly["time"] != times:
            raise RuntimeError("Punkty siatki mają różne osie czasu")
        rows = [
            {"time": time, **{name: hourly[name][i] for name in GRID_HOURLY}}
            for i, time in enumerate(times)
        ]
        enrich_hourly(rows)
        for name in names:
            fields[name].append([row[name] for row in rows])

    return {
        "fetched_at": fetched_at,
        "timezone": TIMEZONE,
        "latitudes": GRID_LATITUDES,
        "longitudes": GRID_LONGITUDES,
        "times": times,
        "fields": fields,
    }
