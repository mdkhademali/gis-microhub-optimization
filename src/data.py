"""
data.py
-------
Study-area preparation: municipal boundary, road network, and points of
interest (POIs) for Natore Municipality, Bangladesh.

DATA STRATEGY
-------------
This module first attempts to pull real OpenStreetMap data via OSMnx
(road network, boundary, POIs). Many execution environments (including
the one used to build this repository) restrict outbound network access
to the Overpass/Nominatim APIs. When that happens, the module falls back
to a documented, reproducible SYNTHETIC road network and boundary that
approximates the real spatial layout of Natore Municipality:

    - Centered on the real town centroid (24.4206 N, 88.9885 E)
    - Sized to the approximate municipal extent (~4.2 km x 3.6 km)
    - Built as an irregular grid + ring-road graph, which is a standard,
      well-documented way to approximate small South-Asian district-town
      street layouts (a dense core grid + a bypass/ring road + radial
      arterials) when live OSM pulls are unavailable.

Whichever path is used, the resulting boundary/graph/POI objects have an
identical schema, so every downstream notebook/script is agnostic to
which source produced them. The active data source is always recorded
in `data/processed/data_source_log.json` and printed to stdout — this
is never silently swapped for real data in the README or results.
"""

from __future__ import annotations

import json
import os
import warnings
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from shapely.geometry import Point, Polygon, box

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
RANDOM_SEED = 42
CRS_GEOGRAPHIC = "EPSG:4326"
CRS_PROJECTED = "EPSG:32645"  # UTM Zone 45N — correct for Natore, Bangladesh

# Real-world centroid of Natore town (documented, public knowledge)
NATORE_CENTER_LAT = 24.4206
NATORE_CENTER_LON = 88.9885

# Approximate municipal extent (half-widths, in metres) used for the
# reproducible fallback boundary. Natore Municipality covers roughly
# 15.85 sq km; this box (~4.2 km x 3.6 km) approximates that footprint.
HALF_WIDTH_M = 2100
HALF_HEIGHT_M = 1800

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"


def _log_source(name: str, source: str, note: str = "") -> None:
    """Append a record of which data source (real OSM vs synthetic
    fallback) was actually used, so the README/limitations section can
    cite this file rather than an assumption."""
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    log_path = DATA_PROCESSED / "data_source_log.json"
    log = {}
    if log_path.exists():
        log = json.loads(log_path.read_text())
    log[name] = {"source": source, "note": note}
    log_path.write_text(json.dumps(log, indent=2))
    print(f"[data.py] {name}: source='{source}' {('- ' + note) if note else ''}")


def get_study_area_boundary() -> gpd.GeoDataFrame:
    """Return the Natore Municipality boundary as a GeoDataFrame (EPSG:4326).

    Tries OSMnx `geocode_to_gdf` first. Falls back to a rectangular
    approximation centered on the real town centroid if the live
    geocoding service is unreachable (e.g. sandboxed/offline execution).
    """
    try:
        import osmnx as ox

        gdf = ox.geocode_to_gdf("Natore Municipality, Natore, Bangladesh")
        gdf = gdf[["geometry"]].copy()
        gdf["name"] = "Natore Municipality"
        _log_source("boundary", "OpenStreetMap (osmnx.geocode_to_gdf)")
        return gdf.to_crs(CRS_GEOGRAPHIC)
    except Exception as exc:  # noqa: BLE001 — deliberately broad: any
        # network/geocoding failure should trigger the documented fallback
        warnings.warn(f"OSM boundary fetch failed ({exc}); using synthetic fallback.")

    # --- Reproducible synthetic fallback -----------------------------------
    center = gpd.GeoSeries([Point(NATORE_CENTER_LON, NATORE_CENTER_LAT)], crs=CRS_GEOGRAPHIC)
    center_proj = center.to_crs(CRS_PROJECTED).iloc[0]
    rect_proj = box(
        center_proj.x - HALF_WIDTH_M,
        center_proj.y - HALF_HEIGHT_M,
        center_proj.x + HALF_WIDTH_M,
        center_proj.y + HALF_HEIGHT_M,
    )
    gdf = gpd.GeoDataFrame({"name": ["Natore Municipality (approximated)"]},
                            geometry=[rect_proj], crs=CRS_PROJECTED)
    gdf = gdf.to_crs(CRS_GEOGRAPHIC)
    _log_source(
        "boundary", "synthetic_fallback",
        "Rectangular approximation centred on the real town centroid "
        "(24.4206N, 88.9885E), sized to the municipality's approximate "
        "15.85 sq km extent. Used because live OSM geocoding was unreachable.",
    )
    return gdf


def get_road_network(boundary_gdf: gpd.GeoDataFrame) -> nx.MultiDiGraph:
    """Return a drivable road network graph covering the boundary.

    Tries OSMnx `graph_from_polygon` first. Falls back to a synthetic,
    reproducible grid-plus-ring-road graph representative of a small
    South-Asian district-town street layout.
    """
    try:
        import osmnx as ox

        polygon = boundary_gdf.to_crs(CRS_GEOGRAPHIC).geometry.iloc[0]
        G = ox.graph_from_polygon(polygon, network_type="drive", simplify=True)
        G = ox.project_graph(G, to_crs=CRS_PROJECTED)
        _log_source("road_network", "OpenStreetMap (osmnx.graph_from_polygon)")
        return G
    except Exception as exc:  # noqa: BLE001
        warnings.warn(f"OSM road network fetch failed ({exc}); using synthetic fallback.")

    return _synthetic_road_network(boundary_gdf)


def _synthetic_road_network(boundary_gdf: gpd.GeoDataFrame) -> nx.MultiDiGraph:
    """Build a reproducible synthetic road network: an irregular core
    grid (representing the dense municipal core) plus a rectangular ring
    road and four radial arterials connecting the core to the ring —
    a standard simplified representation of small Bangladeshi district
    towns such as Natore.
    """
    rng = np.random.default_rng(RANDOM_SEED)

    boundary_proj = boundary_gdf.to_crs(CRS_PROJECTED)
    minx, miny, maxx, maxy = boundary_proj.total_bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2

    G = nx.MultiDiGraph()
    G.graph["crs"] = CRS_PROJECTED
    node_id = 0
    node_lookup = {}

    def add_node(x, y):
        nonlocal node_id
        key = (round(x, 1), round(y, 1))
        if key in node_lookup:
            return node_lookup[key]
        nid = node_id
        G.add_node(nid, x=x, y=y)
        node_lookup[key] = nid
        node_id += 1
        return nid

    def add_edge(n1, n2, road_type="residential"):
        x1, y1 = G.nodes[n1]["x"], G.nodes[n1]["y"]
        x2, y2 = G.nodes[n2]["x"], G.nodes[n2]["y"]
        length = float(np.hypot(x2 - x1, y2 - y1))
        G.add_edge(n1, n2, length=length, highway=road_type)
        G.add_edge(n2, n1, length=length, highway=road_type)

    # --- Core grid (dense municipal centre, ~60% of extent) ---
    core_half_w = (maxx - minx) * 0.30
    core_half_h = (maxy - miny) * 0.30
    n_cols, n_rows = 7, 6
    xs = np.linspace(cx - core_half_w, cx + core_half_w, n_cols)
    ys = np.linspace(cy - core_half_h, cy + core_half_h, n_rows)
    # jitter grid nodes slightly for a realistic, non-perfectly-rectilinear layout
    grid_nodes = {}
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            jx = x + rng.uniform(-25, 25)
            jy = y + rng.uniform(-25, 25)
            grid_nodes[(i, j)] = add_node(jx, jy)
    for i in range(n_cols):
        for j in range(n_rows):
            if i + 1 < n_cols:
                add_edge(grid_nodes[(i, j)], grid_nodes[(i + 1, j)], "residential")
            if j + 1 < n_rows:
                add_edge(grid_nodes[(i, j)], grid_nodes[(i, j + 1)], "residential")

    # --- Ring road around the municipal boundary (primary road) ---
    ring_pts = []
    n_ring = 16
    for k in range(n_ring):
        angle = 2 * np.pi * k / n_ring
        rx = cx + (maxx - minx) / 2 * 0.92 * np.cos(angle)
        ry = cy + (maxy - miny) / 2 * 0.92 * np.sin(angle)
        ring_pts.append(add_node(rx, ry))
    for k in range(n_ring):
        add_edge(ring_pts[k], ring_pts[(k + 1) % n_ring], "primary")

    # --- Radial arterials connecting core grid corners to ring road ---
    corners = [grid_nodes[(0, 0)], grid_nodes[(n_cols - 1, 0)],
               grid_nodes[(0, n_rows - 1)], grid_nodes[(n_cols - 1, n_rows - 1)],
               grid_nodes[(n_cols // 2, 0)], grid_nodes[(n_cols // 2, n_rows - 1)],
               grid_nodes[(0, n_rows // 2)], grid_nodes[(n_cols - 1, n_rows // 2)]]
    for corner in corners:
        gx, gy = G.nodes[corner]["x"], G.nodes[corner]["y"]
        # connect to the NEAREST ring node so radial arterials fan out
        # cleanly rather than crossing the whole study area
        dists = [np.hypot(gx - G.nodes[rp]["x"], gy - G.nodes[rp]["y"]) for rp in ring_pts]
        nearest_ring = ring_pts[int(np.argmin(dists))]
        add_edge(corner, nearest_ring, "secondary")

    _log_source(
        "road_network", "synthetic_fallback",
        f"Reproducible grid(core, {n_cols}x{n_rows}) + ring-road({n_ring} nodes) "
        f"+ radial-arterial network generated with numpy seed={RANDOM_SEED}. "
        "Approximates a typical small Bangladeshi district-town street layout "
        "(dense core + bypass ring + radial connectors). Used because live "
        "OSM road data was unreachable.",
    )
    return G


def get_pois(boundary_gdf: gpd.GeoDataFrame, n_pois: int = 40) -> gpd.GeoDataFrame:
    """Return commercial/urban-activity POIs within the boundary.

    Tries OSMnx `features_from_polygon` for shops/markets/offices.
    Falls back to a reproducible synthetic POI set concentrated around
    the municipal core (reflecting typical commercial clustering).
    """
    try:
        import osmnx as ox

        polygon = boundary_gdf.to_crs(CRS_GEOGRAPHIC).geometry.iloc[0]
        tags = {"shop": True, "amenity": ["marketplace", "bank", "pharmacy"], "office": True}
        gdf = ox.features_from_polygon(polygon, tags=tags)
        gdf = gdf[gdf.geometry.type == "Point"][["geometry"]].reset_index(drop=True)
        gdf["poi_id"] = [f"POI_{i:04d}" for i in range(len(gdf))]
        _log_source("pois", "OpenStreetMap (osmnx.features_from_polygon)")
        return gdf.to_crs(CRS_GEOGRAPHIC)
    except Exception as exc:  # noqa: BLE001
        warnings.warn(f"OSM POI fetch failed ({exc}); using synthetic fallback.")

    rng = np.random.default_rng(RANDOM_SEED + 1)
    boundary_proj = boundary_gdf.to_crs(CRS_PROJECTED)
    minx, miny, maxx, maxy = boundary_proj.total_bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2

    # Commercial POIs cluster near the centre (higher density) with a
    # long tail toward the periphery — reflects typical district-town
    # commercial geography (central bazaar + scattered local shops).
    pts = []
    for _ in range(n_pois):
        r = rng.exponential(scale=(maxx - minx) * 0.18)
        theta = rng.uniform(0, 2 * np.pi)
        x = np.clip(cx + r * np.cos(theta), minx, maxx)
        y = np.clip(cy + r * np.sin(theta), miny, maxy)
        pts.append(Point(x, y))

    gdf = gpd.GeoDataFrame(
        {"poi_id": [f"POI_{i:04d}" for i in range(n_pois)]}, geometry=pts, crs=CRS_PROJECTED
    ).to_crs(CRS_GEOGRAPHIC)
    _log_source(
        "pois", "synthetic_fallback",
        f"{n_pois} points drawn from a centre-weighted exponential radial "
        f"distribution (numpy seed={RANDOM_SEED + 1}), approximating typical "
        "commercial clustering around a district-town core bazaar.",
    )
    return gdf


def graph_to_gdfs(G: nx.MultiDiGraph):
    """Convert a (real or synthetic) road graph to node/edge GeoDataFrames
    in the projected CRS, for plotting and network analysis."""
    node_records = []
    for n, d in G.nodes(data=True):
        node_records.append({"osmid": n, "x": d["x"], "y": d["y"], "geometry": Point(d["x"], d["y"])})
    nodes_gdf = gpd.GeoDataFrame(node_records, crs=CRS_PROJECTED).set_index("osmid")

    edge_records = []
    for u, v, k, d in G.edges(keys=True, data=True):
        x1, y1 = G.nodes[u]["x"], G.nodes[u]["y"]
        x2, y2 = G.nodes[v]["x"], G.nodes[v]["y"]
        from shapely.geometry import LineString
        edge_records.append({
            "u": u, "v": v, "key": k, "length": d.get("length", 0),
            "highway": d.get("highway", "unclassified"),
            "geometry": LineString([(x1, y1), (x2, y2)]),
        })
    edges_gdf = gpd.GeoDataFrame(edge_records, crs=CRS_PROJECTED)
    return nodes_gdf, edges_gdf


def prepare_all(save: bool = True):
    """Run the full Step-1 data preparation pipeline and optionally save
    outputs to data/processed/."""
    boundary = get_study_area_boundary()
    G = get_road_network(boundary)
    pois = get_pois(boundary)
    nodes_gdf, edges_gdf = graph_to_gdfs(G)

    if save:
        DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
        boundary.to_file(DATA_PROCESSED / "boundary.geojson", driver="GeoJSON")
        pois.to_file(DATA_PROCESSED / "pois.geojson", driver="GeoJSON")
        edges_gdf.to_crs(CRS_GEOGRAPHIC).to_file(DATA_PROCESSED / "road_edges.geojson", driver="GeoJSON")
        nodes_gdf_geo = nodes_gdf.set_crs(CRS_PROJECTED).to_crs(CRS_GEOGRAPHIC)
        nodes_gdf_geo.to_file(DATA_PROCESSED / "road_nodes.geojson", driver="GeoJSON")
        print(f"[data.py] Saved boundary, road network ({len(nodes_gdf)} nodes, "
              f"{len(edges_gdf)} edges), and {len(pois)} POIs to {DATA_PROCESSED}")

    return boundary, G, pois, nodes_gdf, edges_gdf


if __name__ == "__main__":
    prepare_all()
