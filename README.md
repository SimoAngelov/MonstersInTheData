# MonstersInTheData
Studying the patterns behind the sightings, not the monsters themselves.

Course project for Data Science 2026, SoftUni.
See the [project proposal](docs/project_proposal.ipynb).

## Setup
The project uses Python 3.14 in a conda environment:

```
conda create -n monsters python=3.14
conda activate monsters
pip install -r requirements.txt
```

The notebooks are in `notebooks/` and import code from `src/`. Run them from the `notebooks/` folder.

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

| Dataset | Source |
|---------|--------|
| BFRO Bigfoot reports | [TidyTuesday 2022-09-13](https://github.com/rfordatascience/tidytuesday/tree/main/data/2022/2022-09-13) (T. Renner) |
| Loch Ness Monster reports | [Paxton, Shine & Popov (2025)](https://github.com/Tullimonstrum/NessiestatsforJSDSE), GPL-3 |
| GBIF – American black bear (*Ursus americanus*), USA | GBIF.org (29 November 2026) GBIF Occurrence Download [doi:10.15468/dl.a29h4q](https://doi.org/10.15468/dl.a29h4q). Filters: has coordinates, no geospatial issues, country = USA |
| GBIF – Eurasian otter (*Lutra lutra*), Loch Ness area | GBIF.org (29 November 2026) GBIF Occurrence Download [doi:10.15468/dl.79twvb](https://doi.org/10.15468/dl.79twvb). Filters: has coordinates, no geospatial issues, 57.0–57.5° N, 4.9–4.1° W |
| US Census – county population, April 1, 2010 | U.S. Census Bureau, Vintage 2020 – [CO-EST2020-alldata](https://www2.census.gov/programs-surveys/popest/datasets/2010-2020/counties/totals/co-est2020-alldata.csv). Used: `ESTIMATESBASE2010` (2010 census count with later corrections, county boundaries as of January 1, 2020) |

## Project structure
```
config/         decisions per column for each dataset (JSON), read by src/clean.py
data/raw/       raw data, tracked with DVC
docs/           project proposal
notebooks/      01_data_collection.ipynb – review of the four datasets and the decisions
                02_data_cleaning.ipynb – the cleaning steps and the rows they affect
src/            reusable code: paths, config, cleaning (clean.py), added columns (added_columns.py)
test.py         scratch file for trying out the functions in src/ (not part of the pipeline)
```