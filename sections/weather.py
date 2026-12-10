"""Weather: the day's forecast from Open-Meteo (free, no key), using the
Met Office UK model where available.

https://open-meteo.com/en/docs/ukmo-api
"""

import json
import ssl
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import urlopen

import certifi

from . import Section, para, table

API = "https://api.open-meteo.com/v1/forecast"
SSL = ssl.create_default_context(cafile=certifi.where())

DAILY = [
    "weather_code", "temperature_2m_max", "temperature_2m_min",
    "precipitation_sum", "precipitation_probability_max",
    "wind_speed_10m_max", "wind_gusts_10m_max", "sunrise", "sunset",
]
HOURLY = [
    "weather_code", "temperature_2m", "precipitation_probability",
    "precipitation", "wind_speed_10m", "wind_direction_10m",
]

# WMO weather interpretation codes.
WMO = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail",
}

COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


# --- Data: Open-Meteo --------------------------------------------------------

def fetch(cfg, day):
    query = urlencode({
        "latitude": cfg["lat"],
        "longitude": cfg["lon"],
        "models": cfg["model"],
        "timezone": "Europe/London",
        "wind_speed_unit": "mph",
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
        "daily": ",".join(DAILY),
        "hourly": ",".join(HOURLY),
    })
    with urlopen(f"{API}?{query}", timeout=20, context=SSL) as r:
        return json.load(r)


# --- Section -----------------------------------------------------------------

def _desc(code):
    return WMO.get(code, "—") if code is not None else "—"


def _compass(deg):
    return COMPASS[round(deg / 45) % 8] if deg is not None else ""


def _num(x, fmt="{:.0f}"):
    if x is None:
        return "—"
    s = fmt.format(x)
    return s[1:] if s.startswith("-") and float(s) == 0 else s   # no "-0"


def build(ctx):
    cfg = ctx.config.WEATHER
    data = fetch(cfg, ctx.date)
    d = {k: v[0] for k, v in data["daily"].items()}
    h = data["hourly"]

    sunrise = datetime.fromisoformat(d["sunrise"])
    sunset = datetime.fromisoformat(d["sunset"])
    daylight = sunset - sunrise
    hrs, mins = divmod(daylight.seconds // 60, 60)

    summary = (
        f"{_desc(d['weather_code'])}. "
        f"{_num(d['temperature_2m_min'])}–{_num(d['temperature_2m_max'])}°C. "
        f"Rain {_num(d['precipitation_probability_max'])}%, "
        f"{_num(d['precipitation_sum'], '{:.1f}')} mm. "
        f"Wind to {_num(d['wind_speed_10m_max'])} mph, "
        f"gusts {_num(d['wind_gusts_10m_max'])}."
    )
    sun = f"Sunrise {sunrise:%H:%M} · sunset {sunset:%H:%M} · {hrs}h {mins:02d}m daylight"

    hourly = []
    for i, t in enumerate(h["time"]):
        if datetime.fromisoformat(t).hour not in cfg["hours"]:
            continue
        hourly.append([
            t[11:16],
            _desc(h["weather_code"][i]),
            f"{_num(h['temperature_2m'][i])}°",
            f"{_num(h['precipitation_probability'][i])}%",
            f"{_compass(h['wind_direction_10m'][i])} {_num(h['wind_speed_10m'][i])}",
        ])

    return Section(title=f"Weather · {cfg['place']}", blocks=[
        para(summary),
        para(sun),
        table(["", "", "Temp", "Rain", "Wind mph"], hourly,
              align=["left", "left", "right", "right", "right"]),
    ])
