#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

usage() {
  echo "usage: ./run_all.sh [--scrape] [--images <dir with <camera>/<image>.jpg>] [--serve]"
  echo "  --scrape   re-download weather, PM2.5, rain and OpenStreetMap data (needs internet)"
  echo "  --images   re-run the pixel health check on the raw CCTV images"
  echo "  --serve    start the dashboard at the end"
}

SCRAPE=0; IMAGES=""; SERVE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --scrape) SCRAPE=1; shift ;;
    --images) IMAGES="${2:?--images needs a directory}"; shift 2 ;;
    --serve) SERVE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "run_all: unknown option '$1'" >&2; usage >&2; exit 2 ;;
  esac
done

step() { echo; echo "==> $*"; }

if [[ $SCRAPE -eq 1 ]]; then
  step "0/4 web scraping: Open-Meteo weather + PM2.5, IEM METAR, OSM places and roads, SYNOP rain"
  (cd scraping && uv run python fetch_weather.py && uv run python fetch_places.py && uv run python osm_fetch.py \
     && uv run python realweather/decode.py && uv run python realweather/hourly_rain.py)
fi

if [[ -n "$IMAGES" ]]; then
  step "1/4 frame health check on $IMAGES"
  (cd pipeline && uv run python frame_health.py "$IMAGES")
fi

step "2/4 DuckLake: bronze -> silver -> gold"
(cd lake && uv run python build.py)

step "3/4 analysis: panel regression, writes outputs/ and insights.* tables"
(cd analysis && uv run python run.py > /dev/null && tail -n 1 outputs/results.txt > /dev/null && echo "results: analysis/outputs/results.txt")

step "4/4 dashboard"
if [[ $SERVE -eq 1 ]]; then
  (cd dashboard && uv run streamlit run app.py)
else
  echo "start it with: cd dashboard && uv run streamlit run app.py"
fi
