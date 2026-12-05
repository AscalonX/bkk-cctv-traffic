import json
import os

HERE = "/home/ray/Chula/CCTV/.scratchpad/label_site"
RAW = "/home/ray/Chula/CCTV/data/detections_codetr/raw"


def main():
    samples = json.load(open(f"{HERE}/samples_label_15.json"))
    cameras = sorted({s["camera"] for s in samples}, key=int)
    raw = {c: json.load(open(f"{RAW}/cam{c}.json", encoding="utf-8")) for c in cameras}
    missing = [s["image"] for s in samples if s["image"] not in raw[s["camera"]]]
    if missing:
        raise RuntimeError(f"{len(missing)} labeler frames missing from full-run results, e.g. {missing[:3]}")
    dets = {s["image"]: raw[s["camera"]][s["image"]] for s in samples}
    json.dump(dets, open(f"{HERE}/dets_codetr_1333.json", "w"), ensure_ascii=False)
    print(f"labeler dets at 1333x800: {len(dets)} frames from {len(cameras)} cameras")


if __name__ == "__main__":
    main()
