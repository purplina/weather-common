"""Pola wyliczane z surowej prognozy: astronomia, zmiany ciśnienia i temperatury."""

from __future__ import annotations

from datetime import datetime
from typing import Any

CARDINAL_PHASES = (
    (0.0, "new_moon"),
    (0.25, "first_quarter"),
    (0.5, "full_moon"),
    (0.75, "last_quarter"),
)

TIME_OF_DAY_RANGES = {
    "poranek": (4, 7),              # 4:00-6:59
    "przedpołudnie": (7, 11),       # 7:00-10:59
    "południe": (11, 15),           # 11:00-14:59
    "popołudnie": (15, 19),         # 15:00-18:59
    "wieczór": (19, 23),            # 19:00-22:59 (zmierzch dołączony)
    "noc": (23, 4),                 # 23:00-3:59 (wraps to next day)
}


def get_time_of_day(hour: int) -> str:
    """Określa porę dnia na podstawie godziny (0-23)."""
    for period, (start, end) in TIME_OF_DAY_RANGES.items():
        if start <= end:
            if start <= hour < end:
                return period
        else:  # wraps around midnight (noc)
            if hour >= start or hour < end:
                return period
    return "noc"

SYNODIC_MONTH_DAYS = 29.530588853

_HALF_DAY_PHASE = 0.5 / SYNODIC_MONTH_DAYS


def classify_moon_phase(moon_phase: float) -> str:
    """Klasyfikuje ułamkową fazę księżyca (0-1, 0=nów, 0.25=I kwadra,
    0.5=pełnia, 0.75=ostatnia kwadra) na jedną z 8 nazwanych faz — patrz
    komentarz przy CARDINAL_PHASES o tym, dlaczego kwadry są wąskie, a
    sierp/garb szerokie, nie odwrotnie."""
    phase = moon_phase % 1.0
    for target, label in CARDINAL_PHASES:
        distance = abs(phase - target)
        distance = min(distance, 1.0 - distance)  # cykliczny dystans (zawijanie 0/1)
        if distance <= _HALF_DAY_PHASE:
            return label
    if phase < 0.25:
        return "waxing_crescent"
    if phase < 0.5:
        return "waxing_gibbous"
    if phase < 0.75:
        return "waning_gibbous"
    return "waning_crescent"


def _build_daily_astro_lookup(daily: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Buduje słownik data -> {sunrise, sunset, moon_phase, moonrise, moonset} z bloku 'daily'."""
    if not daily or "time" not in daily:
        return {}

    days = daily["time"]
    sunrises = daily.get("sunrise", [])
    sunsets = daily.get("sunset", [])
    moon_phases = daily.get("moon_phase", [])
    moonrises = daily.get("moonrise", [])
    moonsets = daily.get("moonset", [])

    lookup: dict[str, dict[str, Any]] = {}
    for index, day in enumerate(days):
        lookup[day] = {
            "sunrise": sunrises[index] if index < len(sunrises) else None,
            "sunset": sunsets[index] if index < len(sunsets) else None,
            "moon_phase": moon_phases[index] if index < len(moon_phases) else None,
            "moonrise": moonrises[index] if index < len(moonrises) else None,
            "moonset": moonsets[index] if index < len(moonsets) else None,
        }
    return lookup


def _collect_daily_datetimes(
    daily_astro: dict[str, dict[str, Any]], key: str
) -> list[datetime]:
    """Zbiera i sortuje wszystkie wystąpienia danego zdarzenia (np. moonrise) z całego okresu."""
    times = [
        datetime.fromisoformat(day_data[key])
        for day_data in daily_astro.values()
        if day_data.get(key)
    ]
    times.sort()
    return times


def _closest_event_minutes(dt: datetime, times: list[datetime]) -> float | None:
    """Liczy podpisaną liczbę minut do najbliższego zdarzenia (dodatnia = w przyszłości)."""
    if not times:
        return None
    closest = min(times, key=lambda t: abs((t - dt).total_seconds()))
    return round((closest - dt).total_seconds() / 60, 1)


def _astro_fields(dt: datetime, astro: dict[str, Any] | None) -> dict[str, Any]:
    """Liczy minuty do wschodu / od zachodu słońca i kategorię fazy księżyca."""
    fields: dict[str, Any] = {
        "sunrise": None,
        "sunset": None,
        "minutes_to_sunrise": None,
        "minutes_since_sunset": None,
        "moon_phase": None,
        "moon_phase_category": None,
        "moonrise": None,
        "moonset": None,
    }
    if not astro:
        return fields

    sunrise, sunset, moon_phase = astro["sunrise"], astro["sunset"], astro["moon_phase"]

    fields["sunrise"] = sunrise
    fields["sunset"] = sunset
    fields["moonrise"] = astro.get("moonrise")
    fields["moonset"] = astro.get("moonset")

    if sunrise is not None:
        sunrise_dt = datetime.fromisoformat(sunrise)
        fields["minutes_to_sunrise"] = round(
            (sunrise_dt - dt.replace(tzinfo=None)).total_seconds() / 60, 1
        )

    if sunset is not None:
        sunset_dt = datetime.fromisoformat(sunset)
        fields["minutes_since_sunset"] = round(
            (dt.replace(tzinfo=None) - sunset_dt).total_seconds() / 60, 1
        )

    if moon_phase is not None:
        fields["moon_phase"] = moon_phase
        fields["moon_phase_category"] = classify_moon_phase(moon_phase)

    return fields

TIDE_MIN_DAYS = 3


def _diurnal_pressure_profile(times: list[str], pressure: list[float | None]) -> dict[int, float]:
    """Średnie odchylenie ciśnienia od 24-godzinnej średniej kroczącej dla
    każdej godziny doby."""
    n = len(pressure)
    residuals: dict[int, list[float]] = {}
    for i in range(12, n - 12):
        window = pressure[i - 12 : i + 13]
        if any(v is None for v in window):
            continue
        mean = (sum(window[1:-1]) + 0.5 * (window[0] + window[-1])) / 24
        hour = int(times[i][11:13])
        residuals.setdefault(hour, []).append(pressure[i] - mean)
    if len(residuals) < 24 or min(len(v) for v in residuals.values()) < TIDE_MIN_DAYS:
        return {h: 0.0 for h in range(24)}
    profile = {h: sum(v) / len(v) for h, v in residuals.items()}
    offset = sum(profile.values()) / 24
    return {h: value - offset for h, value in profile.items()}


def enrich_hourly(rows: list[dict[str, Any]]) -> None:
    """Dopisuje do godzin pola liczone z sąsiednich godzin: zmiany ciśnienia
    (surowe pressure_msl_delta_* i pressure_trend_* bez rytmu dobowego),
    zmianę i średnie kroczące temperatury."""
    times = [row["time"] for row in rows]
    pressure_values = [row.get("pressure_msl") for row in rows]
    temperature_values = [row.get("temperature_2m") for row in rows]
    profile = _diurnal_pressure_profile(times, pressure_values)
    pressure_trend_values = [
        None if value is None else value - profile[int(time[11:13])]
        for time, value in zip(times, pressure_values)
    ]

    for index, row in enumerate(rows):
        for hours in (3, 6, 12, 24):
            ago = _value_n_ago(pressure_values, index, hours)
            row[f"pressure_msl_{hours}h_ago"] = ago
            row[f"pressure_msl_delta_{hours}h"] = _delta(pressure_values, index, ago)
            row[f"pressure_trend_{hours}h"] = _delta(
                pressure_trend_values, index, _value_n_ago(pressure_trend_values, index, hours)
            )

        temperature_24h_ago = _value_n_ago(temperature_values, index, 24)
        row["temperature_2m_24h_ago"] = temperature_24h_ago
        row["temperature_2m_delta_24h"] = _delta(temperature_values, index, temperature_24h_ago)

        row["temperature_2m_avg_12h"] = _avg_last_n(temperature_values, index, 12)
        row["temperature_2m_avg_24h"] = _avg_last_n(temperature_values, index, 24)


def _value_n_ago(values: list[float | None], index: int, hours: int) -> float | None:
    if index < hours or not values:
        return None
    return values[index - hours]


def _avg_last_n(values: list[float | None], index: int, hours: int) -> float | None:
    """Średnia z ostatnich `hours` godzin (łącznie z bieżącą)."""
    if not values or index < hours - 1:
        return None
    window = values[index - hours + 1 : index + 1]
    if any(value is None for value in window):
        return None
    return round(sum(window) / len(window), 2)


def _delta(values: list[float | None], index: int, value_n_ago: float | None) -> float | None:
    if not values or value_n_ago is None:
        return None
    current_value = values[index]
    if current_value is None:
        return None
    return round(current_value - value_n_ago, 2)


def build_rows(payload: dict[str, Any], variables: list[str]) -> list[dict[str, Any]]:
    """Odpowiedź API dla jednego punktu -> lista godzin z polami wyliczanymi."""
    hourly = payload["hourly"]
    daily_astro = _build_daily_astro_lookup(payload.get("daily"))
    moonrise_times = _collect_daily_datetimes(daily_astro, "moonrise")
    moonset_times = _collect_daily_datetimes(daily_astro, "moonset")

    rows: list[dict[str, Any]] = []
    for index, time_value in enumerate(hourly["time"]):
        dt = datetime.fromisoformat(time_value)
        row: dict[str, Any] = {"time": time_value, "time_of_day": get_time_of_day(dt.hour)}
        for variable in variables:
            row[variable] = hourly[variable][index]
        row.update(_astro_fields(dt, daily_astro.get(dt.date().isoformat())))
        row["minutes_from_moonrise"] = _closest_event_minutes(dt, moonrise_times)
        row["minutes_from_moonset"] = _closest_event_minutes(dt, moonset_times)
        rows.append(row)

    enrich_hourly(rows)
    return rows
