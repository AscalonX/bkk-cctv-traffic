import json
import os
import urllib.request

from PIL import Image, ImageDraw

DATA = "/home/ray/Chula/CCTV/data"
ROOT = f"{DATA}/cctv_images/cctv_images"
OUT = f"{DATA}/road_capacity/images"
STANDARD = f"{DATA}/detections_codetr/standard"
LABELS = f"{DATA}/street_labels.json"
SCALE = 3
LANE_STYLE = {"incoming": ((0, 140, 255), "BLUE = incoming"), "outgoing": ((255, 140, 0), "ORANGE = outgoing")}


def emptiest_frame(camera, images):
    boxes = json.load(open(f"{STANDARD}/cam{camera}_boxes.json", encoding="utf-8"))
    return min(images, key=lambda name: len(boxes[name]))


def overlay(camera, name, shapes):
    picture = Image.open(f"{ROOT}/{camera}/{name}").convert("RGB")
    picture = picture.resize((picture.width * SCALE, picture.height * SCALE), Image.LANCZOS).convert("RGBA")
    layer = Image.new("RGBA", picture.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for shape in shapes:
        color = LANE_STYLE[shape["lane"]][0]
        points = [(x * SCALE, y * SCALE) for x, y in shape["points"]]
        draw.polygon(points, fill=color + (55,), outline=color + (255,), width=4)
    return Image.alpha_composite(picture, layer).convert("RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    labels = json.load(open(LABELS, encoding="utf-8"))
    cameras = json.load(urllib.request.urlopen("http://localhost:8771/api/cameras"))["cameras"]
    index = []
    for cam in cameras:
        label = labels.get(cam["camera"])
        if not label:
            continue
        name = emptiest_frame(cam["camera"], cam["images"])
        overlay(cam["camera"], name, label["shapes"]).save(f"{OUT}/cam{cam['camera']}.png")
        lanes = {lane: any(s["lane"] == lane for s in label["shapes"]) for lane in LANE_STYLE}
        index.append({"camera": cam["camera"], "index": cam["index"], "image": f"{OUT}/cam{cam['camera']}.png",
                      "frame": name, "has_incoming": lanes["incoming"], "has_outgoing": lanes["outgoing"],
                      "labeled_lane_counts": label["lane_counts"]})
    json.dump(index, open(f"{DATA}/road_capacity/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(index), "overlay images ->", OUT)


if __name__ == "__main__":
    main()
