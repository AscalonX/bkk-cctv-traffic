# Architecture

## Components (course mapping)

| # | Component | Folder | Output |
|---|---|---|---|
| 0 | Web scraping (required, separate) | `scraping/` | `data/context/*.csv` |
| 1 | Data Engineering | `pipeline/` (images → counts), `labeler/` (road labels), `lake/` (DuckLake bronze → silver → gold) | `data/lake/` |
| 2 | Data Science | `analysis/` | `analysis/outputs/`, `insights.*` lake tables |
| 3 | BI Dashboard | `dashboard/` | Streamlit app on top of `gold.*` and `insights.*` |
| 4 | Insights | `docs/REPORT_final.md`, dashboard "Findings" page | |

## End-to-end flow

```
                 ┌──────────────── image side (GPU, run once, ~2 h) ────────────────┐
BMA CCTV images ─┤ pipeline/: health check → Co-DETR boxes → SAM2 masks →            │
                 │ keep cars on labeled road (labeler/) → per-frame counts           │
                 └──────────────────────────────► data/raw/frames_codetr.csv ────────┘
                                                                      │
scraping/: OSM Overpass, Open-Meteo weather + PM2.5,                  │
           IEM METAR, SYNOP rain ──► data/context/*.csv ──────────────┤
                                                                      ▼
lake/build.py (DuckDB + DuckLake)   bronze ─► silver ─► gold
                                                         │
                     analysis/run.py (panel regression) ◄┤──► insights.*
                                                         ▼
                                         dashboard/app.py (Streamlit BI)
```

`run_all.sh` runs everything after the image side: (scraping) → (health check) → lake → analysis → dashboard. The lake catalog is SQLite (`data/lake/catalog.sqlite`) with Parquet files, so the dashboard can read while the lake is rebuilt. The image side needs the 1.5 GB image set and a GPU, so it is a separate, documented step.

## Lake layers

| Layer | Table | Grain | Built from |
|---|---|---|---|
| bronze | `frames` | 1 row per image | `data/raw/frames_codetr.csv` (as is) |
| bronze | `frame_metrics` | 1 row per image | `data/raw/frame_metrics.csv` from `pipeline/frame_health.py` |
| bronze | `cameras`, `camera_votes`, `capacity_review`, `camera_features` | 1 row per camera | `data/raw/*.csv` |
| bronze | `rain_hourly`, `weather_grid`, `places` | as scraped | `data/context/*.csv` |
| silver | `cameras` | camera | id, name, lat/lon, junction vote |
| silver | `frame_health` | image | pixel rules → ok / blank / solid_color / test_pattern / frozen |
| silver | `frames` | image | typed timestamp, hour, counts, car units; only frames with status ok |
| silver | `rain` | hour | observed rain now and in the previous hour |
| silver | `weather` | camera × hour | temperature, humidity, PM2.5 from the nearest grid cell |
| silver | `place_counts` | camera | schools/offices/malls within radius, km from center |
| silver | `capacity` | camera | cars that fit per direction (reviewed > AI estimate) |
| gold | `camera_hour` | camera × hour | the analysis panel (hours with ≥ 2 frames) |
| gold | `camera_summary` | camera | dashboard KPIs per camera |
| gold | `cleaning_summary` | camera | images kept / removed by reason |
| gold | `hour_profile` | camera × day type × hour | dashboard charts |
| insights | `time_effects`, `place_effects`, `interactions`, `hour_profile`, `weekend_by_hour`, `school_by_hour` | effect | written by `analysis/run.py` |

## Data quality checks (fail loudly)

`lake/build.py` stops with a clear error if: a raw file is missing, a detected frame has no health check, a frame timestamp does not parse, a frame belongs to an unknown camera, weather or the gold panel has duplicate camera-hours, or a camera-hour has no weather.

## Validation

The lake's `gold.camera_hour` was compared with the earlier pandas panel: 7,678 of 7,678 camera-hours present, 7,677 identical on every column. The one difference is a test-pattern frame the stricter pixel rules now remove. All model results match to the second decimal.
