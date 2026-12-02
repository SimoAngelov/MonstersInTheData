'''
scratch file for trying out the functions in src/ (not part of the pipeline)

run from the project root:  python test.py
'''
import pandas as pd

from src.paths import RAW, PROCESSED, CONFIG
from src.config import load_config, added_columns
from src.clean import (
    apply_rules, add_columns, rename_columns, check_columns,
    clean_bfro, clean_loch_ness, clean_gbif, clean_census,
    normalize_county, join_bfro_census,
)

pd.set_option("display.max_columns", 40)


# ---------- config ----------
bfro_config = load_config("bfro")
bfro_columns = added_columns(bfro_config)
for name, entry in bfro_columns.items():
    print(f"column {name}:")
    for key, value in entry.items():
        print(f"\t{key}: {value}")


# ---------- one dataset at a time (comment out what you don't need) ----------
# bfro = clean_bfro(is_log=True)
# print(bfro.shape)
# print(bfro.head())

# census = clean_census(is_log=True)
# print(census.shape)

# loch_ness = clean_loch_ness(is_log=True)
# gbif = clean_gbif(is_log=True)


# ---------- join ----------
# print(normalize_county("Doña Ana County"))
# bfro_with_population = join_bfro_census(bfro, census, is_log=True)
# print(bfro_with_population["population_2010"].isna().sum())  # expect 1 report