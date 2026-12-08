# Avangrid outage risk

A data science capstone with Avangrid on bird-caused power outages. It maps where birds keep knocking out power
across New York, Connecticut and Maine, and ranks each outage location by risk so crews know which poles to
retrofit first.

![Map of bird-contact outages across New York, Connecticut and Maine, colored by risk tier](docs/risk-map.svg)

## Why it matters

Ospreys build their nests on utility poles and towers near water, and birds that touch energized lines cause
outages, equipment damage and fires, and are often killed. Across Avangrid's four utilities, bird contact accounts
for thousands of recorded outages. Retrofitting a pole with nest platforms, perch guards or covered conductors
costs money, and ospreys are protected under the Migratory Bird Treaty Act, so active nests can't simply be
removed. Knowing where the risk concentrates lets crews spend retrofit budgets on the poles that matter most.

## What we did

1. **Combined the data.** About 11,000 outages from four utilities (CMP, NYSEG, RG&E and UI), each with fault
   coordinates, were joined with confirmed osprey nest locations and water features in GeoPandas.
2. **Built two spatial features per outage.** The distance to the nearest water, and whether the outage falls
   inside a 1 km buffer around a confirmed nest.
3. **Scored risk two ways.**
   - A rule-based label for each utility, from the two features.
   - A Gaussian mixture model with 3 clusters on the scaled features. It assigns each location a high, medium or
     low risk tier, with a probability for each tier.
4. **Mapped the results.** Folium maps of outages, nest buffers, risk tiers and outage density, plus two Streamlit
   dashboards: one for outages and nests, and one to explore all 153,000 outages by month, utility and cause.

![How each location is scored](docs/scoring.svg)

| ![Close-up of southern and midcoast Maine](docs/hotspot-maine.svg) | ![Outage locations by utility and risk tier](docs/by-utility.svg) |
| --- | --- |

**About these figures.** The outage locations are the capstone data. The risk tiers in the figures are an
illustrative approximation, not the Gaussian mixture model's output, which needs the nest and water data that
aren't in this repository: each location is ranked by how many bird-contact outages fall within 2 km of it,
within its own utility. `scripts/make_figures.py` regenerates them.

## Known issues

- **Distances are in degrees.** The notebook buffers nests and measures distance to water in latitude and
  longitude, so "1 km" is actually 1,000 degrees and the water threshold is in degrees too. Reprojecting to a
  metric coordinate system first, such as UTM zone 18N (EPSG:32618), fixes both.
- **Cluster labels are assumed.** The mixture model's clusters are mapped to high, medium and low by number, and
  the notebook notes this may be wrong. Labelling each cluster by its average distance to water and nest share
  would make it reliable.
- **One rule looks inverted.** The rule-based labels rate "near water, away from nests" as high risk, above
  "near water and near a nest".

## Run it

Needs Python 3.10 or newer. Avangrid's data isn't included in this repository: put the files listed in
[`data/README.md`](data/README.md) into `data/` first.

```sh
pip install -r requirements.txt
streamlit run dashboard/outage_dashboard.py   # explore all outages by month, utility and cause
streamlit run dashboard/nest_map.py           # outages and confirmed osprey nests
jupyter notebook notebooks/risk_analysis.ipynb
```

## Repository layout

| Path | Purpose |
| --- | --- |
| `notebooks/risk_analysis.ipynb` | Spatial features, rule-based labels, the Gaussian mixture model and the maps |
| `notebooks/outage_parser.ipynb` | Cleans the raw outage export into `data/outage_parsed.csv` |
| `dashboard/outage_dashboard.py` | Streamlit explorer for all outages |
| `dashboard/nest_map.py` | Streamlit map of outages and confirmed nests |
| `data/` | Where Avangrid's data goes (not included); see [`data/README.md`](data/README.md) |
| `docs/` | The figures in this README |
| `scripts/make_figures.py` | Regenerates the figures |

## Team

Kari Chen, Aditya Chilla, Aparna Palit and Mahmoud Tarifi, with Avangrid as the project sponsor, 2023.
