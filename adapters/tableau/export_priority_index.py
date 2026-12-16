"""Join the exported Gold CSVs and run the priority index, ready for Tableau.

Why this is a separate step from hyper_extract_builder.py
-----------------------------------------------------------
use_cases/compute_priority_index.py (Issue #11) is deliberately pure pandas with
no I/O: it takes a DataFrame that already has the right columns and returns a
scored, ranked DataFrame. That keeps the scoring formula unit-testable in
isolation (tests/test_compute_priority_index.py) and reusable from anywhere --
a notebook, a script, a future orchestrator.

Someone still has to assemble that input DataFrame from the three separate
Gold exports (gold_ghg_metrics.csv, gold_renewable_metrics.csv,
gold_waste_metrics.csv), each with its own grain and column names. That
assembly is I/O- and schema-mapping concern, not scoring logic, so it lives
here as its own adapter rather than inside the tested scoring function or
duplicated inline in a Databricks notebook cell.

Usage
-----
    python3 adapters/tableau/export_priority_index.py \\
        --ghg /path/to/gold_ghg_metrics.csv \\
        --renewable /path/to/gold_renewable_metrics.csv \\
        --waste /path/to/gold_waste_metrics.csv \\
        --output /path/to/gold_priority_index.csv

The renewable export has one row per (la_code, year, metric_type) --
RENEWABLE_METRIC_TYPE and RENEWABLE_YEAR pick the single row per authority
that feeds the priority index (current capacity, not generation, latest
year), matching the "renewable lane: capacity per capita" methodology in
docs/Senior_Addendum.md.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from use_cases.compute_priority_index import compute_priority_index

RENEWABLE_METRIC_TYPE = "capacity"
RENEWABLE_YEAR = 2025

# Known Gold-source data-quality issue, found while building the Issue #15 map
# export's tooltip data. gold_waste_metrics.csv gives Kingston upon Thames
# (E09000021) number_of_households = 3,723 against population_thousands = 172.7
# -- about 46.4 people/household, versus 1.6-4.0 (median 2.76) for every other
# England-only authority. That single bad household count inflates its derived
# residual_kg_per_household_england_only to 8,185.1 kg (dataset mean 592.4,
# next-highest 1,050.8 for Newham), which is what pushed Kingston to rank #3 in
# the priority index reported in Issue #14.
#
# Treated here as missing data -- the same handling compute_priority_index
# already applies to the 77 non-English authorities with no waste data at all
# -- rather than kept as-is or guessed at with a replacement figure we can't
# verify against the source. With this override, Kingston's priority_score
# drops from 0.663530 to 0.519329 and its rank moves from #3 to #105. See
# docs/Senior_Addendum.md for the full writeup.
WASTE_DATA_QUALITY_NULLS = {
    "E09000021": "residual_kg_per_household_england_only",  # Kingston upon Thames
}


def _apply_waste_data_quality_overrides(waste: pd.DataFrame) -> pd.DataFrame:
    """Null out specific known-bad cells in the raw waste export (see
    WASTE_DATA_QUALITY_NULLS) before anything downstream reads them. Applied here,
    at the adapter boundary, rather than upstream in Gold: the Gold CSVs are treated
    as an immutable external source (we don't own the Databricks notebook that
    produces number_of_households), so the correction is made explicit and
    documented where this pipeline consumes them, not by silently editing the file."""
    waste = waste.copy()
    for la_code, column in WASTE_DATA_QUALITY_NULLS.items():
        waste.loc[waste["la_code"] == la_code, column] = pd.NA
    return waste


def build_priority_index_input(
    ghg: pd.DataFrame, renewable: pd.DataFrame, waste: pd.DataFrame
) -> pd.DataFrame:
    """Assemble the one-row-per-authority frame compute_priority_index expects.

    - ghg: already one row per la_code -- emissions_per_capita_t_co2e and
      pct_change_2019_2024 are taken as-is.
    - renewable: one row per (la_code, year, metric_type) -- filtered down to
      a single row per la_code before the join, or the join would silently
      fan out rows.
    - waste: already one row per la_code, England-only (residual_kg_per_household
      is genuinely absent, not zero, for the ~74 non-English authorities --
      left as NaN for compute_priority_index's reweighting to handle). Also passed
      through _apply_waste_data_quality_overrides first, which nulls out the one
      known-bad cell documented in WASTE_DATA_QUALITY_NULLS above.
    """
    waste = _apply_waste_data_quality_overrides(waste)

    renewable_current = (
        renewable[
            (renewable["metric_type"] == RENEWABLE_METRIC_TYPE)
            & (renewable["year"] == RENEWABLE_YEAR)
        ][["la_code", "capacity_or_generation_per_capita"]]
        .rename(columns={"capacity_or_generation_per_capita": "renewable_capacity_per_capita"})
    )

    merged = (
        ghg[["la_code", "la_name", "emissions_per_capita_t_co2e", "pct_change_2019_2024"]]
        .merge(renewable_current, on="la_code", how="left")
        .merge(
            waste[["la_code", "residual_kg_per_household_england_only"]],
            on="la_code",
            how="left",
        )
    )
    return merged


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghg", required=True, type=Path)
    parser.add_argument("--renewable", required=True, type=Path)
    parser.add_argument("--waste", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    ghg = pd.read_csv(args.ghg)
    renewable = pd.read_csv(args.renewable)
    waste = pd.read_csv(args.waste)

    merged = build_priority_index_input(ghg, renewable, waste)
    missing_renewable = merged["renewable_capacity_per_capita"].isna().sum()
    missing_waste = merged["residual_kg_per_household_england_only"].isna().sum()
    if missing_renewable:
        print(
            f"WARNING: {missing_renewable} authorities missing renewable_capacity_per_capita "
            "-- compute_priority_index does not reweight for this lane, these rows will rank with a NaN score."
        )

    result = compute_priority_index(merged)
    result = result.merge(merged[["la_code", "la_name"]], on="la_code", how="left")

    # Each lane's actual weighted contribution to priority_score (weight_used *
    # score). Precomputed here, rather than left for Tableau calculated fields,
    # so a stacked bar built straight from these columns sums to priority_score
    # exactly -- the allocation split is read off the data, not recomputed by
    # a chart author who might apply the wrong weight.
    result["climate_contribution"] = result["climate_weight_used"] * result["climate_score"]
    result["renewable_contribution"] = result["renewable_weight_used"] * result["renewable_score"]
    result["waste_contribution"] = (result["waste_weight_used"] * result["waste_score"]).fillna(0)

    result = result[
        ["rank", "la_code", "la_name", "priority_score",
         "climate_score", "renewable_score", "waste_score",
         "climate_weight_used", "renewable_weight_used", "waste_weight_used",
         "climate_contribution", "renewable_contribution", "waste_contribution"]
    ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(f"Wrote {len(result)} rows -> {args.output}")
    print(f"Missing waste data (reweighted, not an error): {missing_waste} authorities")
    print(result.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
