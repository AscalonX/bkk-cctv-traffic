import json
import os
import time

from ultralytics import SAM

ROOT = "/home/ray/Chula/CCTV/data/cctv_images/cctv_images"
HERE = "/home/ray/Chula/CCTV/.scratchpad/label_site"
WEIGHTS = "/home/ray/Chula/CCTV/.scratchpad/sam/sam2.1_l.pt"
MIN_SCORE = 0.10


def prompts(boxes):
    return [(i, b[:4]) for i, b in enumerate(boxes) if b[4] >= MIN_SCORE]


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return w * h / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h)


def align(picked, returned):
    if len(returned) == len(picked):
        return [(i, j) for j, (i, _) in enumerate(picked)]
    n, m = len(picked), len(returned)
    best = [[float("-inf")] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for a in range(1, n + 1):
        for b in range(0, min(a, m) + 1):
            skip = best[a - 1][b]
            take = best[a - 1][b - 1] + iou(picked[a - 1][1], returned[b - 1]) if b else float("-inf")
            best[a][b] = max(skip, take)
    pairs, a, b = [], n, m
    while b:
        if best[a][b] == best[a - 1][b]:
            a -= 1
        else:
            pairs.append((picked[a - 1][0], b - 1))
            a, b = a - 1, b - 1
    return pairs[::-1]


def segment(model, path, picked):
    result = model(path, bboxes=[box for _, box in picked], device=0, verbose=False)[0]
    returned = result.boxes.xyxy.cpu().tolist()
    if len(returned) > len(picked):
        raise RuntimeError(f"SAM2 on {path}: {len(returned)} masks for only {len(picked)} prompt boxes")
    pairs = align(picked, returned)
    polygons = result.masks.xy
    return {str(i): [[round(float(x), 1), round(float(y), 1)] for x, y in polygons[j]] for i, j in pairs if len(polygons[j]) >= 3}


def main():
    model = SAM(WEIGHTS)
    dets = json.load(open(os.environ.get("DETS", f"{HERE}/dets_codetr.json")))
    samples = json.load(open(os.environ.get("SAMPLES", f"{HERE}/samples_label.json")))
    out = {}
    for n, s in enumerate(samples):
        start = time.time()
        picked = prompts(dets[s["image"]])
        out[s["image"]] = segment(model, f"{ROOT}/{s['camera']}/{s['image']}", picked) if picked else {}
        print(n + 1, s["camera"], len(picked), "boxes", f"{time.time() - start:.2f}s", flush=True)
    json.dump(out, open(os.environ.get("MASKS", f"{HERE}/sam2_masks.json"), "w"))


if __name__ == "__main__":
    main()
