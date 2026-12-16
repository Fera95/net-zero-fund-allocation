"""Join the exported Gold CSVs into a map-ready, unit-labelled CSV for Tableau (Issue #15).

Why this is a separate export from export_priority_index.py (Issue #14)
-------------------------------------------------------------------------
export_priority_index.py feeds a stacked bar built from abstract 0-1 lane scores and
their weighted contributions -- exactly what a "ranked list + allocation split" view
needs, and nothing a board member would read a unit into.

The map view (US-15) has a different, explicit acceptance criterion: "Units labelled
(kt CO2e, %, etc.) in every tooltip." A 0-1 climate_score tells a board member nothing
about whether an area emits 2 or 20 tonnes of CO2e per person -- so the map's tooltip
needs the real, named-unit metrics (t CO2e per capita, kt CO2e, %, MW per capita,
kg/household), not the normalised scores. This module reuses the same join logic as
export_priority_index.py (via build_priority_index_input) for consistency, then carries
the raw metrics through instead of discarding them after normalisation.

Usage
-----
    python3 adapters/tableau/export_priority_map.py \\
        --ghg /path/to/gold_ghg_metrics.csv \\
        --renewable /path/to/gold_renewable_metrics.csv \\
        --waste /path/to/gold_waste_metrics.csv \\
        --output /path/to/gold_priority_map.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from adapters.tableau.export_priority_index import (
    RENEWABLE_METRIC_TYPE,
    RENEWABLE_YEAR,
    build_priority_index_input,
)
from use_cases.compute_priority_index import compute_priority_index

# Columns carried through purely for the tooltip, with their real units -- never fed
# into compute_priority_index, which only ever sees the four REQUIRED_COLUMNS.
GHG_TOOLTIP_COLUMNS = ["la_code", "emissions_kt_co2e_2024", "population_thousands"]
WASTE_TOOLTIP_COLUMNS = ["la_code", "recycling_rate_pct_england_only"]


def build_priority_map_output(
    ghg: pd.DataFrame, renewable: pd.DataFrame, waste: pd.DataFrame
) -> pd.DataFrame:
    """Score + rank every authority, then attach the raw, labelled metrics for tooltips.

    Returns one row per la_code with: rank, priority_score, la_name, and the raw
    metrics a board member can read units off directly -- emissions_kt_co2e_2024 (kt
    CO2e), emissions_per_capita_t_co2e (t CO2e/capita), pct_change_2019_2024 (%),
    renewable_capacity_mw_per_capita (MW/capita), recycling_rate_pct_england_only (%,
    null outside England) and residual_kg_per_household_england_only (kg/household,
    null outside England).
    """
    merged = build_priority_index_input(ghg, renewable, waste)
    scored = compute_priority_index(merged)

    result = scored[["la_code", "rank", "priority_score"]].merge(
        merged[
            [
                "la_code",
                "la_name",
                "emissions_per_capita_t_co2e",
                "pct_change_2019_2024",
                "renewable_capacity_per_capita",
                "residual_kg_per_household_england_only",
            ]
        ],
        on="la_code",
        how="left",
    )
    result = result.merge(ghg[GHG_TOOLTIP_COLUMNS], on="la_code", how="left")
    result = result.merge(waste[WASTE_TOOLTIP_COLUMNS], on="la_code", how="left")

    result = result.rename(
        columns={"renewable_capacity_per_capita": "renewable_capacity_mw_per_capita"}
    )

    return result[
        [
            "rank",
            "la_code",
            "la_name",
            "priority_score",
            "emissions_kt_co2e_2024",
            "emissions_per_capita_t_co2e",
            "pct_change_2019_2024",
            "renewable_capacity_mw_per_capita",
            "recycling_rate_pct_england_only",
            "residual_kg_per_household_england_only",
            "population_thousands",
        ]
    ].sort_values("rank").reset_index(drop=True)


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

    result = build_priority_map_output(ghg, renewable, waste)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(f"Wrote {len(result)} rows -> {args.output}")
    print(f"Renewable metric basis: {RENEWABLE_METRIC_TYPE} / {RENEWABLE_YEAR}")
    missing_waste = result["residual_kg_per_household_england_only"].isna().sum()
    print(f"Missing waste tooltip data (England-only by source, not an error): {missing_waste} authorities")
    print(result.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
