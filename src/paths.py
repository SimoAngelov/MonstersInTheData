'''
project paths, resolved relative to the repository root

Used by the notebooks and by src/clean.py, so that no path is hard-coded.
'''
from pathlib import Path

# the root of the project
ROOT = Path(__file__).resolve().parent.parent

# the raw data, the processed data and the config folders
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
CONFIG = ROOT / "config"


def rel(path: str | Path) -> str:
    '''
    path relative to the repo root, with forward slashes

    Parameters
    ----------
    path : string or Path
        a path inside the repository

    Returns
    -------
    string
        e.g. "data/processed/bfro.parquet"
    '''
    return Path(path).resolve().relative_to(ROOT).as_posix()
