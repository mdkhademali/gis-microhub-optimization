"""
visualization.py
-----------------
Shared publication-quality plotting helpers: consistent color palette,
typography, north arrow, scale bar, and figure-saving convention
(300 DPI PNG, optional SVG).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrow

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = PROJECT_ROOT / "outputs" / "figures"
MAP_DIR = PROJECT_ROOT / "outputs" / "maps"

# --- Consistent palette -----------------------------------------------
COLORS = {
    "boundary": "#2b2b2b",
    "road_primary": "#4a4a4a",
    "road_secondary": "#8c8c8c",
    "road_residential": "#c2c2c2",
    "demand_low": "#fee8c8",
    "demand_high": "#e34a33",
    "poi": "#6a51a3",
    "candidate": "#4292c6",
    "selected_hub": "#d62728",
    "baseline": "#969696",
    "optimized": "#2ca02c",
    "bg": "#f7f7f5",
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
    "axes.edgecolor": "#444444",
    "axes.linewidth": 0.8,
})


def add_north_arrow(ax, x=0.94, y=0.90, size=0.045):
    """Draw a simple north arrow in axes-fraction coordinates."""
    ax.annotate(
        "N", xy=(x, y), xytext=(x, y - size),
        xycoords="axes fraction", textcoords="axes fraction",
        ha="center", va="center", fontsize=11, fontweight="bold",
        arrowprops=dict(arrowstyle="-|>", color="black", lw=1.6),
        path_effects=[pe.withStroke(linewidth=3, foreground="white")],
    )


def add_scale_bar(ax, length_m=500, location=(0.05, 0.05), crs_units="m"):
    """Draw a simple metric scale bar. Assumes the axes are in a projected
    CRS with metre units (EPSG:32645 in this project)."""
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    x0 = xlim[0] + location[0] * (xlim[1] - xlim[0])
    y0 = ylim[0] + location[1] * (ylim[1] - ylim[0])
    ax.plot([x0, x0 + length_m], [y0, y0], color="black", lw=2.5,
             solid_capstyle="butt", path_effects=[pe.withStroke(linewidth=4, foreground="white")])
    label = f"{length_m} m" if length_m < 1000 else f"{length_m/1000:.1f} km"
    ax.text(x0 + length_m / 2, y0 + 0.015 * (ylim[1] - ylim[0]), label,
            ha="center", va="bottom", fontsize=8.5,
            path_effects=[pe.withStroke(linewidth=3, foreground="white")])


def style_map_axes(ax, title=None, subtitle=None):
    ax.set_axis_off()
    if title:
        ax.set_title(title, fontsize=14, fontweight="bold", pad=14, loc="left")
    if subtitle:
        ax.text(0.0, 1.01, subtitle, transform=ax.transAxes, fontsize=9.5,
                color="#555555", ha="left", va="bottom")


def save_fig(fig, name: str, subdir: str = "figures", dpi: int = 300, also_svg: bool = False):
    out_dir = FIG_DIR if subdir == "figures" else MAP_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{name}.png"
    fig.savefig(png_path, dpi=dpi, bbox_inches="tight")
    if also_svg:
        fig.savefig(out_dir / f"{name}.svg", bbox_inches="tight")
    print(f"[visualization.py] Saved {png_path}")
    return png_path


def add_source_note(fig, note="Synthetic data for methodological demonstration | CRS: EPSG:32645"):
    fig.text(0.01, -0.01, note, fontsize=7.5, color="#777777", ha="left", va="top")
