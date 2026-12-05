import altair as alt
import pandas as pd
import streamlit as st

import charts
import lake


def citywide_grid():
    hours = lake.camera_hour()
    grid = hours.groupby(["date", "hour"], as_index=False).agg(vehicles=("vehicles", "mean"), rain=("rain", "max"))
    grid["label"] = pd.to_datetime(grid["date"]).dt.strftime("%a %d")
    return grid


def rain_marks(grid):
    wet = grid[grid["rain"] == 1]
    return alt.Chart(wet).mark_text(text="☂", fontSize=13, color="#1b4f9c").encode(x="hour:O", y=alt.Y("label:N", sort=None))


def rain_vs_dry(hours):
    hours = hours.assign(weather=hours["rain"].map({0: "Dry", 1: "Rain observed"}))
    by_hour = hours.groupby(["hour", "weather"], as_index=False)["vehicles"].mean()
    scale = alt.Scale(domain=["Dry", "Rain observed"], range=[charts.MUTED, "#1b4f9c"])
    return charts.lines(by_hour, "vehicles", "weather", scale, "Vehicles per frame")


def pm25_chart(hours):
    by_hour = hours.groupby(["date", "hour"], as_index=False)["pm25"].mean()
    by_hour["label"] = pd.to_datetime(by_hour["date"]).dt.strftime("%a %d")
    return alt.Chart(by_hour).mark_line(strokeWidth=2).encode(
        x=alt.X("hour:Q", axis=charts.HOUR_AXIS), y=alt.Y("pm25:Q", title="PM2.5 (µg/m³, model)"),
        color=alt.Color("label:N", sort=sorted(by_hour["label"].unique(), key=lambda d: d[-2:]), legend=alt.Legend(title=None, orient="right")),
        tooltip=["label", "hour", alt.Tooltip("pm25:Q", format=".1f")]).properties(height=300)


def render():
    st.title("Time & weather")
    grid = citywide_grid()
    st.subheader("Average traffic, every hour of the week")
    st.altair_chart(charts.heatmap(grid) + rain_marks(grid), width="stretch")
    st.caption("☂ = rain observed somewhere in Bangkok that hour (TMD SYNOP + airport METAR). Sat 29 and Sun 30 are the weekend.")
    hours = lake.camera_hour()
    left, right = st.columns(2)
    with left:
        st.subheader("Rain vs dry hours")
        st.altair_chart(rain_vs_dry(hours), width="stretch")
        rain = lake.insight("time_effects").set_index("term").loc["rain"]
        st.warning(f"Rain hours look {rain['pct']:+.1f}% quieter, but moving the rain to other days gives effects just as big. "
                   "With one week and one city-wide rain series, rain cannot be told apart from day-to-day noise.")
    with right:
        st.subheader("PM2.5 through the day")
        st.altair_chart(pm25_chart(hours), width="stretch")
        st.caption("No clear link between PM2.5 and vehicle counts in this week.")
