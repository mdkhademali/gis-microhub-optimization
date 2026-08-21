"""
optimization.py
----------------
Step 6 (economic optimization / location-allocation), Step 7 (break-even
interpretation), Step 8 (baseline comparison), and Step 9 (sensitivity
analysis).

Method: exhaustive combinatorial search over candidate locations. With
N_CANDIDATES ~20-30 and k in {1,2,3}, the number of combinations is small
(e.g. C(24,3) = 2,024), so a full enumeration is fast, exact, and fully
transparent, no heuristic/metaheuristic solver is required at this scale.
For each combination, demand points are allocated to their NEAREST selected
hub (a standard p-median / nearest-facility allocation rule), and the total
annual cost is computed via `economics.compute_hub_cost`. The combination
with the lowest total annual cost is the "optimal" configuration for that k.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from . import economics as econ


def assign_demand_to_hubs(dist_matrix_km: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Given a (n_selected_hubs x n_demand) distance matrix, return:
      - nearest_hub_idx: for each demand point, index (within the selected
        set) of its nearest hub
      - nearest_dist_km: the corresponding distance
    """
    nearest_hub_idx = np.argmin(dist_matrix_km, axis=0)
    nearest_dist_km = np.min(dist_matrix_km, axis=0)
    return nearest_hub_idx, nearest_dist_km


def evaluate_combination(
    combo_indices: tuple[int, ...],
    full_dist_matrix_km: np.ndarray,
    demand_units: np.ndarray,
    assumptions: dict | None = None,
) -> dict:
    """Evaluate one candidate combination (tuple of row indices into
    full_dist_matrix_km) as a hub configuration: assign demand to the
    nearest selected hub, then compute total annual cost."""
    sub_matrix = full_dist_matrix_km[list(combo_indices), :]
    _, nearest_dist_km = assign_demand_to_hubs(sub_matrix)
    result = econ.compute_hub_cost(nearest_dist_km, demand_units, len(combo_indices), assumptions)
    result["candidate_indices"] = combo_indices
    return result


def search_best_combination(
    full_dist_matrix_km: np.ndarray,
    demand_units: np.ndarray,
    k: int,
    assumptions: dict | None = None,
    top_n: int = 24,
) -> pd.DataFrame:
    """Exhaustively evaluate all C(top_n, k) combinations of the top_n
    (by suitability) candidates and return a DataFrame of all results,
    sorted by total annual cost ascending.

    Restricting to the top_n candidates (rather than literally every
    candidate) keeps the search space small and consistent with the
    project's scope-control requirement, while still exploring every
    combination among the spatially strongest sites.
    """
    n_available = full_dist_matrix_km.shape[0]
    pool = list(range(min(top_n, n_available)))
    rows = []
    for combo in combinations(pool, k):
        rows.append(evaluate_combination(combo, full_dist_matrix_km, demand_units, assumptions))
    df = pd.DataFrame(rows).sort_values("total_annual_cost_bdt").reset_index(drop=True)
    return df


def run_all_scenarios(
    full_dist_matrix_km: np.ndarray,
    demand_units: np.ndarray,
    k_values=(1, 2, 3),
    assumptions: dict | None = None,
    top_n: int = 24,
) -> dict[int, pd.DataFrame]:
    """Run the exhaustive search for each k in k_values. Returns a dict
    {k: DataFrame of all combinations, sorted best-first}."""
    return {k: search_best_combination(full_dist_matrix_km, demand_units, k, assumptions, top_n) for k in k_values}


def sensitivity_analysis(
    full_dist_matrix_km: np.ndarray,
    demand_units: np.ndarray,
    base_assumptions: dict,
    k_values=(1, 2, 3),
    perturbation: float = 0.20,
    top_n: int = 24,
) -> pd.DataFrame:
    """Step 9: perturb cost_per_km, rent, and demand volume by +/-20%
    (one factor at a time, holding others at baseline) and re-run the
    optimization to check whether the best k and the best candidate set
    remain stable."""
    rows = []
    factors = {
        "transportation_cost_per_km": "cost_per_km_per_unit_bdt",
        "hub_rent": "hub_annual_rent_bdt",
    }

    def best_for_assumptions(assumptions, demand_arr, label, direction):
        for k in k_values:
            df = search_best_combination(full_dist_matrix_km, demand_arr, k, assumptions, top_n)
            best = df.iloc[0]
            rows.append({
                "scenario": label, "direction": direction, "n_hubs": k,
                "total_annual_cost_bdt": best["total_annual_cost_bdt"],
                "best_candidate_indices": best["candidate_indices"],
            })

    # baseline
    best_for_assumptions(base_assumptions, demand_units, "baseline", "base")

    for label, key in factors.items():
        for direction, mult in [("minus20pct", 1 - perturbation), ("plus20pct", 1 + perturbation)]:
            a = dict(base_assumptions)
            a[key] = a[key] * mult
            best_for_assumptions(a, demand_units, label, direction)

    # demand volume perturbation
    for direction, mult in [("minus20pct", 1 - perturbation), ("plus20pct", 1 + perturbation)]:
        best_for_assumptions(base_assumptions, demand_units * mult, "demand_volume", direction)

    df = pd.DataFrame(rows)

    # identify, for each scenario/direction, which k had lowest cost
    best_k = (
        df.sort_values("total_annual_cost_bdt")
        .groupby(["scenario", "direction"])
        .first()
        .reset_index()[["scenario", "direction", "n_hubs", "total_annual_cost_bdt"]]
        .rename(columns={"n_hubs": "optimal_n_hubs"})
    )
    return df, best_k
