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
    cards[0].metric("Weekends", f"{time.loc['weekend', 'pct']:+.0f}%", "vehicles vs weekdays", delta_color="off")
    cards[1].metric("Weekday 17:00", f"{profile.set_index('hour').loc[17, 'weekday']:+.0f}%", "vs camera average", delta_color="off")
    cards[2].metric("Junction cameras", f"{place.loc['junction', 'pct']:+.0f}%", "more vehicles", delta_color="off")
    cards[3].metric("Near rail, morning rush", f"{mix.loc['rail_1000m:morning_rush', 'pct']:+.1f}%", "per extra step of stations", delta_color="off")


def story():
    st.markdown("""
1. **Weekends are quieter, mostly in the morning.** The 7:00 commute almost disappears on weekends; by noon the gap is small.
2. **Weekday traffic peaks at 17:00.**
3. **Junction cameras see more cars and fuller roads.**
4. **Wider roads carry more cars but are not fuller**, which confirms the occupancy measure removes road size.
5. **Near rail stations the morning rush is smaller**, which fits commuters taking the train.
6. **School areas show a 16:00 pick-up bump and a weaker evening rush.**
7. **Rain, payday and most points of interest show no reliable effect in one week.** Not enough evidence ≠ no effect.
""")
    st.caption("Panel regression with camera / time fixed effects, Driscoll-Kraay standard errors, Benjamini–Hochberg correction. Associations, not causes.")


def place_chart():
    place = lake.insight("place_effects").assign(label=lambda f: f["term"].map(PLACE_LABELS), significant=lambda f: f["p_bh"] < 0.05)
    st.altair_chart(charts.forest(place, "label", "pct", "ci_low", "ci_high", "significant", "% change in vehicles (95% CI)"), width="stretch")


def interaction_chart():
    mix = lake.insight("interactions").assign(label=lambda f: f["term"].map(INTERACTION_LABELS), significant=lambda f: f["p_bh"] < 0.05)
    st.altair_chart(charts.forest(mix, "label", "pct", "ci_low", "ci_high", "significant", "% change during the rush (95% CI)"), width="stretch")
    st.caption("Rail × evening and junction × evening do not survive two-way clustered errors; treat them as hints.")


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
