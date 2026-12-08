# Data

Avangrid provided the data for this capstone, and it belongs to Avangrid, so it isn't included in this repository.
The repository's MIT license covers the code only.

To run the notebooks, dashboards and figure script, put these files in this folder:

| File | Contents | Used by |
| --- | --- | --- |
| `cmp.csv`, `nyseg.csv`, `rge.csv`, `ui.csv` | Outages for each utility from 2018 onward, mostly bird contacts | `scripts/make_figures.py` |
| `Outages01012020through09012023.csv` | The raw export of all outages, January 2020 to September 2023 | `notebooks/outage_parser.ipynb` |
| `outage_parsed.csv` | The cleaned outages, written by `notebooks/outage_parser.ipynb` | `dashboard/outage_dashboard.py` |
| `outages_cleaned.csv` | Bird-contact outages prepared for the spatial analysis | `notebooks/risk_analysis.ipynb` |
| `confirmed_osprey_nests.csv` | Confirmed osprey nest locations | `notebooks/risk_analysis.ipynb`, `dashboard/nest_map.py` |
| `map_NY_CT.geojson` | Water features for New York and Connecticut | `notebooks/risk_analysis.ipynb` |
| `outages_clustered_numeric.csv` | Outages with their mixture-model cluster and probability | `notebooks/risk_analysis.ipynb` |
| `Osprey Data, Confirmed Nests as of 8.2.2023.xlsx` | Avangrid's osprey nest survey | `dashboard/nest_map.py` |

The per-utility files have the columns `CauseDesc`, `Division`, `OPCO` (the operating company), `faultlatitude`
and `faultlongitude`. `outage_parsed.csv` has `Mod_PSC_Cause`, `faultlatitude`, `faultlongitude`, `OPCO` and
`YYYYMM`.
