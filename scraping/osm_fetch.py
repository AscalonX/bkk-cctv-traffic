from pathlib import Path
import json
import os
import sys
import urllib.parse
import urllib.request

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = str(ROOT / "data" / "context" / "osm_extra")
OVERPASS = "https://overpass-api.de/api/interpreter"
MARGIN_DEG = 0.015
ROAD_RADIUS_M = 40
ROAD_CLASSES = "motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link"


def bbox(cams):
    return (cams["lat"].min() - MARGIN_DEG, cams["lon"].min() - MARGIN_DEG, cams["lat"].max() + MARGIN_DEG, cams["lon"].max() + MARGIN_DEG)


def poi_query(box):
    b = ",".join(f"{v:.5f}" for v in box)
    return f"""[out:json][timeout:240];
(
  node["railway"~"^(station|halt)$"]({b}); way["railway"="station"]({b});
  node["public_transport"="station"]["station"~"subway|light_rail|monorail"]({b});
  node["highway"="bus_stop"]({b});
  node["highway"="traffic_signals"]({b});
  node["shop"~"^(mall|department_store)$"]({b}); way["shop"~"^(mall|department_store)$"]({b});
);
out center tags;"""


def road_query(cams):
    arounds = "\n".join(f'  way(around:{ROAD_RADIUS_M},{c.lat:.6f},{c.lon:.6f})["highway"~"^({ROAD_CLASSES})$"];' for c in cams.itertuples())
    return f"[out:json][timeout:240];\n(\n{arounds}\n);\nout tags geom;"


def fetch(query, path):
    if os.path.exists(path):
        print(f"cached {path}")
        return
    request = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": query}).encode(),
                                     headers={"User-Agent": "cctv-traffic-research/0.1"})
    with urllib.request.urlopen(request, timeout=300) as response:
        data = json.load(response)
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{path}: {len(data['elements'])} elements")


def cameras():
    table = pd.read_csv(ROOT / "data" / "raw" / "cctv_info.csv", dtype={"camera_id": str})
    return table.rename(columns={"camera_id": "camera", "latitude": "lat", "longitude": "lon"})[["camera", "lat", "lon"]]


def main():
    os.makedirs(OUT, exist_ok=True)
    cams = cameras()
    fetch(poi_query(bbox(cams)), f"{OUT}/pois.json")
    fetch(road_query(cams), f"{OUT}/roads_near_cameras.json")


if __name__ == "__main__":
    main()
