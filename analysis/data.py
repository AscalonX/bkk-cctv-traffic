from functools import cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
INPUTS = ROOT / "inputs"
OUTPUTS = ROOT / "outputs"
CATALOG = ROOT.parent / "data" / "lake" / "catalog.sqlite"
SIDES = ("incoming", "outgoing")
CONTINUOUS = ["km_from_center", "schools_500m", "offices_500m", "malls_clean_1000m", "rail_1000m",
              "lanes_total", "bus_stops_500m", "signals_500m"]
BINARY = ["junction", "arterial"]
PLACE = CONTINUOUS + BINARY


def read_panel(name):
    return pd.read_csv(INPUTS / name, dtype={"camera": str}, parse_dates=["hour_start"])


def lake(read_only=True):
    if not CATALOG.exists():
        raise FileNotFoundError(f"DuckLake catalog missing at {CATALOG}; run lake/build.py first")
    con = duckdb.connect()
    con.sql("INSTALL ducklake; INSTALL sqlite; LOAD ducklake")
    con.sql(f"ATTACH 'ducklake:sqlite:{CATALOG}' AS lake" + (" (READ_ONLY)" if read_only else ""))
    return con


@cache
def cached_lake_table(name):
    return lake().execute(f"SELECT * FROM lake.{name}").df()


def lake_table(name):
    return cached_lake_table(name).copy()


def write_insights(tables):
    con = lake(read_only=False)
    for name, table in tables.items():
        con.register("frame", table)
        con.sql(f"CREATE OR REPLACE TABLE lake.insights.{name} AS SELECT * FROM frame")
        con.unregister("frame")


def features():
    return lake_table("silver.camera_features")


def capacities():
    return lake_table("silver.capacity")


def with_occupancy(data, capacity_scale=None):
    data = data.drop(columns=[f"{s}_occupancy" for s in SIDES], errors="ignore")
    caps = capacities()
    if capacity_scale is not None:
        caps = caps.merge(capacity_scale, on="camera")
        for side in SIDES:
            caps[f"{side}_capacity"] = caps[f"{side}_capacity"] * caps[f"{side}_scale"]
    data = data.merge(caps[["camera", *[f"{s}_capacity" for s in SIDES]]], on="camera", how="left")
    for side in SIDES:
        data[f"{side}_occupancy"] = data[f"{side}_car_units"] / data[f"{side}_capacity"]
    return data


def standardize(data):
    cams = data.groupby("camera")[CONTINUOUS].first()
    for column in CONTINUOUS:
        data[f"{column}_raw"] = data[column]
        data[column] = (data[column] - cams[column].mean()) / cams[column].std()
    return data


def final_panel():
    data = lake_table("gold.camera_hour").drop(columns=["malls_1000m"])
    data = data.merge(features(), on="camera", how="left")
    data = data.dropna(subset=["rain_prev", "junction", "lanes_total"]).reset_index(drop=True)
    if (data["vehicles"] <= 0).any():
        raise ValueError("vehicles has zero hours; log(vehicles) would be undefined")
    data["log_vehicles"] = np.log(data["vehicles"])
    return standardize(with_occupancy(data))


def indexed(data):
    return data.set_index(["camera", "hour_start"])
