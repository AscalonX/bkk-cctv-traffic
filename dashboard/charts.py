import altair as alt
import pandas as pd
import pydeck as pdk

WEEKDAY, WEEKEND = "#2a78d6", "#eb6834"
INCOMING, OUTGOING = "#2a78d6", "#eb6834"
ACCENT, MUTED = "#ff5347", "#9a9a95"
DAY_TYPE = alt.Scale(domain=["Weekday", "Weekend"], range=[WEEKDAY, WEEKEND])
SIDE = alt.Scale(domain=["Incoming", "Outgoing"], range=[INCOMING, OUTGOING])
HOUR_AXIS = alt.Axis(values=list(range(6, 21, 2)), labelExpr="datum.value + ':00'", title=None)


def day_type(frame):
    return frame.assign(day=frame["weekend"].map({0: "Weekday", 1: "Weekend"}))


def lines(frame, y, color, scale, y_title):
    base = alt.Chart(frame).encode(
        x=alt.X("hour:Q", axis=HOUR_AXIS),
        y=alt.Y(f"{y}:Q", title=y_title),
        color=alt.Color(f"{color}:N", scale=scale, legend=alt.Legend(title=None, orient="top")),
        tooltip=["hour", color, alt.Tooltip(f"{y}:Q", format=".2f")])
    return (base.mark_line(strokeWidth=2.5) + base.mark_circle(size=60)).properties(height=320)


def band(frame, title_y, color=ACCENT, zero=True):
    base = alt.Chart(frame).encode(x=alt.X("hour:Q", axis=HOUR_AXIS))
    area = base.mark_area(opacity=0.18, color=color).encode(y=alt.Y("low:Q", title=title_y), y2="high:Q")
    line = base.mark_line(color=color, strokeWidth=2.5).encode(y="pct:Q")
    dots = base.mark_circle(color=color, size=60).encode(
        y="pct:Q", tooltip=["hour", alt.Tooltip("pct:Q", format="+.1f"), alt.Tooltip("low:Q", format="+.1f"), alt.Tooltip("high:Q", format="+.1f")])
    layers = [area, line, dots]
    if zero:
        layers.insert(0, alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=MUTED).encode(y="y:Q"))
    return alt.layer(*layers).properties(height=320)


def forest(frame, label, value, low, high, significant, x_title):
    base = alt.Chart(frame).encode(y=alt.Y(f"{label}:N", sort=alt.EncodingSortField(value, order="descending"), title=None,
                                           axis=alt.Axis(labelLimit=320)))
    color = alt.condition(f"datum.{significant}", alt.value(WEEKDAY), alt.value(MUTED))
    rule = base.mark_rule(strokeWidth=3).encode(x=alt.X(f"{low}:Q", title=x_title), x2=f"{high}:Q", color=color)
    point = base.mark_circle(size=120, opacity=1).encode(
        x=f"{value}:Q", color=color,
        tooltip=[label, alt.Tooltip(f"{value}:Q", format="+.1f"), alt.Tooltip(f"{low}:Q", format="+.1f"), alt.Tooltip(f"{high}:Q", format="+.1f")])
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=MUTED).encode(x="x:Q")
    return (zero + rule + point).properties(height=36 * len(frame) + 40)


def heatmap(frame):
    return alt.Chart(frame).mark_rect().encode(
        x=alt.X("hour:O", title=None, axis=alt.Axis(labelExpr="datum.value + ':00'")),
        y=alt.Y("label:N", sort=None, title=None),
        color=alt.Color("vehicles:Q", scale=alt.Scale(scheme="oranges"), legend=alt.Legend(title="Vehicles per frame")),
        tooltip=["label", "hour", alt.Tooltip("vehicles:Q", format=".1f"), alt.Tooltip("rain:Q", title="rain observed")],
    ).properties(height=300)


def ranked_bars(frame, label, value, title, color=WEEKDAY, fmt=".1f", row_height=26):
    return alt.Chart(frame).mark_bar(color=color, cornerRadiusEnd=4).encode(
        x=alt.X(f"{value}:Q", title=title),
        y=alt.Y(f"{label}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
        tooltip=[label, alt.Tooltip(f"{value}:Q", format=fmt)],
    ).properties(height=row_height * len(frame) + 40)


def stacked_bars(frame, label, parts, colors, title):
    long = frame.melt(id_vars=[label], value_vars=parts, var_name="part", value_name="value")
    return alt.Chart(long).mark_bar().encode(
        x=alt.X("value:Q", title=title, stack=True),
        y=alt.Y(f"{label}:N", sort=None, title=None),
        color=alt.Color("part:N", scale=alt.Scale(domain=parts, range=colors), legend=alt.Legend(title=None, orient="top")),
        tooltip=[label, "part", "value"],
    ).properties(height=28 * frame[label].nunique() + 40)


def daily(frame):
    base = alt.Chart(frame).encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(format="%a %d", tickCount={"interval": "day", "step": 1})),
        y=alt.Y("vehicles:Q", title="Vehicles per frame"),
        tooltip=[alt.Tooltip("date:T", format="%a %d %b"), alt.Tooltip("vehicles:Q", format=".1f")])
    return (base.mark_line(color=WEEKDAY, strokeWidth=2.5) + base.mark_circle(color=WEEKDAY, size=70)).properties(height=260)


def camera_map(cameras, value, label, selected=None):
    frame = cameras.copy()
    low, high = frame[value].min(), frame[value].max()
    share = (frame[value] - low) / ((high - low) or 1)
    frame["radius"] = 120 + 480 * share
    frame["color"] = [ramp(x) for x in share]
    if selected is not None:
        chosen = frame["camera"] == selected
        frame["color"] = [[255, 83, 71, 255] if c else [150, 150, 145, 110] for c in chosen]
        frame["radius"] = [520 if c else 140 for c in chosen]
        frame = frame.sort_values("camera", key=lambda c: c == selected)
    frame["value_text"] = frame[value].map(lambda v: f"{v:,.2f}")
    layer = pdk.Layer("ScatterplotLayer", data=frame, get_position="[lon, lat]", get_radius="radius",
                      get_fill_color="color", stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=1,
                      pickable=True)
    view = pdk.ViewState(latitude=13.755, longitude=100.535, zoom=11.2)
    tooltip = {"text": "cam {camera} · {name}\n" + label + ": {value_text}"}
    return pdk.Deck(layers=[layer], initial_view_state=view, map_style="light", tooltip=tooltip)


def ramp(share, light=(253, 224, 196), dark=(194, 65, 12)):
    return [int(a + (b - a) * share) for a, b in zip(light, dark)] + [225]
