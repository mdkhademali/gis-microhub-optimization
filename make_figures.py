"""
make_figures.py
----------------
Generates all required publication-quality figures (Figures 1-8) plus
3 LinkedIn-ready figures, saved as 300 DPI PNGs under outputs/figures/
and outputs/maps/.

Called from run_pipeline.py after all analysis steps have completed, or
can be run standalone against already-saved data/outputs/tables files.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from src import visualization as viz
from src.visualization import COLORS

CRS_PROJECTED = "EPSG:32645"


def _to_proj(gdf):
    return gdf.to_crs(CRS_PROJECTED) if gdf.crs and gdf.crs.to_string() != CRS_PROJECTED else gdf


def fig1_study_area_roads(boundary, edges_gdf, nodes_gdf):
    boundary_p = _to_proj(boundary)
    fig, ax = plt.subplots(figsize=(9, 7.5))
    boundary_p.boundary.plot(ax=ax, color=COLORS["boundary"], linewidth=1.8, zorder=1)
    for htype, color, lw in [
        ("primary", COLORS["road_primary"], 1.8),
        ("secondary", COLORS["road_secondary"], 1.3),
        ("residential", COLORS["road_residential"], 0.8),
    ]:
        sub = edges_gdf[edges_gdf["highway"] == htype]
        if len(sub):
            sub.plot(ax=ax, color=color, linewidth=lw, zorder=2)
    unclassified = edges_gdf[~edges_gdf["highway"].isin(["primary", "secondary", "residential"])]
    if len(unclassified):
        unclassified.plot(ax=ax, color=COLORS["road_residential"], linewidth=0.7, zorder=2)

    viz.style_map_axes(ax, "Figure 1. Study Area and Road Network",
                        "Natore Municipality, Bangladesh")
    viz.add_north_arrow(ax)
    viz.add_scale_bar(ax, length_m=500, location=(0.62, 0.03))
    legend_elems = [
        Line2D([0], [0], color=COLORS["boundary"], lw=1.8, label="Municipal boundary"),
        Line2D([0], [0], color=COLORS["road_primary"], lw=1.8, label="Ring/primary road"),
        Line2D([0], [0], color=COLORS["road_secondary"], lw=1.3, label="Secondary/arterial road"),
        Line2D([0], [0], color=COLORS["road_residential"], lw=0.8, label="Residential/local road"),
    ]
    ax.legend(handles=legend_elems, loc="lower left", fontsize=8, frameon=True, facecolor="white")
    viz.add_source_note(fig, "Road network: reproducible synthetic fallback (see docs/methodology.md) | CRS: EPSG:32645")
    viz.save_fig(fig, "fig01_study_area_road_network", subdir="maps")
    plt.close(fig)


def fig2_demand_density(boundary, demand_gdf, edges_gdf):
    boundary_p = _to_proj(boundary)
    demand_p = _to_proj(demand_gdf)
    fig, ax = plt.subplots(figsize=(9, 7.5))
    boundary_p.boundary.plot(ax=ax, color=COLORS["boundary"], linewidth=1.5, zorder=3)
    edges_gdf.plot(ax=ax, color="#e0e0e0", linewidth=0.5, zorder=1)

    x = demand_p.geometry.x
    y = demand_p.geometry.y
    sizes = 15 + demand_p["demand_units"] * 6
    sc = ax.scatter(x, y, c=demand_p["demand_units"], cmap="OrRd", s=sizes,
                     edgecolor="white", linewidth=0.4, alpha=0.9, zorder=4)
    cbar = fig.colorbar(sc, ax=ax, shrink=0.6, pad=0.02)
    cbar.set_label("Synthetic demand (units/day)", fontsize=9)

    viz.style_map_axes(ax, "Figure 2. Synthetic Delivery Demand Distribution",
                        "SYNTHETIC data generated for methodological demonstration")
    viz.add_north_arrow(ax)
    viz.add_scale_bar(ax, length_m=500, location=(0.62, 0.03))
    viz.add_source_note(fig, "Demand values are SYNTHETIC — not observed order data | CRS: EPSG:32645")
    viz.save_fig(fig, "fig02_synthetic_demand_density", subdir="maps")
    plt.close(fig)


def fig3_suitability_index(boundary, scored_gdf, edges_gdf):
    boundary_p = _to_proj(boundary)
    cand_p = _to_proj(scored_gdf)
    fig, ax = plt.subplots(figsize=(9, 7.5))
    boundary_p.boundary.plot(ax=ax, color=COLORS["boundary"], linewidth=1.5, zorder=3)
    edges_gdf.plot(ax=ax, color="#e6e6e6", linewidth=0.5, zorder=1)

    sc = ax.scatter(cand_p.geometry.x, cand_p.geometry.y, c=cand_p["suitability_index"],
                     cmap="viridis", s=140, edgecolor="black", linewidth=0.6, zorder=4)
    for _, row in cand_p.iterrows():
        if row["suitability_rank"] <= 5:
            ax.annotate(row["candidate_id"], (row.geometry.x, row.geometry.y),
                        xytext=(5, 5), textcoords="offset points", fontsize=7.5, fontweight="bold")
    cbar = fig.colorbar(sc, ax=ax, shrink=0.6, pad=0.02)
    cbar.set_label("Micro-Hub Suitability Index (0-1)", fontsize=9)

    viz.style_map_axes(ax, "Figure 3. Micro-Hub Suitability Index",
                        "Weighted composite of demand, accessibility, and land-use criteria")
    viz.add_north_arrow(ax)
    viz.add_scale_bar(ax, length_m=500, location=(0.62, 0.03))
    viz.add_source_note(fig)
    viz.save_fig(fig, "fig03_suitability_index_map", subdir="maps")
    plt.close(fig)


def fig4_candidates_and_selected(boundary, scored_gdf, edges_gdf, optimal_ids_str):
    boundary_p = _to_proj(boundary)
    cand_p = _to_proj(scored_gdf)
    selected_ids = set(x.strip() for x in optimal_ids_str.split(","))

    fig, ax = plt.subplots(figsize=(9, 7.5))
    boundary_p.boundary.plot(ax=ax, color=COLORS["boundary"], linewidth=1.5, zorder=3)
    edges_gdf.plot(ax=ax, color="#e6e6e6", linewidth=0.5, zorder=1)

    non_selected = cand_p[~cand_p["candidate_id"].isin(selected_ids)]
    selected = cand_p[cand_p["candidate_id"].isin(selected_ids)]

    ax.scatter(non_selected.geometry.x, non_selected.geometry.y, c=COLORS["candidate"],
               s=70, edgecolor="white", linewidth=0.5, alpha=0.8, zorder=4, label="Candidate location")
    ax.scatter(selected.geometry.x, selected.geometry.y, c=COLORS["selected_hub"],
               s=220, marker="*", edgecolor="black", linewidth=0.8, zorder=5, label="Selected optimal hub")
    for _, row in selected.iterrows():
        ax.annotate(row["candidate_id"], (row.geometry.x, row.geometry.y),
                    xytext=(8, 8), textcoords="offset points", fontsize=9, fontweight="bold")

    viz.style_map_axes(ax, "Figure 4. Candidate Locations and Selected Optimal Hub(s)",
                        f"Economically optimal configuration: {optimal_ids_str}")
    viz.add_north_arrow(ax)
    viz.add_scale_bar(ax, length_m=500, location=(0.62, 0.03))
    ax.legend(loc="lower left", fontsize=8.5, frameon=True, facecolor="white")
    viz.add_source_note(fig)
    viz.save_fig(fig, "fig04_candidates_selected_hubs", subdir="maps")
    plt.close(fig)


def fig5_baseline_vs_optimized(boundary, demand_gdf, scored_gdf, edges_gdf,
                                worst_candidate_idx, optimal_ids_str):
    boundary_p = _to_proj(boundary)
    demand_p = _to_proj(demand_gdf)
    cand_p = _to_proj(scored_gdf).reset_index(drop=True)
    selected_ids = set(x.strip() for x in optimal_ids_str.split(","))

    baseline_hub = cand_p.iloc[[worst_candidate_idx]]
    optimized_hubs = cand_p[cand_p["candidate_id"].isin(selected_ids)]

    fig, axes = plt.subplots(1, 2, figsize=(15, 7))
    for ax, hubs, title, color in [
        (axes[0], baseline_hub, "Baseline (lowest-suitability site)", COLORS["baseline"]),
        (axes[1], optimized_hubs, f"Optimized ({len(optimized_hubs)}-hub configuration)", COLORS["optimized"]),
    ]:
        boundary_p.boundary.plot(ax=ax, color=COLORS["boundary"], linewidth=1.3, zorder=3)
        edges_gdf.plot(ax=ax, color="#ececec", linewidth=0.4, zorder=1)
        ax.scatter(demand_p.geometry.x, demand_p.geometry.y, c="#fdbb84", s=10, alpha=0.55, zorder=2)
        for _, hub in hubs.iterrows():
            for _, d in demand_p.iterrows():
                ax.plot([hub.geometry.x, d.geometry.x], [hub.geometry.y, d.geometry.y],
                        color=color, linewidth=0.15, alpha=0.35, zorder=2)
        ax.scatter(hubs.geometry.x, hubs.geometry.y, c=color, s=200, marker="*",
                   edgecolor="black", linewidth=0.8, zorder=5)
        viz.style_map_axes(ax, title)
        viz.add_north_arrow(ax, x=0.90, y=0.90)

    fig.suptitle("Figure 5. Baseline vs. Optimized Logistics Network", fontsize=15, fontweight="bold", y=1.02)
    viz.add_source_note(fig)
    viz.save_fig(fig, "fig05_baseline_vs_optimized_network", subdir="maps")
    plt.close(fig)


def fig6_scenario_comparison(scenario_results, best_per_k_df):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))

    ks = best_per_k_df["n_hubs"].astype(int).to_numpy()
    ax = axes[0]
    bars = ax.bar(ks.astype(str), best_per_k_df["total_annual_cost_bdt"] / 1e6,
                  color=[COLORS["candidate"], COLORS["selected_hub"], COLORS["optimized"]][:len(ks)])
    ax.set_xlabel("Number of micro-hubs (k)")
    ax.set_ylabel("Total annual logistics cost (million BDT)")
    ax.set_title("Total Annual Cost by Scenario", fontweight="bold")
    for b, v in zip(bars, best_per_k_df["total_annual_cost_bdt"] / 1e6):
        ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.2f}M", ha="center", va="bottom", fontsize=9)

    ax2 = axes[1]
    ax2.bar(ks.astype(str), best_per_k_df["avg_distance_km"],
            color=[COLORS["candidate"], COLORS["selected_hub"], COLORS["optimized"]][:len(ks)])
    ax2.set_xlabel("Number of micro-hubs (k)")
    ax2.set_ylabel("Average demand-to-hub distance (km)")
    ax2.set_title("Average Service Distance by Scenario", fontweight="bold")
    for i, v in enumerate(best_per_k_df["avg_distance_km"]):
        ax2.text(i, v, f"{v:.2f}", ha="center", va="bottom", fontsize=9)

    fig.suptitle("Figure 6. Comparison of 1, 2, and 3 Micro-Hub Scenarios", fontsize=14, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    viz.add_source_note(fig, "Illustrative cost assumptions — see docs/methodology.md")
    viz.save_fig(fig, "fig06_scenario_comparison")
    plt.close(fig)


def fig7_cost_vs_hubs(best_per_k_df):
    fig, ax = plt.subplots(figsize=(8.5, 6))
    ks = best_per_k_df["n_hubs"].astype(int).to_numpy()
    costs = best_per_k_df["total_annual_cost_bdt"].to_numpy() / 1e6
    trans = best_per_k_df["transportation_cost_bdt"].to_numpy() / 1e6
    fixed = (best_per_k_df["hub_operating_cost_bdt"] + best_per_k_df["hub_rent_cost_bdt"]).to_numpy() / 1e6

    ax.plot(ks, costs, marker="o", color=COLORS["selected_hub"], linewidth=2.4, markersize=9, label="Total annual cost", zorder=5)
    ax.plot(ks, trans, marker="s", color=COLORS["candidate"], linewidth=1.8, markersize=7, linestyle="--", label="Transportation cost")
    ax.plot(ks, fixed, marker="^", color=COLORS["optimized"], linewidth=1.8, markersize=7, linestyle="--", label="Fixed cost (rent + operating)")

    best_idx = int(np.argmin(costs))
    ax.scatter([ks[best_idx]], [costs[best_idx]], s=260, facecolor="none",
               edgecolor="black", linewidth=2, zorder=6)
    ax.annotate("Economically optimal", (ks[best_idx], costs[best_idx]),
                xytext=(10, 15), textcoords="offset points", fontsize=9.5, fontweight="bold")

    ax.set_xticks(ks)
    ax.set_xlabel("Number of micro-hubs (k)")
    ax.set_ylabel("Annual cost (million BDT)")
    ax.set_title("Figure 7. Total Annual Cost vs. Number of Micro-Hubs", fontweight="bold", fontsize=13)
    ax.legend(fontsize=9, frameon=True)
    ax.grid(alpha=0.25)
    viz.add_source_note(fig, "Illustrative cost assumptions — see docs/methodology.md")
    viz.save_fig(fig, "fig07_cost_vs_number_of_hubs")
    plt.close(fig)


def fig8_sensitivity(sens_best_k):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    scenarios = sens_best_k["scenario"].unique()
    x_labels = []
    optimal_k_vals = []
    colors_list = []
    color_map = {"baseline": "#555555", "transportation_cost_per_km": COLORS["candidate"],
                 "hub_rent": COLORS["selected_hub"], "demand_volume": COLORS["optimized"]}

    for scen in scenarios:
        sub = sens_best_k[sens_best_k["scenario"] == scen]
        for _, row in sub.iterrows():
            label = "Baseline" if scen == "baseline" else f"{scen}\n({row['direction']})"
            x_labels.append(label)
            optimal_k_vals.append(row["optimal_n_hubs"])
            colors_list.append(color_map.get(scen, "#888888"))

    bars = ax.bar(range(len(x_labels)), optimal_k_vals, color=colors_list, edgecolor="black", linewidth=0.5)
    ax.set_xticks(range(len(x_labels)))
    ax.set_xticklabels(x_labels, fontsize=8, rotation=20, ha="right")
    ax.set_ylabel("Economically optimal number of hubs (k)")
    ax.set_title("Figure 8. Sensitivity of Optimal Hub Count to \u00b120% Cost/Demand Assumptions",
                 fontweight="bold", fontsize=12.5)
    ax.set_yticks([0, 1, 2, 3])
    for b, v in zip(bars, optimal_k_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.05, str(int(v)), ha="center", fontsize=9)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    viz.add_source_note(fig, "Perturbations: transportation cost/km, hub rent, demand volume, each \u00b120%")
    viz.save_fig(fig, "fig08_sensitivity_analysis")
    plt.close(fig)


def linkedin_figures(boundary, demand_gdf, scored_gdf, edges_gdf, optimal_ids_str, best_per_k_df):
    boundary_p = _to_proj(boundary)
    demand_p = _to_proj(demand_gdf)
    cand_p = _to_proj(scored_gdf)
    selected_ids = set(x.strip() for x in optimal_ids_str.split(","))
    selected = cand_p[cand_p["candidate_id"].isin(selected_ids)]

    # LinkedIn A — Where should a hub be located?
    fig, ax = plt.subplots(figsize=(9, 8))
    boundary_p.boundary.plot(ax=ax, color="#1a1a1a", linewidth=2, zorder=3)
    edges_gdf.plot(ax=ax, color="#dcdcdc", linewidth=0.6, zorder=1)
    sc = ax.scatter(demand_p.geometry.x, demand_p.geometry.y, c=demand_p["demand_units"],
                     cmap="OrRd", s=14 + demand_p["demand_units"] * 5, alpha=0.85, zorder=2, edgecolor="none")
    ax.scatter(cand_p.geometry.x, cand_p.geometry.y, facecolor="none", edgecolor=COLORS["candidate"],
               s=90, linewidth=1.1, zorder=4)
    ax.scatter(selected.geometry.x, selected.geometry.y, c=COLORS["selected_hub"], s=380,
               marker="*", edgecolor="black", linewidth=1, zorder=5)
    viz.style_map_axes(ax, "Where Should a Logistics Micro-Hub Be Located?",
                        "GIS-based site selection | Natore Municipality, Bangladesh")
    viz.add_north_arrow(ax)
    viz.add_scale_bar(ax, length_m=500, location=(0.62, 0.03))
    viz.add_source_note(fig, "Synthetic demand for methodological demonstration | CRS: EPSG:32645")
    viz.save_fig(fig, "linkedin_A_where_should_hub_be_located")
    plt.close(fig)

    # LinkedIn B — how many hubs does a city need?
    fig, ax = plt.subplots(figsize=(8, 6))
    ks = best_per_k_df["n_hubs"].astype(int).to_numpy()
    costs = best_per_k_df["total_annual_cost_bdt"].to_numpy() / 1e6
    ax.plot(ks, costs, marker="o", color=COLORS["selected_hub"], linewidth=3, markersize=11, zorder=4)
    ax.fill_between(ks, costs, costs.min() - 0.3, color=COLORS["selected_hub"], alpha=0.08)
    best_idx = int(np.argmin(costs))
    ax.scatter([ks[best_idx]], [costs[best_idx]], s=300, facecolor="gold", edgecolor="black", linewidth=1.5, zorder=5)
    ax.set_xticks(ks)
    ax.set_xlabel("Number of micro-hubs")
    ax.set_ylabel("Total annual logistics cost (million BDT)")
    ax.set_title("How Many Micro-Hubs Does a City Actually Need?", fontweight="bold", fontsize=13)
    ax.grid(alpha=0.25)
    viz.add_source_note(fig, "Illustrative cost assumptions — see docs/methodology.md")
    viz.save_fig(fig, "linkedin_B_how_many_hubs_needed")
    plt.close(fig)

    # LinkedIn C — GIS meets economics conceptual figure
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    ax = axes[0]
    sc = ax.scatter(cand_p.geometry.x, cand_p.geometry.y, c=cand_p["suitability_index"],
                     cmap="viridis", s=160, edgecolor="black", linewidth=0.5)
    boundary_p.boundary.plot(ax=ax, color="#1a1a1a", linewidth=1.4)
    ax.set_title("Spatial Suitability", fontweight="bold")
    ax.set_axis_off()
    fig.colorbar(sc, ax=ax, shrink=0.6, label="Suitability index")

    ax2 = axes[1]
    ax2.plot(ks, costs, marker="o", color=COLORS["selected_hub"], linewidth=3, markersize=10)
    ax2.set_xticks(ks)
    ax2.set_xlabel("Number of hubs")
    ax2.set_ylabel("Annual cost (million BDT)")
    ax2.set_title("Economic Optimum", fontweight="bold")
    ax2.grid(alpha=0.25)

    fig.suptitle("GIS Meets Economics in Last-Mile Logistics", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    viz.add_source_note(fig)
    viz.save_fig(fig, "linkedin_C_gis_meets_economics")
    plt.close(fig)


def generate_all_figures(*, boundary, edges_gdf, nodes_gdf, pois, demand_gdf, scored_gdf,
                          dist_matrix_km, demand_units, scenario_results, best_per_k_df,
                          baseline_result, optimized_row, worst_candidate_idx, sens_best_k,
                          optimal_k, optimal_ids_str):
    fig1_study_area_roads(boundary, edges_gdf, nodes_gdf)
    fig2_demand_density(boundary, demand_gdf, edges_gdf)
    fig3_suitability_index(boundary, scored_gdf, edges_gdf)
    fig4_candidates_and_selected(boundary, scored_gdf, edges_gdf, optimal_ids_str)
    fig5_baseline_vs_optimized(boundary, demand_gdf, scored_gdf, edges_gdf, worst_candidate_idx, optimal_ids_str)
    fig6_scenario_comparison(scenario_results, best_per_k_df)
    fig7_cost_vs_hubs(best_per_k_df)
    fig8_sensitivity(sens_best_k)
    linkedin_figures(boundary, demand_gdf, scored_gdf, edges_gdf, optimal_ids_str, best_per_k_df)
    print("[make_figures.py] All 8 required figures + 3 LinkedIn figures generated.")
