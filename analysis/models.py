import itertools

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS
from statsmodels.stats.multitest import multipletests

from data import PLACE, indexed

HOURS = "C(hour, Treatment(12))"
WEATHER = "rain + rain_prev + temp + pm25"
TIME_TERMS = ["weekend", "rain", "rain_prev", "temp", "pm25"]
INTERACTIONS = ["rail_1000m:morning_rush", "rail_1000m:evening_rush", "lanes_total:evening_rush", "junction:evening_rush"]
DK = {"cov_type": "kernel", "kernel": "bartlett", "bandwidth": 6}


def pct(b):
    return 100 * (np.exp(b) - 1)


def sample(fit):
    return {"obs": int(fit.nobs), "cameras": int(fit.entity_info["total"])}


def bh(p):
    return multipletests(p, method="fdr_bh")[1]


def camera_fe(data, extra="", outcome="log_vehicles", weather=True, cov=DK):
    rhs = " + ".join(x for x in (HOURS, "weekend" if data["weekend"].nunique() > 1 else "", WEATHER if weather else "", extra) if x)
    model = PanelOLS.from_formula(f"{outcome} ~ {rhs} + EntityEffects", indexed(data), drop_absorbed=True)
    return model.fit(**cov)


def time_effects(data):
    fit = camera_fe(data)
    b, se = fit.params[TIME_TERMS], fit.std_errors[TIME_TERMS]
    table = pd.DataFrame({"pct": pct(b), "ci_low": pct(b - 1.96 * se), "ci_high": pct(b + 1.96 * se), "p": fit.pvalues[TIME_TERMS]})
    return table.assign(**sample(fit)).round(3)


def weekend_randomization(data):
    dates = sorted(data["date"].unique())
    observed = camera_fe(data).params["weekend"]
    null = [camera_fe(data.assign(weekend=data["date"].isin(pair).astype(int))).params["weekend"] for pair in itertools.combinations(dates, 2)]
    return {"weekend_pct": round(pct(observed), 2), "rank_most_negative": int(np.sum(np.array(null) <= observed)), "of_pairs": len(null)}


def shifted_rain(data, hourly, start, shift):
    moved = hourly.copy()
    moved.index = moved.index + pd.Timedelta(days=shift)
    moved.index = moved.index - pd.to_timedelta(((moved.index.normalize() - start).days // 7) * 7, unit="D")
    return data.drop(columns=["rain", "rain_prev"]).merge(moved, left_on="hour_start", right_index=True)


def common_rows(frames):
    keys = set.intersection(*(set(zip(f["camera"], f["hour_start"])) for f in frames))
    return [f[[k in keys for k in zip(f["camera"], f["hour_start"])]] for f in frames]


def rain_placebo(data):
    hourly = data.drop_duplicates("hour_start").set_index("hour_start")[["rain", "rain_prev"]]
    start = data["hour_start"].dt.normalize().min()
    frames = common_rows([data] + [shifted_rain(data, hourly, start, shift) for shift in range(1, 7)])
    fits = [camera_fe(f) for f in frames]
    return {"common_sample": sample(fits[0]), "rain_pct": round(pct(fits[0].params["rain"]), 2),
            "placebo_pcts": [round(pct(f.params["rain"]), 2) for f in fits[1:]],
            "placebo_more_negative": int(sum(f.params["rain"] <= fits[0].params["rain"] for f in fits[1:]))}


def hour_profile(data, weekend):
    part = data[data["weekend"] == weekend]
    within = part["log_vehicles"] - part.groupby("camera")["log_vehicles"].transform("mean")
    return pct(within.groupby(part["hour"]).mean()).round(2)


def weekend_by_hour(data):
    terms = []
    for h in range(6, 21):
        data[f"wk_h{h}"] = data["weekend"] * (data["hour"] == h)
        terms.append(f"wk_h{h}")
    fit = PanelOLS.from_formula(f"log_vehicles ~ {HOURS} + {WEATHER} + {' + '.join(terms)} + EntityEffects", indexed(data), drop_absorbed=True).fit(**DK)
    b, se = fit.params[terms], fit.std_errors[terms]
    return pd.DataFrame({"hour": range(6, 21), "pct": pct(b).values, "low": pct(b - 1.96 * se).values, "high": pct(b + 1.96 * se).values}).assign(**sample(fit))


def place_counts(data):
    fit = PanelOLS.from_formula(f"log_vehicles ~ {' + '.join(PLACE)} + TimeEffects", indexed(data)).fit(cov_type="clustered", cluster_entity=True)
    b, se = fit.params[PLACE], fit.std_errors[PLACE]
    table = pd.DataFrame({"pct": pct(b), "ci_low": pct(b - 1.96 * se), "ci_high": pct(b + 1.96 * se), "p": fit.pvalues[PLACE]})
    table["p_bh"] = bh(table["p"])
    return table.assign(**sample(fit)).round(3)


def place_occupancy(data, side="incoming"):
    part = data.dropna(subset=[f"{side}_occupancy"])
    fit = PanelOLS.from_formula(f"{side}_occupancy ~ {' + '.join(PLACE)} + TimeEffects", indexed(part)).fit(cov_type="clustered", cluster_entity=True)
    b, se = fit.params[PLACE], fit.std_errors[PLACE]
    mean = part[f"{side}_occupancy"].mean()
    table = pd.DataFrame({"points": b, "ci_low": b - 1.96 * se, "ci_high": b + 1.96 * se,
                          "pct_of_mean": 100 * b / mean, "p": fit.pvalues[PLACE]})
    table["p_bh"] = bh(table["p"])
    return table.assign(**sample(fit)).round(4), round(mean, 4)


def interactions(data, cov=DK):
    fit = camera_fe(data, " + ".join(INTERACTIONS), cov=cov)
    b, se = fit.params[INTERACTIONS], fit.std_errors[INTERACTIONS]
    table = pd.DataFrame({"pct": pct(b), "ci_low": pct(b - 1.96 * se), "ci_high": pct(b + 1.96 * se), "p": fit.pvalues[INTERACTIONS]})
    table["p_bh"] = bh(table["p"])
    return table.assign(**sample(fit)).round(4)


def school_by_hour(data):
    terms = []
    for v in ("schools_500m", "rail_1000m", "lanes_total"):
        for h in range(6, 21):
            if h == 12:
                continue
            data[f"{v}_h{h}"] = data[v] * (data["hour"] == h)
            terms.append(f"{v}_h{h}")
    fit = camera_fe(data, " + ".join(terms))
    school = [t for t in terms if t.startswith("schools")]
    rows = pd.DataFrame([{"hour": int(t.split("_h")[1]), "pct": pct(fit.params[t]), "low": pct(fit.params[t] - 1.96 * fit.std_errors[t]),
                          "high": pct(fit.params[t] + 1.96 * fit.std_errors[t]), "p": fit.pvalues[t]} for t in school])
    rows["p_bh"] = bh(rows["p"])
    noon = pd.DataFrame([{"hour": 12, "pct": 0.0, "low": 0.0, "high": 0.0, "p": np.nan, "p_bh": np.nan}])
    return pd.concat([rows, noon]).sort_values("hour").reset_index(drop=True).assign(**sample(fit))
