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

Why this module also attaches lat/long (plotting coordinates, not just a tooltip field)
-----------------------------------------------------------------------------------------
Live-tested in Tableau Public 2026.3 (see docs/Senior_Addendum.md): assigning a
Geographic Role ("Provincia/Municipio/Condado") to `la_name` and letting Tableau's
built-in place database geocode it matched only ~160 of 361 current UK local
authorities (44%) -- the May-2023 reorganisation (Cumberland, North Yorkshire, etc.)
and Scottish/Northern Irish naming are outside what Tableau Public's free geocoding
covers. A filled or symbol map built on that would leave the majority of the UK blank,
which defeats "regional patterns visible at a glance" (US-15's framing). Instead,
`reference_data/lad23_centroids.csv` -- ONS's own published Local Authority District
(May 2023) centroid lookup, keyed by the same la_code/GSS code already used throughout
this pipeline -- is joined in directly, giving exact lat/long for all 361 authorities
with no geocoding guesswork. See docs/Data_Source_References.md for provenance.

Usage
-----
    python3 adapters/tableau/export_priority_map.py \\
        --ghg /path/to/gold_ghg_metrics.csv \\
        --renewable /path/to/gold_renewable_metrics.csv \\
        --waste /path/to/gold_waste_metrics.csv \\
        --centroids adapters/tableau/reference_data/lad23_centroids.csv \\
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

# Barnsley and Sheffield carry different ONS codes between our Gold sources, already
# documented in docs/Boundary_Mapping_Notes.md (Issue #8): the renewable/GHG Gold join
# standardised on E08000038/E08000039, while ONS's current (May 2023) boundary/centroid
# file -- the source for reference_data/lad23_centroids.csv -- uses the standard
# E08000016/E08000019. Remapped here so the centroid join doesn't silently drop two
# authorities, rather than re-deriving the fix a second time in a different module.
CENTROID_CODE_FIXES = {
    "E08000016": "E08000038",  # Barnsley
    "E08000019": "E08000039",  # Sheffield
}


def _apply_centroid_code_fixes(centroids: pd.DataFrame) -> pd.DataFrame:
    centroids = centroids.copy()
    centroids["la_code"] = centroids["la_code"].replace(CENTROID_CODE_FIXES)
    return centroids


def build_priority_map_output(
    ghg: pd.DataFrame, renewable: pd.DataFrame, waste: pd.DataFrame, centroids: pd.DataFrame
) -> pd.DataFrame:
    """Score + rank every authority, then attach the raw, labelled metrics for tooltips
    plus lat/long for plotting.

    Returns one row per la_code with: rank, priority_score, la_name, the raw metrics a
    board member can read units off directly -- emissions_kt_co2e_2024 (kt CO2e),
    emissions_per_capita_t_co2e (t CO2e/capita), pct_change_2019_2024 (%),
    renewable_capacity_mw_per_capita (MW/capita), recycling_rate_pct_england_only (%,
    null outside England) and residual_kg_per_household_england_only (kg/household,
    null outside England) -- and lat/long (decimal degrees, from
    reference_data/lad23_centroids.csv) for every one of the 361 authorities, since
    Tableau Public's own geocoding only covers ~44% of them (see module docstring).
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

    centroids_fixed = _apply_centroid_code_fixes(centroids)
    result = result.merge(centroids_fixed[["la_code", "lat", "long"]], on="la_code", how="left")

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
            "lat",
            "long",
        ]
    ].sort_values("rank").reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghg", required=True, type=Path)
    parser.add_argument("--renewable", required=True, type=Path)
    parser.add_argument("--waste", required=True, type=Path)
    parser.add_argument(
        "--centroids",
        required=True,
        type=Path,
        help="ONS LAD (May 2023) centroid lookup, e.g. adapters/tableau/reference_data/lad23_centroids.csv",
    )
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    ghg = pd.read_csv(args.ghg)
    renewable = pd.read_csv(args.renewable)
    waste = pd.read_csv(args.waste)
    centroids = pd.read_csv(args.centroids)

    result = build_priority_map_output(ghg, renewable, waste, centroids)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(f"Wrote {len(result)} rows -> {args.output}")
    print(f"Renewable metric basis: {RENEWABLE_METRIC_TYPE} / {RENEWABLE_YEAR}")
    missing_waste = result["residual_kg_per_household_england_only"].isna().sum()
    print(f"Missing waste tooltip data (England-only by source, not an error): {missing_waste} authorities")
    missing_coords = result["lat"].isna().sum()
    print(f"Missing lat/long (should be 0 -- every authority must plot): {missing_coords} authorities")
    print(result.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
