"""Compute the Local Net Zero Acceleration Fund priority index.

This module is pure Python/pandas with no Databricks or Spark dependency, so it can be
unit-tested and reasoned about without a cluster (Clean Architecture: use_cases depends
only on plain data, never on infrastructure). The Databricks adapter that calls this is
expected to assemble the required columns from `gold_ghg_metrics`, `gold_renewable_metrics`
and `gold_waste_metrics` (joined on `la_code`) and hand the resulting pandas DataFrame to
`compute_priority_index`.

METHODOLOGY (documented here, not just in code, so it survives a board Q&A)
-----------------------------------------------------------------------------
1. Normalisation -- min-max, scaled to [0, 1] per metric across all local authorities.
   Chosen over z-score because a 0-1 scale reads directly as "how extreme is this area,
   from the best to the worst in this dataset" -- far more intuitive to a non-technical
   board than a z-score's standard-deviation units. Trade-off accepted: a single outlier
   authority can compress everyone else's score toward the low end of the scale.

2. Three named lanes, each representing one of the fund's stated concerns, weighted:
       climate:    0.40  (primary -- it is a "Net Zero Acceleration Fund")
       renewable:  0.30  (existing clean-energy infrastructure gap)
       waste:      0.30  (circular-economy / collection performance)

3. Alternative considered and rejected (-> Senior Addendum trade-off):
   Equal lane weighting (33/33/33) was considered and rejected. It would treat waste
   collection performance as equally important as the emissions reduction that gives the
   fund its name, diluting its primary purpose and making "why did X outrank Y on a
   1-point emissions difference but a wider waste gap" harder to defend to a board than a
   methodology that names climate as primary up front.

4. Within the climate lane, level (60%) matters more than recent trend (40%): an area can
   have a fast recent improvement and still be the highest absolute per-capita emitter
   that most needs support, so trend is a meaningful secondary signal, not the headline.

5. Waste data only covers England (287 of 364 UK local authorities -- see
   docs/Boundary_Mapping_Notes.md). For the 77 non-English authorities, the waste lane's
   30% weight is redistributed proportionally across climate and renewable, rather than
   imputing a waste score from data that was never collected for them. Each row's actual
   (possibly redistributed) weights are returned alongside the score, so "why did X rank
   above Y" can always be answered by pointing at real numbers, not a black box.

Higher priority_score = more funding need = higher rank (rank 1 = top priority).
"""

from __future__ import annotations

import pandas as pd

NORMALISATION_METHOD = "min-max"

LANE_WEIGHTS = {
    "climate": 0.40,
    "renewable": 0.30,
    "waste": 0.30,
}

CLIMATE_SUB_WEIGHTS = {
    "emissions_level": 0.60,
    "emissions_trend": 0.40,
}

REQUIRED_COLUMNS = [
    "la_code",
    "emissions_per_capita_t_co2e",
    "pct_change_2019_2024",
    "renewable_capacity_per_capita",
    "residual_kg_per_household_england_only",
]


def _min_max_normalize(series: pd.Series) -> pd.Series:
    """Scale a series to [0, 1]. A zero-variance series (every LA tied) returns 0.5 for
    every row rather than dividing by zero or arbitrarily ranking a constant metric."""
    lo, hi = series.min(), series.max()
    if pd.isna(lo) or pd.isna(hi) or hi == lo:
        return pd.Series(0.5, index=series.index)
    return (series - lo) / (hi - lo)


def compute_priority_index(metrics: pd.DataFrame) -> pd.DataFrame:
    """Compute the per-authority priority score and rank.

    Parameters
    ----------
    metrics : one row per `la_code`, with the columns listed in REQUIRED_COLUMNS.
        `residual_kg_per_household_england_only` may be null for non-English authorities
        (waste is England-only by source) -- this is handled explicitly, not silently.

    Returns
    -------
    DataFrame with la_code, the three lane scores (waste_score may be null), the actual
    weight used per lane per row (so missing-waste reweighting is always visible, not a
    black box), the final priority_score (0-1, higher = more funding need) and rank
    (1 = highest priority).
    """
    missing_cols = set(REQUIRED_COLUMNS) - set(metrics.columns)
    if missing_cols:
        raise ValueError(f"compute_priority_index: missing required columns {sorted(missing_cols)}")

    df = metrics.copy()

    # --- Climate lane: 60% current level + 40% recent trend ---------------------------
    climate_level = _min_max_normalize(df["emissions_per_capita_t_co2e"])
    # pct_change_2019_2024 is typically negative (emissions falling). A less-negative /
    # positive value means less progress, i.e. more need -- so it is normalised directly,
    # with NO sign inversion.
    climate_trend = _min_max_normalize(df["pct_change_2019_2024"])
    df["climate_score"] = (
        CLIMATE_SUB_WEIGHTS["emissions_level"] * climate_level
        + CLIMATE_SUB_WEIGHTS["emissions_trend"] * climate_trend
    )

    # --- Renewable lane: lower existing capacity per capita = more need (inverted) ----
    renewable_norm = _min_max_normalize(df["renewable_capacity_per_capita"])
    df["renewable_score"] = 1 - renewable_norm

    # --- Waste lane: higher residual waste per household = more need (England only) ---
    has_waste = df["residual_kg_per_household_england_only"].notna()
    waste_score = pd.Series(index=df.index, dtype=float)
    if has_waste.any():
        waste_score.loc[has_waste] = _min_max_normalize(
            df.loc[has_waste, "residual_kg_per_household_england_only"]
        )
    df["waste_score"] = waste_score  # stays null for non-English authorities

    # --- Effective weights per row: redistribute the waste lane's weight when absent ---
    climate_weight = pd.Series(LANE_WEIGHTS["climate"], index=df.index, dtype=float)
    renewable_weight = pd.Series(LANE_WEIGHTS["renewable"], index=df.index, dtype=float)
    waste_weight = pd.Series(LANE_WEIGHTS["waste"], index=df.index, dtype=float)

    missing_waste = ~has_waste
    reweight_base = LANE_WEIGHTS["climate"] + LANE_WEIGHTS["renewable"]
    climate_weight.loc[missing_waste] = LANE_WEIGHTS["climate"] / reweight_base
    renewable_weight.loc[missing_waste] = LANE_WEIGHTS["renewable"] / reweight_base
    waste_weight.loc[missing_waste] = 0.0

    df["climate_weight_used"] = climate_weight
    df["renewable_weight_used"] = renewable_weight
    df["waste_weight_used"] = waste_weight

    df["priority_score"] = (
        climate_weight * df["climate_score"]
        + renewable_weight * df["renewable_score"]
        + waste_weight * df["waste_score"].fillna(0)
    )

    df["rank"] = df["priority_score"].rank(ascending=False, method="min").astype(int)

    return df[
        [
            "la_code",
            "climate_score",
            "renewable_score",
            "waste_score",
            "climate_weight_used",
            "renewable_weight_used",
            "waste_weight_used",
            "priority_score",
            "rank",
        ]
    ].sort_values("rank").reset_index(drop=True)
