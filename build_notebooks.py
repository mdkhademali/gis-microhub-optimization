"""build_notebooks.py, generates notebooks/01-05 as .ipynb files (unexecuted)."""
import nbformat as nbf
from pathlib import Path

NB_DIR = Path(__file__).resolve().parent / "notebooks"
NB_DIR.mkdir(exist_ok=True)


def make_nb(cells):
    nb = nbf.v4.new_notebook()
    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    return nb


def md(text):
    return nbf.v4.new_markdown_cell(text)


def code(text):
    return nbf.v4.new_code_cell(text)


# ============================================================ 01 ==========
nb1 = make_nb([
    md("# 01 — Data Preparation\n"
       "**GIS-Based Optimal Micro-Hub Location Selection — Natore Municipality, Bangladesh**\n\n"
       "This notebook prepares the base GIS layers for the study:\n"
       "- Municipal boundary\n"
       "- Road network (nodes and edges)\n"
       "- Commercial/urban-activity points of interest (POIs)\n\n"
       "**Data strategy.** The pipeline first attempts to pull real OpenStreetMap data via "
       "`osmnx`. If the live geocoding/Overpass services are unreachable (e.g. in a "
       "network-restricted execution environment), it falls back to a documented, "
       "reproducible **synthetic** boundary/road-network/POI set that approximates the real "
       "spatial layout of Natore Municipality. Whichever source is used is recorded in "
       "`data/processed/data_source_log.json` — see the printed log below for what was "
       "actually used in this run. This never silently overstates the data as real."),
    code("import sys\nsys.path.insert(0, '..')\nimport geopandas as gpd\nimport matplotlib.pyplot as plt\n"
         "from src import data as data_mod\nfrom src import visualization as viz\n"
         "%matplotlib inline"),
    md("## Prepare boundary, road network, and POIs"),
    code("boundary, G, pois, nodes_gdf, edges_gdf = data_mod.prepare_all(save=True)\n"
         "print(f'Boundary: {len(boundary)} feature(s)')\n"
         "print(f'Road network: {len(nodes_gdf)} nodes, {len(edges_gdf)} edges')\n"
         "print(f'POIs: {len(pois)} points')"),
    md("## Data source log\nConfirms which layers used real OSM data vs. the documented synthetic fallback."),
    code("import json\nlog = json.load(open('../data/processed/data_source_log.json'))\n"
         "for k, v in log.items():\n    print(f\"{k}: {v['source']}\")\n    if v.get('note'):\n        print(f\"   note: {v['note']}\")"),
    md("## Quick visual check"),
    code("fig, ax = plt.subplots(figsize=(7,6))\n"
         "boundary.to_crs(edges_gdf.crs).boundary.plot(ax=ax, color='black', linewidth=1.5)\n"
         "edges_gdf.plot(ax=ax, color='#999999', linewidth=0.6)\n"
         "pois.to_crs(edges_gdf.crs).plot(ax=ax, color='purple', markersize=15)\n"
         "ax.set_title('Study area: boundary, road network, POIs')\n"
         "ax.set_axis_off()\nplt.show()"),
    md("## Summary\n"
       "The boundary, road network, and POI layers are saved to `data/processed/` as GeoJSON "
       "for use by all subsequent notebooks. Proceed to **02_demand_model.ipynb**."),
])

# ============================================================ 02 ==========
nb2 = make_nb([
    md("# 02 — Synthetic Delivery Demand Model\n\n"
       "> **Synthetic delivery demand generated for methodological demonstration.**\n"
       "> No real order/delivery records were used. Demand values below are **not** "
       "observed data.\n\n"
       "This notebook generates ~220 synthetic delivery-demand points using a reproducible, "
       "spatially-driven sampling procedure (random seed = 42) based on three drivers: "
       "proximity to POIs (commercial activity), proximity to the road network "
       "(accessibility), and proximity to the municipal centre (settlement-density proxy)."),
    code("import sys\nsys.path.insert(0, '..')\nimport geopandas as gpd\nimport matplotlib.pyplot as plt\n"
         "from src import demand as demand_mod\nfrom src import visualization as viz\n"
         "%matplotlib inline\n\n"
         "boundary = gpd.read_file('../data/processed/boundary.geojson')\n"
         "pois = gpd.read_file('../data/processed/pois.geojson')\n"
         "nodes = gpd.read_file('../data/processed/road_nodes.geojson').to_crs('EPSG:32645')"),
    md("## Generate synthetic demand points"),
    code("demand_gdf = demand_mod.generate_demand_points(boundary, pois, nodes, n_points=220, seed=42)\n"
         "demand_mod.save_demand(demand_gdf)\n"
         "demand_gdf.head()"),
    md("## Demand summary statistics (synthetic)"),
    code("demand_gdf['demand_units'].describe()"),
    code("demand_gdf['demand_category'].value_counts(normalize=True).round(3) * 100"),
    md("## Demand density visualization"),
    code("fig, ax = plt.subplots(figsize=(7,6))\n"
         "d_proj = demand_gdf.to_crs('EPSG:32645')\n"
         "sc = ax.scatter(d_proj.geometry.x, d_proj.geometry.y, c=d_proj['demand_units'],\n"
         "                 cmap='OrRd', s=15 + d_proj['demand_units']*5, alpha=0.85)\n"
         "boundary.to_crs('EPSG:32645').boundary.plot(ax=ax, color='black', linewidth=1.2)\n"
         "fig.colorbar(sc, ax=ax, label='Synthetic demand (units/day)')\n"
         "ax.set_title('Synthetic delivery demand (for methodological demonstration)')\n"
         "ax.set_axis_off()\nplt.show()"),
    md("## Summary\nSynthetic demand points and attributes are saved to `data/synthetic/`. "
       "Proceed to **03_spatial_suitability.ipynb**."),
])

# ============================================================ 03 ==========
nb3 = make_nb([
    md("# 03 — Candidate Locations and Spatial Suitability Analysis\n\n"
       "This notebook (a) generates 20-30 candidate micro-hub locations constrained to be "
       "near the road network and mutually spaced apart, and (b) computes a 5-criterion "
       "**Micro-Hub Suitability Index** (0-1) for each candidate.\n\n"
       "**Weights are configurable** — see `src/suitability.py::SUITABILITY_WEIGHTS`. The "
       "defaults used here are an illustrative AHP-style scheme documented in "
       "`docs/methodology.md`, not derived from an empirical expert survey."),
    code("import sys\nsys.path.insert(0, '..')\nimport geopandas as gpd\nimport matplotlib.pyplot as plt\n"
         "from src import suitability as suit_mod\n%matplotlib inline\n\n"
         "boundary = gpd.read_file('../data/processed/boundary.geojson')\n"
         "pois = gpd.read_file('../data/processed/pois.geojson')\n"
         "nodes = gpd.read_file('../data/processed/road_nodes.geojson').to_crs('EPSG:32645')\n"
         "demand_gdf = gpd.read_file('../data/synthetic/synthetic_delivery_demand.geojson')"),
    md("## Suitability weighting scheme (editable configuration)"),
    code("suit_mod.SUITABILITY_WEIGHTS"),
    md("## Generate candidate locations"),
    code("candidates = suit_mod.generate_candidate_locations(boundary, nodes)\n"
         "print(f'{len(candidates)} candidate locations generated')"),
    md("## Compute the suitability index"),
    code("scored = suit_mod.compute_suitability(candidates, demand_gdf, pois, nodes, boundary)\n"
         "suit_mod.save_candidates(scored)\n"
         "scored[['candidate_id','suitability_index','suitability_rank']].head(10)"),
    md("## Suitability index map"),
    code("fig, ax = plt.subplots(figsize=(7,6))\n"
         "cand_proj = scored.to_crs('EPSG:32645')\n"
         "sc = ax.scatter(cand_proj.geometry.x, cand_proj.geometry.y, c=cand_proj['suitability_index'],\n"
         "                 cmap='viridis', s=140, edgecolor='black')\n"
         "boundary.to_crs('EPSG:32645').boundary.plot(ax=ax, color='black', linewidth=1.2)\n"
         "fig.colorbar(sc, ax=ax, label='Suitability index (0-1)')\n"
         "ax.set_title('Micro-Hub Suitability Index by candidate location')\n"
         "ax.set_axis_off()\nplt.show()"),
    md("## Top-ranked candidate\nThe highest-suitability candidate is reported below. Note: the "
       "**most spatially suitable** location is not necessarily the **economically optimal** "
       "one — this is examined in Notebook 04."),
    code("scored.iloc[0][['candidate_id','suitability_index','demand_density','road_accessibility',\n"
         "                 'demand_proximity','commercial_activity','landuse_suitability']]"),
    md("## Summary\nCandidate locations with suitability scores are saved to `data/synthetic/`. "
       "Proceed to **04_economic_optimization.ipynb**."),
])

# ============================================================ 04 ==========
nb4 = make_nb([
    md("# 04 — Spatial Cost Model and Economic Optimization\n\n"
       "This notebook implements Steps 5-9 of the methodology:\n"
       "1. Spatial cost model (transportation + operating + rent)\n"
       "2. Location-allocation optimization for k = 1, 2, 3 micro-hubs (exhaustive search)\n"
       "3. Break-even / incremental cost interpretation\n"
       "4. Baseline vs. optimized comparison\n"
       "5. Sensitivity analysis (±20%)\n\n"
       "> **All cost parameters are illustrative assumptions for methodological "
       "demonstration** (see `src/economics.py::COST_ASSUMPTIONS`), not observed market "
       "prices."),
    code("import sys\nsys.path.insert(0, '..')\nimport geopandas as gpd\nimport numpy as np\nimport pandas as pd\n"
         "from src import economics as econ_mod\nfrom src import optimization as opt_mod\n\n"
         "scored = gpd.read_file('../data/synthetic/candidate_locations_suitability.geojson')\n"
         "demand_gdf = gpd.read_file('../data/synthetic/synthetic_delivery_demand.geojson')\n"
         "cand_proj = scored.to_crs('EPSG:32645')\ndemand_proj = demand_gdf.to_crs('EPSG:32645')\n"
         "cand_xy = np.array([[g.x, g.y] for g in cand_proj.geometry])\n"
         "demand_xy = np.array([[g.x, g.y] for g in demand_proj.geometry])\n"
         "demand_units = demand_proj['demand_units'].to_numpy()"),
    md("## Cost assumptions (editable configuration)"),
    code("econ_mod.COST_ASSUMPTIONS"),
    md("## Build the (candidate x demand) network-distance matrix\n"
       "Straight-line distance x a 1.25 circuity factor approximates road-network travel "
       "distance without requiring full shortest-path routing for every combination."),
    code("dist_matrix_m = econ_mod.network_distance_matrix(cand_xy, demand_xy)\n"
         "dist_matrix_km = (dist_matrix_m * econ_mod.CIRCUITY_FACTOR) / 1000.0\n"
         "dist_matrix_km.shape"),
    md("## Economic optimization: k = 1, 2, 3 hubs (exhaustive search)"),
    code("scenario_results = opt_mod.run_all_scenarios(dist_matrix_km, demand_units, k_values=(1,2,3), top_n=len(cand_xy))\n"
         "best_rows = []\nfor k, df in scenario_results.items():\n"
         "    best = df.iloc[0].to_dict()\n"
         "    ids = [scored.iloc[i]['candidate_id'] for i in best['candidate_indices']]\n"
         "    best['candidate_ids'] = ', '.join(ids)\n"
         "    best_rows.append(best)\n"
         "    print(f\"k={k}: {ids} -> {best['total_annual_cost_bdt']:,.0f} BDT/yr, "
         "coverage={best['pct_demand_within_threshold']:.1f}%\")"),
    code("best_df = pd.DataFrame(best_rows).drop(columns=['candidate_indices'])\n"
         "best_df = econ_mod.summarize_scenarios(best_df.to_dict('records'))\n"
         "best_df[['n_hubs','candidate_ids','total_distance_km','avg_distance_km',\n"
         "         'total_annual_cost_bdt','pct_demand_within_threshold','cost_per_delivery_unit_bdt']]"),
    md("## Break-even / incremental cost interpretation\n"
       "**Concept:** more micro-hubs reduce travel distance but increase fixed costs. "
       "The table below shows whether each additional hub is economically justified."),
    code("rows = []\nfor i in range(1, len(best_df)):\n"
         "    prev, curr = best_df.iloc[i-1], best_df.iloc[i]\n"
         "    rows.append({'transition': f\"{int(prev['n_hubs'])} -> {int(curr['n_hubs'])}\",\n"
         "                 'incremental_annual_cost_bdt': curr['total_annual_cost_bdt'] - prev['total_annual_cost_bdt'],\n"
         "                 'distance_reduction_km': prev['total_distance_km'] - curr['total_distance_km'],\n"
         "                 'economically_justified': curr['total_annual_cost_bdt'] < prev['total_annual_cost_bdt']})\n"
         "breakeven_df = pd.DataFrame(rows)\nbreakeven_df"),
    md("## Baseline vs. optimized comparison\n"
       "Baseline = the lowest-suitability single candidate site (proxy for an ad hoc, "
       "non-optimized facility choice)."),
    code("worst_idx = int(scored['suitability_index'].idxmin())\n"
         "baseline = opt_mod.evaluate_combination((worst_idx,), dist_matrix_km, demand_units)\n"
         "optimized = best_df.loc[best_df['total_annual_cost_bdt'].idxmin()]\n"
         "print('Baseline total annual cost: {:,.0f} BDT'.format(baseline['total_annual_cost_bdt']))\n"
         "print('Optimized total annual cost: {:,.0f} BDT'.format(optimized['total_annual_cost_bdt']))\n"
         "dist_improve = (baseline['total_distance_km'] - optimized['total_distance_km']) / baseline['total_distance_km'] * 100\n"
         "cost_improve = (baseline['total_annual_cost_bdt'] - optimized['total_annual_cost_bdt']) / baseline['total_annual_cost_bdt'] * 100\n"
         "print(f'Distance reduction: {dist_improve:.1f}%')\nprint(f'Cost reduction: {cost_improve:.1f}%')"),
    md("## Sensitivity analysis (±20%)\n"
       "Perturbs transportation cost/km, hub rent, and demand volume one at a time and "
       "re-optimizes to test whether the optimal hub count is stable."),
    code("sens_df, sens_best_k = opt_mod.sensitivity_analysis(dist_matrix_km, demand_units,\n"
         "    econ_mod.COST_ASSUMPTIONS, k_values=(1,2,3), top_n=len(cand_xy))\n"
         "sens_best_k"),
    md("## Summary\nAll scenario, break-even, baseline-comparison, and sensitivity tables are "
       "saved to `outputs/tables/` by `run_pipeline.py`. Proceed to "
       "**05_results_and_visualization.ipynb**."),
])

# ============================================================ 05 ==========
nb5 = make_nb([
    md("# 05 — Results and Visualization\n\n"
       "This notebook loads the result tables produced by the pipeline and reports the "
       "final answers to the project's key research questions. All figures referenced here "
       "are generated by `make_figures.py` (called from `run_pipeline.py`) and saved under "
       "`outputs/maps/` and `outputs/figures/`."),
    code("import sys\nsys.path.insert(0, '..')\nimport json\nimport pandas as pd\nfrom IPython.display import Image, display\n\n"
         "scenario_df = pd.read_csv('../outputs/tables/scenario_comparison_1_2_3_hubs.csv')\n"
         "breakeven_df = pd.read_csv('../outputs/tables/breakeven_analysis.csv')\n"
         "baseline_df = pd.read_csv('../outputs/tables/baseline_vs_optimized.csv')\n"
         "sens_df = pd.read_csv('../outputs/tables/sensitivity_optimal_k_summary.csv')\n"
         "summary = json.load(open('../outputs/tables/results_summary.json'))"),
    md("## Key results summary"),
    code("summary"),
    md("### 1. Highest spatial suitability"),
    code("print(f\"Candidate {summary['top_suitability_candidate']} \"\n"
         "      f\"(suitability index = {summary['top_suitability_score']:.3f})\")"),
    md("### 2-3. Economically optimal configuration"),
    code("print(f\"Optimal number of hubs: {summary['economically_optimal_n_hubs']}\")\n"
         "print(f\"Optimal location(s): {summary['economically_optimal_candidate_ids']}\")\n"
         "print(f\"Total annual cost: {summary['economically_optimal_annual_cost_bdt']:,.0f} BDT\")"),
    md("### 4-5. Improvement vs. baseline"),
    code("print(f\"Distance reduction vs baseline: {summary['distance_reduction_vs_baseline_pct']:.1f}%\")\n"
         "print(f\"Cost reduction vs baseline: {summary['cost_reduction_vs_baseline_pct']:.1f}%\")"),
    md("### 6. Effect of additional hubs"),
    code("breakeven_df"),
    md("### 7. Sensitivity to assumptions"),
    code("sens_df"),
    md("## Figures"),
    code("for f in ['fig01_study_area_road_network','fig02_synthetic_demand_density',\n"
         "          'fig03_suitability_index_map','fig04_candidates_selected_hubs',\n"
         "          'fig05_baseline_vs_optimized_network']:\n"
         "    display(Image(filename=f'../outputs/maps/{f}.png', width=600))"),
    code("for f in ['fig06_scenario_comparison','fig07_cost_vs_number_of_hubs','fig08_sensitivity_analysis']:\n"
         "    display(Image(filename=f'../outputs/figures/{f}.png', width=600))"),
    md("## Limitations\n"
       "- Delivery demand is **synthetic**, generated from plausible spatial drivers, not observed orders.\n"
       "- The road network is a **documented reproducible fallback** where live OSM access was unavailable.\n"
       "- Cost parameters (transportation cost/km, hub operating cost, rent) are **illustrative "
       "assumptions**, not observed market prices.\n"
       "- Results are reproducible (fixed random seeds) and internally consistent, but should not "
       "be read as empirical findings about Natore's actual logistics economics without "
       "validation against real data.\n\n"
       "See `docs/methodology.md` and the main `README.md` for the full discussion."),
])

notebooks = {
    "01_data_preparation.ipynb": nb1,
    "02_demand_model.ipynb": nb2,
    "03_spatial_suitability.ipynb": nb3,
    "04_economic_optimization.ipynb": nb4,
    "05_results_and_visualization.ipynb": nb5,
}

for name, nb in notebooks.items():
    path = NB_DIR / name
    nbf.write(nb, path)
    print(f"Wrote {path}")
