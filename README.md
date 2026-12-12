# MonstersInTheData
Studying the patterns behind the sightings, not the monsters themselves.

Course project for Data Science 2026, SoftUni.
See the [project proposal](docs/project_proposal.ipynb).

## Contents
- [Main notebook](notebooks/MonstersInTheData.ipynb) - the summary of the project: the question, the answer and the results (start here)
- [Project structure](#project-structure) - where the notebooks, the code and the data are
- [Setup](#setup) - the Python environment and the packages
- [Getting the data](#getting-the-data) - `dvc pull`, the data sources and where they come from
  - [Roads and forest (H3)](#roads-and-forest-h3) - how the two files for H3 were made and why we chose these sources
- [Cleaning the data](#cleaning-the-data) - `dvc repro` and what's in each processed file
  - [Without pyarrow](#without-pyarrow) - a CSV copy of the processed data for machines without `pyarrow`
  - [Cross-references between the notebooks](#cross-references-between-the-notebooks) - the script that turns the section numbers into links

## Project structure
- [`notebooks/`](notebooks) - the analysis, in order. They import code from `src/`
  - [`MonstersInTheData.ipynb`](notebooks/MonstersInTheData.ipynb) - the main notebook: a summary of the whole project (start here)
  - [`01_data_collection.ipynb`](notebooks/01_data_collection.ipynb) - review of the raw data and the decisions
  - [`02_data_cleaning.ipynb`](notebooks/02_data_cleaning.ipynb) - the cleaning steps, the rows they affect, and the common table
  - [`03_data_exploration.ipynb`](notebooks/03_data_exploration.ipynb) - exploratory analysis of the processed data
  - [`04_data_analysis.ipynb`](notebooks/04_data_analysis.ipynb) - the tests of the hypotheses
- [`src/`](src) - reusable code
  - [`paths.py`](src/paths.py) - the project paths, relative to the root of the repository
  - [`config.py`](src/config.py) - reads the decisions in `config/`
  - [`clean.py`](src/clean.py) - the cleaning (the DVC stage): raw data + `config/` → `data/processed/`
  - [`added_columns.py`](src/added_columns.py) - the flags and the derived columns we add to each dataset
  - [`extract_roads.py`](src/extract_roads.py) - takes the 4 columns we need from the EPA road file (one-off, not part of the pipeline)
  - [`harmonise.py`](src/harmonise.py) - the common table of all sources
  - [`stats.py`](src/stats.py) - the statistical tests of `04`
  - [`crossrefs.py`](src/crossrefs.py) - the anchors in the headings and the links between the sections of the notebooks
  - [`export_csv.py`](src/export_csv.py) - a CSV copy of `data/processed/`
- [`config/`](config) - the decisions per column for each dataset (JSON), read by `src/clean.py`
- `data/`
  - [`raw/`](data/raw) - raw data, one folder per source, tracked with DVC (only the `.dvc` files are in Git)
  - `processed/` - cleaned data (Parquet), the output of the DVC stage (from `dvc pull` or `dvc repro`)
- [`docs/project_proposal.ipynb`](docs/project_proposal.ipynb) - the project proposal
- [`dvc.yaml`](dvc.yaml) - the DVC pipeline (the `clean` stage)
- [`requirements.txt`](requirements.txt) - the Python packages
- [`test.py`](test.py) - scratch file for trying out the functions in `src/` (not part of the pipeline)
- `csv_export/` - CSV copy of `data/processed/` (not in Git, made by `src/export_csv.py`)

## Setup
The project uses Python 3.14 in a conda environment:

```
conda create -n monsters python=3.14
conda activate monsters
pip install -r requirements.txt
```

If a `monsters` environment already exists, close VS Code first and remove it with `conda env remove -n monsters` - Windows can't delete files that a running kernel holds.

The notebooks are in `notebooks/` and import code from `src/`. Run them from the `notebooks/` folder.

The interactive map in section 3 of `03_data_exploration.ipynb` (Folium) isn't saved in the notebook, because it is large and GitHub doesn't show it. To see it, uncomment the last line of its cell and run the notebook locally. The static maps next to it are visible in GitHub.

## Getting the data
Raw data are tracked with [DVC](https://dvc.org). The DVC cache is stored in a public repository ([MonstersInTheData-storage](https://github.com/SimoAngelov/MonstersInTheData-storage)), so no account or token is needed:

```
pip install dvc
dvc pull
```

If the storage repository is unavailable, the raw data can be downloaded directly from their original sources:

```
dvc update -R data/raw
```

The MD5 hashes in the `.dvc` files identify the exact versions used. If `git status` shows a changed `.dvc` file after `dvc update`, the source has changed since this analysis.

GBIF keeps the download files until May 29, 2027. After that, `dvc update` no longer works for the two GBIF files, but `dvc pull` still does, and the DOIs below stay valid.

The road and forest files are different - they're added with `dvc add`, so `dvc update` can't download them again. Where they come from and how to make them again is below.

| Dataset | Source |
|---------|--------|
| BFRO Bigfoot reports | [TidyTuesday 2022-09-13](https://github.com/rfordatascience/tidytuesday/tree/main/data/2022/2022-09-13) (T. Renner) |
| Loch Ness Monster reports | [Paxton, Shine & Popov (2025)](https://github.com/Tullimonstrum/NessiestatsforJSDSE), GPL-3 |
| GBIF - American black bear (*Ursus americanus*), USA | GBIF.org (29 November 2026) GBIF Occurrence Download [doi:10.15468/dl.a29h4q](https://doi.org/10.15468/dl.a29h4q). Filters: has coordinates, no geospatial issues, country = USA |
| GBIF - Eurasian otter (*Lutra lutra*), Loch Ness area | GBIF.org (29 November 2026) GBIF Occurrence Download [doi:10.15468/dl.79twvb](https://doi.org/10.15468/dl.79twvb). Filters: has coordinates, no geospatial issues, 57.0-57.5° N, 4.9-4.1° W |
| US Census - county population, April 1, 2010 | U.S. Census Bureau, Vintage 2020 - [CO-EST2020-alldata](https://www2.census.gov/programs-surveys/popest/datasets/2010-2020/counties/totals/co-est2020-alldata.csv). Used: `ESTIMATESBASE2010` (2010 census count with later corrections, county boundaries as of January 1, 2020) |
| Roads - road density by county | U.S. EPA, [Smart Location Database v3](https://catalog.data.gov/dataset/smart-location-database) (Jan 2021). Used: `D3A`, `Ac_Land` |
| Forest - tree canopy by county, 2020 | Greenfield & Nowak (2023), USDA Forest Service, [doi:10.2737/RDS-2022-0085](https://doi.org/10.2737/RDS-2022-0085). Used: `PCTCAN2020` |

### Roads and forest (H3)

#### Roads - EPA Smart Location Database (v3, Jan 2021)

- **File:** `EPA_SmartLocationDatabase_V3_Jan_2021_Final.csv`, direct link: https://edg.epa.gov/EPADataCommons/public/OA/EPA_SmartLocationDatabase_V3_Jan_2021_Final.csv (downloaded on 2026-12-02)
- **MD5 of the CSV:** `17ee28cd5ed7793ac9a24564615d76c3`
- **Documentation:** Chapman, J., Fox, E. H., Bachman, W., Frank, L. D., Thomas, J., & Reyes, A. R. (2021). *Smart Location Database: Technical Documentation and User Guide, Version 3.0.* U.S. EPA. https://www.epa.gov/sites/default/files/2021-06/documents/epa_sld_3.0_technicaldocumentationuserguide_may2021.pdf
- **In the repo:** `data/raw/roads/sld_roads.csv.gz` (DVC), made with `python -m src.extract_roads <path to the CSV or zip>`

Why this source? The proposal said TIGER/Line or OpenStreetMap. Both give us road lines, so we'd have to cut them by county ourselves. The SLD already has the road network density for every census block group. We only need to add the block groups up by county.

What's in `D3A`? It's the total road density - all road types, from HERE maps (2018) - in miles of road per square mile of land (p. 20). The land is `Ac_Land`, in acres (p. 19). So `sum(D3A × Ac_Land) / sum(Ac_Land)` gives us the miles of road per square mile of the whole county.

Why only 4 columns? The CSV is 192 MB, which is too big for GitHub. We keep `STATEFP`, `COUNTYFP`, `Ac_Land` and `D3A` - that's about 3 MB.

Two things to know. `STATEFP` and `COUNTYFP` come without leading zeros ("8" instead of "08"), so we add them back. `GEOID20` is broken in EPA's own file - it's in scientific notation, like `4.8113E+11` - so we don't use it.

#### Forest - Greenfield & Nowak (2023)

- **Source:** Greenfield, E. J., & Nowak, D. J. (2023). *Percent tree and impervious cover for 2020 and projected in 2070 for three RPA scenarios (average, maximum and minimum) for the 2020 RPA Assessment.* Fort Collins, CO: Forest Service Research Data Archive. https://doi.org/10.2737/RDS-2022-0085
- **Downloaded from:** the DataLumos mirror - https://www.datalumos.org/datalumos/project/248918/version/V1/view (2026-12-03). The USFS site blocks requests from our network. The zip is the original one - 192,170 bytes, the same size as in the USFS catalog.
- **MD5:** zip `cdfa4043dc2a0733f6ddbaaff9eb2bb9`, `Average_Scenario.csv` `e27a7f51631ee0a96d8ed06583de7e63`
- **In the repo:** `data/raw/forest/Average_Scenario.csv` (DVC), copied from `Data/` in the zip. We use `GEOID` and `PCTCAN2020` (percent tree canopy in 2020).

Why this source? The proposal said NLCD. NLCD is a raster map, so we'd have to work out the forest share of every county ourselves. Here it's already done for every county in the lower 48 states. Tree canopy isn't exactly forest, but it's close enough for a county-level comparison.

We tried the USFS FIA county estimates first. About 30% of the counties there had `-1` (missing), including whole states like Georgia and Texas. So we dropped it.

Things to know. `GEOID` comes without leading zeros for 287 counties. The file isn't UTF-8, so we read it as `latin-1`. "Doña Ana" is broken in the file itself, but we join by `GEOID`, so it doesn't matter. There's no data for Alaska and Hawaii. The authors filled missing values from a neighboring county. All three scenario files have the same 2020 values - they only differ for 2070 - so it doesn't matter which one we take.


## Cleaning the data
The cleaning is a DVC stage (`clean` in `dvc.yaml`). It reads the raw data and the decisions in `config/`, and writes one Parquet file per dataset to `data/processed/`. Run it from the root of the repository:

```
dvc repro
```

DVC runs the stage again only if something it depends on has changed: `config/`, `data/raw/`, or one of the four files in `src/` that the cleaning uses (`clean.py`, `config.py`, `added_columns.py`, `paths.py`). Otherwise it skips it. The other files in `src/` are for the analysis, so changing them doesn't rerun the cleaning. `dvc pull` gets `data/processed/` as well, so after a pull there's nothing to run.

The same works without DVC:

```
python -m src.clean
```

Why `python -m` and not `python src/clean.py`? The code imports `src.paths` and `src.config`, and Python finds the `src` package only when it starts from the root.

Why Parquet and not CSV? Parquet keeps the types from the cleaning - the dates, the FIPS codes with their leading zeros, and whole numbers with missing values (`Int64`). A CSV would lose all three.

| File | Rows | Columns | What's in it |
|------|------|---------|--------------|
| `bfro.parquet` | 5020 | 31 | BFRO reports, with the county FIPS code and population from Census |
| `census.parquet` | 3143 | 6 | population per county, April 1, 2010 |
| `loch_ness.parquet` | 1432 | 16 | Loch Ness reports |
| `gbif_bear.parquet` | 39176 | 15 | black bear records, USA |
| `gbif_otter.parquet` | 648 | 15 | otter records, Loch Ness area |
| `roads.parquet` | 3142 | 3 | road density (miles of road per square mile of land) and land area (acres) per county |
| `forest.parquet` | 3108 | 2 | tree canopy per county, 2020 (percent) |

What each step does and how many rows it changes is in `notebooks/02_data_cleaning.ipynb`. At the end (section 7) all sources go into one common table - one row per report or encounter, with the same columns for every source. It's made by `src/harmonise.py` every time a notebook needs it, so it isn't a separate file.

### Without pyarrow
Parquet needs `pyarrow`. On a machine without it, the processed tables can be copied as CSV, together with the type of every column:

```
python -m src.export_csv
```

This writes the CSV files and `dtypes.json` to `csv_export/` (ignored by Git). `load_csv_export()` in the same file reads them back with the original types. It's only a copy for checking the code - the analysis uses the Parquet files.

### Cross-references between the notebooks
The section numbers in the text of the notebooks ("3.2.7 in `01`", "(2.1)") are links to the sections, and every numbered heading has an anchor (`sec-3-2-7`). They're made by a script, not by hand:

```
python -m src.crossrefs notebooks/*.ipynb            # add the anchors and the links
python -m src.crossrefs --check notebooks/*.ipynb    # only check that every link has its anchor
```

It only changes the Markdown cells and can run again after new text - it doesn't link anything twice. JupyterLab and nbviewer jump to the section; VS Code and GitHub open the right notebook, but at the top. It isn't part of the DVC pipeline.

### Checking the outputs before a commit
After Restart and Run All on Windows a block of printed text sometimes comes out twice - the same text and the same numbers, in a different cell each run. The code prints it once. Before committing notebooks with new outputs:

```
python -m src.check_outputs notebooks/*.ipynb
```

It lists the code cells whose printed text differs from the last commit. After a change in the code a difference is expected; a doubled block means the cell should run again. It isn't part of the DVC pipeline.