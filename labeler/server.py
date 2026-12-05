import csv
import json
import os
import importlib.util
import threading
import time
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import export

DETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dets_codetr.json")
MASKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sam2_masks.json")
PICKER_SPEC = importlib.util.spec_from_file_location("pick_server", "/home/ray/Chula/CCTV/.scratchpad/pick_site/server.py")
picker = importlib.util.module_from_spec(PICKER_SPEC)
PICKER_SPEC.loader.exec_module(picker)
FRAMES_PER_CAMERA = 15

VOTES_CSV = "/home/ray/Chula/CCTV/data/camera_votes_20261204_2234.csv"
LABELS = "/home/ray/Chula/CCTV/data/street_labels.json"
AI_TUNES = "/home/ray/Chula/CCTV/data/street_ai_tune.json"
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
PORT = 8771
ACTIVE_SECONDS = 12
LOCK = threading.Lock()
PRESENCE = {}


def want_cameras():
    with open(VOTES_CSV, encoding="utf-8-sig") as f:
        wanted = [r["camera"] for r in csv.DictReader(f) if r["pick_result"] == "want"]
    by_id = {c["camera"]: c for c in picker.CAMERAS}
    missing = [c for c in wanted if c not in by_id]
    if missing:
        raise RuntimeError(f"want cameras missing from image folder {picker.ROOT}: {missing}")
    picker.SAMPLES = FRAMES_PER_CAMERA
    quality = json.load(open(picker.QUALITY, encoding="utf-8"))
    return [{**by_id[c], "images": picker.camera_samples(c, quality), "index": i} for i, c in enumerate(sorted(wanted, key=int))]


CAMERAS = want_cameras()
CAMERA_IDS = {c["camera"] for c in CAMERAS}


def load_json(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


def write_json(path, data):
    tmp = path + ".tmp"
    json.dump(data, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_labels():
    return load_json(LABELS)


def load_tunes():
    return load_json(AI_TUNES)


def export_everything():
    export.export_all(load_labels(), load_tunes(), CAMERAS, picker.ROOT)


LANES = ("incoming", "outgoing")
MAX_LANES = 12
CLASSES = ("car", "bus", "truck", "motorcycle")


def valid_points(points):
    return isinstance(points, list) and len(points) >= 3 and all(
        isinstance(v, list) and len(v) == 2 and all(isinstance(n, (int, float)) for n in v) for v in points)


def valid_shapes(shapes):
    return isinstance(shapes, list) and all(
        isinstance(s, dict) and s.get("lane") in LANES and valid_points(s.get("points")) for s in shapes)


def valid_lane_counts(counts):
    return isinstance(counts, dict) and set(counts) == set(LANES) and all(
        isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= MAX_LANES for n in counts.values())


def valid_ai(ai):
    return (isinstance(ai, dict) and set(ai) == {"conf", "nms", "classes", "road_only"}
                          and all(isinstance(ai[k], (int, float)) and 0 <= ai[k] <= 1 for k in ("conf", "nms"))
                          and isinstance(ai["classes"], list) and set(ai["classes"]) <= set(CLASSES)
                          and isinstance(ai["road_only"], bool))


def detections_for(camera, path=DETS, what="Co-DETR detections"):
    if not os.path.exists(path):
        raise FileNotFoundError(f"{what} not ready yet: {path} missing")
    dets = json.load(open(path, encoding="utf-8"))
    images = next(c["images"] for c in CAMERAS if c["camera"] == camera)
    return {name: dets[name] for name in images}


def save_tune(camera, ai, name):
    with LOCK:
        tunes = load_tunes()
        tunes[camera] = {**ai, "by": name, "at": datetime.now().isoformat(timespec="seconds")}
        write_json(AI_TUNES, tunes)
        export_everything()


def save_label(camera, shapes, lane_counts, name):
    with LOCK:
        labels = load_labels()
        history = labels.get(camera, {}).get("history", [])
        if camera in labels:
            history.append({k: labels[camera][k] for k in ("by", "at", "shapes", "lane_counts")})
        labels[camera] = {"shapes": shapes, "lane_counts": lane_counts, "by": name, "at": datetime.now().isoformat(timespec="seconds"), "history": history[-10:]}
        write_json(LABELS, labels)
        export_everything()


def active_people():
    now = time.time()
    return [{"client": c, "name": p["name"], "camera": p["camera"]} for c, p in PRESENCE.items() if now - p["seen"] <= ACTIVE_SECONDS]


def state():
    labels = load_labels()
    summary = {c: {"by": l["by"], "at": l["at"], "lane_counts": l["lane_counts"],
                   **{lane: sum(s["lane"] == lane for s in l["shapes"]) for lane in LANES}}
               for c, l in labels.items()}
    return {"labels": summary, "tunes": load_tunes(), "people": active_people()}


class Handler(SimpleHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        path = unquote(url.path)
        if path == "/":
            return picker.Handler.send_file(self, PAGE, "text/html")
        if path == "/api/cameras":
            return self.send_json({"cameras": CAMERAS, **state()})
        if path == "/api/state":
            return self.send_json(state())
        if path == "/api/label":
            camera = parse_qs(url.query).get("camera", [""])[0]
            label = load_labels().get(camera, {"shapes": [], "lane_counts": {lane: 0 for lane in LANES}})
            return self.send_json({**label, "ai": load_tunes().get(camera)})
        if path == "/api/dets":
            camera = parse_qs(url.query).get("camera", [""])[0]
            if camera not in CAMERA_IDS:
                return self.send_error(400, f"unknown camera {camera!r}")
            try:
                return self.send_json(detections_for(camera))
            except FileNotFoundError as error:
                return self.send_error(503, str(error))
        if path == "/api/masks":
            camera = parse_qs(url.query).get("camera", [""])[0]
            if camera not in CAMERA_IDS:
                return self.send_error(400, f"unknown camera {camera!r}")
            try:
                return self.send_json(detections_for(camera, MASKS, "SAM2 masks"))
            except FileNotFoundError as error:
                return self.send_error(503, str(error))
        if path.startswith("/img/"):
            camera, name = path[5:].split("/", 1)
            full = os.path.realpath(f"{picker.ROOT}/{camera}/{name}")
            if camera not in CAMERA_IDS or not full.startswith(os.path.realpath(picker.ROOT) + "/"):
                return self.send_error(403, f"image not allowed: {path}")
            return picker.Handler.send_file(self, full, "image/jpeg")
        self.send_error(404, f"unknown path {path}")

    def do_POST(self):
        path = urlparse(self.path).path
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        name = str(body.get("name", "")).strip()[:30]
        if not name:
            return self.send_error(400, "missing name")
        if path == "/api/heartbeat":
            PRESENCE[str(body.get("client"))[:64]] = {"name": name, "camera": body.get("camera"), "seen": time.time()}
            return self.send_json(state())
        if path == "/api/save":
            if body.get("camera") not in CAMERA_IDS:
                return self.send_error(400, f"camera not in want list: {body.get('camera')!r}")
            if not valid_shapes(body.get("shapes")):
                return self.send_error(400, f"shapes must be a list of {{lane: {LANES}, points: [[x,y],...] (>= 3)}}")
            if not valid_lane_counts(body.get("lane_counts")):
                return self.send_error(400, f"lane_counts must be {{incoming: int, outgoing: int}} each 0..{MAX_LANES}")
            save_label(body["camera"], body["shapes"], body["lane_counts"], name)
            return self.send_json(state())
        if path == "/api/save_ai":
            if body.get("camera") not in CAMERA_IDS:
                return self.send_error(400, f"camera not in want list: {body.get('camera')!r}")
            if not valid_ai(body.get("ai")):
                return self.send_error(400, f"ai must be {{conf: 0..1, nms: 0..1, classes: subset of {CLASSES}, road_only: bool}}")
            save_tune(body["camera"], body["ai"], name)
            return self.send_json(state())
        self.send_error(404, f"unknown path {path}")

    def log_message(self, fmt, *args):
        if "/api/heartbeat" not in self.requestline and "/api/state" not in self.requestline:
            super().log_message(fmt, *args)


if __name__ == "__main__":
    print(f"http://localhost:{PORT}  ({len(CAMERAS)} want cameras, labels saved to {LABELS})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
