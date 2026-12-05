from pathlib import Path
import csv
import io
import json
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "context"
START, END = "2026-08-25", "2026-08-31"
LATS = [round(13.5 + 0.1 * i, 2) for i in range(7)]
LONS = [round(100.2 + 0.1 * i, 2) for i in range(8)]
WEATHER_VARS = ["temperature_2m", "relative_humidity_2m", "precipitation", "rain", "weather_code",
                "cloud_cover", "wind_speed_10m", "wind_gusts_10m", "visibility"]
AIR_VARS = ["pm2_5", "pm10"]
AIRPORTS = {"VTBD": "Don Mueang Airport", "VTBS": "Suvarnabhumi Airport"}
WMO = {0: "clear", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "rime fog",
       51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
       80: "light showers", 81: "showers", 82: "violent showers", 95: "thunderstorm",
       96: "thunderstorm with hail", 99: "thunderstorm with heavy hail"}
AGENT = {"User-Agent": "research-script/1.0"}


def get(url, params):
    full = url + "?" + urllib.parse.urlencode(params, doseq=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(full, headers=AGENT), timeout=180) as response:
            return response.read().decode("utf-8")
    except Exception as error:
        raise RuntimeError(f"request failed: {full[:200]} -> {type(error).__name__}: {error}") from error


def grid_points():
    return [(lat, lon) for lat in LATS for lon in LONS]


def open_meteo(url, variables):
    points = grid_points()
    params = {"latitude": ",".join(str(p[0]) for p in points), "longitude": ",".join(str(p[1]) for p in points),
              "start_date": START, "end_date": END, "hourly": ",".join(variables), "timezone": "Asia/Bangkok"}
    answer = json.loads(get(url, params))
    if not isinstance(answer, list) or len(answer) != len(points):
        raise RuntimeError(f"{url} returned {type(answer).__name__} with {len(answer)} items for {len(points)} points: {str(answer)[:300]}")
    return dict(zip(points, answer))


def grid_rows():
    weather = open_meteo("https://historical-forecast-api.open-meteo.com/v1/forecast", WEATHER_VARS)
    air = open_meteo("https://air-quality-api.open-meteo.com/v1/air-quality", AIR_VARS)
    for point in grid_points():
        hours, pollution = weather[point]["hourly"], air[point]["hourly"]
        if hours["time"] != pollution["time"]:
            raise RuntimeError(f"weather and air hours differ at {point}")
        for i, time in enumerate(hours["time"]):
            yield grid_row(point, time, {v: hours[v][i] for v in WEATHER_VARS}, {v: pollution[v][i] for v in AIR_VARS})


def grid_row(point, time, weather, air):
    hour = int(time[11:13])
    code = weather["weather_code"]
    return {"grid_lat": point[0], "grid_lon": point[1], "datetime": time.replace("T", " "),
            "in_cctv_hours": int(6 <= hour <= 21), **weather,
            "weather_text": WMO.get(code, "") if code is not None else "", **air}


def airport_rows():
    params = {"station": list(AIRPORTS), "data": ["tmpc", "relh", "sknt", "vsby", "wxcodes", "skyc1", "skyl1"],
              "year1": 2026, "month1": 8, "day1": 25, "year2": 2026, "month2": 9, "day2": 1,
              "tz": "Asia/Bangkok", "format": "onlycomma", "latlon": "yes", "missing": "empty", "trace": "empty"}
    for row in csv.DictReader(io.StringIO(get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params))):
        codes = row["wxcodes"]
        yield {"station": row["station"], "name": AIRPORTS[row["station"]], "lat": row["lat"], "lon": row["lon"],
               "datetime": row["valid"], "in_cctv_hours": int(6 <= int(row["valid"][11:13]) <= 21),
               "temp_c": row["tmpc"], "humidity_pct": row["relh"], "wind_knots": row["sknt"],
               "visibility_km": round(float(row["vsby"]) * 1.609, 1) if row["vsby"] else "",
               "weather_codes": codes, "raining": int("RA" in codes or "DZ" in codes or "SH" in codes),
               "thunder": int("TS" in codes), "cloud_low": row["skyc1"], "cloud_base_ft": row["skyl1"]}


def write(name, rows):
    rows = list(rows)
    if not rows:
        raise RuntimeError(f"no rows for {name}")
    with open(f"{OUT}/{name}", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def main():
    write("weather_grid_hourly.csv", grid_rows())
    write("weather_airports_observed.csv", airport_rows())


main()
