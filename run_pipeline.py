"""
run_pipeline.py
----------------
Runs the complete GIS-MicroHub-Optimization pipeline end-to-end:
  1. Study area + road network + POIs (src/data.py)
  2. Synthetic demand generation (src/demand.py)
  3. Candidate locations + suitability index (src/suitability.py)
  4. Spatial cost model (src/economics.py)
  5. Location-allocation optimization for k=1,2,3 (src/optimization.py)
  6. Baseline comparison
  7. Sensitivity analysis
  8. All 8 required figures + LinkedIn figures
  9. CSV result tables

Run from the repository root:
    python run_pipeline.py
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import data as data_mod
from src import demand as demand_mod
from src import suitability as suit_mod
from src import economics as econ_mod
from src import optimization as opt_mod
from src import visualization as viz

warnings.filterwarnings("ignore", category=UserWarning, module="geopandas")

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_SYNTHETIC = PROJECT_ROOT / "data" / "synthetic"
TABLES_DIR = PROJECT_ROOT / "outputs" / "tables"
CRS_PROJECTED = "EPSG:32645"

TABLES_DIR.mkdir(parents=True, exist_ok=True)


def section(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def main():
    # ------------------------------------------------------------------ #
    section("STEP 1 — Study area, road network, POIs")
    boundary, G, pois, nodes_gdf, edges_gdf = data_mod.prepare_all(save=True)
    nodes_proj = nodes_gdf.set_crs(CRS_PROJECTED)

    # ------------------------------------------------------------------ #
    section("STEP 2 — Synthetic delivery demand")
    demand_gdf = demand_mod.generate_demand_points(boundary, pois, nodes_proj)
    demand_mod.save_demand(demand_gdf)

    # ------------------------------------------------------------------ #
    section("STEP 3-4 — Candidate locations + suitability index")
    candidates_gdf = suit_mod.generate_candidate_locations(boundary, nodes_proj)
    scored_gdf = suit_mod.compute_suitability(candidates_gdf, demand_gdf, pois, nodes_proj, boundary)
    suit_mod.save_candidates(scored_gdf)

    # ------------------------------------------------------------------ #
    section("STEP 5 — Spatial cost model inputs")
    cand_proj = scored_gdf.to_crs(CRS_PROJECTED)
    demand_proj = demand_gdf.to_crs(CRS_PROJECTED)
    cand_xy = np.array([[g.x, g.y] for g in cand_proj.geometry])
    demand_xy = np.array([[g.x, g.y] for g in demand_proj.geometry])
    demand_units = demand_proj["demand_units"].to_numpy()

    dist_matrix_m = econ_mod.network_distance_matrix(cand_xy, demand_xy)
    dist_matrix_km = (dist_matrix_m * econ_mod.CIRCUITY_FACTOR) / 1000.0
    print(f"Distance matrix shape: {dist_matrix_km.shape} (candidates x demand points)")
    print(f"Circuity factor applied: {econ_mod.CIRCUITY_FACTOR}x (straight-line -> approx. road distance)")

    # ------------------------------------------------------------------ #
    section("STEP 6 — Economic optimization (k = 1, 2, 3 hubs)")
    scenario_results = opt_mod.run_all_scenarios(dist_matrix_km, demand_units, k_values=(1, 2, 3), top_n=len(cand_xy))
    best_per_k = []
    for k, df in scenario_results.items():
        best = df.iloc[0].to_dict()
        best_ids = [scored_gdf.iloc[i]["candidate_id"] for i in best["candidate_indices"]]
        best["candidate_ids"] = ", ".join(best_ids)
        best_per_k.append(best)
        print(f"k={k}: best combo {best_ids} | total annual cost = {best['total_annual_cost_bdt']:,.0f} BDT "
              f"| coverage@threshold = {best['pct_demand_within_threshold']:.1f}%")

    best_per_k_df = pd.DataFrame(best_per_k).drop(columns=["candidate_indices"])
    best_per_k_df = econ_mod.summarize_scenarios(best_per_k_df.to_dict("records"))
    best_per_k_df.to_csv(TABLES_DIR / "scenario_comparison_1_2_3_hubs.csv", index=False)

    optimal_k_row = best_per_k_df.loc[best_per_k_df["total_annual_cost_bdt"].idxmin()]
    optimal_k = int(optimal_k_row["n_hubs"])
    optimal_ids = optimal_k_row["candidate_ids"]
    print(f"\n>>> Economically optimal configuration: k={optimal_k} hub(s) -> {optimal_ids}")

    # ------------------------------------------------------------------ #
    section("STEP 7 — Break-even / incremental cost interpretation")
    breakeven_rows = []
    for i in range(1, len(best_per_k_df)):
        prev = best_per_k_df.iloc[i - 1]
        curr = best_per_k_df.iloc[i]
        incremental_cost = curr["total_annual_cost_bdt"] - prev["total_annual_cost_bdt"]
        distance_saved = prev["total_distance_km"] - curr["total_distance_km"]
        breakeven_rows.append({
            "transition": f"{int(prev['n_hubs'])} -> {int(curr['n_hubs'])} hub(s)",
            "incremental_annual_cost_bdt": incremental_cost,
            "distance_reduction_km": distance_saved,
            "economically_justified": bool(incremental_cost < 0),
        })
    breakeven_df = pd.DataFrame(breakeven_rows)
    breakeven_df.to_csv(TABLES_DIR / "breakeven_analysis.csv", index=False)
    print(breakeven_df.to_string(index=False))

    # ------------------------------------------------------------------ #
    section("STEP 8 — Baseline vs optimized comparison")
    # Baseline = worst-suitability single candidate (proxy for an
    # unoptimized, ad hoc current facility choice), vs the best k-hub scenario.
    worst_candidate_idx = int(scored_gdf["suitability_index"].idxmin())
    baseline_result = opt_mod.evaluate_combination((worst_candidate_idx,), dist_matrix_km, demand_units)
    optimized_row = best_per_k_df.loc[best_per_k_df["total_annual_cost_bdt"].idxmin()]

    baseline_vs_optimized = pd.DataFrame([
        {
            "scenario": "Baseline (lowest-suitability single site)",
            "n_hubs": 1,
            "total_distance_km": baseline_result["total_distance_km"],
            "avg_distance_km": baseline_result["avg_distance_km"],
            "total_annual_cost_bdt": baseline_result["total_annual_cost_bdt"],
            "pct_demand_within_threshold": baseline_result["pct_demand_within_threshold"],
            "cost_per_delivery_unit_bdt": baseline_result["cost_per_delivery_unit_bdt"],
        },
        {
            "scenario": f"Optimized ({int(optimized_row['n_hubs'])}-hub configuration)",
            "n_hubs": int(optimized_row["n_hubs"]),
            "total_distance_km": optimized_row["total_distance_km"],
            "avg_distance_km": optimized_row["avg_distance_km"],
            "total_annual_cost_bdt": optimized_row["total_annual_cost_bdt"],
            "pct_demand_within_threshold": optimized_row["pct_demand_within_threshold"],
            "cost_per_delivery_unit_bdt": optimized_row["cost_per_delivery_unit_bdt"],
        },
    ])
    baseline_vs_optimized["distance_improvement_pct"] = (
        (baseline_vs_optimized["total_distance_km"].iloc[0] - baseline_vs_optimized["total_distance_km"])
        / baseline_vs_optimized["total_distance_km"].iloc[0] * 100
    )
    baseline_vs_optimized["cost_improvement_pct"] = (
        (baseline_vs_optimized["total_annual_cost_bdt"].iloc[0] - baseline_vs_optimized["total_annual_cost_bdt"])
        / baseline_vs_optimized["total_annual_cost_bdt"].iloc[0] * 100
    )
    baseline_vs_optimized.to_csv(TABLES_DIR / "baseline_vs_optimized.csv", index=False)
    print(baseline_vs_optimized.to_string(index=False))

    # ------------------------------------------------------------------ #
    section("STEP 9 — Sensitivity analysis (+/-20%)")
    sens_df, sens_best_k = opt_mod.sensitivity_analysis(
        dist_matrix_km, demand_units, econ_mod.COST_ASSUMPTIONS, k_values=(1, 2, 3), top_n=len(cand_xy)
    )
    sens_df.drop(columns=["best_candidate_indices"]).to_csv(TABLES_DIR / "sensitivity_analysis_full.csv", index=False)
    sens_best_k.to_csv(TABLES_DIR / "sensitivity_optimal_k_summary.csv", index=False)
    print(sens_best_k.to_string(index=False))

    # ------------------------------------------------------------------ #
    section("Saving key config/results snapshot")
    results_summary = {
        "top_suitability_candidate": scored_gdf.iloc[0]["candidate_id"],
        "top_suitability_score": float(scored_gdf.iloc[0]["suitability_index"]),
        "economically_optimal_n_hubs": optimal_k,
        "economically_optimal_candidate_ids": optimal_ids,
        "economically_optimal_annual_cost_bdt": float(optimal_k_row["total_annual_cost_bdt"]),
        "distance_reduction_vs_baseline_pct": float(baseline_vs_optimized["distance_improvement_pct"].iloc[1]),
        "cost_reduction_vs_baseline_pct": float(baseline_vs_optimized["cost_improvement_pct"].iloc[1]),
        "suitability_weights": suit_mod.SUITABILITY_WEIGHTS,
        "cost_assumptions": econ_mod.COST_ASSUMPTIONS,
    }
    with open(TABLES_DIR / "results_summary.json", "w") as f:
        json.dump(results_summary, f, indent=2)
    print(json.dumps(results_summary, indent=2))

    # ------------------------------------------------------------------ #
    section("Generating figures")
    from make_figures import generate_all_figures
    generate_all_figures(
        boundary=boundary, edges_gdf=edges_gdf, nodes_gdf=nodes_proj, pois=pois,
        demand_gdf=demand_gdf, scored_gdf=scored_gdf, dist_matrix_km=dist_matrix_km,
        demand_units=demand_units, scenario_results=scenario_results,
        best_per_k_df=best_per_k_df, baseline_result=baseline_result,
        optimized_row=optimized_row, worst_candidate_idx=worst_candidate_idx,
        sens_best_k=sens_best_k, optimal_k=optimal_k, optimal_ids_str=optimal_ids,
    )

    section("PIPELINE COMPLETE")
    print("All processed data, tables, and figures have been generated under data/, outputs/.")


if __name__ == "__main__":
    main()
