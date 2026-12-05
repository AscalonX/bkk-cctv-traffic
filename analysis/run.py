import time

import pandas as pd

import charts
import checks
import data as d
import models as m

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", None)


def section(title, value):
    return f"== {title}\n{value}\n"


def sample_sizes(final):
    rows = {"vehicle models (time, place, interactions, school)": m.time_effects(final).iloc[0],
            "incoming occupancy": m.place_occupancy(final, "incoming")[0].iloc[0],
            "outgoing occupancy": m.place_occupancy(final, "outgoing")[0].iloc[0]}
    table = pd.DataFrame({k: {"cameras": int(v["cameras"]), "camera-hours": int(v["obs"])} for k, v in rows.items()}).T
    note = ("Occupancy needs a labeled road direction and a capacity estimate; some cameras show only one direction "
            "(one-way roads or the far side out of view), so outgoing occupancy covers fewer cameras.")
    return f"{table.to_string()}\n{note}"


def analysis(final):
    occupancy, occupancy_mean = m.place_occupancy(final)
    return [section("Sample", f"{len(final)} camera-hours, {final['camera'].nunique()} cameras, dates {final['date'].min()}..{final['date'].max()}"),
            section("Sample size of every model", sample_sizes(final)),
            section("Time effects (camera FE, Driscoll-Kraay bw6), % change in the geometric mean of vehicles", m.time_effects(final)),
            section("Weekend randomization (all 2-day pairs)", m.weekend_randomization(final)),
            section("Rain placebo (rain series shifted by whole days; all models on one common sample)", m.rain_placebo(final)),
            section("Weekday hour profile (% vs camera mean)", m.hour_profile(final, 0).to_string()),
            section("Weekend vs weekday by hour (camera FE, DK 95% CI)", m.weekend_by_hour(final.copy()).round(2).to_string(index=False)),
            section("Place effects on log(vehicles) (time FE, camera-cluster SE, BH); continuous vars per 1 SD", m.place_counts(final)),
            section(f"Place effects on incoming occupancy, in occupancy points (mean occupancy = {occupancy_mean})", occupancy),
            section("Interactions per 1 SD (camera FE, DK bw6, BH)", m.interactions(final)),
            section("School effect by hour vs noon, per 1 SD schools (controls: rail x hour, lanes x hour; p_bh over 14 hours)", m.school_by_hour(final).round(4).to_string(index=False))]


def robustness(final):
    compare, counts, weekend = checks.selection(final)
    return [section("Check: rail x rush with center/office x rush controls", checks.rail_controls(final)),
            section("Check: rail x morning rush, weekdays vs weekends (no weather: only 2 weekend days)", checks.rail_weekday_weekend(final)),
            section("Check: ceiling (camera busyness x rush)", checks.ceiling(final)),
            section("Check: p-values under other standard errors (BH within each SE choice)", checks.bandwidths(final)),
            section("Check: rail x morning rush x weekend (does the rail effect differ on weekends?)", checks.rail_triple(final)),
            section("Check: rail x morning rush with other station buffers (per 1 SD stations)", checks.rail_buffers(final)),
            section("Check: junction occupancy using only medium-confidence capacity cameras", checks.capacity_confidence(final)),
            section("Check: key results without cameras 112 and 169 (known wrong road labels)", checks.without_cameras(final)),
            section("Check: vehicle place effects on the incoming-occupancy sample (common sample)", checks.occupancy_sample(final)),
            section("Check: road capacity sensitivity (random +-30% per camera-direction)", checks.capacity_sensitivity(final)),
            section(f"Check: selection, picked vs not picked cameras {counts}", compare),
            section("Check: selection, weekend effect with old v1 counts", weekend)]


def figures(final):
    cams = final["camera"].nunique()
    return [charts.hour_profile(m.hour_profile(final, 0), m.hour_profile(final, 1), cams),
            charts.band(m.weekend_by_hour(final.copy()), "Weekend drop follows commute hours", f"Camera FE + weather, Driscoll-Kraay 95% CI, {cams} cameras",
                        "Weekend vs weekday (%)", "fig2_weekend_by_hour.png", charts.ORANGE),
            charts.band(m.school_by_hour(final.copy()), "School areas: bump at 16:00, weaker evening rush",
                        f"Per 1 SD schools within 500 m vs noon; controls rail x hour, lanes x hour; DK 95% CI; {cams} cameras",
                        "% vs noon", "fig3_school_by_hour.png", mark=(16, "16:00 pickup bump")),
            charts.occupancy_profile(final),
            charts.place_effects(m.place_counts(final), cams)]


def insight_tables(final):
    return {"time_effects": m.time_effects(final).rename_axis("term").reset_index(),
            "place_effects": m.place_counts(final).rename_axis("term").reset_index(),
            "interactions": m.interactions(final).rename_axis("term").reset_index(),
            "hour_profile": pd.DataFrame({"weekday": m.hour_profile(final, 0), "weekend": m.hour_profile(final, 1)}).rename_axis("hour").reset_index(),
            "weekend_by_hour": m.weekend_by_hour(final.copy()),
            "school_by_hour": m.school_by_hour(final.copy())}


def main():
    start = time.time()
    d.OUTPUTS.mkdir(exist_ok=True)
    charts.use_font()
    final = d.final_panel()
    text = "\n".join(analysis(final) + robustness(final))
    (d.OUTPUTS / "results.txt").write_text(text)
    paths = figures(final)
    d.write_insights(insight_tables(final))
    print(text)
    print("figures:", *[p.name for p in paths], f"\nfinished in {time.time() - start:.0f}s")


if __name__ == "__main__":
    main()
