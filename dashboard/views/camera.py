import pandas as pd
import streamlit as st

import charts
import lake

MIX = ["car", "motorcycle", "bus", "truck"]
MIX_COLORS = ["#2a78d6", "#8fb8ea", "#eb6834", "#f2a782"]


def pick_camera(summary):
    labels = dict(zip("cam " + summary["camera"] + " · " + summary["name"], summary["camera"]))
    return labels[st.selectbox("Camera (sorted by traffic)", list(labels))]


def facts(row):
    cards = st.columns(4)
    cards[0].metric("Vehicles per frame", f"{row['avg_vehicles']:.1f}")
    cards[1].metric("Weekday peak", f"{int(row['weekday_peak_hour'])}:00")
    cards[2].metric("Weekend vs weekday", f"{100 * row['weekend_change']:+.0f}%")
    cards[3].metric("Heavy vehicles", f"{100 * row['heavy_share']:.0f}%")
    more = st.columns(4)
    more[0].metric("Junction", {1.0: "Yes", 0.0: "No"}.get(row["junction"], "?"))
    more[1].metric("Lanes (labeled)", "?" if pd.isna(row["lanes_total"]) else f"{int(row['lanes_total'])}")
    more[2].metric("Rail stations ≤ 1 km", f"{int(row['rail_1000m'])}")
    more[3].metric("Road occupancy in / out", occupancy_text(row))


def occupancy_text(row):
    parts = [row["incoming_occupancy"], row["outgoing_occupancy"]]
    return " / ".join("–" if pd.isna(p) else f"{100 * p:.0f}%" for p in parts)


def hour_charts(camera):
    profile = charts.day_type(lake.hour_profile().query("camera == @camera"))
    st.altair_chart(charts.lines(profile, "vehicles", "day", charts.DAY_TYPE, "Vehicles per frame"), width="stretch")
    weekday = profile[profile["weekend"] == 0].melt(id_vars="hour", value_vars=["incoming_occupancy", "outgoing_occupancy"], var_name="side", value_name="occupancy")
    weekday = weekday.dropna().assign(side=lambda f: f["side"].str.split("_").str[0].str.title(), occupancy=lambda f: 100 * f["occupancy"])
    if not weekday.empty:
        st.markdown("**Weekday road occupancy (% of capacity)**")
        st.altair_chart(charts.lines(weekday, "occupancy", "side", charts.SIDE, "% of road capacity"), width="stretch")


def day_chart(camera):
    hours = lake.camera_hour().query("camera == @camera")
    days = hours.groupby("date", as_index=False)["vehicles"].mean()
    days["date"] = pd.to_datetime(days["date"])
    st.altair_chart(charts.daily(days), width="stretch")


def mix_chart(camera):
    hours = lake.camera_hour().query("camera == @camera")
    mix = pd.DataFrame([{"label": "mix", **{k: round(hours[k].mean(), 2) for k in MIX}}])
    st.altair_chart(charts.stacked_bars(mix, "label", MIX, MIX_COLORS, "Vehicles per frame"), width="stretch")


def cleaning_note(camera):
    row = lake.cleaning().set_index("camera").loc[camera]
    removed = row["images"] - row["kept"]
    st.caption(f"Cleaning: {row['images']} images → {row['kept']} kept · removed {removed} "
               f"(blank {row['blank']}, frozen {row['frozen']}, test pattern {row['test_pattern']}, solid color {row['solid_color']})")


def render():
    st.title("Camera explorer")
    summary = lake.camera_summary()
    camera = pick_camera(summary)
    row = summary.set_index("camera").loc[camera]
    left, right = st.columns([2, 3])
    with left:
        st.image(str(lake.camera_image(camera)), caption=f"cam {camera}, weekday around noon (real frame)", width="stretch")
        cleaning_note(camera)
        st.pydeck_chart(charts.camera_map(summary, "avg_vehicles", "vehicles", selected=camera), height=260)
    with right:
        facts(row)
        st.markdown("**Traffic by hour**")
        hour_charts(camera)
    left, right = st.columns(2)
    with left:
        st.markdown("**Day by day**")
        day_chart(camera)
    with right:
        st.markdown("**Vehicle mix**")
        mix_chart(camera)
