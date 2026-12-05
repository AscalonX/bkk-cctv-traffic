from pathlib import Path
import csv
import json
import math
import re
import urllib.parse
import urllib.request
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "osm_places_raw.json"
OUT = ROOT / "data" / "context"
QUERY = """[out:json][timeout:240];
area["name:en"="Bangkok"]["admin_level"="4"]->.a;
(nwr["amenity"~"^(school|kindergarten|college|university)$"](area.a);
 nwr["shop"~"^(mall|department_store)$"](area.a);
 nwr["office"](area.a);
 nwr["building"="office"](area.a););
out center tags;"""
BANGKOK_BOX = (13.49, 14.0, 100.32, 100.94)
DUPLICATE_METERS = 300
NON_FORMAL = re.compile(r"กวดวิชา|ติวเตอร์|tutor|สอนขับ|driving|dance|เต้น|ว่ายน้ำ|swim|ดนตรี|music|ทำอาหาร|cooking|"
                        r"มวย|muay|นวด|massage|สปา|spa|เสริมสวย|beauty|สอนภาษา|language (school|institute|center)", re.I)
FIELDS = ["group", "type", "name", "name_th", "name_en", "lat", "lon", "osm_id", "osm_url", "operator", "levels", "street", "website"]


def download():
    body = urllib.parse.urlencode({"data": QUERY}).encode()
    request = urllib.request.Request("https://overpass-api.de/api/interpreter", data=body, headers={"User-Agent": "research-script/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            text = response.read().decode("utf-8")
    except Exception as error:
        raise RuntimeError(f"Overpass download failed: {type(error).__name__}: {error}") from error
    open(RAW, "w", encoding="utf-8").write(text)
    return json.loads(text)["elements"]


def kind_of(tags):
    if tags.get("amenity") in ("school", "kindergarten", "college", "university"):
        return "school", tags["amenity"]
    if tags.get("shop") in ("mall", "department_store"):
        return "mall", tags["shop"]
    if "office" in tags:
        return "office", tags["office"]
    return "office", "office_building"


def place_of(element):
    tags = element.get("tags", {})
    lat = element.get("lat", element.get("center", {}).get("lat"))
    lon = element.get("lon", element.get("center", {}).get("lon"))
    group, kind = kind_of(tags)
    name = tags.get("name") or tags.get("name:th") or tags.get("name:en") or ""
    return {"group": group, "type": kind, "name": name.strip(), "name_th": tags.get("name:th", ""), "name_en": tags.get("name:en", ""),
            "lat": lat, "lon": lon, "osm_id": f"{element['type']}/{element['id']}",
            "osm_url": f"https://www.openstreetmap.org/{element['type']}/{element['id']}",
            "operator": tags.get("operator", ""), "levels": tags.get("building:levels", ""),
            "street": tags.get("addr:street", ""), "website": tags.get("website", "")}


def problem(place):
    if place["lat"] is None:
        return "no location"
    if not (BANGKOK_BOX[0] <= place["lat"] <= BANGKOK_BOX[1] and BANGKOK_BOX[2] <= place["lon"] <= BANGKOK_BOX[3]):
        return "outside Bangkok box"
    if not place["name"]:
        return "no name"
    if place["group"] == "school" and NON_FORMAL.search(place["name"] + " " + place["name_en"]):
        return "not a formal school (tutoring, driving, dance, ...)"
    return ""


def meters(a, b):
    dy = (a["lat"] - b["lat"]) * 111_320
    dx = (a["lon"] - b["lon"]) * 111_320 * math.cos(math.radians(a["lat"]))
    return math.hypot(dx, dy)


def normalized(name):
    return re.sub(r"[\s\-\(\)\.,'\"]+", "", name.lower())


def drop_duplicates(places):
    kept, dropped = [], []
    by_name = defaultdict(list)
    for place in sorted(places, key=lambda p: p["osm_id"].startswith("node")):
        twins = by_name[(place["group"], normalized(place["name"]))]
        if any(meters(place, other) < DUPLICATE_METERS for other in twins):
            dropped.append({**place, "reason": f"duplicate within {DUPLICATE_METERS} m"})
        else:
            twins.append(place)
            kept.append(place)
    return kept, dropped


def write(name, rows, fields):
    with open(f"{OUT}/{name}", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    places = [place_of(e) for e in download()]
    good = [p for p in places if not problem(p)]
    rejected = [{**p, "reason": problem(p)} for p in places if problem(p)]
    kept, duplicates = drop_duplicates(good)
    kept.sort(key=lambda p: (p["group"], p["type"], p["name"]))
    write("places_bangkok.csv", kept, FIELDS)
    write("places_dropped.csv", rejected + duplicates, FIELDS + ["reason"])
    counts = defaultdict(int)
    for p in kept:
        counts[(p["group"], p["type"])] += 1
    print("raw", len(places), "kept", len(kept), "dropped", len(rejected) + len(duplicates))
    reasons = defaultdict(int)
    for r in rejected + duplicates:
        reasons[(r["group"], r["reason"])] += 1
    print(dict(reasons))
    for key in sorted(counts, key=lambda k: -counts[k])[:25]:
        print(key, counts[key])


main()
