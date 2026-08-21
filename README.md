## GIS-Based Optimal Micro-Hub Location Selection for Urban Last-Mile Logistics: A Spatial–Economic Approach

*A reproducible GIS + spatial-economic framework for siting urban logistics micro-hubs, applied to Natore Municipality, Bangladesh.*

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python](https://img.shields.io/badge/Python-3.12-blue.svg)
![Reproducible](https://img.shields.io/badge/Reproducible-Yes-brightgreen.svg)
![Status](https://img.shields.io/badge/Status-Prototype%2FResearch-orange.svg)

![Micro-hub site selection map](outputs/figures/linkedin_A_where_should_hub_be_located.png)

---

## Overview

Where should a last-mile logistics micro-hub be located in a small urban
municipality, and how many hubs actually make economic sense? This project
builds a compact, end-to-end GIS + spatial-economic prototype that answers
both questions for **Natore Municipality, Bangladesh**, combining a GIS
suitability analysis (demand, accessibility, land use) with a transparent
spatial cost model and combinatorial location-allocation optimization. The
central finding the project is designed to surface: **the most spatially
suitable location is not necessarily the most economically optimal one.**

## Research Question

> Where should a micro-hub be located, and how many micro-hubs are
> economically justified for serving urban last-mile delivery demand?

## Objectives

1. Identify spatially suitable micro-hub locations using a multi-criteria GIS index.
2. Build a transparent spatial cost model covering transportation, operating, and rent costs.
3. Determine the economically optimal number and placement of micro-hubs (1, 2, or 3).
4. Quantify break-even behaviour: when do additional hubs stop paying for themselves?
5. Compare an optimized configuration against a non-optimized baseline.
6. Test the robustness of the result to ±20% changes in cost/demand assumptions.

## Study Area

**Natore Municipality, Natore District, Rajshahi Division, Bangladesh** —
centred at approximately 24.4206°N, 88.9885°E, covering an approximate
15.85 km² municipal extent. See [Limitations](#limitations) and
[docs/methodology.md](docs/methodology.md) for how the boundary was
obtained in this run.

## Methodology

```
Study Area & Roads → Synthetic Demand → Candidate Hubs → Suitability Index
        → Spatial Cost Model → Location-Allocation Optimization (k=1,2,3)
        → Break-Even Analysis → Baseline Comparison → Sensitivity Analysis
```

Full step-by-step methodology, formulas, and justification for every
parameter: **[docs/methodology.md](docs/methodology.md)**.

## Data Sources

| Layer | Real/open data? | What this run actually used |
|---|---|---|
| Municipal boundary | Attempted via OSMnx/Nominatim | **Synthetic fallback** (documented, reproducible), live geocoding was unreachable in this execution environment |
| Road network | Attempted via OSMnx/Overpass | **Synthetic fallback** (documented, reproducible grid + ring-road network) |
| POIs | Attempted via OSMnx/Overpass | **Synthetic fallback** (centre-weighted synthetic points) |
| Delivery demand | N/A — no public dataset exists | **Synthetic by design**, generated from spatial drivers |
| Cost parameters | N/A — no local cost data sourced | **Illustrative assumptions**, clearly labeled |

The code **always tries the real OpenStreetMap pull first**
(`src/data.py`) and will use it automatically wherever OSM services are
reachable, nothing needs to change to run this project against real OSM
data in an unrestricted environment. Every run logs exactly which source
was used to `data/processed/data_source_log.json`. **Nothing synthetic is
ever presented as observed data.**

## Methods

- **GIS suitability analysis**, 5-criterion, min-max normalized, weighted composite index (weights editable, AHP-style justification documented).
- **Network analysis**, road-node accessibility scoring; Euclidean × circuity-factor distance as a road-network travel-distance proxy.
- **Economic cost model**, transportation + operating + rent, fully parameterized and editable.
- **Location-allocation optimization**, exhaustive combinatorial search over candidate combinations for k = 1, 2, 3 hubs, nearest-hub demand assignment.
- **Sensitivity analysis**, ±20% perturbation of transportation cost, rent, and demand volume.

## Key Results

*(Values below are the actual output of this run, see `outputs/tables/results_summary.json` for the machine-readable version. Re-running the pipeline with the same seeds reproduces these exactly.)*

| Question | Result |
|---|---|
| Highest-suitability candidate | **C_09** (suitability index = 0.811) |
| Economically optimal configuration | **1 hub, candidate C_16** |
| Total annual cost (optimal) | **600,626 BDT/year** |
| Distance reduction vs. baseline | **39.3%** |
| Cost reduction vs. baseline | **2.8%** |
| Coverage within 2.5 km service threshold | 83.6% (optimal) vs. 42.3% (baseline) |
| Additional hub economically justified? | **No**, incremental fixed costs (≈571,000–572,000 BDT/yr per added hub) exceed transportation savings at every step (1→2 and 2→3) |
| Sensitivity | Optimal hub count (**k = 1**) is **stable** across all ±20% perturbations of transportation cost, rent, and demand volume |

**Interpretation.** The top-ranked *spatially* suitable site (C_09) differs
from the *economically* optimal site (C_16), confirming the project's
core premise. At the assumed cost structure, a single, centrally-located,
high-accessibility hub outperforms multi-hub configurations because fixed
per-hub costs (staffing/operating + rent) dominate the relatively small
transportation-cost savings achievable at Natore's synthetic demand
volume. This is a legitimate and interesting output of the model, not a
degenerate result, see `outputs/figures/fig07_cost_vs_number_of_hubs.png`
for the visual breakdown of fixed vs. transportation cost by scenario.

### Figures

| # | Figure | File |
|---|---|---|
| 1 | Study area and road network | `outputs/maps/fig01_study_area_road_network.png` |
| 2 | Synthetic demand density | `outputs/maps/fig02_synthetic_demand_density.png` |
| 3 | Micro-Hub Suitability Index map | `outputs/maps/fig03_suitability_index_map.png` |
| 4 | Candidate + selected optimal hub | `outputs/maps/fig04_candidates_selected_hubs.png` |
| 5 | Baseline vs. optimized network | `outputs/maps/fig05_baseline_vs_optimized_network.png` |
| 6 | 1/2/3-hub scenario comparison | `outputs/figures/fig06_scenario_comparison.png` |
| 7 | Total annual cost vs. number of hubs | `outputs/figures/fig07_cost_vs_number_of_hubs.png` |
| 8 | Sensitivity analysis | `outputs/figures/fig08_sensitivity_analysis.png` |
| A–C | LinkedIn-ready figures | `outputs/figures/linkedin_A_*.png`, `linkedin_B_*.png`, `linkedin_C_*.png` |

## Limitations

- **Synthetic delivery demand.** No real order/delivery records were used; all 220 demand points and volumes are generated from plausible spatial drivers under a fixed random seed, explicitly labeled synthetic throughout.
- **Synthetic boundary/road network/POIs.** Used only because live OpenStreetMap access (Nominatim/Overpass) was unreachable in the execution environment that built this repository. The code prefers real OSM data automatically when available, see [docs/methodology.md](docs/methodology.md) §1.
- **Illustrative cost parameters.** Transportation cost/km, hub operating cost, and rent are assumed, round, order-of-magnitude values, not observed market prices or company financial data.
- **Distance approximation.** Road-network travel distance is approximated as Euclidean distance × a 1.25 circuity factor, not full shortest-path routing, to keep the combinatorial search over thousands of candidate combinations tractable.
- **Transferability.** Findings reflect the assumed demand distribution and cost structure for a town of Natore's size; they are not empirical claims about Natore's actual logistics economics.

## Reproducibility

```bash
git clone <this-repo-url>
cd GIS-MicroHub-Optimization
pip install -r requirements.txt

# Run the full pipeline (data → demand → suitability → economics → figures)
python run_pipeline.py

# Or step through the analysis interactively:
jupyter notebook notebooks/
```

All random processes use fixed seeds (`RANDOM_SEED = 42` for demand,
`seed = 7` for candidates, etc., see each module). Re-running
`run_pipeline.py` reproduces every table and figure in this repository
exactly. The project runs entirely from the repository root using
relative paths; no absolute local paths are used anywhere in the code.


## Technologies

Python 3.12 · GeoPandas · OSMnx · NetworkX · Shapely · Matplotlib · NumPy · Pandas · SciPy · scikit-learn · Jupyter

## Citation

If you use or build on this project, please cite it as:

```
Ali, M. K. (2026). GIS-Based Optimal Micro-Hub Location Selection for Urban
Last-Mile Logistics: A Spatial–Economic Approach [Software]. Centre for
Environmental Research & Innovation (CERI).
https://github.com/mdkhademali/gis-microhub-optimization
```

---

*Md Khadem Ali · Head of Geospatial & Data Analytics, Centre for Environmental Research & Innovation (CERI) · [www.khademali.com](https://khademali.com)*
