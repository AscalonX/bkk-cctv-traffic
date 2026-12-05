import streamlit as st

import charts
import lake

PLACE_LABELS = {"junction": "Junction camera", "lanes_total": "More lanes (+1 SD)", "rail_1000m": "Rail stations ≤ 1 km (+1 SD)",
                "offices_500m": "Offices ≤ 500 m (+1 SD)", "malls_clean_1000m": "Malls ≤ 1 km (+1 SD)",
                "schools_500m": "Schools ≤ 500 m (+1 SD)", "arterial": "Main road", "bus_stops_500m": "Bus stops ≤ 500 m (+1 SD)",
                "signals_500m": "Traffic signals ≤ 500 m (+1 SD)", "km_from_center": "Farther from center (+1 SD)"}
INTERACTION_LABELS = {"rail_1000m:morning_rush": "Near rail × morning rush", "rail_1000m:evening_rush": "Near rail × evening rush",
                      "lanes_total:evening_rush": "Wide road × evening rush", "junction:evening_rush": "Junction × evening rush"}


def headline_cards():
    time = lake.insight("time_effects").set_index("term")
    place = lake.insight("place_effects").set_index("term")
    mix = lake.insight("interactions").set_index("term")
    profile = lake.insight("hour_profile")
    cards = st.columns(4)
    cards[0].metric("Weekend vs weekday", f"{time.loc['weekend', 'pct']:+.0f}%")
    cards[1].metric("Weekday 17:00 vs camera average", f"{profile.set_index('hour').loc[17, 'weekday']:+.0f}%")
    cards[2].metric("Junction vs non-junction", f"{place.loc['junction', 'pct']:+.0f}%")
    cards[3].metric("Morning rush near rail (per +1 SD stations)", f"{mix.loc['rail_1000m:morning_rush', 'pct']:+.1f}%")


def story():
    st.markdown("""
1. **Weekends have about 23% fewer vehicles**, with the biggest gap in the early morning, which fits a much smaller weekend commute.
2. **Weekday traffic peaks at 17:00.**
3. **Junction cameras see more vehicles and higher road occupancy** (holds with medium-confidence capacity only and without the two mislabeled cameras).
4. **Wider roads carry more vehicles but are not clearly fuller**, consistent with the occupancy proxy partly adjusting for road size.
5. **Near rail stations the weekday morning rush is smaller**; on weekends the pattern is significantly weaker. This fits commuters using the train but does not prove it.
6. **School areas have a weaker evening rush (17:00–19:00).** The 16:00 pick-up bump is only a hint (not significant after correction).
7. **Rain, payday and most points of interest show no reliable association in one week.** Not enough evidence ≠ no effect.
""")
    st.caption("Panel regression with camera / time fixed effects, Driscoll-Kraay standard errors, Benjamini–Hochberg correction. "
               "% = change in the conditional geometric mean of vehicles. Exploratory associations from one week, not causes.")


def place_chart():
    place = lake.insight("place_effects").assign(label=lambda f: f["term"].map(PLACE_LABELS), significant=lambda f: f["p_bh"] < 0.05)
    st.altair_chart(charts.forest(place, "label", "pct", "ci_low", "ci_high", "significant", "% change in vehicles (95% CI)"), width="stretch")


def interaction_chart():
    mix = lake.insight("interactions").assign(label=lambda f: f["term"].map(INTERACTION_LABELS), significant=lambda f: f["p_bh"] < 0.05)
    st.altair_chart(charts.forest(mix, "label", "pct", "ci_low", "ci_high", "significant", "% change during the rush (95% CI)"), width="stretch")
    st.caption("Rail × evening and junction × evening do not survive two-way clustered errors; treat them as hints.")


def school_note():
    school = lake.insight("school_by_hour").set_index("hour")
    held = [f"{h}:00" for h in school.index if school.loc[h, "p_bh"] < 0.05]
    return f"Significant after correction over 14 hours (BH): {', '.join(held)}. 16:00 is +{school.loc[16, 'pct']:.1f}% but p_bh {school.loc[16, 'p_bh']:.3f}."


def render():
    st.title("Findings")
    headline_cards()
    story()
    left, right = st.columns(2)
    with left:
        st.subheader("Place effects")
        st.caption("Blue = significant after correction. Each camera compared with others at the same moment.")
        place_chart()
    with right:
        st.subheader("Who gets a smaller rush hour")
        interaction_chart()
    left, right = st.columns(2)
    with left:
        st.subheader("Weekend vs weekday, hour by hour")
        st.altair_chart(charts.band(lake.insight("weekend_by_hour"), "Weekend vs weekday (%)", charts.WEEKEND), width="stretch")
    with right:
        st.subheader("School areas vs noon")
        st.altair_chart(charts.band(lake.insight("school_by_hour"), "% vs noon per +1 SD schools"), width="stretch")
        st.caption(school_note())
