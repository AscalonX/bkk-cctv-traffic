import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "frame_metrics.csv"
THUMB = (32, 24)


def image_metrics(path):
    try:
        image = Image.open(path).convert("RGB")
    except OSError as error:
        raise RuntimeError(f"frame_health: cannot open image {path}: {error}") from error
    width, height = image.size
    scene = image.crop((0, int(height * 0.12), width, int(height * 0.85)))
    gray = np.asarray(scene.convert("L"), dtype=np.float32)
    saturation = np.asarray(scene.convert("HSV"), dtype=np.float32)[..., 1] / 255
    thumb = np.asarray(scene.convert("L").resize(THUMB), dtype=np.int16)
    return {"camera": path.parent.name, "image": path.name, "gray_mean": round(float(gray.mean()), 2),
            "gray_std": round(float(gray.std()), 2), "saturation": round(float(saturation.mean()), 3),
            "thumb": thumb.tobytes().hex()}


def frozen_flags(table):
    table = table.sort_values(["camera", "image"]).reset_index(drop=True)
    thumbs = np.stack([np.frombuffer(bytes.fromhex(h), dtype=np.int16) for h in table["thumb"]]).astype(np.float32)
    previous = np.roll(thumbs, 1, axis=0)
    same_camera = table["camera"].eq(table["camera"].shift(1)).to_numpy()
    table["diff_prev"] = np.where(same_camera, np.abs(thumbs - previous).mean(axis=1), np.nan).round(3)
    return table.drop(columns="thumb")


def scan(image_root):
    paths = sorted(Path(image_root).glob("*/*.jpg"))
    if not paths:
        raise FileNotFoundError(f"frame_health: no .jpg files under {image_root}/<camera>/")
    with ProcessPoolExecutor(max_workers=12) as pool:
        rows = list(pool.map(image_metrics, paths, chunksize=256))
    return frozen_flags(pd.DataFrame(rows))


def main(image_root):
    table = scan(image_root)
    table.to_csv(OUT, index=False)
    print(f"frame_health: {len(table):,} images, {table['camera'].nunique()} cameras -> {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python frame_health.py <image_root containing <camera>/<image>.jpg>")
    main(sys.argv[1])
