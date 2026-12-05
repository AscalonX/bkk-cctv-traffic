# Image pipeline (GPU side)

Turns raw CCTV images into one row of counts per image (`data/raw/frames_codetr.csv`).
It needs the 1.5 GB image set and a GPU (about 2 h on an RTX 5060 Ti), so `run_all.sh` does not run it by default.

| Step | Script | Output |
|---|---|---|
| 1. Pixel health check | `frame_health.py <image_dir>` | `data/raw/frame_metrics.csv` (contrast, saturation, change vs previous frame). The lake turns these into blank / solid color / test pattern / frozen / ok. Runs in ~20 s on 12 cores; repo-relative. |
| 2. Vehicle boxes | `run_all_codetr.py` | Co-DETR (Co-DINO Swin-L, MMDetection), input 1333×800, TF32. All raw boxes saved. |
| 3. Vehicle masks | `run_sam2.py` | SAM2.1-L masks prompted by the boxes; masks matched back to boxes with an IoU alignment. |
| 4. Filter | `filter_detections.py` | Keep car / bus / truck / motorcycle, conf ≥ 0.25, NMS 0.5, foot point inside the labeled road. |
| 5. Counts | `standard_counts.py` | Per-image counts by class and direction, car units (bus/truck = 2.5). |
| 6. Road capacity | `capacity_images.py`, `merge_capacity.py` | AI estimate of cars that fit per direction, then human-reviewed fixes (`data/raw/capacity_review.csv`). |
| Labels | `../labeler/server.py`, `export.py`, `refresh_labeler.py` | The team's road shapes, direction and lane counts per camera. |

Steps 2–6 were run once on the team GPU machine and still use absolute paths from that machine. Their outputs are committed in `data/raw/`, so everything after them is fully reproducible.
