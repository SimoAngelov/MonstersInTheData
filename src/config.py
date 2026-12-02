import json

from src.paths import CONFIG


def load_config(name: str) -> dict:
    '''
    read the column decisions for a dataset

    Parameters
    ----------
    name : string
        dataset name, e.g. "bfro", "loch_ness", "gbif", "census"

    Returns
    -------
    dict
        the contents of config/<name>_columns.json

    Raises
    ------
    FileNotFoundError
        if there is no config file for this dataset
    '''
    path = CONFIG / f"{name}_columns.json"
    if not path.exists():
        raise FileNotFoundError(f"No config for '{name}': {path} doesn't exist")
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def added_columns(config: dict) -> dict:
    '''
    collect the columns we add to a dataset (flags and derived)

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