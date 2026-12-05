import streamlit as st

import charts
import lake

MAP_METRICS = {"Average vehicles per frame": ("avg_vehicles", "vehicles"),
               "Weekend change (%)": ("weekend_change_pct", "weekend change %"),
               "Road occupancy, incoming": ("incoming_occupancy", "incoming occupancy")}


def kpis():
    cleaning, summary = lake.cleaning(), lake.camera_summary()
    effects = lake.insight("time_effects").set_index("term")
    profile = lake.insight("hour_profile")
    peak = int(profile.loc[profile["weekday"].idxmax(), "hour"])
    cards = st.columns(6)
    cards[0].metric("Images scanned", f"{cleaning['images'].sum():,}")
    cards[1].metric("Clean frames used", f"{cleaning.loc[cleaning['analyzed'], 'kept'].sum():,}")
    cards[2].metric("Cameras analyzed", f"{len(summary)}")
    cards[3].metric("Camera-hours", f"{summary['hours'].sum():,}")
    cards[4].metric("Weekday peak hour", f"{peak}:00", help=f"{profile['weekday'].max():+.0f}% vehicles vs the camera's own average")
    cards[5].metric("Weekend vs weekday", f"{effects.loc['weekend', 'pct']:+.0f}%", help="Camera fixed-effects model, 95% CI in Findings")


def city_map(summary):
    choice = st.radio("Color the map by", list(MAP_METRICS), horizontal=True)
    column, label = MAP_METRICS[choice]
    st.pydeck_chart(charts.camera_map(summary.dropna(subset=[column]), column, label), height=460)
    st.caption("Bigger, darker dot = higher value. Hover a dot to see the camera.")


def citywide_hours():
    profile = charts.day_type(lake.hour_profile())
    citywide = profile.groupby(["day", "hour"], as_index=False)["vehicles"].mean()
    st.altair_chart(charts.lines(citywide, "vehicles", "day", charts.DAY_TYPE, "Vehicles per frame (camera average)"), width="stretch")


def busiest(summary):
    top = summary.head(10).assign(label=lambda f: "cam " + f["camera"] + " · " + f["name"].str.slice(0, 34))
    st.altair_chart(charts.ranked_bars(top, "label", "avg_vehicles", "Vehicles per frame"), width="stretch")


def render():
    st.title("Bangkok CCTV traffic")
    st.caption("76 BMA cameras counted (72 used in the models) · 25–31 Aug 2026 · 06:00–21:00 · one frame every ~10 minutes, counted by Co-DETR")
    kpis()
    summary = lake.camera_summary().assign(weekend_change_pct=lambda f: 100 * f["weekend_change"])
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Where the traffic is")
        city_map(summary)
    with right:
        st.subheader("Busiest cameras")
        busiest(summary)
    st.subheader("When the traffic is: weekday vs weekend")
    citywide_hours()
    st.info("Weekday traffic peaks at **17:00**. Weekends have about a quarter fewer vehicles, with the **biggest gap in the early morning**.")
