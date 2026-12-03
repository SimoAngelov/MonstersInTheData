import pandas as pd
import unicodedata

from src.paths import RAW, PROCESSED, rel
from src.config import ROW_RULE_KEYS, COLUMN_RULE_KEYS, load_config, added_column_rules
from src.added_columns import BFRO_ADDED, LOCH_NESS_ADDED, GBIF_ADDED, CENSUS_ADDED

IMPLEMENTED_COLUMN_RULES = {"keep", "target_dtype", "target_name", "strip",
                            "na_values", "fill_from", "fill_value", "fill_when"}

# one GBIF download per species, a tab-separated file inside each zip
GBIF_FILES = {
    "bear": "ursus_americanus_us.zip",
    "otter": "lutra_lutra_loch_ness.zip",
}

# keys of a set_values / set_na item that aren't the id column
SET_RULE_KEYS = {"column", "from", "to", "reason"}

# ---------- common steps ----------

def ids_mask(table: pd.DataFrame, id_column: str, ids, rule_name: str) -> pd.Series:
    '''
    find the rows with the given ids and check that every id is there

    Parameters
    ----------
    table : DataFrame
        table with the original column names
    id_column : string
        column with the ids, e.g. Report.ID
    ids : integer or list
        one id or a list of ids from the config
    rule_name : string
        name of the rule, for the error message

    Returns
    -------
    Series
        True for the rows with one of the ids

    Raises
    ------
    AssertionError
        if an id from the config isn't in the table - then the rule would do nothing
    '''
    ids = ids if isinstance(ids, list) else [ids]

    # numbers are compared as numbers (BFRO number), text as text (Loch Ness Report.ID: 3560.1)
    if pd.api.types.is_numeric_dtype(table[id_column]):
        column_values = table[id_column]
        wanted = ids
    else:
        column_values = table[id_column].astype(str)
        wanted = [str(one_id) for one_id in ids]

    missing = set(wanted) - set(column_values)
    assert not missing, f"{rule_name}: ids {missing} not found in {id_column}"

    return column_values.isin(wanted)


def id_column_of(item: dict) -> str:
    '''
    find the id column of a set_values / set_na item, e.g. {"Report.ID": 4078, "column": ...}

    Parameters
    ----------
    item : dict
        one item of the rule

    Returns
    -------
    string
        the only key that isn't column, from, to or reason
    '''
    id_columns = item.keys() - SET_RULE_KEYS
    assert len(id_columns) == 1, f"Expected one id column in {item}, found {id_columns}"
    return id_columns.pop()


def apply_row_rules(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    keep or drop rows by the dataset rules (they may use columns we drop later)

    Parameters
    ----------
    table : DataFrame
        raw table with the original column names
    config : dict
        column decisions for the dataset (dataset rules such as keep_rows, drop_numbers)
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        a new table without the dropped rows

    Raises
    ------
    NotImplementedError
        if a row rule hasn't been implemented
    '''

    new_table = table.copy()

    # in the order of the JSON file - the order of the rules may matter
    for rule_name, rule in config["dataset"].items():
        if rule_name not in ROW_RULE_KEYS:
            continue

        rows_before = len(new_table)
        if rule_name == "keep_rows":
            # the column from the rule, e.g. SUMLEV for every row
            column_values = new_table[rule["column"]]
            # True where the value is allowed
            is_kept = column_values.isin(rule["values"])
            new_table = new_table[is_kept]

        elif rule_name == "drop_report_ids":
            is_dropped = ids_mask(new_table, "Report.ID", rule["values"], rule_name)
            new_table = new_table[~is_dropped]

        elif rule_name == "drop_numbers":
            is_dropped = ids_mask(new_table, "number", rule["values"], rule_name)
            new_table = new_table[~is_dropped]

        elif rule_name == "drop_rows":
            # a list of {column, values}: drop the rows with one of the values, e.g. NOT_DETECTED
            for item in rule:
                is_dropped = new_table[item["column"]].isin(item["values"])
                new_table = new_table[~is_dropped]

        elif rule_name == "keep_basis_of_record":
            # only the kinds of records we compare with the reports, e.g. HUMAN_OBSERVATION
            is_kept = new_table["basisOfRecord"].isin(rule["values"])
            new_table = new_table[is_kept]

        elif rule_name in ("set_values", "set_na"):
            # these change single values, not the number of rows
            for item in rule:
                id_column = id_column_of(item)
                column = item["column"]
                is_changed = ids_mask(new_table, id_column, item[id_column], rule_name)

                if rule_name == "set_values":
                    # change only if the value is still the wrong one from the config
                    is_changed &= new_table[column] == item["from"]
                    assert is_changed.any(), f"{rule_name}: no row in {column} with {item['from']}"
                    new_table.loc[is_changed, column] = item["to"]
                else:
                    new_table.loc[is_changed, column] = pd.NA

                if is_log:
                    print(f"{rule_name}: {column} in {is_changed.sum()} rows")

        else:
            raise NotImplementedError(f"Row rule '{rule_name}' isn't implemented yet!")

        if is_log and rule_name not in ("set_values", "set_na"):
            print(f"{rule_name}: {rows_before} -> {len(new_table)} rows")

    return new_table


def apply_column_rules(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    apply the rules for single columns that change values, not types (na_values, fill, strip)

    Parameters
    ----------
    table : DataFrame
        table after apply_row_rules, with the original column names
    config : dict
        column decisions for the dataset
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        a new table with the changed values
    '''

    new_table = table.copy()

    for column, column_rules in config["columns"].items():
        if not column_rules["keep"]:
            continue

        # values that mean "missing", e.g. "Unknown" in season
        if "na_values" in column_rules:
            is_na = new_table[column].isin(column_rules["na_values"])
            new_table.loc[is_na, column] = pd.NA
            if is_log:
                print(f"na_values {column}: {is_na.sum()} values")

        # fill_from: None means "decided not to fill" (season, 3.2.5)
        if column_rules.get("fill_from") is not None:
            raise NotImplementedError(f"fill_from for '{column}' isn't implemented yet!")

        # fill only the missing values, and only where the condition holds
        if "fill_value" in column_rules:
            is_filled = new_table[column].isna() & new_table.eval(column_rules["fill_when"])
            new_table.loc[is_filled, column] = column_rules["fill_value"]
            if is_log:
                print(f"fill {column}: {is_filled.sum()} values with '{column_rules['fill_value']}'")

        if column_rules.get("strip", False):
            stripped = new_table[column].str.strip()
            changed = (stripped != new_table[column]).sum()
            new_table[column] = stripped

            if is_log:
                print(f"strip {column}: {changed} values")

    return new_table


def add_columns(table: pd.DataFrame, config: dict, functions: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    add the flag and derived columns from the dataset rules

    Parameters
    ----------
    table : DataFrame
        table after apply_row_rules, still with the original column names and types
    config : dict
        column decisions for the dataset
    functions : dict
        column name -> function that computes it from the table, e.g. CENSUS_ADDED
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    DataFrame
        a new table with the added columns

    Raises
    ------
    AssertionError
        if a column in the config has no function, or a function has no column in the config
    '''
    rules = added_column_rules(config)

    # every added column in the config needs a function, and the other way around
    assert set(rules) == set(functions), set(rules) ^ set(functions)

    new_table = table.copy()
    for name, rule in rules.items():
        new_table[name] = functions[name](new_table)

        # derived columns may have their own type, e.g. fips -> string
        if "target_dtype" in rule:
            new_table[name] = new_table[name].astype(rule["target_dtype"])

        if is_log:
            if rule["kind"] == "flags":
                print(f"{name}: {new_table[name].sum()} of {len(new_table)} rows")
            else:
                print(f"{name}: added")

    return new_table


def convert_types(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    convert the kept columns to their target_dtype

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
        a new table with the converted types

    Raises
    ------
    NotImplementedError
        if a column rule hasn't been implemented
    '''

    new_table = table.copy()

    for column, column_rules in config["columns"].items():
        not_implemented = (column_rules.keys() & COLUMN_RULE_KEYS) - IMPLEMENTED_COLUMN_RULES
        if not_implemented:
            raise NotImplementedError(f"Column rules '{not_implemented}' for '{column}' aren't implemented yet!")

        if column_rules["keep"] and column_rules["target_dtype"] is not None:
            type_before = new_table[column].dtype
            target_dtype = column_rules["target_dtype"]

            # text dates need parsing, astype doesn't always do it
            if target_dtype.startswith("datetime64"):
                new_table[column] = pd.to_datetime(new_table[column]).astype(target_dtype)
            else:
                new_table[column] = new_table[column].astype(target_dtype)

            if is_log:
                print(f"{column}: {type_before} -> {new_table[column].dtype}")

    return new_table


def select_columns(table: pd.DataFrame, config: dict, is_log: bool = False) -> pd.DataFrame:
    '''
    keep only the kept and the added columns, and number the rows from 0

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
        a new table with only the kept and the added columns
    '''
    kept = [column for column, column_rules in config["columns"].items() if column_rules["keep"]]
    kept += list(added_column_rules(config))

    if is_log:
        print(f"columns: {table.shape[1]} -> {len(kept)}")

    # reindex the rows from 0 and drop the old indexing
    return table[kept].reset_index(drop=True)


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
        if the columns differ from the kept columns plus added_column_rules(config)
    '''

    kept = {
        column_rules.get("target_name", column)
        for column, column_rules in config["columns"].items()
        if column_rules["keep"]
    }
    expected = kept | set(added_column_rules(config))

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
    bfro_config = load_config("bfro")
    bfro = pd.read_csv(RAW / "bfro" / "bigfoot.csv")

    bfro = apply_row_rules(bfro, bfro_config, is_log)
    bfro = apply_column_rules(bfro, bfro_config, is_log)
    bfro = add_columns(bfro, bfro_config, BFRO_ADDED, is_log)
    bfro = convert_types(bfro, bfro_config, is_log)
    bfro = select_columns(bfro, bfro_config, is_log)
    bfro = rename_columns(bfro, bfro_config, is_log)
    check_columns(bfro, bfro_config, is_log)

    return bfro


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
    loch_ness_config = load_config("loch_ness")

    # Report.ID as text: 3560.1 stays as it is and 3218 doesn't become "3218.0" (4.2.1)
    loch_ness = pd.read_csv(RAW / "loch_ness" / "Nessiereducedforeducationpaper.csv",
                            dtype={"Report.ID": str})

    loch_ness = apply_row_rules(loch_ness, loch_ness_config, is_log)
    loch_ness = apply_column_rules(loch_ness, loch_ness_config, is_log)
    loch_ness = add_columns(loch_ness, loch_ness_config, LOCH_NESS_ADDED, is_log)
    loch_ness = convert_types(loch_ness, loch_ness_config, is_log)
    loch_ness = select_columns(loch_ness, loch_ness_config, is_log)
    loch_ness = rename_columns(loch_ness, loch_ness_config, is_log)
    check_columns(loch_ness, loch_ness_config, is_log)

    return loch_ness


def clean_gbif(is_log: bool = False) -> dict:
    '''
    clean the GBIF records of both species with the same rules (5.2-5.7)

    Parameters
    ----------
    is_log : bool
        print what the step does and how many rows it affects (default False)

    Returns
    -------
    dict
        species name -> processed records, e.g. {"bear": ..., "otter": ...};
        the otter flags are in both tables, for the bear they are always False
    '''
    gbif_config = load_config("gbif")
    gbif = {}

    for species, file_name in GBIF_FILES.items():
        if is_log:
            print(f"--- {species} ---")

        records = pd.read_csv(RAW / "gbif" / file_name, sep="\t", low_memory=False)

        records = apply_row_rules(records, gbif_config, is_log)
        records = apply_column_rules(records, gbif_config, is_log)
        records = add_columns(records, gbif_config, GBIF_ADDED, is_log)
        records = convert_types(records, gbif_config, is_log)
        records = select_columns(records, gbif_config, is_log)
        records = rename_columns(records, gbif_config, is_log)
        check_columns(records, gbif_config, is_log)

        gbif[species] = records

    return gbif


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
    census_config = load_config("census")

    # SUMLEV, STATE and COUNTY as text: "050" for keep_rows and the leading zeros of the FIPS codes (6.2)
    census = pd.read_csv(RAW / "census" / "co-est2020-alldata.csv", encoding="latin-1",
                         dtype={"SUMLEV": str, "STATE": str, "COUNTY": str})

    census = apply_row_rules(census, census_config, is_log)
    census = apply_column_rules(census, census_config, is_log)
    census = add_columns(census, census_config, CENSUS_ADDED, is_log)
    census = convert_types(census, census_config, is_log)
    census = select_columns(census, census_config, is_log)
    census = rename_columns(census, census_config, is_log)
    check_columns(census, census_config, is_log)

    return census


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
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "".join(ch for ch in name.lower() if ch.isalpha())


def join_bfro_census(bfro: pd.DataFrame, census: pd.DataFrame, is_log: bool = False) -> pd.DataFrame:
    '''
    add the county FIPS code and population to the BFRO reports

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
        the BFRO reports with fips and population_2010 (Int64);
        county_renames are applied, and the unresolved county
        (Valdez-Chitina-Whittier) is left with <NA>

    Raises
    ------
    ValueError
        if a pair in county_renames matches no report, if the join
        changes the number of reports, or if the counties left without
        population are not the ones in unresolved
    '''

    # 0. Retrieve census config data
    census_config = load_config("census")
    dataset = census_config["dataset"]
    join_with_bfro = dataset["join_with_bfro"]

    county_renames = join_with_bfro["county_renames"]
    unresolved = join_with_bfro["unresolved"]

    # 1. Reports
    reports = bfro.copy()
    reports["county_match"] = reports["county"]

    # manual renames from 6.4 (county_renames)
    renamed_reports = 0
    for pair in county_renames:
        is_pair = (reports["state"] == pair["state"]) & (reports["county"] == pair["bfro"])
        if is_pair.any():
            reports.loc[is_pair, "county_match"] = pair["census"]
            renamed_reports += is_pair.sum()
        else:
            raise ValueError(f"county_renames: no BFRO reports for {pair['bfro']}, {pair['state']}")

    # key for the join: the county name after the renames, normalized
    reports["county_key"] = reports["county_match"].map(normalize_county)


    # 2. Census side
    # only the columns we need from Census
    counties = census[["state", "county", "fips", "population_2010"]].copy()

    # key for the join, the same rules as for the reports
    counties["county_key"] = counties["county"].map(normalize_county)

    # the BFRO county name stays, drop the census one before the merge
    counties = counties.drop(columns="county")

    # 3. Join
    # left: every report stays, even without a county in Census
    # many_to_one: one county can have many reports, not the other way
    joined = reports.merge(counties, on=["state", "county_key"], how="left", validate="m:1")

    # 4. Check: same number of reports
    if len(joined) != len(bfro):
        raise ValueError(f"join changed the number of reports: {len(joined)} instead of {len(bfro)}")

    # 5. Check: only the unresolved county is left without population
    is_missing = joined["population_2010"].isna()
    missing_pairs = set(zip(joined.loc[is_missing, "state"], joined.loc[is_missing, "county"]))
    expected_pairs = {(item["state"], item["bfro"]) for item in unresolved}

    if missing_pairs != expected_pairs:
        raise ValueError(f"unresolved counties: {missing_pairs} instead of {expected_pairs}")

    # 6. Log
    if is_log:
        all_pairs = set(zip(reports["state"], reports["county"]))
        joined_pairs = len(all_pairs) - len(missing_pairs)
        joined_reports = len(joined) - is_missing.sum()

        print(f"renamed: {renamed_reports} reports, {len(county_renames)} pairs")
        print(f"joined pairs: {joined_pairs} of {len(all_pairs)}")
        print(f"joined reports: {joined_reports} of {len(joined)}")
        print(f"unresolved: {missing_pairs}")

    # 7. Clean up
    # the helper columns are only for the join
    joined = joined.drop(columns=["county_match", "county_key"])

    # the NaN for Valdez made the population float; Int64 keeps it whole and allows <NA>
    joined["population_2010"] = joined["population_2010"].astype("Int64")

    return joined


def main(is_log: bool = True) -> None:
    '''
    clean all datasets and write them to data/processed

    Parameters
    ----------
    is_log : bool
        print what each step does and how many rows it affects (default True)
    '''
    PROCESSED.mkdir(parents=True, exist_ok=True)

    # Census first: the BFRO join needs it
    census = clean_census(is_log)
    bfro = clean_bfro(is_log)
    bfro = join_bfro_census(bfro, census, is_log)
    loch_ness = clean_loch_ness(is_log)
    gbif = clean_gbif(is_log)

    tables = {"bfro": bfro, "census": census, "loch_ness": loch_ness}

    # clean_gbif returns one table per species
    for name, records in gbif.items():
        tables[f"gbif_{name}"] = records

    for name, table in tables.items():
        path = PROCESSED / f"{name}.parquet"
        table.to_parquet(path, index=False)
        print(f"{rel(path)}: {table.shape[0]} rows, {table.shape[1]} columns")


if __name__ == "__main__":
    main()