from pathlib import Path
import csv
import glob
import gzip
import json
import math
import warnings
from datetime import datetime, timedelta

from pymetdecoder import DecodeWarning, synop

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "context" / "weather_stations_observed.csv"
SYNOP = ROOT / "data" / "raw" / "synop"
BANGKOK = timedelta(hours=7)
FIELDS = ["station", "name", "lat", "lon", "datetime", "utc", "in_cctv_hours", "temp_c", "dewpoint_c", "humidity_pct",
          "wind_dir_deg", "wind_ms", "pressure_msl_hpa", "visibility_km", "cloud_okta", "weather_code", "weather_table",
          "weather_text", "raining_now", "rain_mm", "rain_period_h", "rain_1h_mm", "rain_24h_mm", "raw_synop"]

warnings.simplefilter("ignore", DecodeWarning)


def station_info():
    stations = json.load(gzip.open(SYNOP / "stations.json.gz"))
    return {s["id"]: s for s in stations}


def weather_text(code, table):
    if code is None:
        return ""
    ranges = MANNED if table == "4677" else AUTOMATIC
    return next(text for low, high, text in ranges if low <= code <= high)


MANNED = [(0, 3, "no weather"), (4, 9, "haze/smoke/dust"), (10, 12, "mist"), (13, 13, "lightning"),
          (14, 16, "rain in sight"), (17, 17, "thunder, no rain"), (18, 19, "squall"), (20, 20, "drizzle last hour"),
          (21, 21, "rain last hour"), (22, 24, "precip last hour"), (25, 25, "showers last hour"),
          (26, 28, "precip/fog last hour"), (29, 29, "thunderstorm last hour"), (30, 49, "fog"),
          (50, 59, "drizzle"), (60, 61, "light rain"), (62, 63, "moderate rain"), (64, 65, "heavy rain"),
          (66, 79, "rain/ice"), (80, 80, "light rain shower"), (81, 81, "moderate/heavy rain shower"),
          (82, 82, "violent rain shower"), (83, 90, "showers"), (91, 94, "rain after thunderstorm"),
          (95, 95, "thunderstorm with rain"), (96, 99, "heavy thunderstorm")]
AUTOMATIC = [(0, 3, "no weather"), (4, 9, "haze/smoke/dust"), (10, 19, "mist/other"), (20, 26, "precip last hour"),
             (27, 39, "dust/fog"), (40, 48, "precipitation"), (49, 58, "drizzle"), (59, 60, "rain"),
             (61, 61, "light rain"), (62, 62, "moderate rain"), (63, 63, "heavy rain"), (64, 79, "rain/ice"),
             (80, 80, "showers"), (81, 81, "light rain shower"), (82, 82, "moderate rain shower"),
             (83, 84, "heavy rain shower"), (85, 89, "showers"), (90, 90, "thunderstorm"),
             (91, 92, "thunderstorm, light/moderate"), (93, 99, "heavy thunderstorm")]


def value(report, *path):
    for key in path:
        if report is None:
            return None
        report = report.get(key)
    return report


def humidity(temp, dew):
    if temp is None or dew is None:
        return None
    vapor = lambda t: math.exp(17.625 * t / (243.04 + t))
    return round(100 * vapor(dew) / vapor(temp), 1)


def wind_ms(report):
    speed = value(report, "surface_wind", "speed")
    if speed is None or speed.get("value") is None:
        return None
    return round(speed["value"] * (0.5144 if speed["unit"] == "KT" else 1), 1)


def rain(report):
    for key in ("precipitation_s3", "precipitation_s1"):
        amount = value(report, key, "amount", "value")
        if amount is not None:
            return amount, value(report, key, "time_before_obs", "value")
    return None, None


def raining_now(code, table, rain_mm, period):
    if code is not None:
        return int(code >= (50 if table == "4677" else 40))
    if period == 1 and rain_mm is not None:
        return int(rain_mm > 0)
    return None


def to_row(raw_line, report, info):
    utc = datetime(*map(int, raw_line.split(",")[1:6]))
    local = utc + BANGKOK
    weather = report.get("present_weather")
    code, table = (weather["value"], weather["_table"]) if weather else (None, None)
    temp, dew = value(report, "air_temperature", "value"), value(report, "dewpoint_temperature", "value")
    rain_mm, period = rain(report)
    visibility = value(report, "visibility", "value")
    return {"station": info["id"], "name": info["name"]["en"], "lat": info["location"]["latitude"],
            "lon": info["location"]["longitude"], "datetime": local.strftime("%Y-%m-%d %H:%M"),
            "utc": utc.strftime("%Y-%m-%d %H:%M"), "in_cctv_hours": int(6 <= local.hour <= 21),
            "temp_c": temp, "dewpoint_c": dew, "humidity_pct": humidity(temp, dew),
            "wind_dir_deg": value(report, "surface_wind", "direction", "value"), "wind_ms": wind_ms(report),
            "pressure_msl_hpa": value(report, "sea_level_pressure", "value"),
            "visibility_km": visibility / 1000 if visibility is not None else None,
            "cloud_okta": value(report, "cloud_cover", "value"), "weather_code": code, "weather_table": table,
            "weather_text": weather_text(code, table), "rain_mm": rain_mm, "rain_period_h": period,
            "rain_1h_mm": rain_mm if period == 1 else None,
            "rain_24h_mm": value(report, "precipitation_24h", "amount", "value"),
            "raining_now": raining_now(code, table, rain_mm, period), "raw_synop": raw_line.split(",", 6)[6]}


def in_window(row):
    return "2026-08-25 00:00" <= row["datetime"] <= "2026-08-31 23:59"


def decode_file(path, stations, skipped):
    rows = []
    for line in open(path, encoding="utf-8").read().splitlines():
        message = line.split(",", 6)[6]
        if "NIL" in message:
            skipped.append(line)
            continue
        report = synop.SYNOP().decode(message)
        rows.append(to_row(line, report, stations[report["station_id"]["value"]]))
    return [r for r in rows if in_window(r)]


def main():
    stations, skipped, rows = station_info(), [], []
    for path in sorted(SYNOP.glob("synop_*.txt")):
        rows += decode_file(path, stations, skipped)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["station"], r["datetime"])))
    print(len(rows), "rows written,", len(skipped), "NIL (missing) reports skipped")


main()
