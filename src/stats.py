'''
the statistical tests of notebooks/04_data_analysis.ipynb

The functions here don't know about the datasets: they take counts, tables or arrays and return the
test statistic, the p-value, the effect size and its interval. What is tested, on which rows, and
why this test and not another, is explained in 04 - the section of 04 is given with each function,
e.g. "(2.1 in 04)". The code that picks the rows and builds the tables stays in 04.

The p-values are as in scipy: two-sided unless a function says otherwise.
'''
import numpy as np
import pandas as pd
from scipy import optimize, stats


# ---------- chi-square (H1, H2a, H6) ----------

def noncentral_bounds(chi2: float, df: int, level: float = 0.95) -> tuple[float, float]:
    '''
    confidence interval for the noncentrality of a chi-square statistic (2.1 in 04)

    We look for the noncentrality for which the observed chi-square is at the upper and at the
    lower (1 - level) / 2 quantile of the noncentral chi-square distribution.

    Parameters
    ----------
    chi2 : float
        The observed chi-square.
    df : int
        Its degrees of freedom.
    level : float
        Confidence level of the interval (default 0.95).

    Returns
    -------
    tuple
        The lower and the upper end; 0 where even the central distribution is too far.
    '''
    tail = (1 - level) / 2

    def noncentrality(prob: float) -> float:
        # the noncentrality for which P(X <= chi2) = prob; 0 if even the central distribution is too far
        if stats.chi2.cdf(chi2, df) < prob:
            return 0.0
        return optimize.brentq(lambda nc: stats.ncx2.cdf(chi2, df, nc) - prob, 1e-9, 10 * chi2 + 100)

    return noncentrality(1 - tail), noncentrality(tail)


def chi_square_gof(observed: pd.Series, expected: pd.Series, level: float = 0.95) -> dict:
    '''
    chi-square goodness of fit with Cohen's w, its confidence interval and D (2.1 in 04)

    scipy.stats.chisquare with its default ddof=0, i.e. k - 1 degrees of freedom.

    Parameters
    ----------
    observed : pd.Series
        Observed counts per group.
    expected : pd.Series
        Expected counts per group (the same index), with the same total.
    level : float
        Confidence level of the interval (default 0.95).

    Returns
    -------
    dict
        chi2, df, p, w = sqrt(chi2 / N) and its interval (w_low, w_high),
        and share_to_move (D, see share_to_move).
    '''
    chi2, p = stats.chisquare(observed, expected)
    df = len(observed) - 1
    n = observed.sum()
    nc_low, nc_high = noncentral_bounds(chi2, df, level)
    return {
        "chi2": chi2,
        "df": df,
        "p": p,
        "w": np.sqrt(chi2 / n),
        "w_low": np.sqrt(nc_low / n),
        "w_high": np.sqrt(nc_high / n),
        "share_to_move": share_to_move(observed, expected),
    }


def share_to_move(observed: pd.Series, expected: pd.Series) -> float:
    '''
    D: the share of the counts that would have to move to another group to match the model (2.1 in 04)

    Half the sum of |O_i / N - E_i / N|: every count that leaves one group arrives in another,
    so the sum counts it twice.

    Parameters
    ----------
    observed, expected : pd.Series
        Counts per group (the same index), with the same total N.

    Returns
    -------
    float
        Between 0 (the counts are exactly as expected) and 1.
    '''
    n = observed.sum()
    return 0.5 * (observed / n - expected / n).abs().sum()


def chi_square_independence(table: pd.DataFrame, correction: bool = True, level: float = 0.95) -> dict:
    '''
    chi-square test of independence for a contingency table, with Cramér's V and its interval (8.1 in 04)

    The interval is found as for Cohen's w (noncentral_bounds), now with (r - 1)(c - 1) degrees of freedom.
    V and its interval always use the chi-square without Yates' correction: the correction is only for p (8.2 in 04).

    Parameters
    ----------
    table : pd.DataFrame
        Counts: rows are the groups, columns the categories.
    correction : bool
        Yates' correction (default True, as in scipy); scipy applies it only with 1 degree of freedom (2 x 2).
    level : float
        Confidence level of the interval (default 0.95).

    Returns
    -------
    dict
        n, chi2 and p (with the correction, if it applies), df, the smallest expected count,
        V and its interval (v_low, v_high).
    '''
    # correction=True (the default) is Yates' correction, but scipy applies it only with 1 degree of freedom (2 x 2)
    result = stats.chi2_contingency(table, correction=correction)
    df = result.dof
    # The effect size comes from the ordinary chi-square; with more than 1 degree of freedom the two are the same
    chi2 = stats.chi2_contingency(table, correction=False).statistic
    n = table.to_numpy().sum()
    scale = n * (min(table.shape) - 1)
    nc_low, nc_high = noncentral_bounds(chi2, df, level)
    return {
        "n": n,
        "chi2": result.statistic,
        "df": df,
        "p": result.pvalue,
        "smallest_expected": result.expected_freq.min(),
        "v": np.sqrt(chi2 / scale),
        "v_low": np.sqrt(nc_low / scale),
        "v_high": np.sqrt(nc_high / scale),
    }


# ---------- Spearman (H2a, H2b, H3, H6) ----------

def day_length_hours(latitude: float, day_of_year: pd.Series) -> pd.Series:
    '''
    hours from sunrise to sunset (3.4 in 04)

    Cooper's declination and the day length formula in Duffie and Beckman (2013) - the simple formula,
    without refraction.

    Parameters
    ----------
    latitude : float
        Latitude in degrees, north positive; between the polar circles.
    day_of_year : pd.Series
        Day of the year, 1-365.

    Returns
    -------
    pd.Series
        Length of the day in hours.
    '''
    declination = np.radians(23.45) * np.sin(2 * np.pi * (284 + day_of_year) / 365)
    return 24 / np.pi * np.arccos(-np.tan(np.radians(latitude)) * np.tan(declination))


def spearman_ci(rho: float, n: int, level: float = 0.95) -> tuple[float, float]:
    '''
    confidence interval for a Spearman rho (4.1 in 04)

    Fisher transformation with the standard error of Bonett and Wright (2000): sqrt((1 + rho^2 / 2) / (n - 3)).

    Parameters
    ----------
    rho : float
        The Spearman correlation.
    n : int
        Number of pairs.
    level : float
        Confidence level of the interval (default 0.95).

    Returns
    -------
    tuple
        The lower and the upper end of the interval.
    '''
    z = np.arctanh(rho)
    standard_error = np.sqrt((1 + rho**2 / 2) / (n - 3))
    # 1.96 for 95%: the 97.5th percentile of the normal distribution
    z_quantile = stats.norm.ppf(0.5 + level / 2)
    return np.tanh(z - z_quantile * standard_error), np.tanh(z + z_quantile * standard_error)


def partial_spearman(table: pd.DataFrame, x: str, y: str, control: str) -> dict:
    '''
    one-sided partial Spearman correlation of x and y with the control held fixed (5.1 in 04)

    H_A: the partial rho > 0. Pearson on the ranks is Spearman; the partial correlation removes from
    x and y what goes with the control. p from Student's t with n - 3 degrees of freedom (Fisher, 1924).

    Parameters
    ----------
    table : pd.DataFrame
        One row per unit (in 04 per county), with the three columns.
    x, y : str
        The two columns whose relationship we measure.
    control : str
        The column held fixed.

    Returns
    -------
    dict
        The number of rows (counties), the ordinary rho of x and y, rho of y with the control,
        the share of y's ranks left after the control, the partial rho, t, the one-sided p
        and the interval for the partial rho (rho_low, rho_high).
    '''
    # Pearson on the ranks is Spearman; ties get the average of their ranks, as in spearmanr (3.4 in 04)
    rho = table[[x, y, control]].rank().corr()
    rho_xy, rho_xz, rho_yz = rho.loc[x, y], rho.loc[x, control], rho.loc[y, control]
    partial = (rho_xy - rho_xz * rho_yz) / np.sqrt((1 - rho_xz**2) * (1 - rho_yz**2))

    # One controlled variable takes one more degree of freedom: n - 3 instead of n - 2 (Fisher, 1924)
    n = len(table)
    degrees = n - 3
    t = partial * np.sqrt(degrees / (1 - partial**2))
    # One-sided: the upper tail of t, because H_A is rho > 0
    p = stats.t.sf(t, degrees)

    # The interval of spearman_ci, with n - 1 in place of n for the same reason, i.e. SE with n - 4
    rho_low, rho_high = spearman_ci(partial, n - 1)
    return {
        "counties": n,
        "rho": rho_xy,
        "rho_with_control": rho_yz,
        "left_after_control": 1 - rho_yz**2,
        "partial_rho": partial,
        "t": t,
        "p": p,
        "rho_low": rho_low,
        "rho_high": rho_high,
    }


def rank_residuals(table: pd.DataFrame, column: str, control: str) -> pd.Series:
    '''
    the ranks of a column minus the straight line through them against the ranks of the control (5.1 in 04)

    The partial rho of partial_spearman is the ordinary correlation of two such residuals.

    Parameters
    ----------
    table : pd.DataFrame
        One row per unit (in 04 per county).
    column : str
        The column whose ranks we clean.
    control : str
        The column whose straight line we take away.

    Returns
    -------
    pd.Series
        What the control doesn't explain in the ranks of the column.
    '''
    ranks = table[[column, control]].rank()
    slope, intercept = np.polyfit(ranks[control], ranks[column], 1)
    return ranks[column] - (intercept + slope * ranks[control])


# ---------- the toroidal permutation test (H4) ----------

def count_grid(table: pd.DataFrame, cell_deg: float, lat_range: tuple[float, float],
               lon_range: tuple[float, float]) -> np.ndarray:
    '''
    number of rows of a table in every cell of a grid over a box (6.1 in 04)

    The cells start at whole multiples of cell_deg, so grids with the same cell size are the same.

    Parameters
    ----------
    table : pd.DataFrame
        A table with latitude and longitude columns, all inside the box.
    cell_deg : float
        Size of a cell in degrees, e.g. 1.
    lat_range, lon_range : tuple of float
        South and north edge, west and east edge of the box, in degrees.

    Returns
    -------
    np.ndarray
        Counts with one row per band of latitude (south to north)
        and one column per band of longitude (west to east).
    '''
    first_row = np.floor(lat_range[0] / cell_deg)
    first_col = np.floor(lon_range[0] / cell_deg)
    n_rows = int(np.ceil(lat_range[1] / cell_deg) - first_row)
    n_cols = int(np.ceil(lon_range[1] / cell_deg) - first_col)

    rows = (np.floor(table.latitude.to_numpy() / cell_deg) - first_row).astype(int)
    cols = (np.floor(table.longitude.to_numpy() / cell_deg) - first_col).astype(int)

    counts = np.zeros((n_rows, n_cols), dtype=int)
    np.add.at(counts, (rows, cols), 1)
    return counts


def shifted_rhos(report_grid: np.ndarray, bear_grid: np.ndarray, study_area: np.ndarray) -> pd.DataFrame:
    '''
    Spearman rho between the reports and the bears for every toroidal shift of the bear grid (6.2 in 04)

    The bear grid moves by (row_shift, col_shift) cells and what leaves on one side comes in on the other
    (np.roll). The reports and the study area don't move.

    Parameters
    ----------
    report_grid : np.ndarray
        Reports per cell.
    bear_grid : np.ndarray
        Bear encounters per cell, the same shape.
    study_area : np.ndarray
        True for the cells that take part, the same shape.

    Returns
    -------
    pd.DataFrame
        One row per shift: row_shift, col_shift and rho; the shift (0, 0) is the observed one.
    '''
    n_rows, n_cols = bear_grid.shape
    reports = report_grid[study_area]
    rows = []
    for row_shift in range(n_rows):
        for col_shift in range(n_cols):
            shifted = np.roll(bear_grid, (row_shift, col_shift), axis=(0, 1))
            rho = stats.spearmanr(reports, shifted[study_area]).statistic
            rows.append({"row_shift": row_shift, "col_shift": col_shift, "rho": rho})
    return pd.DataFrame(rows)


def toroidal_test(report_grid: np.ndarray, bear_grid: np.ndarray, study_area: np.ndarray) -> dict:
    '''
    one-sided permutation test over all toroidal shifts: is the observed rho larger than by chance? (6.2 in 04)

    H_A: rho is larger than for the shifted maps. p counts the observed shift too (+1, Phipson and Smyth, 2010).

    Parameters
    ----------
    report_grid, bear_grid, study_area : np.ndarray
        As in shifted_rhos.

    Returns
    -------
    dict
        rho (observed), the null distribution (all shifts except (0, 0)), its mean and 95th percentile,
        the number of shifts, the shifts without a rho, those with rho >= observed,
        and p = (1 + shifts with rho >= observed) / (all shifts).
    '''
    rhos = shifted_rhos(report_grid, bear_grid, study_area)
    is_observed = (rhos.row_shift == 0) & (rhos.col_shift == 0)
    observed = rhos.rho[is_observed].iloc[0]
    null = rhos.rho[~is_observed].to_numpy()

    # A shift where all bears leave the study area gives no rho (constant zeros); it can't be >= observed
    n_undefined = int(np.isnan(null).sum())
    is_as_large = null >= observed
    return {
        "rho": observed,
        "null": null,
        "null_mean": np.nanmean(null),
        "null_95th": np.nanpercentile(null, 95),
        "shifts": len(rhos),
        "undefined": n_undefined,
        "as_large": int(is_as_large.sum()),
        "p": (1 + is_as_large.sum()) / len(rhos),
    }


# ---------- Poisson rates (H5) ----------

def rate_ratio_test(before: int, after: int, years_before: int, years_after: int, level: float = 0.95) -> dict:
    '''
    one-sided conditional test for two Poisson rates and the rate ratio with its interval (7.1 in 04)

    H_A: the rate after is higher. Given the total, every count falls in "after" with probability equal
    to its share of the time if H_0 is true (Przyborowski and Wilenski, 1940), so the test is binomial.
    The interval is the exact (Clopper-Pearson) one for that share, turned into a ratio of rates.

    Parameters
    ----------
    before, after : int
        Counts in the window before and in the window after.
    years_before, years_after : int
        Length of each window in years.
    level : float
        Confidence level of the interval (default 0.95).

    Returns
    -------
    dict
        The two counts, the rate ratio after / before, its interval (ratio_low, ratio_high) and the one-sided p.
    '''
    total = before + after
    # If H_0 is true, every encounter falls in "after" with probability equal to its share of the time
    share_after = years_after / (years_before + years_after)
    # One-sided: H_A is "more frequent after"
    p = stats.binomtest(after, total, share_after, alternative="greater").pvalue

    # Exact (Clopper-Pearson) interval for the share of "after", two-sided,
    # then turned into a ratio of rates: share / (1 - share) * years_before / years_after
    share_low, share_high = stats.binomtest(after, total, share_after).proportion_ci(level, method="exact")
    scale = years_before / years_after
    return {
        "before": before,
        "after": after,
        "rate_ratio": (after / years_after) / (before / years_before),
        "ratio_low": share_low / (1 - share_low) * scale,
        "ratio_high": share_high / (1 - share_high) * scale,
        "p": p,
    }


# ---------- Mann-Whitney (H6) ----------

def superiority(values: np.ndarray, is_first: np.ndarray) -> float:
    '''
    probability of superiority U / (n1 * n2) (8.1 in 04)

    The share of the pairs (first, second) in which the first value is larger, with ties counted
    as half (McGraw and Wong, 1992).

    Parameters
    ----------
    values : np.ndarray
        The values of both groups together.
    is_first : np.ndarray
        True for the values of the first group.

    Returns
    -------
    float
        Between 0 and 1; 0.5 means no difference.
    '''
    # Average ranks for the ties; U is the rank sum minus its smallest possible value
    ranks = stats.rankdata(values)
    n_first = is_first.sum()
    n_second = len(values) - n_first
    u = ranks[is_first].sum() - n_first * (n_first + 1) / 2
    return u / (n_first * n_second)


def bootstrap_superiority(
    values: np.ndarray, is_first: np.ndarray, clusters: np.ndarray | None = None, n_boot: int = 2000,
    level: float = 0.95, seed: int | None = None
) -> dict:
    '''
    percentile bootstrap intervals for the probability of superiority: by cluster and by single value (8.1 in 04)

    Parameters
    ----------
    values, is_first : np.ndarray
        As in superiority.
    clusters : np.ndarray or None
        The cluster of every value (in 8.1 the county); a cluster is drawn with all its values.
        None (default) if the values have no clusters: then only the interval by single value is given.
    n_boot : int
        Number of resamples (default 2000).
    level : float
        Confidence level of the intervals (default 0.95).
    seed : int or None
        Seed of the random generator; the same seed gives the same intervals. None (default) - a new one every time.

    Returns
    -------
    dict
        The interval by cluster (cluster_low, cluster_high; NaN without clusters)
        and by single value (single_low, single_high).
    '''
    # A fresh generator from the seed, so the intervals are the same however many times it runs
    generator = np.random.default_rng(seed)
    members = None
    if clusters is not None:
        codes, names = pd.factorize(clusters)
        members = [np.flatnonzero(codes == k) for k in range(len(names))]
    tail = 100 * (1 - level) / 2

    by_cluster, by_single = [], []
    for _ in range(n_boot):
        if members is not None:
            # Whole clusters with replacement: the values of one cluster stay together
            picked = generator.integers(0, len(members), len(members))
            rows = np.concatenate([members[k] for k in picked])
            by_cluster.append(superiority(values[rows], is_first[rows]))
        # Single values with replacement: as if every value were independent
        rows = generator.integers(0, len(values), len(values))
        by_single.append(superiority(values[rows], is_first[rows]))

    cluster_low, cluster_high = np.percentile(by_cluster, [tail, 100 - tail]) if by_cluster else (np.nan, np.nan)
    single_low, single_high = np.percentile(by_single, [tail, 100 - tail])
    return {"cluster_low": cluster_low, "cluster_high": cluster_high,
            "single_low": single_low, "single_high": single_high}


def mann_whitney_test(table: pd.DataFrame, value: str, group: str, first: str, cluster: str | None = None,
                      seed: int | None = None) -> dict:
    '''
    two-sided Mann-Whitney test with the probability of superiority and its bootstrap intervals (8.1 in 04)

    Parameters
    ----------
    table : pd.DataFrame
        One row per report (or encounter), with the value, the group and the cluster.
    value : str
        The column with the numbers that are compared.
    group : str
        The column with the two groups.
    first : str
        Which group is "first": U and the probability of superiority are counted for it.
    cluster : str or None
        The column with the clusters for the bootstrap (in 8.1 the county); None (default) if there are none.
    seed : int or None
        Seed for the bootstrap (see bootstrap_superiority).

    Returns
    -------
    dict
        The group sizes and medians, U of the first group, the two-sided p,
        the probability of superiority and its two intervals.
    '''
    is_first = (table[group] == first).to_numpy()
    values = table[value].to_numpy(dtype=float)
    # The defaults, said out loud (8.1 in 04): two-sided, continuity correction,
    # "auto" -> the normal approximation with the tie correction, because there are ties
    result = stats.mannwhitneyu(
        values[is_first], values[~is_first], alternative="two-sided", use_continuity=True, method="auto"
    )
    clusters = None if cluster is None else table[cluster].to_numpy()
    return {
        "n_first": is_first.sum(),
        "n_second": (~is_first).sum(),
        "median_first": np.median(values[is_first]),
        "median_second": np.median(values[~is_first]),
        "u": result.statistic,
        "p": result.pvalue,
        "superiority": superiority(values, is_first),
        **bootstrap_superiority(values, is_first, clusters, seed=seed),
    }


# ---------- multiple testing (9 in 04) ----------

def holm(p_values: pd.Series, alpha: float = 0.05) -> pd.DataFrame:
    '''
    Holm's step-down correction for a family of p-values (Holm, 1979) (9 in 04)

    The p-values are sorted from the smallest. The i-th (i = 1 ... m) is compared with alpha / (m - i + 1);
    we reject until the first one that is above its threshold, and from there on we don't reject.
    The adjusted p is the same decision as a number: max over j <= i of (m - j + 1) * p_(j), at most 1,
    and H_0 is rejected exactly when it is <= alpha. Holm needs no assumption about how the p-values
    depend on each other.

    Parameters
    ----------
    p_values : pd.Series
        One p-value per test; the index names the tests.
    alpha : float
        Significance level of the whole family (default 0.05).

    Returns
    -------
    pd.DataFrame
        One row per test, from the smallest p: p, rank, threshold alpha / (m - rank + 1),
        p_holm (the adjusted p) and reject (True / False).
    '''
    assert p_values.notna().all(), "Every test needs a p-value"
    assert p_values.between(0, 1).all(), "p-values must be between 0 and 1"

    ordered = p_values.sort_values(kind="stable")
    m = len(ordered)
    rank = np.arange(1, m + 1)
    # (m - i + 1) * p_(i), then the running maximum, so the adjusted p never goes down
    p_holm = np.minimum(1, np.maximum.accumulate((m - rank + 1) * ordered.to_numpy()))
    return pd.DataFrame({
        "p": ordered,
        "rank": rank,
        "threshold": alpha / (m - rank + 1),
        "p_holm": p_holm,
        "reject": p_holm <= alpha,
    }, index=ordered.index)
