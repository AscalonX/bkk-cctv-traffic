import pandas as pd
import streamlit as st

import charts
import lake

STATUSES = ["blank", "frozen", "test_pattern", "solid_color"]
STATUS_COLORS = ["#9a9a95", "#eb6834", "#ff5347", "#7a3b9c"]


def funnel():
    cleaning = lake.cleaning()
    analyzed = cleaning[cleaning["analyzed"]]
    steps = pd.DataFrame({
        "step": ["1. Images scraped (100 cameras)", "2. Images of the 76 cameras the team picked", "3. Clean frames after health check",
                 "4. Camera-hours (≥ 2 frames)"],
        "count": [cleaning["images"].sum(), analyzed["images"].sum(), analyzed["kept"].sum(), lake.camera_summary()["hours"].sum()]})
    st.altair_chart(charts.ranked_bars(steps, "step", "count", "Rows", fmt=",", row_height=56), width="stretch")


def per_camera():
    cleaning = lake.cleaning()
    removed = cleaning.assign(removed=cleaning["images"] - cleaning["kept"]).sort_values("removed", ascending=False)
    worst = removed.head(15).assign(label=lambda f: "cam " + f["camera"])
    st.altair_chart(charts.stacked_bars(worst, "label", STATUSES, STATUS_COLORS, "Images removed"), width="stretch")


def render():
    st.title("Data quality & lineage")
    st.markdown("Every image is checked from its pixels before counting: **blank** (no contrast), **solid color**, "
                "**test pattern** (color bars), **frozen** (same picture as the frame before).")
    left, right = st.columns(2)
    with left:
        st.subheader("From images to analysis rows")
        funnel()
    with right:
        st.subheader("Cameras with the most removed frames")
        per_camera()
    st.subheader("DuckLake tables")
    st.caption("bronze = raw as scraped/detected · silver = cleaned and typed · gold = analysis and dashboard tables · insights = model results")
    tables = lake.lake_tables()
    st.dataframe(tables, hide_index=True, width="stretch", height=36 * len(tables) + 40,
                 column_config={"rows": st.column_config.NumberColumn(format="localized")})
