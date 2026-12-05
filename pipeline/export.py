import csv
import json
import os

from PIL import Image, ImageDraw

OUT = "/home/ray/Chula/CCTV/data/street_labels"
LANES = ("incoming", "outgoing")
LANE_VALUE = {"incoming": 1, "outgoing": 2}
LANE_RGB = {"incoming": (0, 200, 255), "outgoing": (255, 176, 32)}


def box_of(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]


def polygon_area(points):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]))) / 2


def write_masks(camera, shapes, size):
    lanes_mask = Image.new("L", size, 0)
    for lane in LANES:
        mask = Image.new("L", size, 0)
        for shape in (s for s in shapes if s["lane"] == lane):
            points = [tuple(p) for p in shape["points"]]
            ImageDraw.Draw(mask).polygon(points, fill=255)
            ImageDraw.Draw(lanes_mask).polygon(points, fill=LANE_VALUE[lane])
        mask.save(f"{OUT}/masks/cam{camera}_{lane}.png")
    lanes_mask.save(f"{OUT}/masks/cam{camera}_lanes.png")


def write_overlay(camera, shapes, image_path):
    picture = Image.open(image_path).convert("RGB")
    layer = Image.new("RGBA", picture.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for shape in shapes:
        color = LANE_RGB[shape["lane"]]
        draw.polygon([tuple(p) for p in shape["points"]], fill=color + (80,), outline=color + (255,))
        draw.rectangle(box_of(shape["points"]), outline=color + (255,), width=1)
    Image.alpha_composite(picture.convert("RGBA"), layer).convert("RGB").save(f"{OUT}/overlay/cam{camera}.jpg", quality=92)


def shape_rows(camera, info, label):
    rows = []
    for number, shape in enumerate(label["shapes"]):
        x1, y1, x2, y2 = box_of(shape["points"])
        rows.append({"camera": camera, "index": info["index"], "lane": shape["lane"], "shape": number,
                     "x1": x1, "y1": y1, "x2": x2, "y2": y2, "area_px": round(polygon_area(shape["points"]), 1),
                     "points": json.dumps(shape["points"])})
    return rows


def camera_row(camera, info, label):
    return {"camera": camera, "index": info["index"], "location": info["name"],
            "incoming_lanes": label["lane_counts"]["incoming"], "outgoing_lanes": label["lane_counts"]["outgoing"],
            "incoming_shapes": sum(s["lane"] == "incoming" for s in label["shapes"]),
            "outgoing_shapes": sum(s["lane"] == "outgoing" for s in label["shapes"]),
            "by": label["by"], "at": label["at"]}


def tune_row(camera, info, tune):
    return {"camera": camera, "index": info["index"], "location": info["name"], "conf": tune["conf"], "nms_iou": tune["nms"],
            "classes": " ".join(tune["classes"]), "road_only": tune["road_only"], "by": tune["by"], "at": tune["at"]}


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def export_all(labels, tunes, cameras, root):
    for folder in ("masks", "overlay"):
        os.makedirs(f"{OUT}/{folder}", exist_ok=True)
    by_id = {c["camera"]: c for c in cameras}
    shapes, cams = [], []
    for camera, label in sorted(labels.items(), key=lambda kv: int(kv[0])):
        info = by_id[camera]
        image_path = f"{root}/{camera}/{info['images'][0]}"
        write_masks(camera, label["shapes"], Image.open(image_path).size)
        write_overlay(camera, label["shapes"], image_path)
        shapes += shape_rows(camera, info, label)
        cams.append(camera_row(camera, info, label))
    write_csv(f"{OUT}/shapes_bboxes.csv", shapes, ["camera", "index", "lane", "shape", "x1", "y1", "x2", "y2", "area_px", "points"])
    write_csv(f"{OUT}/cameras_lanes.csv", cams, ["camera", "index", "location", "incoming_lanes", "outgoing_lanes", "incoming_shapes",
                                                 "outgoing_shapes", "by", "at"])
    tune_rows = [tune_row(c, by_id[c], t) for c, t in sorted(tunes.items(), key=lambda kv: int(kv[0]))]
    write_csv(f"{OUT}/ai_tune.csv", tune_rows, ["camera", "index", "location", "conf", "nms_iou", "classes", "road_only", "by", "at"])
    json.dump(tunes, open(f"{OUT}/ai_tune.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(labels, open(f"{OUT}/labels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
