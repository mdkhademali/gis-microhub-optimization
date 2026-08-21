"""
suitability.py
---------------
Step 3 (candidate micro-hub locations) and Step 4 (GIS suitability index).

WEIGHTS ARE CONFIGURABLE. The default weights below are an illustrative,
transparent AHP-style scheme documented in docs/methodology.md. They are
NOT derived from an empirical AHP survey, edit `SUITABILITY_WEIGHTS`
to test alternative expert judgements.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

RANDOM_SEED = 7
CRS_PROJECTED = "EPSG:32645"
CRS_GEOGRAPHIC = "EPSG:4326"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_SYNTHETIC = PROJECT_ROOT / "data" / "synthetic"

# --------------------------------------------------------------------- #
# CONFIGURATION — edit freely to test alternative expert judgements
# --------------------------------------------------------------------- #
SUITABILITY_WEIGHTS = {
    "demand_density": 0.30,      # local concentration of delivery demand
    "road_accessibility": 0.25,  # proximity/connectivity to the road network
    "demand_proximity": 0.20,    # (network-distance-based) closeness to overall demand
    "commercial_activity": 0.15, # proximity to POI/commercial clusters
    "landuse_suitability": 0.10, # simple built-up / non-fringe proxy
}
assert abs(sum(SUITABILITY_WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1.0"

N_CANDIDATES = 24
DEMAND_KERNEL_BANDWIDTH_FACTOR = 0.10  # fraction of study-area diagonal


def generate_candidate_locations(
    boundary_gdf: gpd.GeoDataFrame,
    nodes_gdf: gpd.GeoDataFrame,
    n_candidates: int = N_CANDIDATES,
    seed: int = RANDOM_SEED,
    min_spacing_frac: float = 0.06,
) -> gpd.GeoDataFrame:
    """Generate candidate micro-hub locations constrained to be near the
    road network, spread across the municipality, and mutually separated
    (no two candidates closer than `min_spacing_frac` * study-area diagonal).

    This is NOT a random scatter: candidates are snapped near road nodes
    (road accessibility is a precondition for a logistics micro-hub site)
    and filtered for minimum spacing so they represent genuinely distinct
    siting options rather than redundant clusters.
    """
    rng = np.random.default_rng(seed)
    boundary_proj = boundary_gdf.to_crs(CRS_PROJECTED)
    minx, miny, maxx, maxy = boundary_proj.total_bounds
    diag = np.hypot(maxx - minx, maxy - miny)
    min_spacing = diag * min_spacing_frac

    node_coords = nodes_gdf.reset_index()[["x", "y"]].to_numpy()
    boundary_poly = boundary_proj.geometry.iloc[0]

    chosen = []
    idx_pool = rng.permutation(len(node_coords))
    for idx in idx_pool:
        if len(chosen) >= n_candidates:
            break
        x, y = node_coords[idx]
        # small jitter so candidates are "near roads" but not literally
        # on top of intersections (representing adjacent plots)
        jx = x + rng.uniform(-15, 15)
        jy = y + rng.uniform(-15, 15)
        pt = Point(jx, jy)
        if not boundary_poly.buffer(50).contains(pt):
            continue
        if chosen:
            d = np.min([pt.distance(c) for c in chosen])
            if d < min_spacing:
                continue
        chosen.append(pt)

    df = pd.DataFrame({"candidate_id": [f"C_{i:02d}" for i in range(len(chosen))]})
    gdf = gpd.GeoDataFrame(df, geometry=chosen, crs=CRS_PROJECTED)
    return gdf.to_crs(CRS_GEOGRAPHIC)


def _minmax_normalize(series: pd.Series) -> pd.Series:
    rng = series.max() - series.min()
    if rng == 0:
        return pd.Series(0.5, index=series.index)
    return (series - series.min()) / rng


def compute_suitability(
    candidates_gdf: gpd.GeoDataFrame,
    demand_gdf: gpd.GeoDataFrame,
    pois_gdf: gpd.GeoDataFrame,
    nodes_gdf: gpd.GeoDataFrame,
    boundary_gdf: gpd.GeoDataFrame,
    weights: dict | None = None,
) -> gpd.GeoDataFrame:
    """Compute the 4-5 criterion Micro-Hub Suitability Index (0-1) for each
    candidate location.

    Criteria (all normalized 0-1 via min-max across candidates):
      1. demand_density        — kernel-weighted sum of nearby demand_units
      2. road_accessibility    — inverse distance to nearest road node
      3. demand_proximity      — inverse of mean Euclidean distance to ALL
                                  demand points (captures overall centrality
                                  to demand, distinct from local density)
      4. commercial_activity   — inverse distance to nearest POI
      5. landuse_suitability   — proxy: inverse distance to municipal centre
                                  minus a penalty for being very close to the
                                  boundary edge (fringe/undeveloped land)
    """
    weights = weights or SUITABILITY_WEIGHTS
    cand_proj = candidates_gdf.to_crs(CRS_PROJECTED)
    demand_proj = demand_gdf.to_crs(CRS_PROJECTED)
    poi_proj = pois_gdf.to_crs(CRS_PROJECTED)
    boundary_proj = boundary_gdf.to_crs(CRS_PROJECTED)

    cand_xy = np.array([[g.x, g.y] for g in cand_proj.geometry])
    demand_xy = np.array([[g.x, g.y] for g in demand_proj.geometry])
    demand_w = demand_proj["demand_units"].to_numpy()
    poi_xy = np.array([[g.x, g.y] for g in poi_proj.geometry])
    node_xy = nodes_gdf.reset_index()[["x", "y"]].to_numpy()

    minx, miny, maxx, maxy = boundary_proj.total_bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    diag = np.hypot(maxx - minx, maxy - miny)
    bandwidth = diag * DEMAND_KERNEL_BANDWIDTH_FACTOR

    n = len(cand_xy)
    demand_density = np.zeros(n)
    demand_proximity_inv = np.zeros(n)
    road_access_inv = np.zeros(n)
    commercial_inv = np.zeros(n)
    landuse_score = np.zeros(n)

    for i, (x, y) in enumerate(cand_xy):
        d_to_demand = np.hypot(demand_xy[:, 0] - x, demand_xy[:, 1] - y)
        # Gaussian kernel density weighted by demand volume (local concentration)
        kernel = np.exp(-(d_to_demand ** 2) / (2 * bandwidth ** 2))
        demand_density[i] = float(np.sum(kernel * demand_w))

        # overall proximity to demand (mean distance, inverted)
        demand_proximity_inv[i] = 1.0 / (1.0 + np.mean(d_to_demand))

        d_to_road = np.min(np.hypot(node_xy[:, 0] - x, node_xy[:, 1] - y))
        road_access_inv[i] = 1.0 / (1.0 + d_to_road)

        d_to_poi = np.min(np.hypot(poi_xy[:, 0] - x, poi_xy[:, 1] - y)) if len(poi_xy) else diag
        commercial_inv[i] = 1.0 / (1.0 + d_to_poi)

        d_to_centre = np.hypot(x - cx, y - cy)
        d_to_edge = min(x - minx, maxx - x, y - miny, maxy - y)
        edge_penalty = 1.0 if d_to_edge > diag * 0.03 else 0.5
        landuse_score[i] = edge_penalty / (1.0 + d_to_centre)

    out = cand_proj.copy()
    out["demand_density_raw"] = demand_density
    out["demand_density"] = _minmax_normalize(pd.Series(demand_density))
    out["road_accessibility"] = _minmax_normalize(pd.Series(road_access_inv))
    out["demand_proximity"] = _minmax_normalize(pd.Series(demand_proximity_inv))
    out["commercial_activity"] = _minmax_normalize(pd.Series(commercial_inv))
    out["landuse_suitability"] = _minmax_normalize(pd.Series(landuse_score))

    out["suitability_index"] = (
        weights["demand_density"] * out["demand_density"]
        + weights["road_accessibility"] * out["road_accessibility"]
        + weights["demand_proximity"] * out["demand_proximity"]
        + weights["commercial_activity"] * out["commercial_activity"]
        + weights["landuse_suitability"] * out["landuse_suitability"]
    )
    out = out.sort_values("suitability_index", ascending=False).reset_index(drop=True)
    out["suitability_rank"] = np.arange(1, len(out) + 1)
    return out.to_crs(CRS_GEOGRAPHIC)


def save_candidates(gdf: gpd.GeoDataFrame, path: Path | None = None) -> None:
    path = path or (DATA_SYNTHETIC / "candidate_locations_suitability.geojson")
    DATA_SYNTHETIC.mkdir(parents=True, exist_ok=True)
    gdf.to_file(path, driver="GeoJSON")
    csv_gdf = gdf.copy()
    csv_gdf["longitude"] = csv_gdf.geometry.x
    csv_gdf["latitude"] = csv_gdf.geometry.y
    csv_gdf.drop(columns="geometry").to_csv(str(path).replace(".geojson", ".csv"), index=False)
    print(f"[suitability.py] Saved {len(gdf)} candidates with suitability scores to {path}")


if __name__ == "__main__":
    boundary = gpd.read_file(DATA_PROCESSED / "boundary.geojson")
    pois = gpd.read_file(DATA_PROCESSED / "pois.geojson")
    nodes = gpd.read_file(DATA_PROCESSED / "road_nodes.geojson").to_crs(CRS_PROJECTED)
    demand = gpd.read_file(DATA_SYNTHETIC / "synthetic_delivery_demand.geojson")

    candidates = generate_candidate_locations(boundary, nodes)
    scored = compute_suitability(candidates, demand, pois, nodes, boundary)
    save_candidates(scored)
    print(scored[["candidate_id", "suitability_index", "suitability_rank"]].head(10).to_string(index=False))
