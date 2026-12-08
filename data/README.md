# Data

Avangrid provided this data for the capstone, and it belongs to Avangrid. Keep the repository private and don't
redistribute the files. The repository's MIT license covers the code only, not this data.

## Committed files

| File | Rows | Contents |
| --- | ---: | --- |
| `cmp.csv` | 4,581 | Outages for Central Maine Power (Maine) |
| `nyseg.csv` | 3,403 | Outages for New York State Electric & Gas (New York) |
| `rge.csv` | 1,180 | Outages for Rochester Gas and Electric (New York) |
| `ui.csv` | 1,989 | Outages for United Illuminating (Connecticut) |
| `outage_parsed.csv` | 153,342 | All outages for the four utilities, January 2020 to September 2023 |

The four utility files cover 2018 onward and share the columns `CauseDesc`, `Division`, `OPCO` (the operating
company), `faultlatitude` and `faultlongitude`. About 98% of their rows are bird contacts; the rest are foreign
objects, other animals and similar causes.

`outage_parsed.csv` has the columns `Mod_PSC_Cause`, `faultlatitude`, `faultlongitude`, `OPCO` and `YYYYMM`. It is
written by `notebooks/outage_parser.ipynb` and read by `dashboard/outage_dashboard.py`.

## Inputs that are not committed

Put these files in this folder to run the notebooks and the nest map:

| File | Used by |
| --- | --- |
| `Outages01012020through09012023.csv` | `notebooks/outage_parser.ipynb` (the raw outage export) |
| `outages_cleaned.csv` | `notebooks/risk_analysis.ipynb` |
| `confirmed_osprey_nests.csv` | `notebooks/risk_analysis.ipynb`, `dashboard/nest_map.py` |
| `map_NY_CT.geojson` | `notebooks/risk_analysis.ipynb` (water features for New York and Connecticut) |
| `outages_clustered_numeric.csv` | `notebooks/risk_analysis.ipynb` |
| `Osprey Data, Confirmed Nests as of 8.2.2023.xlsx` | `dashboard/nest_map.py` |
