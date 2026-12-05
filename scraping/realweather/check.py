from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CONTEXT = ROOT / "data" / "context"
SAME_AIRPORT = {"48456": "VTBD", "48429": "VTBS"}


def load():
    stations = pd.read_csv(f"{CONTEXT}/weather_stations_observed.csv", dtype={"station": str})
    airports = pd.read_csv(f"{CONTEXT}/weather_airports_observed.csv")
    grid = pd.read_csv(f"{CONTEXT}/weather_grid_hourly.csv")
    return stations, airports, grid


def check_coverage(stations):
    print("== coverage per station (rows, first, last, hours with 1h rain value)")
    for station, rows in stations.groupby("station"):
        print(station, rows["name"].iloc[0][:30], len(rows), rows["datetime"].min(), rows["datetime"].max(), rows["rain_1h_mm"].notna().sum())


def check_same_airport(stations, airports):
    print("== same airport, same hour: SYNOP vs METAR temperature")
    for station, icao in SAME_AIRPORT.items():
        a = stations[stations["station"] == station][["datetime", "temp_c"]]
        b = airports[airports["station"] == icao][["datetime", "temp_c"]]
        both = a.merge(b, on="datetime", suffixes=("_synop", "_metar"))
        diff = (both["temp_c_synop"] - both["temp_c_metar"]).abs()
        print(station, icao, "pairs", len(both), "mean |diff| C", round(diff.mean(), 2), "max", diff.max())


def check_daily_peak(stations, grid):
    print("== hour of max temperature (local) should be ~13-16")
    print("stations", stations.groupby(stations["datetime"].str[11:13])["temp_c"].mean().idxmax())
    print("grid    ", grid.groupby(grid["datetime"].str[11:13])["temperature_2m"].mean().idxmax())


def daily_rain_from_hours(stations):
    hourly = stations[stations["rain_1h_mm"].notna()].copy()
    hourly["day"] = hourly["datetime"].str[:10]
    return hourly.pivot_table(index="day", columns="station", values="rain_1h_mm", aggfunc="sum").round(1)


def nearest_grid(grid, lat, lon):
    points = grid[["grid_lat", "grid_lon"]].drop_duplicates()
    best = ((points["grid_lat"] - lat) ** 2 + (points["grid_lon"] - lon) ** 2).idxmin()
    return grid[(grid["grid_lat"] == points.loc[best, "grid_lat"]) & (grid["grid_lon"] == points.loc[best, "grid_lon"])]


def check_rain_vs_model(stations, grid):
    print("== daily rain mm: station gauge (sum of 1h) vs Open-Meteo model at nearest grid point")
    gauge = daily_rain_from_hours(stations)
    for station in gauge.columns:
        info = stations[stations["station"] == station].iloc[0]
        model = nearest_grid(grid, info["lat"], info["lon"]).assign(day=lambda g: g["datetime"].str[:10]).groupby("day")["precipitation"].sum().round(1)
        print(station, info["name"][:25])
        print(pd.DataFrame({"gauge": gauge[station], "model": model}).T.to_string())


def check_rain_hours_agree(stations, grid):
    print("== rainy hours (>=0.5 mm): does the model catch the same hours?")
    for station, rows in stations[stations["rain_1h_mm"].notna()].groupby("station"):
        model = nearest_grid(grid, rows["lat"].iloc[0], rows["lon"].iloc[0])[["datetime", "precipitation"]]
        both = rows[["datetime", "rain_1h_mm"]].merge(model, on="datetime")
        wet_gauge, wet_model = both["rain_1h_mm"] >= 0.5, both["precipitation"] >= 0.5
        print(station, "gauge wet hours", int(wet_gauge.sum()), "model wet hours", int(wet_model.sum()), "both", int((wet_gauge & wet_model).sum()))


def check_metar_rain_vs_gauge(stations, airports):
    print("== METAR 'raining' hours vs nearest hourly gauge (48453 Bangna for VTBS, 48455 for VTBD)")
    for icao, station in (("VTBS", "48453"), ("VTBD", "48455")):
        a = airports[airports["station"] == icao][["datetime", "raining"]]
        b = stations[stations["station"] == station][["datetime", "rain_1h_mm"]].dropna()
        both = a.merge(b, on="datetime")
        print(icao, station, "metar rain hours", int(both["raining"].sum()), "gauge wet hours", int((both["rain_1h_mm"] > 0).sum()),
              "both", int(((both["raining"] == 1) & (both["rain_1h_mm"] > 0)).sum()))


def check_24h_totals(stations):
    print("== physical limits")
    print("temp range", stations["temp_c"].min(), stations["temp_c"].max(), "| humidity", stations["humidity_pct"].min(), stations["humidity_pct"].max(),
          "| wind max m/s", stations["wind_ms"].max(), "| 1h rain max", stations["rain_1h_mm"].max(), "| pressure", stations["pressure_msl_hpa"].min(), stations["pressure_msl_hpa"].max())


def main():
    stations, airports, grid = load()
    check_coverage(stations)
    check_same_airport(stations, airports)
    check_daily_peak(stations, grid)
    check_24h_totals(stations)
    check_rain_vs_model(stations, grid)
    check_rain_hours_agree(stations, grid)
    check_metar_rain_vs_gauge(stations, airports)


main()
