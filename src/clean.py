import pandas as pd

from src.paths import RAW, PROCESSED
from src.config import load_config, added_columns


# ---------- common steps ----------

def apply_rules(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    apply the column decisions and the dataset rules to a raw table

    Parameters
    ----------
    table : DataFrame
        raw table with the original column names
    config : dict
        column decisions for the dataset (keep, na_values, fill_from,
        target_dtype, and dataset rules such as drop_numbers)
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        a new table with only the kept columns, converted types and dropped rows
    '''
    ...


def add_columns(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    add the flag and derived columns from the dataset rules

    Parameters
    ----------
    table : DataFrame
        table after apply_rules, still with the original column names
    config : dict
        column decisions for the dataset
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        a new table with the added columns
    '''
    ...


def rename_columns(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    rename the kept columns by target_name (the last step)

    Parameters
    ----------
    table : DataFrame
        table with the original column names
    config : dict
        column decisions for the dataset
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        a new table with snake_case names; columns without target_name keep their name
    '''

    new_names = {
        column: column_rules["target_name"]
        for column, column_rules in config["columns"].items()
        if column_rules["keep"] and "target_name" in column_rules
    }

    new_table = table.rename(columns=new_names, errors="raise")

    if is_log:
        print(f"columns before {list(table.columns)}")
        print(f"columns after {list(new_table.columns)}")

    return new_table

def check_columns(table: pd.DataFrame, config: dict, is_log: bool = False) -> None:
    '''
    check that the processed table has exactly the expected columns

    Parameters
    ----------
    table : DataFrame
        processed table
    config : dict
        column decisions for the dataset
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Raises
    ------
    AssertionError
        if the columns differ from the kept columns plus added_columns(config)
    '''

    kept = {
        column_rules.get("target_name", column)
        for column, column_rules in config["columns"].items()
        if column_rules["keep"]
    }
    expected = kept | set(added_columns(config))

    assert set(table.columns) == expected, set(table.columns) ^ expected

    if is_log:
        print(f"columns ok: {len(expected)} ({len(kept)} kept + {len(expected) - len(kept)} added)")


# ---------- one function per dataset ----------

def clean_bfro(is_log: bool = False) -> pd.DataFrame:
    '''
    clean the BFRO reports (incl. the masks from 01, e.g. year_suspect)

    Parameters
    ----------
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        the processed BFRO reports
    '''
    ...


def clean_loch_ness(is_log: bool = False) -> pd.DataFrame:
    '''
    clean the Loch Ness sightings

    Parameters
    ----------
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        the processed Loch Ness sightings
    '''
    ...


def clean_gbif(is_log: bool = False) -> pd.DataFrame:
    '''
    clean the GBIF records (read from the zip files; flags otter_survey and otter_wdc)

    Parameters
    ----------
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        the processed GBIF records
    '''
    ...


def clean_census(is_log: bool = False) -> pd.DataFrame:
    '''
    clean the county population table (latin-1; derived fips)

    Parameters
    ----------
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        the processed population per county
    '''
    ...


# ---------- BFRO and Census ----------

def normalize_county(name: str) -> str:
    '''
    normalize a county name for matching: lower case, no accents, letters only

    Parameters
    ----------
    name : string
        county name as written in BFRO or Census

    Returns
    -------
    string
        the normalized name
    '''
    ...


def join_bfro_census(bfro: pd.DataFrame, census: pd.DataFrame, is_log: bool = False) -> pd.DataFrame:
    '''
    add the county population to the BFRO reports

    Parameters
    ----------
    bfro : DataFrame
        processed BFRO reports
    census : DataFrame
        processed population per county
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        the BFRO reports with population_2010; county_renames are applied,
        and the unresolved county (Valdez-Chitina-Whittier) is left with NaN
    '''
    ...


if __name__ == "__main__":
    ...  # read raw + config -> write to data/processed