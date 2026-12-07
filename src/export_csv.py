'''
copy of data/processed as CSV, with the types of the columns, and a way to read it back

For a machine without pyarrow (Parquet can't be read there): the Parquet tables are written
as CSV files plus dtypes.json with the shape and the type of every column. load_csv_export
reads them back with the same types. It isn't part of the pipeline (not a DVC stage) and
the folder is in .gitignore.

Run from the root of the repository: python -m src.export_csv
'''
import json
from pathlib import Path

import pandas as pd

from src.paths import PROCESSED, ROOT, rel

# the folder for the CSV copy, next to data/ (in .gitignore)
CSV_EXPORT = ROOT / "csv_export"

# the file with the shape and the column types of every table
DTYPES_FILE = "dtypes.json"

# types that are read as text first, so that codes like fips keep their leading zeros
TEXT_DTYPES = {"string", "str", "category"}


def export_processed_csv(out_dir: Path = CSV_EXPORT, is_log: bool = False) -> dict:
    '''
    write every table in data/processed as CSV, plus the shape and the column types

    Parameters
    ----------
    out_dir : Path
        folder for the CSV files and dtypes.json (default CSV_EXPORT); created if missing
    is_log : bool
        print the shape of every table (default False)

    Returns
    -------
    dict
        {table name: {"shape": [rows, columns], "dtypes": {column: type}}}
    '''
    out_dir.mkdir(parents=True, exist_ok=True)

    dtypes = {}
    for path in sorted(PROCESSED.glob("*.parquet")):
        table = pd.read_parquet(path)
        table.to_csv(out_dir / f"{path.stem}.csv", index=False)
        dtypes[path.stem] = {"shape": list(table.shape), "dtypes": table.dtypes.astype(str).to_dict()}

    (out_dir / DTYPES_FILE).write_text(json.dumps(dtypes, indent=1), encoding="utf-8")

    if is_log:
        print(f"export_processed_csv: {rel(out_dir)}")
        for name, info in dtypes.items():
            print(f"\t{name}: {info['shape'][0]} x {info['shape'][1]}")

    return dtypes


def load_csv_export(in_dir: Path = CSV_EXPORT) -> dict:
    '''
    read the CSV copy back with the original column types

    The order of the categories isn't kept in CSV - they come back in alphabetical order.

    Parameters
    ----------
    in_dir : Path
        folder written by export_processed_csv (default CSV_EXPORT)

    Returns
    -------
    dict
        {table name: DataFrame}

    Raises
    ------
    AssertionError
        if a table doesn't have the shape or the column types from dtypes.json
    '''
    dtypes = json.loads((in_dir / DTYPES_FILE).read_text(encoding="utf-8"))

    tables = {}
    for name, info in dtypes.items():
        column_types = info["dtypes"]
        text_columns = [column for column, dtype in column_types.items() if dtype in TEXT_DTYPES]
        table = pd.read_csv(in_dir / f"{name}.csv", dtype={column: "string" for column in text_columns})

        for column, dtype in column_types.items():
            # dates are text in CSV; the unit (ns, us) comes from dtypes.json
            if dtype.startswith("datetime"):
                table[column] = pd.to_datetime(table[column]).astype(dtype)
            else:
                table[column] = table[column].astype(dtype)

        assert list(table.shape) == info["shape"], f"{name}: shape {table.shape}, expected {info['shape']}"
        loaded_types = table.dtypes.astype(str).to_dict()
        assert loaded_types == column_types, f"{name}: the column types don't match dtypes.json"
        tables[name] = table

    return tables


if __name__ == "__main__":
    export_processed_csv(is_log=True)
