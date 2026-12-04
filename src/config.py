import json

from src.paths import CONFIG

# columns
DESCRIPTIVE_KEYS = {"description", "source_dtype", "reason", "issues", "note"}
COLUMN_RULE_KEYS = {"keep", "target_dtype", "target_name",
                    "na_values", "fill_from", "fill_value", "fill_when", "strip"}

# dataset, by who uses them
ROW_RULE_KEYS = {"keep_rows", "drop_numbers", "drop_report_ids", "drop_rows",
                 "keep_basis_of_record", "set_na", "set_values"}     # apply_rules
ADDED_COLUMN_KEYS = {"flags", "derived"}                             # add_columns
AGGREGATE_KEYS = {"aggregate"}                                       # aggregate_roads
JOIN_KEYS = {"join_with_bfro", "join_with_census"}                   # join_bfro_census, check_census_match
INFO_KEYS = {"key", "county_key", "encounter_key"}                   # descriptive, not applied
ANALYSIS_KEYS = {"hypothesis_checks", "h2b_years", "max_uncertainty_m"}  # for the tests, not cleaning

DATASET_RULE_KEYS = ROW_RULE_KEYS | ADDED_COLUMN_KEYS | AGGREGATE_KEYS | JOIN_KEYS | INFO_KEYS | ANALYSIS_KEYS


def load_config(name: str, is_log: bool = False) -> dict:
    '''
    read the column decisions for a dataset

    Parameters
    ----------
    name : string
        dataset name, e.g. "bfro", "loch_ness", "gbif", "census", "roads", "forest"
    is_log : bool
        print the parameters in the check_known_keys calls (default False)

    Returns
    -------
    dict
        the contents of config/<name>_columns.json

    Raises
    ------
    FileNotFoundError
        if there is no config file for this dataset
    AssertionError
        if the config has a key the code doesn't know
    '''
    path = CONFIG / f"{name}_columns.json"
    if not path.exists():
        raise FileNotFoundError(f"No config for '{name}': {path} doesn't exist")
    with open(path, encoding="utf-8") as file:
        config = json.load(file)

    if is_log:
        print(f"load_config, name: {name}")

    column_keys = {key for column_rules in config["columns"].values() for key in column_rules}
    check_known_keys(column_keys, DESCRIPTIVE_KEYS | COLUMN_RULE_KEYS, f"{name} columns", is_log)
    check_known_keys(set(config["dataset"]), DATASET_RULE_KEYS, f"{name} dataset", is_log)
    return config


def added_column_rules(config: dict) -> dict:
    '''
    collect the rules for the columns we add to a dataset (flags and derived)

    Parameters
    ----------
    config : dict
        column decisions for the dataset

    Returns
    -------
    dict
        column name -> {"kind": "flags" or "derived", "rule": ..., "reason": ...}
    '''
    dataset = config["dataset"]
    return {
        name: {"kind": kind, **entry}
        for kind in ("flags", "derived")
        for name, entry in dataset.get(kind, {}).items()
    }


def check_known_keys(keys: set, known: set, where: str, is_log: bool = False) -> None:
    '''
    check that a config uses only keys the code knows

    Parameters
    ----------
    keys : set
        keys found in the config
    known : set
        keys the code knows how to handle
    where : string
        part of the config, for the error message
    is_log : bool
        print the parameters (default False)

    Raises
    ------
    AssertionError
        if there is a key the code doesn't know
    '''
    unknown = keys - known

    if is_log:
        print(f"check_known_keys")
        print(f"\tkeys: {keys}")
        print(f"\tknown: {known}")
        print(f"\twhere: {where}")
        print(f"\tunknown: {unknown}")

    assert not unknown, f"Unknown keys in {where}: {unknown}"