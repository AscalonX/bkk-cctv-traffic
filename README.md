# Bangkok CCTV Traffic Analysis

2110403 DSDE-CEDT project 2026/1.
We turn 61,319 raw BMA CCTV images into clean vehicle counts and road occupancy, join them with scraped weather, air quality and places, model what drives traffic, and show it all in a Streamlit BI dashboard.

## BI dashboard

![Dashboard overview](docs/guide/img/overview.png)

<table>
  <tr>
    <td width="50%"><b>Camera explorer</b><br><img src="docs/guide/img/camera.png" alt="Camera explorer"></td>
    <td width="50%"><b>Time &amp; weather</b><br><img src="docs/guide/img/time.png" alt="Time and weather"></td>
  </tr>
  <tr>
    <td width="50%"><b>Findings</b><br><img src="docs/guide/img/findings.png" alt="Findings"></td>
    <td width="50%"><b>Data quality &amp; lineage</b><br><img src="docs/guide/img/quality.png" alt="Data quality"></td>
  </tr>
</table>

Full walkthrough: [`docs/BI_Dashboard_Guide.pdf`](docs/BI_Dashboard_Guide.pdf).

## Quick start

```bash
./run_all.sh --serve
```

This builds the DuckLake, re-runs the analysis and opens the dashboard in about a minute (Streamlit prints the URL, usually http://localhost:8501). Needs [uv](https://docs.astral.sh/uv/) and Python 3.13.

Options: `--scrape` re-downloads all external data, `--images <dir>` re-runs the pixel health check on the raw images.

## Components

| # | Course component | Folder | What it does |
|---|---|---|---|
| 0 | Web scraping (required) | `scraping/` | 5 sources via APIs (table below) |
| 1 | Data Engineering | `pipeline/`, `labeler/`, `lake/` | Pixel health check, Co-DETR + SAM2 counting, road labeling web app, DuckLake bronze → silver → gold with quality checks |
| 2 | Data Science | `analysis/` | Panel regression (camera / time fixed effects, Driscoll-Kraay SE, BH correction, placebo and robustness checks) |
| 3 | BI Dashboard | `dashboard/` | 6-page Streamlit app on the lake |
| 4 | Insights | `docs/REPORT_final.md`, dashboard "Findings" | What we found and how sure we are |

Details and the data-flow diagram: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
How to use the dashboard (with screenshots): [`docs/BI_Dashboard_Guide.pdf`](docs/BI_Dashboard_Guide.pdf). Rebuild it with `docs/guide/shoot.py` (dashboard running) and `docs/guide/topdf.py`.

## Scraped data sources

| Source | How | Used for |
|---|---|---|
| OpenStreetMap Overpass API | `scraping/fetch_places.py`, `scraping/osm_fetch.py` | Schools, offices, malls, rail stations, bus stops, signals, road type near each camera |
| Open-Meteo historical forecast API | `scraping/fetch_weather.py` | Hourly temperature, humidity, model rain on a 0.1° grid |
| Open-Meteo air-quality API | `scraping/fetch_weather.py` | Hourly PM2.5 / PM10 |
| Iowa Environmental Mesonet (METAR) | `scraping/fetch_weather.py` | Observed rain at Don Mueang and Suvarnabhumi airports |
| Ogimet SYNOP archive (TMD stations) | raw messages in `data/raw/synop/`, decoded by `scraping/realweather/decode.py` | Observed rain at 8 Bangkok weather stations |

## Key results

| Finding | Size |
|---|---|
| Weekends are quieter, mostly the morning commute | −23% vehicles |
| Weekday traffic peaks at 17:00 | +25% vs camera average |
| Junction cameras | +56% vehicles, fuller roads |
| Near rail stations the morning rush is smaller | −5.3% per step |
| Rain, PM2.5, payday | no reliable effect in one week |

Associations from a one-week pilot, not causes. See the report for limits.

## Repository layout

```
scraping/    external data collection (APIs)
pipeline/    image side: health check, detection, masks, counts (GPU)
labeler/     road / direction / lane labeling web app
lake/        DuckLake build: bronze → silver → gold
analysis/    econometrics; writes insights.* back to the lake
dashboard/   Streamlit BI app
data/raw/    small raw inputs kept in git (frame counts, camera info, labels, SYNOP)
data/context scraped CSVs
docs/        architecture + final report
run_all.sh   one command for everything after the GPU step
```

Not in git: the 1.5 GB image set and model weights (team Google Drive), and `data/lake/` (rebuilt by `run_all.sh`).
