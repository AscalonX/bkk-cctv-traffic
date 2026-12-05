import csv
import glob
import json
import os
import subprocess

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

DATA = "/home/ray/Chula/CCTV/data"
HERE = f"{DATA}/road_capacity"
STANDARD = f"{DATA}/detections_codetr/standard/all_frames.csv"
REVIEW = f"{HERE}/capacity_review.csv"
OUT_FRAMES = f"{DATA}/detections_codetr/standard/all_frames_occupancy.csv"
SIDES = ("incoming", "outgoing")
TILE_W = 528
OVER_CAPACITY = 1.0


def estimates():
    rows = [r for path in sorted(glob.glob(f"{HERE}/estimates/batch_*.json")) for r in json.load(open(path))]
    index = {e["camera"]: e for e in json.load(open(f"{HERE}/index.json"))}
    missing = sorted(set(index) - {r["camera"] for r in rows}, key=int)
    if missing:
        raise RuntimeError(f"no Sonnet estimate for cameras {missing}; check {HERE}/estimates/")
    return rows, index


def review_rows(rows, index, counts):
    out = []
    for r in sorted(rows, key=lambda r: index[r["camera"]]["index"]):
        row = {"camera": r["camera"], "index": index[r["camera"]]["index"], "confidence": r["confidence"], "note": r["note"]}
        for side in SIDES:
            est = r[side] or {}
            p95 = counts.get((r["camera"], side))
            row[f"{side}_lanes"] = est.get("lanes", "")
            row[f"{side}_capacity_sonnet"] = est.get("capacity", "")
            row[f"{side}_car_units_p95"] = "" if p95 is None else round(p95, 1)
            row[f"{side}_capacity_fixed"] = ""
            row[f"{side}_flag"] = "p95 above capacity" if est and p95 is not None and p95 > OVER_CAPACITY * est["capacity"] else ""
        out.append(row)
    return out


def p95_counts(frames):
    units = frames.rename(columns={f"{s}_car_units": s for s in SIDES})[["camera", *SIDES]]
    long = units.melt(id_vars="camera", value_vars=list(SIDES), var_name="side", value_name="count").dropna()
    return long.groupby(["camera", "side"])["count"].quantile(0.95).to_dict()


def font(size):
    path = subprocess.run(["fc-match", "-f", "%{file}", "sans:bold"], capture_output=True, text=True, check=True).stdout
    return ImageFont.truetype(path, size)


def tile(row, index):
    picture = Image.open(index[row["camera"]]["image"]).convert("RGB")
    picture = picture.resize((TILE_W, int(picture.height * TILE_W / picture.width)))
    draw = ImageDraw.Draw(picture)
    draw.rectangle([0, 0, TILE_W, 54], fill=(10, 12, 16))
    draw.text((6, 4), f"Index {row['index']} · cam {row['camera']} · {row['confidence']}", font=font(17), fill=(255, 255, 255))
    parts = [f"{'⬇ in' if s == 'incoming' else '⬆ out'} {row[f'{s}_lanes']}L cap {row[f'{s}_capacity_sonnet']} (p95 {row[f'{s}_car_units_p95']})"
             for s in SIDES if row[f"{s}_capacity_sonnet"] != ""]
    flagged = any(row[f"{s}_flag"] for s in SIDES)
    draw.text((6, 28), "   ".join(parts), font=font(15), fill=(255, 90, 90) if flagged else (140, 230, 160))
    return picture


def review_sheet(rows, index, per_row=6):
    tiles = [tile(r, index) for r in rows]
    h = max(t.height for t in tiles)
    sheet = Image.new("RGB", (per_row * (TILE_W + 8), ((len(tiles) + per_row - 1) // per_row) * (h + 8)), (255, 255, 255))
    for n, t in enumerate(tiles):
        sheet.paste(t, ((n % per_row) * (TILE_W + 8), (n // per_row) * (h + 8)))
    sheet.save(f"{HERE}/capacity_review_sheet.jpg", quality=85)


def capacity_used(review):
    used = {}
    for r in review:
        for side in SIDES:
            value = r[f"{side}_capacity_fixed"] or r[f"{side}_capacity_sonnet"]
            if value != "" and float(value) > 0:
                used[(str(r["camera"]), side)] = float(value)
    return used


def add_occupancy(frames, used):
    for side in SIDES:
        capacity = frames["camera"].map(lambda c, s=side: used.get((c, s)))
        frames[f"{side}_capacity"] = capacity
        frames[f"{side}_occupancy"] = (frames[f"{side}_car_units"] / capacity).round(3)
    return frames


def main():
    frames = pd.read_csv(STANDARD, dtype={"camera": str}, encoding="utf-8-sig")
    rows, index = estimates()
    if os.path.exists(REVIEW):
        review = list(csv.DictReader(open(REVIEW, encoding="utf-8-sig")))
        print(f"using existing {REVIEW} (human fixes kept)")
    else:
        review = review_rows(rows, index, p95_counts(frames))
        with open(REVIEW, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(review[0]))
            writer.writeheader()
            writer.writerows(review)
        review_sheet(review, index)
    occupancy = add_occupancy(frames, capacity_used(review))
    occupancy.to_csv(OUT_FRAMES, index=False, encoding="utf-8-sig")
    flagged = [r["camera"] for r in review if any(r[f"{s}_flag"] for s in SIDES)]
    print(f"{len(review)} cams reviewed-ready -> {REVIEW}; occupancy -> {OUT_FRAMES}; flagged (p95 > capacity): {flagged}")


if __name__ == "__main__":
    main()
