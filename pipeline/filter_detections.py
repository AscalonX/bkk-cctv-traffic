import csv
import json
import os
import re

DATA = "/home/ray/Chula/CCTV/data"
RAW = f"{DATA}/detections_codetr/raw"
OUT = f"{DATA}/detections_codetr/filtered"
TUNES = f"{DATA}/street_ai_tune.json"
LABELS = f"{DATA}/street_labels.json"
VOTES_CSV = f"{DATA}/camera_votes_20261204_2234.csv"
CLASSES = ("car", "bus", "truck", "motorcycle")
FOOT_UP = 0.15
COLUMNS = ["camera", "index", "image", "datetime", "vehicles", *CLASSES, "incoming", "outgoing", "off_road",
           "conf", "nms_iou", "classes", "road_only", "labeled"]


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def inside(x, y, points):
    hit = False
    for (xi, yi), (xj, yj) in zip(points, points[-1:] + points[:-1]):
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
    return hit


def lane_of(box, shapes):
    x, y = (box[0] + box[2]) / 2, box[3] - FOOT_UP * (box[3] - box[1])
    return next((s["lane"] for s in shapes if inside(x, y, s["points"])), None)


def keep(boxes, tune, shapes):
    candidates = sorted((b for b in boxes if b[4] >= tune["conf"] and b[5] in tune["classes"]), key=lambda b: -b[4])
    kept = []
    for box in candidates:
        if all(iou(box, k) <= tune["nms"] for k in kept):
            kept.append(box)
    laned = [b + [lane_of(b, shapes)] for b in kept]
    return [b for b in laned if b[6]] if tune["road_only"] else laned


def frame_time(name):
    day, clock = re.search(r"_(\d{8})_(\d{6})\.jpg$", name).groups()
    return f"{day[:4]}-{day[4:6]}-{day[6:]} {clock[:2]}:{clock[2:4]}:{clock[4:]}"


def frame_row(camera, index, name, boxes, tune, labeled):
    row = {"camera": camera, "index": index, "image": name, "datetime": frame_time(name), "vehicles": len(boxes),
           **{c: sum(b[5] == c for b in boxes) for c in CLASSES},
           "incoming": sum(b[6] == "incoming" for b in boxes), "outgoing": sum(b[6] == "outgoing" for b in boxes),
           "off_road": sum(b[6] is None for b in boxes), "conf": tune["conf"], "nms_iou": tune["nms"],
           "classes": " ".join(tune["classes"]), "road_only": tune["road_only"], "labeled": labeled}
    return row


def filter_camera(camera, index, tune, label):
    raw = json.load(open(f"{RAW}/cam{camera}.json", encoding="utf-8"))
    if tune["road_only"] and not label:
        raise ValueError(f"cam {camera}: tune says road_only but the camera has no saved road label")
    shapes = label["shapes"] if label else []
    kept = {name: keep(boxes, tune, shapes) for name, boxes in sorted(raw.items())}
    json.dump(kept, open(f"{OUT}/cam{camera}_boxes.json", "w", encoding="utf-8"), ensure_ascii=False)
    return [frame_row(camera, index, name, boxes, tune, bool(label)) for name, boxes in kept.items()]


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    tunes = json.load(open(TUNES, encoding="utf-8"))
    labels = json.load(open(LABELS, encoding="utf-8"))
    with open(VOTES_CSV, encoding="utf-8-sig") as f:
        order = sorted((r["camera"] for r in csv.DictReader(f) if r["pick_result"] == "want"), key=int)
    done = [c for c in order if os.path.exists(f"{RAW}/cam{c}.json")]
    rows, skipped = [], []
    for camera in done:
        if camera not in tunes:
            skipped.append(camera)
            continue
        camera_rows = filter_camera(camera, order.index(camera), tunes[camera], labels.get(camera))
        write_csv(f"{OUT}/cam{camera}.csv", camera_rows)
        rows += camera_rows
        print(f"index {order.index(camera)} cam {camera}: {len(camera_rows)} frames, "
              f"mean {sum(r['vehicles'] for r in camera_rows) / len(camera_rows):.1f} vehicles/frame")
    write_csv(f"{OUT}/all_frames.csv", rows)
    print(f"{len(rows)} frames from {len(done) - len(skipped)} cameras -> {OUT}/all_frames.csv | raw but no tune: {skipped}")


if __name__ == "__main__":
    main()
