import json
import os
import sys
import time

MMDET = "/home/ray/Chula/CCTV/.scratchpad/codetr/src/mmdetection"
os.chdir(MMDET)
sys.path.insert(0, MMDET)

import torch
from mmdet.apis import inference_detector, init_detector

torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True

ROOT = "/home/ray/Chula/CCTV/data/cctv_images/cctv_images"
VOTES_CSV = "/home/ray/Chula/CCTV/data/camera_votes_20261204_2234.csv"
OUT = "/home/ray/Chula/CCTV/data/detections_codetr/raw"
CONFIG = f"{MMDET}/projects/CO-DETR/configs/codino/co_dino_5scale_swin_l_16xb1_16e_o365tococo.py"
WEIGHTS = "/home/ray/Chula/CCTV/.scratchpad/codetr/weights/co_dino_swin_l_o365tococo.pth"
LOW_CONF = 0.05
COCO_VEHICLES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
SCALE = (1333, 800)


def want_cameras_by_index():
    import csv
    with open(VOTES_CSV, encoding="utf-8-sig") as f:
        return sorted((r["camera"] for r in csv.DictReader(f) if r["pick_result"] == "want"), key=int)


def not_done():
    return [c for c in want_cameras_by_index() if not os.path.exists(f"{OUT}/cam{c}.json")]


def set_scale(model):
    steps = [s for s in model.cfg.test_dataloader.dataset.pipeline if s["type"] == "Resize"]
    if len(steps) != 1:
        raise RuntimeError(f"expected 1 Resize step in Co-DETR test pipeline, found {len(steps)}")
    steps[0]["scale"] = SCALE


def boxes_of(result):
    found = result.pred_instances.cpu()
    return [[round(float(v), 1) for v in box] + [round(float(score), 4), COCO_VEHICLES[int(label)]]
            for box, score, label in zip(found.bboxes, found.scores, found.labels)
            if int(label) in COCO_VEHICLES and float(score) >= LOW_CONF]


def run_camera(model, camera):
    names = sorted(n for n in os.listdir(f"{ROOT}/{camera}") if n.endswith(".jpg"))
    start = time.time()
    out = {name: boxes_of(inference_detector(model, f"{ROOT}/{camera}/{name}")) for name in names}
    tmp = f"{OUT}/cam{camera}.json.tmp"
    json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(tmp, f"{OUT}/cam{camera}.json")
    return len(names), time.time() - start


def main():
    os.makedirs(OUT, exist_ok=True)
    model = init_detector(CONFIG, WEIGHTS, device="cuda:0")
    set_scale(model)
    index = {c: i for i, c in enumerate(want_cameras_by_index())}
    while queue := not_done():
        camera = queue[0]
        print(f"index {index[camera]} cam {camera}: start ({len(queue)} want cams left, scale {SCALE})", flush=True)
        frames, seconds = run_camera(model, camera)
        print(f"index {index[camera]} cam {camera}: {frames} frames in {seconds / 60:.1f} min", flush=True)
    print("all want cameras done", flush=True)


main()
