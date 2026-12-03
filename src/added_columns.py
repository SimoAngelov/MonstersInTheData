'''
the columns we add to each dataset (flags and derived), one function per column

The names, rules and reasons are in config/<name>_columns.json (dataset -> flags / derived);
here is only the code that computes them. Every function takes the table with the original
column names, after the row rules and before the types are changed, and returns one Series.
The code is the same as the masks in notebooks/01_data_collection.ipynb.
'''
import numpy as np
import pandas as pd


# ---------- BFRO ----------

# a year from 1800 to 2029 as a separate word in the witness text (3.2.5)
YEAR_IN_TEXT_PATTERN = r"\b(1[89]\d\d|20[0-2]\d)\b"
# "Report 1234: (Old) newspaper article/account ..." at the start of the title (3.6.2)
ARTICLE_TITLE_PATTERN = r"^Report \d+: (?:old )?newspaper (?:article|account)"


def day_suspect(table: pd.DataFrame) -> pd.Series:
    '''
    flag the reports whose day is the 1st or the 15th (3.2.6)

    Parameters
    ----------
    table : DataFrame
        BFRO reports with the original column names

    Returns
    -------
    Series
        True where the day was probably filled in
    '''
    date = pd.to_datetime(table["date"], errors="coerce")
    return date.dt.day.isin([1, 15])


def year_suspect(table: pd.DataFrame) -> pd.Series:
    '''
    flag the reports whose date is later than every year in the witness text + 1 (3.2.5)

    Parameters
    ----------
    table : DataFrame
        BFRO reports with the original column names

    Returns
    -------
    Series
        True where the date is probably the filing date
    '''
    date_year = pd.to_datetime(table["date"], errors="coerce").dt.year
    years_in_text = table["observed"].fillna("").str.findall(YEAR_IN_TEXT_PATTERN)

    # only reports with both a date and a year in the text can be checked
    has_both = years_in_text.str.len().gt(0) & date_year.notna()

    max_year_in_text = years_in_text.apply(lambda years: max(map(int, years)) if years else np.nan)
    return has_both & (date_year > max_year_in_text + 1)


def is_article(table: pd.DataFrame) -> pd.Series:
    '''
    flag the reports that are newspaper articles, not witness accounts (3.6.2)

    Parameters
    ----------
    table : DataFrame
        BFRO reports with the original column names

    Returns
    -------
    Series
        True where the title starts with "Report <n>: (old) newspaper article/account"
    '''
    # the match has to be at the start: "newspaper" anywhere also catches witnesses who deliver newspapers
    return table["title"].str.contains(ARTICLE_TITLE_PATTERN, case=False, na=False)


BFRO_ADDED = {
    "day_suspect": day_suspect,
    "year_suspect": year_suspect,
    "is_article": is_article,
}


# ---------- Loch Ness ----------

PRECISE_YEAR_PATTERN = r"\d{4}"

LOCH_NESS_ADDED = {
    # the year isn't a plain four-digit number after strip (4.4.2)
    "year_imprecise": lambda table: ~table["Year"].str.strip().str.fullmatch(PRECISE_YEAR_PATTERN),
    # zero or probably divided by 1000 (4.5.1)
    "distance_under_1m": lambda table: table["AllDistNADpriority"] < 1,
}


# ---------- GBIF ----------

# Scotland Otter Survey (5.5)
SURVEY_KEY = "03e65043"
# one watching point on the northern edge (5.7)
WDC_RECORDER = "WDC Shorewatcher"

GBIF_ADDED = {
    "otter_survey": lambda table: table["datasetKey"].str.startswith(SURVEY_KEY),
    "otter_wdc": lambda table: table["recordedBy"].eq(WDC_RECORDER),
}


# ---------- Census ----------

CENSUS_ADDED = {
    # state FIPS (2 digits) + county FIPS (3 digits), e.g. "01" + "001" = "01001" (6.2)
    "fips": lambda table: table["STATE"] + table["COUNTY"],
}


# ---------- Roads ----------

ROADS_ADDED = {
    # read as text, so the codes keep their leading zeros: "01" + "001" = "01001" (7.2)
    "fips": lambda table: table["STATEFP"] + table["COUNTYFP"],
}


# ---------- Forests ----------

FOREST_ADDED = {
    # GEOID is read as a number, so 287 codes have 4 digits: 1001 -> "01001" (7.3)
    "fips": lambda table: table["GEOID"].astype(str).str.zfill(5),
}
