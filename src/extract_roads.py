'''
extract the road density columns from the EPA Smart Location Database (one-off step, not part of the DVC pipeline)

The full file (~192 MB as CSV) is over GitHub's 100 MB limit for the DVC storage, and we use 4 of its
columns, so only this extract goes into DVC. Run from the project root:

    python -m src.extract_roads <path to the downloaded SLD csv or zip>

Source: https://catalog.data.gov/dataset/smart-location-database (Smart Location Database v3, Jan 2021)
'''
import hashlib
import sys
from pathlib import Path

import pandas as pd

from src.paths import RAW

# the columns we need: county code, land area (the weight) and the road network density
ROAD_COLUMNS = ["STATEFP", "COUNTYFP", "Ac_Land", "D3A"]

OUTPUT = RAW / "roads" / "sld_roads.csv.gz"


def file_md5(path: Path) -> str:
    '''
    compute the MD5 hash of a file, to record which version of the source was used

    Parameters
    ----------
    path : Path
        file to hash

    Returns
    -------
    string
        the MD5 hash as hex digits
    '''
    md5 = hashlib.md5()
    with open(path, "rb") as file:
        # read in blocks, the file is large
        for block in iter(lambda: file.read(1 << 20), b""):
            md5.update(block)
    return md5.hexdigest()


def extract_roads(source: Path, is_log: bool = False) -> pd.DataFrame:
    '''
    read only the road columns from the Smart Location Database and fix the county codes

    Parameters
    ----------
    source : Path
        the downloaded SLD file (csv, or a zip with one csv inside)
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        one row per block group: STATEFP, COUNTYFP (with leading zeros), Ac_Land, D3A

    Raises
    ------
    AssertionError
        if a value is missing or a county code doesn't have the expected length
    '''
    # as text: the codes are written without leading zeros in the source ("8" instead of "08")
    roads = pd.read_csv(source, usecols=ROAD_COLUMNS, dtype={"STATEFP": str, "COUNTYFP": str})

    roads["STATEFP"] = roads["STATEFP"].str.zfill(2)
    roads["COUNTYFP"] = roads["COUNTYFP"].str.zfill(3)

    assert roads.notna().all().all(), "missing values in the extract"
    assert (roads["STATEFP"].str.len() == 2).all() and (roads["COUNTYFP"].str.len() == 3).all()

    if is_log:
        counties = (roads["STATEFP"] + roads["COUNTYFP"]).nunique()
        print(f"block groups: {len(roads)}, counties: {counties}")

    return roads


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.extract_roads <path to the SLD csv or zip>")

    source = Path(sys.argv[1])
    print(f"source: {source.name}, MD5 {file_md5(source)}")

    roads = extract_roads(source, is_log=True)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    roads.to_csv(OUTPUT, index=False)
    print(f"written: {OUTPUT} ({OUTPUT.stat().st_size} B)")
