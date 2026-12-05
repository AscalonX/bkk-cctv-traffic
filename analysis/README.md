# Final econometric pipeline (reproducible)

Re-creates every number and figure in `../REPORT_final.md` from the files in `inputs/`.
It uses only relative paths, with no links to other folders.

## Run

Needs Python 3.13 and [uv](https://docs.astral.sh/uv/), plus a system sans font (`fc-match` is used for charts).

```bash
cd pipeline
uv sync
uv run python run.py
```

It takes about 15 s and writes:
- `outputs/results.txt`
- `outputs/fig1`–`fig5` (`.png`)

## Files

| File | What it does |
|---|---|
| `data.py` | Loads inputs, joins camera features, recomputes occupancy from capacity, standardizes place variables |
| `models.py` | Time effects, weekend randomization, rain placebo, hour profiles, place models, interactions, school-by-hour |
| `checks.py` | Robustness: rail controls, weekday vs weekend, ceiling, standard-error choices, capacity ±30%, camera selection |
| `charts.py` | Figures |
| `run.py` | Runs everything |

## Inputs (data dictionary)

**`panel_v2_codetr.csv`**: one row per camera × clock hour (06–20h, 25–31 Aug 2026). Hours with fewer than 2 frames are dropped.

| Column | Meaning |
|---|---|
| `camera`, `hour_start`, `date`, `hour`, `weekday` | keys |
| `vehicles` | mean Co-DETR vehicles per frame (all 4 types; conf 0.25, NMS 0.5, team road mask) |
| `car`, `bus`, `truck`, `motorcycle` | per-type means |
| `incoming_car_units`, `outgoing_car_units` | car + 2.5·bus + 2.5·truck inside the human-drawn direction polygons |
| `yolo`, `rfdetr` | old detectors (v1), for comparison |
| `frames` | frames in that hour |
| `rain`, `rain_prev` | observed rain anywhere in Bangkok this hour / last hour (TMD SYNOP + METAR), 0/1 |
| `temp`, `humidity`, `pm25` | Open-Meteo grid model at the nearest grid cell (modelled, not measured) |
| `weekend`, `morning_rush` (7–8h), `evening_rush` (16–18h), `school_out` (15–16h) | time flags |
| `km_from_center`, `schools_500m`, `offices_500m`, `junction` | place features (OSM; junction = team vote) |

**`camera_features_v3.csv`**: one row per camera.
- `rail_500m`/`700m`/`1000m`: BTS + MRT + ARL + Red Line stations, with platforms within 150 m merged
- `dist_rail_m`
- `bus_stops_500m`, `signals_500m`
- `malls_1000m`: `shop=mall` only; renamed `malls_clean_1000m`
- `arterial`: trunk/primary within 40 m
- `osm_lanes`, `oneway`, `expressway_within_40m`
- `lanes_in`, `lanes_out`, `lanes_total`: human-labelled

**`capacity_review.csv`**: cars that fit per direction. Sonnet estimate plus reviewed fixes; `*_capacity_fixed` wins when set, and 0 means excluded.

**`panel_v1_yolo_rfdetr_100cams.csv`**: the old v1 panel (100 cameras). Used only for the camera-selection check.

## Upstream (not re-run here)

Detection (Co-DETR on 46.6k frames, about 2 h on a GPU), labelling and OSM fetching produced the inputs above. Their scripts are in `../../detections_codetr/code/` and `../../econ_v3/code/`. They use absolute paths and need the 1.5 GB image set and a GPU.
