import streamlit as st

from views import camera, findings, overview, places, quality, time_weather

PAGES = [
    st.Page(overview.render, title="Overview", icon=":material/dashboard:", url_path="overview", default=True),
    st.Page(camera.render, title="Camera explorer", icon=":material/videocam:", url_path="camera"),
    st.Page(time_weather.render, title="Time & weather", icon=":material/schedule:", url_path="time"),
    st.Page(places.render, title="Places", icon=":material/map:", url_path="places"),
    st.Page(findings.render, title="Findings", icon=":material/insights:", url_path="findings"),
    st.Page(quality.render, title="Data quality", icon=":material/verified:", url_path="quality"),
]


def main():
    st.set_page_config(page_title="Bangkok CCTV traffic", page_icon=":material/traffic:", layout="wide")
    st.navigation(PAGES).run()
    st.sidebar.caption("DSDE-CEDT 2026/1 · data: BMA CCTV, OpenStreetMap, Open-Meteo, TMD/METAR")


main()
