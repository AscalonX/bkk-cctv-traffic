import numpy as np
import pandas as pd

import data as d
import models as m

CAPACITY_DRAWS = 200
CAPACITY_NOISE = 0.30


def rail_controls(data):
    extra = ["km_from_center:morning_rush", "km_from_center:evening_rush", "offices_500m:morning_rush", "offices_500m:evening_rush"]
    fit = m.camera_fe(data, " + ".join(m.INTERACTIONS[:2] + extra))
    return {t: (round(m.pct(fit.params[t]), 2), round(fit.pvalues[t], 4)) for t in m.INTERACTIONS[:2] + extra}


def rail_weekday_weekend(data):
    out = {}
    for name, part in (("weekday", data[data["weekend"] == 0]), ("weekend", data[data["weekend"] == 1])):
        fit = m.camera_fe(part, "rail_1000m:morning_rush", weather=False)
        out[name] = (round(m.pct(fit.params["rail_1000m:morning_rush"]), 2), round(fit.pvalues["rail_1000m:morning_rush"], 4))
    return out


def ceiling(data):
    cams = data.groupby("camera")["log_vehicles"].mean()
    data = data.assign(busy=data["camera"].map((cams - cams.mean()) / cams.std()))
    terms = m.INTERACTIONS[:3] + ["busy:morning_rush", "busy:evening_rush"]
    fit = m.camera_fe(data, " + ".join(terms))
    return {t: (round(m.pct(fit.params[t]), 2), round(fit.pvalues[t], 4)) for t in terms}


def bandwidths(data):
    rows = {}
    for bw in (3, 6, 12):
        cov = {**m.DK, "bandwidth": bw}
        fit = m.camera_fe(data, " + ".join(m.INTERACTIONS), cov=cov)
        rows[f"DK bw{bw}"] = {t: round(fit.pvalues[t], 4) for t in ["weekend", *m.INTERACTIONS]}
    fit = m.camera_fe(data, " + ".join(m.INTERACTIONS), cov={"cov_type": "clustered", "cluster_entity": True, "cluster_time": True})
    rows["two-way cluster"] = {t: round(fit.pvalues[t], 4) for t in ["weekend", *m.INTERACTIONS]}
    return pd.DataFrame(rows)


def random_scale(cameras, rng):
    return pd.DataFrame({"camera": cameras, **{f"{s}_scale": rng.uniform(1 - CAPACITY_NOISE, 1 + CAPACITY_NOISE, len(cameras)) for s in d.SIDES}})


def capacity_sensitivity(data):
    rng = np.random.default_rng(0)
    cams = sorted(data["camera"].unique())
    base = data.drop(columns=[f"{s}_capacity" for s in d.SIDES])
    rows = []
    for _ in range(CAPACITY_DRAWS):
        table, _ = m.place_occupancy(d.with_occupancy(base, random_scale(cams, rng)))
        rows.append({"junction_points": table.loc["junction", "points"], "junction_sig": table.loc["junction", "p_bh"] < 0.05,
                     "lanes_points": table.loc["lanes_total", "points"], "rail_points": table.loc["rail_1000m", "points"]})
    runs = pd.DataFrame(rows)
    return {"draws": CAPACITY_DRAWS, "noise": f"each camera-direction capacity x U({1 - CAPACITY_NOISE}, {1 + CAPACITY_NOISE})",
            "junction_points_median": round(runs["junction_points"].median(), 4),
            "junction_points_5_95": [round(runs["junction_points"].quantile(q), 4) for q in (0.05, 0.95)],
            "junction_significant_share": round(runs["junction_sig"].mean(), 3),
            "lanes_points_5_95": [round(runs["lanes_points"].quantile(q), 4) for q in (0.05, 0.95)],
            "rail_points_5_95": [round(runs["rail_points"].quantile(q), 4) for q in (0.05, 0.95)]}


def selection(final):
    v1 = d.read_panel("panel_v1_yolo_rfdetr_100cams.csv")
    feats = d.features()
    picked = set(final["camera"])
    cams = v1.groupby("camera")["vehicles"].mean().rename("v1_mean_vehicles").reset_index().merge(feats, on="camera")
    cams["picked"] = cams["camera"].isin(picked)
    compare = cams.groupby("picked")[["v1_mean_vehicles", "rail_1000m", "lanes_total", "arterial", "bus_stops_500m", "dist_rail_m"]].mean().round(2)
    v1 = v1.dropna(subset=["rain_prev"]).assign(log_vehicles=lambda t: np.log(t["vehicles"]))
    weekend = {name: round(m.pct(m.camera_fe(part).params["weekend"]), 2)
               for name, part in (("all 100 cams (v1 counts)", v1), ("final 72 cams (v1 counts)", v1[v1["camera"].isin(picked)]))}
    return compare, {"picked": len(picked), "not_picked": int((~cams["picked"]).sum())}, weekend
