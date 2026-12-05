# Bangkok CCTV Traffic Analysis

2110403 DSDE-CEDT project 2026/1. Turns raw BMA CCTV images into vehicle counts and road occupancy, links them to time, weather and places, and shows the results in a dashboard.

## Layout

| Folder | Course component | What it does |
|---|---|---|
| `scraping/` | Required web scraping | OSM Overpass (schools, offices, malls, rail, signals), Open-Meteo weather + PM2.5, IEM ASOS/METAR and SYNOP observed rain |
| `pipeline/` | 1. Data Engineering | Frame cleaning, Co-DETR detection, SAM2 masks, filtering by labeled road, counts per frame, road capacity |
| `labeler/` | 1. Data Engineering | Web app the team used to label road shapes, direction and lanes per camera |
| `analysis/` | 2. Data Science | Panel regression with camera/time fixed effects and robustness checks (`uv run python run.py`, ~15 s) |
| `dashboard/` | 3. BI Dashboard | Streamlit app |
| `docs/REPORT_final.md` | 4. Insights | Findings, checks and limits |
| `data/context/` | Scraped data | Weather, rain, places, camera features |

## Data flow

```
BMA CCTV images ──► pipeline (clean → detect → mask → count) ──┐
scraping (OSM, weather, PM2.5, rain) ──► data/context ─────────┼─► analysis ─► report + figures
labeler (road shapes, lanes) ──────────────────────────────────┘              └─► dashboard
```

## Not in git

- Raw images (~1.5 GB) and model weights: see the team Google Drive.
- Raw detections (`dets_codetr.json`, `sam2_masks.json`).

## Run

```bash
cd analysis && uv sync && uv run python run.py
cd dashboard && uv sync && uv run streamlit run app.py
```
