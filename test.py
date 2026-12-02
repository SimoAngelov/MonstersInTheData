'''
scratch file for trying out the functions in src/ (not part of the pipeline)

run from the project root:  python test.py
'''
import pandas as pd

from src.paths import RAW, PROCESSED, CONFIG
from src.config import load_config, added_column_rules
from src.clean import (
    apply_row_rules, add_columns, convert_types, select_columns,
    rename_columns, check_columns,
    clean_bfro, clean_loch_ness, clean_gbif, clean_census,
    normalize_county, join_bfro_census,
)

pd.set_option("display.max_columns", 40)


# ---------- config ----------
# bfro_config = load_config("bfro", is_log=True)
# for name, entry in added_column_rules(bfro_config).items():
#     print(f"column {name}:")
#     for key, value in entry.items():
#         print(f"\t{key}: {value}")


# ---------- one dataset at a time (comment out what you don't need) ----------
census = clean_census(is_log=True)
# expect 3143 unique FIPS codes, all with 5 characters
print(census["fips"].nunique(), census["fips"].str.len().unique())

# loch_ness = clean_loch_ness(is_log=True)
# print(loch_ness.shape)

# bfro = clean_bfro(is_log=True)
# print(bfro.shape)
# print(bfro.head())

# gbif = clean_gbif(is_log=True)


# ---------- join ----------
# print(normalize_county("Doña Ana County"))
# bfro_with_population = join_bfro_census(bfro, census, is_log=True)
# expect 1 report without population (Valdez-Chitina-Whittier)
# print(bfro_with_population["population_2010"].isna().sum())