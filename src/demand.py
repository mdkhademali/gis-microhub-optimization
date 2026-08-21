"""
demand.py
---------
Synthetic delivery-demand generation.

*** ALL demand values produced here are SYNTHETIC. ***
No real order/delivery records were used or are claimed. Demand points
are generated from plausible spatial drivers (proximity to the
commercial core / POIs, proximity to major roads, and random local
variation) using a fixed random seed for full reproducibility.

Label per project instructions:
    "Synthetic delivery demand generated for methodological demonstration."
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

RANDOM_SEED = 42
CRS_PROJECTED = "EPSG:32645"
CRS_GEOGRAPHIC = "EPSG:4326"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_SYNTHETIC = PROJECT_ROOT / "data" / "synthetic"

DEMAND_CATEGORIES = ["food_delivery", "e_commerce_parcel", "grocery", "pharmacy"]
CATEGORY_WEIGHTS = [0.40, 0.35, 0.15, 0.10]


def generate_demand_points(
    boundary_gdf: gpd.GeoDataFrame,
    pois_gdf: gpd.GeoDataFrame,
    nodes_gdf: gpd.GeoDataFrame,
    n_points: int = 220,
    seed: int = RANDOM_SEED,
) -> gpd.GeoDataFrame:
    """Generate a synthetic, spatially realistic delivery-demand point set.

    Spatial logic (documented, reproducible):
      1. Draw candidate locations uniformly within the municipal boundary.
      2. Score each candidate by three drivers:
           - proximity to POIs (commercial/urban activity proxy)
           - proximity to the road network (accessibility proxy)
           - proximity to the geometric centre (settlement-density proxy,
             standard monocentric approximation for small district towns
             where fine-grained population raster data are not accessible)
      3. Accept/reject candidates via a probability proportional to the
         combined driver score, so demand naturally clusters near the
         commercial core and main roads rather than being spread evenly.
      4. Assign each accepted point a demand category and a demand volume
         (units/day) drawn from a lognormal distribution modulated by the
         same score, so busier locations tend to generate larger orders.

    Returns a GeoDataFrame with columns:
        demand_id, demand_units, demand_category, poi_proximity_score,
        road_proximity_score, centrality_score, composite_driver_score
    """
    rng = np.random.default_rng(seed)

    boundary_proj = boundary_gdf.to_crs(CRS_PROJECTED)
    minx, miny, maxx, maxy = boundary_proj.total_bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    diag = np.hypot(maxx - minx, maxy - miny)

    poi_proj = pois_gdf.to_crs(CRS_PROJECTED)
    poi_coords = np.array([[geom.x, geom.y] for geom in poi_proj.geometry])

    node_coords = nodes_gdf.reset_index()[["x", "y"]].to_numpy()

    boundary_poly = boundary_proj.geometry.iloc[0]

    accepted = []
    attempts = 0
    max_attempts = n_points * 60
    while len(accepted) < n_points and attempts < max_attempts:
        attempts += 1
        x = rng.uniform(minx, maxx)
        y = rng.uniform(miny, maxy)
        pt = Point(x, y)
        if not boundary_poly.contains(pt):
            continue

        # Proximity to nearest POI (closer = higher score)
        d_poi = np.min(np.hypot(poi_coords[:, 0] - x, poi_coords[:, 1] - y)) if len(poi_coords) else diag
        poi_score = np.exp(-d_poi / (diag * 0.12))

        # Proximity to nearest road node (closer = higher score)
        d_road = np.min(np.hypot(node_coords[:, 0] - x, node_coords[:, 1] - y))
        road_score = np.exp(-d_road / (diag * 0.06))

        # Distance-to-centre "settlement density" proxy
        d_centre = np.hypot(x - cx, y - cy)
        centrality_score = np.exp(-d_centre / (diag * 0.35))

        composite = 0.40 * poi_score + 0.30 * road_score + 0.30 * centrality_score
        accept_prob = 0.15 + 0.85 * composite  # baseline floor so periphery isn't empty

        if rng.random() < accept_prob:
            accepted.append({
                "geometry": pt,
                "poi_proximity_score": poi_score,
                "road_proximity_score": road_score,
                "centrality_score": centrality_score,
                "composite_driver_score": composite,
            })

    if len(accepted) < n_points:
        # top-up with uniform points if the rejection sampler undershoots
        needed = n_points - len(accepted)
        for _ in range(needed):
            x = rng.uniform(minx, maxx)
            y = rng.uniform(miny, maxy)
            pt = Point(x, y)
            accepted.append({
                "geometry": pt, "poi_proximity_score": 0.1,
                "road_proximity_score": 0.1, "centrality_score": 0.1,
                "composite_driver_score": 0.1,
            })

    df = pd.DataFrame(accepted[:n_points])
    df["demand_id"] = [f"D_{i:04d}" for i in range(len(df))]

    # Demand volume: lognormal, mean modulated by composite driver score
    base = 3.0 + 9.0 * df["composite_driver_score"].to_numpy()
    noise = rng.lognormal(mean=0.0, sigma=0.35, size=len(df))
    df["demand_units"] = np.clip(np.round(base * noise, 1), 0.5, None)

    df["demand_category"] = rng.choice(DEMAND_CATEGORIES, size=len(df), p=CATEGORY_WEIGHTS)

    gdf = gpd.GeoDataFrame(df, geometry="geometry", crs=CRS_PROJECTED)
    gdf = gdf[[
        "demand_id", "demand_units", "demand_category",
        "poi_proximity_score", "road_proximity_score", "centrality_score",
        "composite_driver_score", "geometry",
    ]]
    return gdf.to_crs(CRS_GEOGRAPHIC)


def save_demand(gdf: gpd.GeoDataFrame) -> None:
    DATA_SYNTHETIC.mkdir(parents=True, exist_ok=True)
    out_path = DATA_SYNTHETIC / "synthetic_delivery_demand.geojson"
    gdf.to_file(out_path, driver="GeoJSON")

    csv_gdf = gdf.copy()
    csv_gdf["longitude"] = csv_gdf.geometry.x
    csv_gdf["latitude"] = csv_gdf.geometry.y
    csv_gdf.drop(columns="geometry").to_csv(DATA_SYNTHETIC / "synthetic_delivery_demand.csv", index=False)
    print(f"[demand.py] Saved {len(gdf)} synthetic demand points to {DATA_SYNTHETIC}")
    print("[demand.py] NOTE: demand_units are SYNTHETIC — generated for methodological "
          "demonstration only, not observed order data.")


if __name__ == "__main__":
    boundary = gpd.read_file(DATA_PROCESSED / "boundary.geojson")
    pois = gpd.read_file(DATA_PROCESSED / "pois.geojson")
    nodes = gpd.read_file(DATA_PROCESSED / "road_nodes.geojson").to_crs(CRS_PROJECTED)
    demand = generate_demand_points(boundary, pois, nodes)
    save_demand(demand)
