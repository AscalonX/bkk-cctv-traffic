from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CONTEXT = ROOT / "data" / "context"


def station_hours():
    stations = pd.read_csv(f"{CONTEXT}/weather_stations_observed.csv", dtype={"station": str})
    known = stations[stations["raining_now"].notna()]
    return known.groupby("datetime").agg(
        stations_reporting=("station", "count"),
        stations_raining=("raining_now", "sum"),
        raining_station_ids=("station", lambda s: " ".join(s[known.loc[s.index, "raining_now"] == 1])),
        max_rain_1h_mm=("rain_1h_mm", "max"))


def airport_hours():
    airports = pd.read_csv(f"{CONTEXT}/weather_airports_observed.csv")
    airports["hour"] = airports["datetime"].str[:13] + ":00"
    wide = airports.pivot_table(index="hour", columns="station", values="raining", aggfunc="max")
    return wide.rename(columns=lambda c: f"metar_{c}_raining")


def main():
    hours = pd.DataFrame(index=pd.date_range("2026-08-25 00:00", "2026-08-31 23:00", freq="h").strftime("%Y-%m-%d %H:%M"))
    table = hours.join(station_hours()).join(airport_hours())
    table["stations_reporting"] = table["stations_reporting"].fillna(0).astype(int)
    table["stations_raining"] = table["stations_raining"].fillna(0).astype(int)
    metar = table.filter(like="metar_").fillna(0).astype(int)
    table[metar.columns] = metar
    table["rain_sources"] = table["stations_raining"] + metar.sum(axis=1)
    table["any_rain_observed"] = (table["rain_sources"] > 0).astype(int)
    table.insert(0, "in_cctv_hours", [int(6 <= int(h[11:13]) <= 21) for h in table.index])
    table.index.name = "datetime"
    table.to_csv(f"{CONTEXT}/rain_observed_hourly.csv")
    print(len(table), "hours,", int(table["any_rain_observed"].sum()), "with rain seen somewhere")
    print(table[table["any_rain_observed"] == 1].drop(columns=["raining_station_ids"]).to_string())


main()
