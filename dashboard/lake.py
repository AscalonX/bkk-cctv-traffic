from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT.parent / "data" / "lake" / "catalog.sqlite"
CONTEXT = ROOT.parent / "data" / "context"
CAMERA_IMAGES = ROOT / "assets" / "cameras"


def lake_version():
    if not CATALOG.exists():
        raise FileNotFoundError(f"DuckLake catalog missing at {CATALOG}; run ./run_all.sh (or lake/build.py) first")
    return CATALOG.stat().st_mtime_ns


@st.cache_resource(max_entries=1)
def connection(version):
    con = duckdb.connect()
    con.sql("INSTALL ducklake; INSTALL sqlite; LOAD ducklake")
    con.sql(f"ATTACH 'ducklake:sqlite:{CATALOG}' AS lake (READ_ONLY)")
    return con


@st.cache_data
def cached_query(sql, version):
    return connection(version).cursor().execute(sql).df()


def query(sql):
    return cached_query(sql, lake_version())


def table(name):
    return query(f"SELECT * FROM lake.{name}")


def camera_summary():
    return table("gold.camera_summary").sort_values("avg_vehicles", ascending=False)


def camera_hour():
    return table("gold.camera_hour")


def hour_profile():
    return table("gold.hour_profile")


def cleaning():
    return table("gold.cleaning_summary")


def insight(name):
    return table(f"insights.{name}")


def rain():
    return table("silver.rain")


@st.cache_data
def places(name):
    located = pd.read_csv(CONTEXT / name, keep_default_na=False)
    located = located[(located["lat"] != "") & (located["lon"] != "")].copy()
    located[["lat", "lon"]] = located[["lat", "lon"]].astype(float)
    return located


def lake_tables():
    names = query("""
        SELECT schema_name, table_name FROM duckdb_tables()
        WHERE database_name = 'lake'
        ORDER BY list_position(['bronze', 'silver', 'gold', 'insights'], schema_name), table_name""")
    names["rows"] = [query(f"SELECT count(*) AS n FROM lake.{s}.{t}")["n"].iloc[0] for s, t in zip(names["schema_name"], names["table_name"])]
    return names.rename(columns={"schema_name": "layer", "table_name": "table"})


def camera_image(camera):
    path = CAMERA_IMAGES / f"{camera}.jpg"
    if not path.exists():
        raise FileNotFoundError(f"dashboard: sample frame for camera {camera} missing at {path}")
    return path
