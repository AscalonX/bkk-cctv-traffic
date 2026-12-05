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


SE_CHOICES = {"DK bw3": {**m.DK, "bandwidth": 3}, "DK bw6": m.DK, "DK bw12": {**m.DK, "bandwidth": 12},
              "two-way cluster": {"cov_type": "clustered", "cluster_entity": True, "cluster_time": True}}


def bandwidths(data):
    terms = ["weekend", *m.INTERACTIONS]
    rows = {}
    for name, cov in SE_CHOICES.items():
        p = m.camera_fe(data, " + ".join(m.INTERACTIONS), cov=cov).pvalues[terms]
        rows[f"{name} p"] = p.round(4)
        rows[f"{name} p_bh"] = pd.Series(m.bh(p), index=terms).round(4)
    return pd.DataFrame(rows)


def rail_triple(data):
    terms = ["rail_1000m:morning_rush", "rail_1000m:weekend", "morning_rush:weekend", "rail_1000m:morning_rush:weekend"]
    fit = m.camera_fe(data, " + ".join(terms))
    rows = {t: {"pct": round(m.pct(fit.params[t]), 2), "ci": [round(m.pct(fit.params[t] + z * fit.std_errors[t]), 2) for z in (-1.96, 1.96)],
                "p": round(fit.pvalues[t], 4)} for t in terms if t in fit.params}
    return {"note": "rail_1000m:morning_rush = weekday effect; the triple term = weekend minus weekday", **rows, **m.sample(fit)}


def standardized(data, column):
    cams = data.groupby("camera")[column].first()
    return (data[column] - cams.mean()) / cams.std()


def rail_buffers(data):
    feats = d.features()[["camera", "rail_500m", "rail_700m"]]
    data = data.drop(columns=["rail_500m", "rail_700m"], errors="ignore").merge(feats, on="camera", how="left")
    out = {}
    for column in ("rail_500m", "rail_700m", "rail_1000m_raw"):
        trial = data.assign(rail_z=standardized(data, column))
        fit = m.camera_fe(trial, "rail_z:morning_rush")
        out[column.replace("_raw", "")] = (round(m.pct(fit.params["rail_z:morning_rush"]), 2), round(fit.pvalues["rail_z:morning_rush"], 4))
    return out


def capacity_confidence(data):
    medium = d.capacities().query("capacity_confidence == 'medium'")["camera"]
    table, mean = m.place_occupancy(data[data["camera"].isin(medium)])
    return {"cameras_medium_confidence": int(medium.nunique()), "mean_occupancy": mean,
            "junction_points": table.loc["junction", ["points", "ci_low", "ci_high", "p_bh"]].round(4).to_dict(),
            **table[["obs", "cameras"]].iloc[0].astype(int).to_dict()}


def key_results(data):
    weekend = m.time_effects(data).loc["weekend"]
    place = m.place_counts(data)
    mix = m.interactions(data)
    school = m.school_by_hour(data.copy()).set_index("hour")
    return {"weekend_pct": weekend["pct"], "junction_pct": place.loc["junction", "pct"], "junction_p_bh": place.loc["junction", "p_bh"],
            "lanes_pct": place.loc["lanes_total", "pct"], "rail_morning_pct": mix.loc["rail_1000m:morning_rush", "pct"],
            "rail_morning_p_bh": mix.loc["rail_1000m:morning_rush", "p_bh"], "lanes_evening_pct": mix.loc["lanes_total:evening_rush", "pct"],
            "school_16_pct": round(school.loc[16, "pct"], 2), "school_16_p_bh": round(school.loc[16, "p_bh"], 4),
            "school_17_p_bh": round(school.loc[17, "p_bh"], 4), "obs": int(weekend["obs"]), "cameras": int(weekend["cameras"])}


def without_cameras(data, cameras=("112", "169")):
    return pd.DataFrame({"all cameras": key_results(data), f"without {', '.join(cameras)}": key_results(data[~data["camera"].isin(cameras)])})


def occupancy_sample(data):
    part = data.dropna(subset=["incoming_occupancy"])
    full, common = m.place_counts(data), m.place_counts(part)
    rows = ["junction", "lanes_total", "rail_1000m"]
    return pd.DataFrame({"vehicles, all cams": full.loc[rows, "pct"], "vehicles, occupancy sample": common.loc[rows, "pct"],
                         "p_bh, occupancy sample": common.loc[rows, "p_bh"]}).assign(
        cams_all=int(full["cameras"].iloc[0]), cams_occupancy=int(common["cameras"].iloc[0]))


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
