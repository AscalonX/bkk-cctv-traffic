import csv
import json
import os
import sys

sys.path.insert(0, "/home/ray/Chula/CCTV/.scratchpad/yolo_compare")
sys.path.insert(0, "/home/ray/Chula/CCTV/.scratchpad/label_site")
import compare
import filter_detections as rules

DATA = "/home/ray/Chula/CCTV/data"
RAW = f"{DATA}/detections_codetr/raw"
OUT = f"{DATA}/detections_codetr/standard"
CONF, NMS_IOU = 0.25, 0.5
CLASSES = ("car", "bus", "truck", "motorcycle")
CAR_UNITS = {"car": 1.0, "bus": 2.5, "truck": 2.5, "motorcycle": 0.0}
COLUMNS = ["camera", "index", "image", "datetime", "vehicles", *CLASSES, "incoming", "outgoing",
           "incoming_car_units", "outgoing_car_units", "lanes_labeled"]


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def kept_boxes(boxes, mask):
    tune = {"conf": CONF, "nms": NMS_IOU, "classes": CLASSES, "road_only": False}
    return [b for b in rules.keep(boxes, tune, []) if compare.on_road(b, mask)]


def car_units(boxes, lanes, side):
    return sum(CAR_UNITS[b[5]] for b, lane in zip(boxes, lanes) if lane == side)


def frame_row(camera, index, name, boxes, shapes):
    lanes = [rules.lane_of(b, shapes) for b in boxes] if shapes else []
    return {"camera": camera, "index": index, "image": name, "datetime": rules.frame_time(name), "vehicles": len(boxes),
            **{c: sum(b[5] == c for b in boxes) for c in CLASSES},
            "incoming": lanes.count("incoming") if shapes else "", "outgoing": lanes.count("outgoing") if shapes else "",
            "incoming_car_units": car_units(boxes, lanes, "incoming") if shapes else "",
            "outgoing_car_units": car_units(boxes, lanes, "outgoing") if shapes else "",
            "lanes_labeled": bool(shapes)}


def count_camera(camera, index, label):
    raw = json.load(open(f"{RAW}/cam{camera}.json", encoding="utf-8"))
    mask = compare.road_mask(camera)
    shapes = label["shapes"] if label else []
    kept = {name: kept_boxes(boxes, mask) for name, boxes in sorted(raw.items())}
    json.dump(kept, open(f"{OUT}/cam{camera}_boxes.json", "w", encoding="utf-8"), ensure_ascii=False)
    return [frame_row(camera, index, name, boxes, shapes) for name, boxes in kept.items()]


def main():
    os.makedirs(OUT, exist_ok=True)
    labels = json.load(open(rules.LABELS, encoding="utf-8"))
    with open(rules.VOTES_CSV, encoding="utf-8-sig") as f:
        order = sorted((r["camera"] for r in csv.DictReader(f) if r["pick_result"] == "want"), key=int)
    missing = [c for c in order if not os.path.exists(f"{RAW}/cam{c}.json")]
    if missing:
        raise FileNotFoundError(f"raw Co-DETR results missing for want cams: {missing}")
    rows = []
    for index, camera in enumerate(order):
        camera_rows = count_camera(camera, index, labels.get(camera))
        write_csv(f"{OUT}/cam{camera}.csv", camera_rows)
        rows += camera_rows
    write_csv(f"{OUT}/all_frames.csv", rows)
    print(f"{len(rows)} frames from {len(order)} cameras -> {OUT}/all_frames.csv "
          f"(conf {CONF}, NMS {NMS_IOU}, all 4 types, team road mask; lanes from {sum(c in labels for c in order)} labeled cams)")


if __name__ == "__main__":
    main()
