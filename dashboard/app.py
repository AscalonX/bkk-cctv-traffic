import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

DATA = "/home/ray/Chula/CCTV/data/context"
CAMERAS = "/home/ray/Chula/CCTV/data/cctv_info.csv"
COLORS = {"school": [0, 200, 255], "office": [255, 170, 0], "mall": [255, 60, 150], "camera": [140, 255, 90], "dropped": [150, 150, 150]}
MODES = ["Dots", "3D towers", "Heatmap"]
STYLES = {"Dark": "dark", "Light": "light", "Road": "road"}


@st.cache_data
def load_places(name):
    table = pd.read_csv(f"{DATA}/{name}", keep_default_na=False)
    if table.empty:
        raise RuntimeError(f"{DATA}/{name} has no rows")
    located = table[(table["lat"] != "") & (table["lon"] != "")].copy()
    located[["lat", "lon"]] = located[["lat", "lon"]].astype(float)
    return located


@st.cache_data
def load_cameras():
    table = pd.read_csv(CAMERAS, dtype={"camera_id": str})
    return pd.DataFrame({"group": "camera", "type": "cctv", "camera": table["camera_id"],
                         "name": "cam " + table["camera_id"] + " · " + table["location_en"].fillna(""),
                         "lat": table["latitude"], "lon": table["longitude"], "osm_url": ""})


def sidebar_filters(places):
    st.sidebar.header("Map")
    mode = st.sidebar.radio("View", MODES, horizontal=True)
    style = st.sidebar.radio("Base map", list(STYLES), horizontal=True)
    st.sidebar.header("Show")
    groups = st.sidebar.multiselect("Groups", ["school", "office", "mall"], default=["school", "mall"])
    in_groups = places[places["group"].isin(groups)]
    types = st.sidebar.multiselect("Types", sorted(in_groups["type"].unique()), default=sorted(in_groups["type"].unique()))
    search = st.sidebar.text_input("Name contains")
    show_cameras = st.sidebar.checkbox("CCTV cameras + area ring", value=True)
    radius = st.sidebar.slider("Camera area ring (m)", 200, 2000, 500, step=100)
    show_dropped = st.sidebar.checkbox("Dropped places (gray)", value=False)
    return mode, style, groups, types, search, show_cameras, radius, show_dropped


def pick(places, groups, types, search):
    chosen = places[places["group"].isin(groups) & places["type"].isin(types)]
    if search:
        text = chosen["name"] + " " + chosen["name_en"]
        chosen = chosen[text.str.contains(search, case=False, regex=False)]
    return chosen


def with_color(table, group_key):
    table = table.copy()
    table["color"] = [COLORS[group_key or g] for g in table["group"]]
    table["label"] = table["name"] + " (" + table["type"] + ")"
    return table


def dots(table, size):
    return pdk.Layer("ScatterplotLayer", data=table, get_position="[lon, lat]", get_fill_color="color",
                     get_radius=size, radius_min_pixels=3, radius_max_pixels=14, pickable=True, opacity=0.9,
                     stroked=True, get_line_color=[0, 0, 0], line_width_min_pixels=1)


def towers(table):
    return pdk.Layer("HexagonLayer", data=table, get_position="[lon, lat]", radius=500, elevation_scale=60,
                     elevation_range=[0, 1000], extruded=True, coverage=0.9, pickable=True, auto_highlight=True)


def heat(table):
    return pdk.Layer("HeatmapLayer", data=table, get_position="[lon, lat]", radius_pixels=40, intensity=1.2, threshold=0.05)


def rings(cameras, radius):
    return pdk.Layer("ScatterplotLayer", data=cameras, get_position="[lon, lat]", get_radius=radius,
                     get_fill_color=[140, 255, 90, 25], get_line_color=[140, 255, 90, 160],
                     stroked=True, filled=True, line_width_min_pixels=1, pickable=False)


def camera_markers(cameras):
    return pdk.Layer("ScatterplotLayer", data=cameras, get_position="[lon, lat]", get_radius=60,
                     radius_min_pixels=6, radius_max_pixels=12, get_fill_color=[140, 255, 90],
                     stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=2, pickable=True)


def camera_labels(cameras):
    return pdk.Layer("TextLayer", data=cameras, get_position="[lon, lat]", get_text="camera", get_size=13,
                     get_color=[255, 255, 255], get_pixel_offset=[0, -16], font_weight="bold",
                     font_settings={"sdf": True}, outline_width=3, outline_color=[0, 0, 0, 255])


def place_layers(mode, chosen):
    if mode == "3D towers":
        return [towers(chosen)]
    if mode == "Heatmap":
        return [heat(chosen)]
    return [dots(with_color(chosen, None), 80)]


def view_for(mode):
    pitch, bearing = (50, -20) if mode == "3D towers" else (0, 0)
    return pdk.ViewState(latitude=13.75, longitude=100.53, zoom=10.5, pitch=pitch, bearing=bearing)


def draw_map(layers, mode, style):
    tooltip = {"text": "{elevationValue} places here"} if mode == "3D towers" else {"text": "{label}\n{lat}, {lon}"}
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view_for(mode), map_style=STYLES[style], tooltip=tooltip), height=680)


def meters_between(lat, lon, lats, lons):
    dy = (lats - lat) * 111_320
    dx = (lons - lon) * 111_320 * np.cos(np.radians(lat))
    return np.hypot(dx, dy)


def places_near_cameras(cameras, chosen, radius):
    rows = []
    for camera in cameras.itertuples():
        near = chosen[meters_between(camera.lat, camera.lon, chosen["lat"].values, chosen["lon"].values) <= radius]
        counts = near["group"].value_counts()
        rows.append({"camera": camera.camera, "where": camera.name.split(" · ", 1)[-1],
                     "schools": int(counts.get("school", 0)), "offices": int(counts.get("office", 0)), "malls": int(counts.get("mall", 0)),
                     "total": len(near)})
    return pd.DataFrame(rows).sort_values("total", ascending=False)


def show_metrics(chosen):
    counts = chosen["group"].value_counts()
    columns = st.columns(4)
    columns[0].metric("Places shown", len(chosen))
    for column, group in zip(columns[1:], ["school", "office", "mall"]):
        column.metric(group.title() + "s", int(counts.get(group, 0)))


def show_table(chosen):
    columns = ["group", "type", "name", "name_en", "lat", "lon", "operator", "osm_url"]
    st.dataframe(chosen[columns], hide_index=True, width="stretch", height=420,
                 column_config={"osm_url": st.column_config.LinkColumn("OSM", display_text="open")})


def build_layers(mode, chosen, dropped, show_cameras, radius, show_dropped, groups, search):
    layers = place_layers(mode, chosen)
    if show_dropped:
        layers.append(dots(with_color(pick(dropped, groups, dropped["type"].unique(), search), "dropped"), 80))
    if show_cameras:
        cameras = with_color(load_cameras(), "camera")
        layers += [rings(cameras, radius), camera_markers(cameras), camera_labels(cameras)]
    return layers


def main():
    st.set_page_config(page_title="Bangkok places check", layout="wide")
    st.title("Bangkok schools, offices, malls")
    places, dropped = load_places("places_bangkok.csv"), load_places("places_dropped.csv")
    mode, style, groups, types, search, show_cameras, radius, show_dropped = sidebar_filters(places)
    chosen = pick(places, groups, types, search)
    show_metrics(chosen)
    st.caption("Source: OpenStreetMap · blue = school · orange = office · pink = mall · green = CCTV + area ring · gray = dropped")
    draw_map(build_layers(mode, chosen, dropped, show_cameras, radius, show_dropped, groups, search), mode, style)
    places_tab, cameras_tab = st.tabs(["Places", f"Places within {radius} m of each camera"])
    with places_tab:
        show_table(chosen)
    with cameras_tab:
        st.dataframe(places_near_cameras(load_cameras(), chosen, radius), hide_index=True, width="stretch", height=420)


main()
