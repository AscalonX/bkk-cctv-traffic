from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CONTEXT = ROOT / "data" / "context"
LAKE = ROOT / "data" / "lake"
MIN_FRAMES_PER_HOUR = 2
CENTER = (13.7466, 100.5393)

BRONZE = {
    "frames": (RAW / "frames_codetr.csv", {"camera": "VARCHAR", "datetime": "VARCHAR"}),
    "frame_metrics": (RAW / "frame_metrics.csv", {"camera": "VARCHAR"}),
    "cameras": (RAW / "cctv_info.csv", {"camera_id": "VARCHAR"}),
    "camera_votes": (RAW / "camera_votes.csv", {"camera": "VARCHAR"}),
    "capacity_review": (RAW / "capacity_review.csv", {"camera": "VARCHAR"}),
    "camera_features": (RAW / "camera_features.csv", {"camera": "VARCHAR"}),
    "rain_hourly": (CONTEXT / "rain_observed_hourly.csv", {"datetime": "VARCHAR"}),
    "weather_grid": (CONTEXT / "weather_grid_hourly.csv", {"datetime": "VARCHAR"}),
    "places": (CONTEXT / "places_bangkok.csv", {"osm_id": "VARCHAR"}),
}


def meters(lat_a, lon_a, lat_b, lon_b):
    return f"sqrt(pow(({lat_b} - {lat_a}) * 111320, 2) + pow(({lon_b} - {lon_a}) * 111320 * cos(radians({lat_a})), 2))"


SILVER = {
    "cameras": """
        SELECT c.camera_id AS camera, c.location_en AS name, c.location AS code,
               c.latitude AS lat, c.longitude AS lon,
               CASE v.junction_result WHEN 'junction' THEN 1.0 WHEN 'not_junction' THEN 0.0 END AS junction,
               coalesce(v.pick_result = 'want', false) AS picked
        FROM bronze.cameras c LEFT JOIN bronze.camera_votes v ON v.camera = c.camera_id""",
    "frame_health": """
        SELECT camera, image, gray_std, saturation, diff_prev,
               CASE WHEN gray_std < 2 THEN 'blank'
                    WHEN gray_std < 6 AND saturation > 0.9 THEN 'solid_color'
                    WHEN saturation > 0.75 AND gray_std > 75 THEN 'test_pattern'
                    WHEN diff_prev < 0.5 THEN 'frozen'
                    ELSE 'ok' END AS status
        FROM bronze.frame_metrics""",
    "frames": """
        SELECT camera, image, strptime(datetime, '%Y-%m-%d %H:%M:%S') AS taken_at,
               date_trunc('hour', strptime(datetime, '%Y-%m-%d %H:%M:%S')) AS hour_start,
               vehicles, car, bus, truck, motorcycle, incoming, outgoing,
               incoming_car_units, outgoing_car_units, lanes_labeled
        FROM bronze.frames
        WHERE image IN (SELECT image FROM silver.frame_health WHERE status = 'ok')""",
    "rain": """
        SELECT strptime(datetime, '%Y-%m-%d %H:%M') AS hour_start,
               any_rain_observed AS rain,
               lag(any_rain_observed) OVER (ORDER BY strptime(datetime, '%Y-%m-%d %H:%M')) AS rain_prev,
               rain_sources, max_rain_1h_mm
        FROM bronze.rain_hourly""",
    "weather": f"""
        WITH points AS (SELECT DISTINCT grid_lat, grid_lon FROM bronze.weather_grid),
        ranked AS (
            SELECT c.camera, p.grid_lat, p.grid_lon,
                   row_number() OVER (PARTITION BY c.camera ORDER BY {meters('c.lat', 'c.lon', 'p.grid_lat', 'p.grid_lon')}) AS rank
            FROM silver.cameras c CROSS JOIN points p)
        SELECT r.camera, strptime(g.datetime, '%Y-%m-%d %H:%M') AS hour_start,
               g.temperature_2m AS temp, g.relative_humidity_2m AS humidity, g.pm2_5 AS pm25,
               g.precipitation AS model_rain_mm
        FROM ranked r JOIN bronze.weather_grid g USING (grid_lat, grid_lon)
        WHERE r.rank = 1""",
    "place_counts": f"""
        SELECT c.camera,
               count(*) FILTER (p."group" = 'school' AND {meters('c.lat', 'c.lon', 'p.lat', 'p.lon')} <= 500) AS schools_500m,
               count(*) FILTER (p."group" = 'office' AND {meters('c.lat', 'c.lon', 'p.lat', 'p.lon')} <= 500) AS offices_500m,
               count(*) FILTER (p."group" = 'mall' AND {meters('c.lat', 'c.lon', 'p.lat', 'p.lon')} <= 1000) AS malls_1000m,
               any_value({meters(CENTER[0], CENTER[1], 'c.lat', 'c.lon')}) / 1000 AS km_from_center
        FROM silver.cameras c CROSS JOIN bronze.places p
        WHERE p.lat IS NOT NULL AND p.lon IS NOT NULL
        GROUP BY c.camera""",
    "capacity": """
        SELECT camera,
               CASE WHEN coalesce(incoming_capacity_fixed, incoming_capacity_sonnet) > 0
                    THEN coalesce(incoming_capacity_fixed, incoming_capacity_sonnet) END AS incoming_capacity,
               CASE WHEN coalesce(outgoing_capacity_fixed, outgoing_capacity_sonnet) > 0
                    THEN coalesce(outgoing_capacity_fixed, outgoing_capacity_sonnet) END AS outgoing_capacity,
               confidence AS capacity_confidence
        FROM bronze.capacity_review""",
    "camera_features": """
        SELECT * RENAME (malls_1000m AS malls_clean_1000m) FROM bronze.camera_features""",
}

GOLD = {
    "cleaning_summary": """
        SELECT h.camera, count(*) AS images,
               count(*) FILTER (h.status = 'ok') AS kept,
               count(*) FILTER (h.status = 'blank') AS blank,
               count(*) FILTER (h.status = 'frozen') AS frozen,
               count(*) FILTER (h.status = 'test_pattern') AS test_pattern,
               count(*) FILTER (h.status = 'solid_color') AS solid_color,
               h.camera IN (SELECT camera FROM bronze.frames) AS analyzed
        FROM silver.frame_health h GROUP BY h.camera""",
    "camera_hour": f"""
        WITH hours AS (
            SELECT camera, hour_start, avg(vehicles) AS vehicles, count(*) AS frames,
                   avg(car) AS car, avg(bus) AS bus, avg(truck) AS truck, avg(motorcycle) AS motorcycle,
                   avg(incoming_car_units) AS incoming_car_units, avg(outgoing_car_units) AS outgoing_car_units
            FROM silver.frames GROUP BY camera, hour_start
            HAVING count(*) >= {MIN_FRAMES_PER_HOUR})
        SELECT h.camera, h.hour_start, h.vehicles, h.frames, r.rain, r.rain_prev,
               w.temp, w.humidity, w.pm25,
               h.incoming_car_units, h.outgoing_car_units,
               h.incoming_car_units / k.incoming_capacity AS incoming_occupancy,
               h.outgoing_car_units / k.outgoing_capacity AS outgoing_occupancy,
               h.car, h.bus, h.truck, h.motorcycle,
               strftime(h.hour_start, '%Y-%m-%d') AS date, hour(h.hour_start) AS hour,
               strftime(h.hour_start, '%a') AS weekday,
               (isodow(h.hour_start) >= 6)::INT AS weekend,
               (hour(h.hour_start) BETWEEN 7 AND 8)::INT AS morning_rush,
               (hour(h.hour_start) BETWEEN 16 AND 18)::INT AS evening_rush,
               (hour(h.hour_start) BETWEEN 15 AND 16)::INT AS school_out,
               p.km_from_center, p.schools_500m, p.offices_500m, p.malls_1000m,
               c.junction, c.lat, c.lon
        FROM hours h
        LEFT JOIN silver.rain r USING (hour_start)
        LEFT JOIN silver.weather w USING (camera, hour_start)
        LEFT JOIN silver.place_counts p USING (camera)
        LEFT JOIN silver.cameras c USING (camera)
        LEFT JOIN silver.capacity k USING (camera)
        ORDER BY h.camera, h.hour_start""",
    "hour_profile": """
        SELECT camera, weekend, hour, avg(vehicles) AS vehicles,
               avg(incoming_occupancy) AS incoming_occupancy, avg(outgoing_occupancy) AS outgoing_occupancy,
               count(*) AS hours
        FROM gold.camera_hour GROUP BY camera, weekend, hour""",
    "camera_summary": """
        WITH peak AS (
            SELECT camera, arg_max(hour, vehicles) AS weekday_peak_hour
            FROM gold.hour_profile WHERE weekend = 0 GROUP BY camera),
        stats AS (
            SELECT camera, count(*) AS hours, sum(frames) AS frames,
                   avg(vehicles) AS avg_vehicles,
                   avg(vehicles) FILTER (weekend = 0) AS weekday_vehicles,
                   avg(vehicles) FILTER (weekend = 1) AS weekend_vehicles,
                   avg(incoming_occupancy) AS incoming_occupancy,
                   avg(outgoing_occupancy) AS outgoing_occupancy,
                   avg(bus + truck) / avg(vehicles) AS heavy_share
            FROM gold.camera_hour GROUP BY camera)
        SELECT c.camera, c.name, c.lat, c.lon, c.junction, f.lanes_total, f.rail_1000m, f.arterial,
               f.dist_rail_m, s.*  EXCLUDE (camera), p.weekday_peak_hour,
               s.weekend_vehicles / s.weekday_vehicles - 1 AS weekend_change
        FROM stats s JOIN silver.cameras c USING (camera)
        LEFT JOIN silver.camera_features f USING (camera)
        LEFT JOIN peak p USING (camera)""",
}


def connect_lake():
    LAKE.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.sql("INSTALL ducklake; INSTALL sqlite; LOAD ducklake")
    con.sql(f"ATTACH 'ducklake:sqlite:{LAKE / 'catalog.sqlite'}' AS lake (DATA_PATH '{LAKE / 'files'}/')")
    con.sql("USE lake")
    for schema in ("bronze", "silver", "gold", "insights"):
        con.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    return con


def load_bronze(con):
    for table, (path, types) in BRONZE.items():
        if not path.exists():
            raise FileNotFoundError(f"bronze.{table}: raw file missing at {path}")
        con.execute(f"CREATE OR REPLACE TABLE bronze.{table} AS SELECT * FROM read_csv(?, header = true, types = {types})", [str(path)])


def build_layer(con, schema, tables):
    for table, sql in tables.items():
        con.sql(f"CREATE OR REPLACE TABLE {schema}.{table} AS {sql}")


def fail_if(con, sql, message):
    row = con.execute(sql).fetchone()
    bad = row[0] if row else 0
    if bad:
        raise ValueError(f"lake check failed: {message} ({bad} rows). Query: {sql}")


def check_quality(con):
    fail_if(con, "SELECT count(*) FROM bronze.frames WHERE image NOT IN (SELECT image FROM silver.frame_health)", "detected frames without a health check")
    fail_if(con, "SELECT count(*) FROM silver.frames WHERE taken_at IS NULL", "frame timestamp did not parse")
    fail_if(con, "SELECT count(*) FROM silver.frames WHERE camera NOT IN (SELECT camera FROM silver.cameras)", "frames from unknown cameras")
    fail_if(con, "SELECT count(*) FROM silver.weather GROUP BY camera, hour_start HAVING count(*) > 1 LIMIT 1", "duplicate weather rows per camera-hour")
    fail_if(con, "SELECT count(*) FROM gold.camera_hour GROUP BY camera, hour_start HAVING count(*) > 1 LIMIT 1", "duplicate camera-hour rows")
    fail_if(con, "SELECT count(*) FROM gold.camera_hour WHERE temp IS NULL", "camera-hours without weather")


def summary(con):
    names = con.execute("""
        SELECT schema_name || '.' || table_name FROM duckdb_tables()
        WHERE database_name = 'lake' ORDER BY 1""").fetchall()
    counts = [(name, con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]) for (name,) in names]
    return "\n".join(f"  {name:28s} {rows:>8,}" for name, rows in counts)


def main():
    con = connect_lake()
    load_bronze(con)
    build_layer(con, "silver", SILVER)
    build_layer(con, "gold", GOLD)
    check_quality(con)
    print(f"DuckLake built at {LAKE}\n{summary(con)}")


if __name__ == "__main__":
    main()
