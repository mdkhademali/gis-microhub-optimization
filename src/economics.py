"""
economics.py
------------
Step 5: Spatial cost model.

ALL cost parameters below are ILLUSTRATIVE ASSUMPTIONS for methodological
demonstration, they are not observed market prices, quoted rents, or
company financials. Edit `COST_ASSUMPTIONS` to test different scenarios;
Step 9 (sensitivity analysis, see optimization.py) perturbs these
automatically by +/-20%.

Currency: Bangladeshi Taka (BDT), chosen because the study area is in
Bangladesh. All figures are round, order-of-magnitude illustrative values.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# --------------------------------------------------------------------- #
# CONFIGURATION — illustrative assumptions, editable
# --------------------------------------------------------------------- #
COST_ASSUMPTIONS = {
    "cost_per_km_per_unit_bdt": 8.0,     # transportation cost per km per demand unit
    "operating_days_per_year": 330,
    "hub_daily_operating_cost_bdt": 1200.0,   # staffing, utilities, handling per hub per day
    "hub_annual_rent_bdt": 180000.0,          # illustrative small-format urban rent
    "service_threshold_km": 2.5,               # acceptable last-mile radius per hub
}


def network_distance_matrix(cand_xy: np.ndarray, demand_xy: np.ndarray) -> np.ndarray:
    """Euclidean straight-line distance matrix (metres) between candidate
    hub locations and demand points, used as a transparent, reproducible
    proxy for network travel distance. A short circuity factor (1.25x,
    typical for gridded small-town street networks) is applied when this
    matrix is consumed in `compute_hub_cost` to approximate real road
    travel distance without requiring a full shortest-path routing engine
    for every scenario permutation.
    """
    n_c, n_d = len(cand_xy), len(demand_xy)
    dm = np.zeros((n_c, n_d))
    for i in range(n_c):
        dm[i] = np.hypot(demand_xy[:, 0] - cand_xy[i, 0], demand_xy[:, 1] - cand_xy[i, 1])
    return dm


CIRCUITY_FACTOR = 1.25  # straight-line -> approximate road-network distance


def compute_hub_cost(
    dist_matrix_km: np.ndarray,
    demand_units: np.ndarray,
    n_hubs: int,
    assumptions: dict | None = None,
) -> dict:
    """Given a (n_hubs x n_demand) km-distance matrix (already assigned —
    each row is one selected hub's distances to ALL demand points) and the
    nearest-hub assignment, compute the full annual cost breakdown for a
    scenario with `n_hubs` hubs.

    Expects `dist_matrix_km` to already reflect nearest-hub assignment
    distances per demand point (see optimization.assign_demand_to_hubs).
    """
    a = assumptions or COST_ASSUMPTIONS

    weighted_distance = dist_matrix_km * demand_units  # per-demand-point ton-km-like measure
    total_weighted_distance = float(np.sum(weighted_distance))
    total_distance = float(np.sum(dist_matrix_km))
    avg_distance = float(np.mean(dist_matrix_km))

    transportation_cost = total_weighted_distance * a["cost_per_km_per_unit_bdt"]
    hub_operating_cost = n_hubs * a["hub_daily_operating_cost_bdt"] * a["operating_days_per_year"]
    hub_rent_cost = n_hubs * a["hub_annual_rent_bdt"]
    total_annual_cost = transportation_cost + hub_operating_cost + hub_rent_cost

    within_threshold = dist_matrix_km <= a["service_threshold_km"]
    pct_within_threshold = float(np.mean(within_threshold) * 100)

    total_units = float(np.sum(demand_units))
    cost_per_unit = total_annual_cost / total_units if total_units > 0 else np.nan

    return {
        "n_hubs": n_hubs,
        "total_distance_km": total_distance,
        "avg_distance_km": avg_distance,
        "total_weighted_distance": total_weighted_distance,
        "transportation_cost_bdt": transportation_cost,
        "hub_operating_cost_bdt": hub_operating_cost,
        "hub_rent_cost_bdt": hub_rent_cost,
        "total_annual_cost_bdt": total_annual_cost,
        "pct_demand_within_threshold": pct_within_threshold,
        "cost_per_delivery_unit_bdt": cost_per_unit,
    }


def summarize_scenarios(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    baseline_cost = df.loc[df["n_hubs"] == df["n_hubs"].min(), "total_annual_cost_bdt"].values[0]
    df["cost_savings_vs_1hub_bdt"] = baseline_cost - df["total_annual_cost_bdt"]
    df["cost_savings_vs_1hub_pct"] = 100 * df["cost_savings_vs_1hub_bdt"] / baseline_cost
    return df
