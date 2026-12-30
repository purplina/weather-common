"""Klient Open-Meteo. Jedyne miejsce, które zna dostawcę danych."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEZONE = "Europe/Warsaw"
BATCH_SIZE = 50
MAX_ATTEMPTS = 4
RETRY_DELAY_SECONDS = 5.0


def _get_json(url: str, timeout: float) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": "weather-common/1.0"})
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            if attempt == MAX_ATTEMPTS:
                raise RuntimeError(f"Open-Meteo niedostępne: {exc}") from exc
            time.sleep(RETRY_DELAY_SECONDS * attempt)


def fetch_points(
    points: list[tuple[float, float]],
    *,
    hourly: list[str],
    daily: list[str] | None = None,
    forecast_days: int = 7,
    past_days: int = 1,
    timeout: float = 60.0,
) -> list[dict[str, Any]]:
    """Prognoza dla listy punktów (szerokość, długość), w tej samej kolejności."""
    results: list[dict[str, Any]] = []
    for start in range(0, len(points), BATCH_SIZE):
        batch = points[start : start + BATCH_SIZE]
        params: dict[str, Any] = {
            "latitude": ",".join(str(lat) for lat, _ in batch),
            "longitude": ",".join(str(lon) for _, lon in batch),
            "hourly": ",".join(hourly),
            "timezone": TIMEZONE,
            "forecast_days": forecast_days,
            "past_days": past_days,
        }
        if daily:
            params["daily"] = ",".join(daily)
        payload = _get_json(f"{FORECAST_URL}?{urllib.parse.urlencode(params)}", timeout)
        payload = payload if isinstance(payload, list) else [payload]

        expected_hours = (forecast_days + past_days) * 24
        if len(payload) != len(batch):
            raise RuntimeError(f"Open-Meteo zwróciło {len(payload)} z {len(batch)} punktów")
        for point, item in zip(batch, payload):
            data = item.get("hourly", {})
            for name in ["time", *hourly]:
                if len(data.get(name) or []) != expected_hours:
                    raise RuntimeError(f"Niepełne dane {name} dla {point}")
        results.extend(payload)
    return results
