import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

from data import OUTPUTS

BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
LABELS = {"junction": "Junction camera", "rail_1000m": "Rail stations within 1 km (+1 SD)", "lanes_total": "Lanes (+1 SD)",
          "malls_clean_1000m": "Malls within 1 km (+1 SD)", "offices_500m": "Offices within 500 m (+1 SD)",
          "schools_500m": "Schools within 500 m (+1 SD)", "arterial": "Arterial road", "bus_stops_500m": "Bus stops within 500 m (+1 SD)",
          "signals_500m": "Signals within 500 m (+1 SD)", "km_from_center": "Distance to center (+1 SD)"}


def use_font():
    path = subprocess.run(["fc-match", "-f", "%{file}", "sans"], capture_output=True, text=True, check=True).stdout
    font_manager.fontManager.addfont(path)
    plt.rcParams.update({"font.family": font_manager.FontProperties(fname=path).get_name(), "font.size": 12,
                         "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                         "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})


def style(ax, title, subtitle):
    ax.set_title(title, loc="left", fontsize=15, fontweight="bold", color=INK, pad=26)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=10, color=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axhline(0, color=MUTED, linewidth=1)


def hour_axis(ax):
    ax.set_xticks(range(6, 21, 2), [f"{h}:00" for h in range(6, 21, 2)])


def line(ax, x, y, color, label=None):
    ax.plot(x, y, color=color, linewidth=2, marker="o", markersize=7, markeredgecolor=SURFACE, markeredgewidth=2, label=label)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUTPUTS / name, dpi=160)
    plt.close(fig)
    return OUTPUTS / name


def hour_profile(weekday, weekend, cams):
    fig, ax = plt.subplots(figsize=(9, 5))
    line(ax, weekday.index, weekday.values, BLUE, "Weekday")
    line(ax, weekend.index, weekend.values, ORANGE, "Weekend")
    ax.legend(frameon=False, loc="lower center")
    hour_axis(ax)
    ax.set_ylabel("% vs camera's own average")
    style(ax, f"Weekday traffic peaks at 17:00 ({weekday.loc[17]:+.0f}%)", f"Shape only: each line vs its own camera average (weekday or weekend); {cams} cameras")
    return save(fig, "fig1_hour_profile.png")


def band(table, title, subtitle, ylabel, name, color=BLUE, mark=None):
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.fill_between(table["hour"], table["low"], table["high"], color=color, alpha=0.15, linewidth=0)
    line(ax, table["hour"], table["pct"], color)
    if mark:
        row = table.loc[table["hour"] == mark[0]].iloc[0]
        ax.annotate(mark[1], (mark[0], row["pct"]), xytext=(mark[0] + 1.3, row["high"]), color=INK, fontsize=10,
                    arrowprops={"arrowstyle": "-", "color": MUTED})
    hour_axis(ax)
    ax.set_ylabel(ylabel)
    style(ax, title, subtitle)
    return save(fig, name)


def occupancy_profile(data):
    weekday = data[data["weekend"] == 0]
    fig, ax = plt.subplots(figsize=(9, 5))
    for side, color in (("incoming", BLUE), ("outgoing", ORANGE)):
        profile = 100 * weekday.groupby("hour")[f"{side}_occupancy"].mean()
        cams = weekday.dropna(subset=[f"{side}_occupancy"])["camera"].nunique()
        line(ax, profile.index, profile.values, color, f"{side.title()} ({cams} cams)")
    ax.legend(frameon=False, loc="lower center")
    ax.set_ylim(bottom=0)
    hour_axis(ax)
    ax.set_ylabel("Mean road occupancy (% of capacity)")
    style(ax, "Weekday road occupancy peaks at 17:00 in both directions", "Car units ÷ estimated road capacity (AI estimate, reviewed); proxy, not physical density")
    return save(fig, "fig4_occupancy_by_hour.png")


def place_effects(table, cams):
    table = table.sort_values("pct")
    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    y = np.arange(len(table))
    colors = [BLUE if p < 0.05 else GRID for p in table["p_bh"]]
    ax.hlines(y, table["ci_low"], table["ci_high"], color=colors, linewidth=2.5)
    ax.scatter(table["pct"], y, color=colors, s=55, zorder=3, edgecolor=SURFACE, linewidth=2)
    ax.set_yticks(y, [LABELS[t] for t in table.index])
    ax.axvline(0, color=MUTED, linewidth=1)
    ax.set_xlabel("% change in vehicles (95% CI)")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_title("Place effects on vehicle counts", loc="left", fontsize=15, fontweight="bold", color=INK, pad=26)
    ax.text(0, 1.02, f"Blue = significant after BH correction. Time FE, camera-cluster SE, {cams} cameras. Association, not cause.",
            transform=ax.transAxes, fontsize=10, color=MUTED)
    return save(fig, "fig5_place_effects.png")
