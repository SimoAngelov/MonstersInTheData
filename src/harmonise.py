'''
one tidy table for the reports and the encounters of all sources

The common schema from the proposal ("Integration strategy"): one row is one report
(BFRO, Loch Ness) or one encounter (GBIF). It's a view on data/processed, not a DVC stage -
the notebooks build it from the processed tables when they need it.
The flags (year_suspect, otter_survey, ...) aren't copied here: they stay in the source
table and are looked up by record_id.
'''
import pandas as pd

from src.config import load_config

# the columns of the common table, in this order
COMMON_COLUMNS = ["source", "record_id", "date", "year", "month",
                  "latitude", "longitude", "location_precision_m", "quality_class"]

# the types of the common columns, the same for every source (so that pandas doesn't guess them)
COMMON_DTYPES = {
    "source": "string",
    "record_id": "string",
    "date": "datetime64[ns]",
    "year": "Int64",
    "month": "Int64",
    "latitude": "float64",
    "longitude": "float64",
    "location_precision_m": "float64",
    "quality_class": "string",
}

# a GBIF event_date with a full day: "2019-06-01", also with a time after it
FULL_DAY_PATTERN = r"\d{4}-\d{2}-\d{2}"


def gbif_encounter_key() -> list[str]:
    '''
    the GBIF encounter key (place + date + recorder) with the processed column names

    Returns
    -------
    list
        e.g. ["latitude", "longitude", "event_date", "recorded_by"]
    '''
    config = load_config("gbif")
    raw_names = config["dataset"]["encounter_key"]["columns"]

    # the config keeps the raw names, data/processed has the target names
    return [config["columns"][name].get("target_name", name) for name in raw_names]


def bfro_to_common(bfro: pd.DataFrame) -> pd.DataFrame:
    '''
    the BFRO reports in the common schema

    Parameters
    ----------
    bfro : DataFrame
        processed BFRO reports (data/processed/bfro.parquet)

    Returns
    -------
    DataFrame
        one row per report, with the columns in COMMON_COLUMNS
    '''
    return pd.DataFrame({
        "source": "bfro",
        "record_id": bfro.report_id.astype("string"),
        "date": bfro.date,
        "year": bfro.date.dt.year.astype("Int64"),
        "month": bfro.date.dt.month.astype("Int64"),
        "latitude": bfro.latitude,
        "longitude": bfro.longitude,
        "location_precision_m": float("nan"),
        "quality_class": bfro.classification.astype("string"),
    })


def loch_ness_to_common(loch_ness: pd.DataFrame) -> pd.DataFrame:
    '''
    the Loch Ness reports in the common schema

    Parameters
    ----------
    loch_ness : DataFrame
        processed Loch Ness reports (data/processed/loch_ness.parquet)

    Returns
    -------
    DataFrame
        one row per report (event_id), with the columns in COMMON_COLUMNS;
        no date and no coordinates - they are left empty, not imputed
    '''
    return pd.DataFrame({
        "source": "loch_ness",
        "record_id": loch_ness.event_id.astype("string"),
        "date": pd.NaT,
        # the year of the encounter, not of the report
        "year": loch_ness.year.astype("Int64"),
        "month": loch_ness.month.astype("Int64"),
        "latitude": float("nan"),
        "longitude": float("nan"),
        "location_precision_m": float("nan"),
        "quality_class": loch_ness.handedness.astype("string"),
    })


def gbif_to_common(records: pd.DataFrame, source: str, encounter_key: list[str]) -> pd.DataFrame:
    '''
    the GBIF encounters of one species in the common schema

    Parameters
    ----------
    records : DataFrame
        processed GBIF records (data/processed/gbif_bear.parquet or gbif_otter.parquet)
    source : string
        name of the source in the common table, e.g. "gbif_bear"
    encounter_key : list
        columns that define one encounter (gbif_encounter_key())

    Returns
    -------
    DataFrame
        one row per encounter, with the columns in COMMON_COLUMNS;
        record_id is the gbif_id of the first record of the encounter
    '''
    # one encounter = one place + date + recorder; the first record stays, as in 03
    encounters = records.drop_duplicates(encounter_key)

    # only a full day becomes a date ("2019-06" and "2019" stay empty), the time is dropped
    day_text = encounters.event_date.str.slice(0, 10)
    is_full_day = day_text.str.fullmatch(FULL_DAY_PATTERN).fillna(False).astype(bool)
    date = pd.to_datetime(day_text.where(is_full_day), format="%Y-%m-%d")

    return pd.DataFrame({
        "source": source,
        "record_id": encounters.gbif_id.astype("string"),
        "date": date,
        "year": encounters.year.astype("Int64"),
        "month": encounters.month.astype("Int64"),
        "latitude": encounters.latitude,
        "longitude": encounters.longitude,
        "location_precision_m": encounters.coordinate_uncertainty_m,
        "quality_class": pd.NA,
    })


def to_common_schema(bfro: pd.DataFrame, loch_ness: pd.DataFrame,
                     gbif_bear: pd.DataFrame, gbif_otter: pd.DataFrame,
                     is_log: bool = False) -> pd.DataFrame:
    '''
    put the reports and the encounters of all sources in one tidy table

    Parameters
    ----------
    bfro : DataFrame
        processed BFRO reports
    loch_ness : DataFrame
        processed Loch Ness reports
    gbif_bear : DataFrame
        processed GBIF records of the black bear
    gbif_otter : DataFrame
        processed GBIF records of the otter
    is_log : bool
        print how many rows each source gives (default False)

    Returns
    -------
    DataFrame
        one row per report or encounter, with the columns in COMMON_COLUMNS

    Raises
    ------
    AssertionError
        if a record_id repeats within a source, or a GBIF date doesn't match its year and month
    '''
    encounter_key = gbif_encounter_key()

    parts = [
        bfro_to_common(bfro),
        loch_ness_to_common(loch_ness),
        gbif_to_common(gbif_bear, "gbif_bear", encounter_key),
        gbif_to_common(gbif_otter, "gbif_otter", encounter_key),
    ]

    # the same types in every part before concat, also for the columns a source doesn't have
    parts = [part[COMMON_COLUMNS].astype(COMMON_DTYPES) for part in parts]
    common = pd.concat(parts, ignore_index=True)

    # few values that repeat - categories, as in data/processed
    common = common.astype({"source": "category", "quality_class": "category"})

    # record_id is how the flags are found in the source table, so it must be unique
    is_repeated = common.duplicated(["source", "record_id"])
    assert not is_repeated.any(), f"Repeated record_id: {common.loc[is_repeated, 'record_id'].tolist()[:5]}"

    # for GBIF the date comes from event_date and the year and month from their own columns
    has_date = common.date.notna()
    is_year_mismatch = has_date & (common.date.dt.year != common.year)
    is_month_mismatch = has_date & (common.date.dt.month != common.month)
    assert not (is_year_mismatch | is_month_mismatch).any(), "A date doesn't match its year or month"

    if is_log:
        print(f"to_common_schema")
        print(f"\tencounter key (GBIF): {encounter_key}")
        for part in parts:
            print(f"\t{part.source.iloc[0]}: {len(part)} rows")
        print(f"\tcommon: {common.shape[0]} x {common.shape[1]}")

    return common
