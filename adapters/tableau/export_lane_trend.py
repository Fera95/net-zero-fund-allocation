"""Build the long-format trend CSV behind the trend/comparison view (Issue #16).

Why this is a new export, not an extension of export_priority_index.py
------------------------------------------------------------------------
Issues #14/#15 both consume a *snapshot* grain: one row per local authority, for
whichever single year the fund's priority ranking is computed against. US-16 asks a
different question -- "is this getting better or worse" -- which needs a *time series*
grain: one row per (local authority, year, ...), so a line can actually be drawn across
2005-2024. None of the existing gold_*.csv exports carry that grain (gold_ghg_metrics.csv
only has three snapshot years -- 2005, 2019, 2024 -- baked in as separate columns), so
this module aggregates directly from the same underlying DESNZ/renewable-electricity
national-statistics releases that (per adapters/databricks/bronze_ingestion_job.py)
already feed this project's Bronze layer, rather than trying to force a second pass
through the existing snapshot-shaped Gold tables. See docs/Senior_Addendum.md for the
full reasoning (this repo has no committed Silver/Gold *trend* job to extend -- only
Bronze ingestion -- and there is no live Databricks cluster in this environment to build
and verify one against, so the aggregation below is the tested, run-against-real-data
equivalent of that job).

Two programme lanes, not three
-------------------------------
US-16 asks for "trend line(s) 2005-2024 for *at least* emissions" -- wording that
anticipates more than one lane, while only requiring emissions to be solid. This module
builds two:

- **Climate** (emissions): the full 2005-2024 window, by LA GHG Sector (Agriculture,
  Commercial, Domestic, Industry, LULUCF, Public Sector, Transport, Waste -- note this is
  an emissions-source breakdown, unrelated to this project's own "waste lane" from the
  priority index, which measures household collection tonnage, not emissions).
- **Renewable** (capacity): 2014-2025, by technology (Onshore Wind, Solar PV, etc.).

**Waste is deliberately excluded.** The only waste dataset available
(`Waste+Collection+data+England+2024-25.csv`) is a single year, England-only -- there is
no second year to draw a line through, and fabricating one would be worse than omitting
it. This is a data-availability limit, not an oversight.

A known, bounded limitation: renewable boundary continuity pre-2023
-----------------------------------------------------------------------
Unlike the GHG emissions release (which DESNZ retrospectively restates onto the current
361-authority boundary for every year back to 2005 -- verified directly against this
release, not assumed), the renewable-electricity release reports each year's *actual*
authority structure at the time. Years before the May-2023 local-government
reorganisation (pre-2020 sheets, in practice) still show predecessor authorities --
Cumbria's former districts (Allerdale, Carlisle, Copeland, Eden, South Lakeland),
pre-unitary North Yorkshire, pre-unitary Somerset -- rather than today's Cumberland,
Westmorland and Furness, North Yorkshire, and Somerset. Those predecessor rows are kept
as their own (legacy) la_code/la_name rather than silently remapped or dropped, so nothing
is lost -- but it means the renewable lane's line for the ~10 affected *current*
authorities will show a gap before the reorg year, while the other ~350 authorities have
a clean, continuous 2014-2025 line. Documented in docs/Senior_Addendum.md alongside the
same May-2023 reorg risk already flagged in docs/Boundary_Mapping_Notes.md.

Usage
-----
    python3 adapters/tableau/export_lane_trend.py \\
        --ghg "/path/to/2005-24-local-authority-ghg-emissions-csv-dataset (1).csv" \\
        --renewable "/path/to/Renewable_electricity_by_local_authority_2014_2025.xlsx" \\
        --output /path/to/gold_lane_trend.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

RAW_GHG_COLUMNS = {
    "Local Authority Code": "la_code",
    "Local Authority": "la_name",
    "Region": "region",
    "Country": "country",
    "Calendar Year": "calendar_year",
    "LA GHG Sector": "sector",
}

# Barnsley and Sheffield again (see export_priority_map.py::CENTROID_CODE_FIXES,
# Issue #8): the renewable-electricity release uses the standard ONS codes
# (E08000016/E08000019), while this project's Gold sources standardised on
# E08000038/E08000039. Verified directly against the real workbook -- without this,
# those two authorities would show zero renewable-lane rows despite having real data
# under a different code. Applied here rather than re-deriving the fix a third time.
RENEWABLE_CODE_FIXES = {
    "E08000016": "E08000038",  # Barnsley
    "E08000019": "E08000039",  # Sheffield
}

RENEWABLE_TECHNOLOGY_COLUMNS = [
    "Onshore Wind",
    "Offshore Wind",
    "Wave/Tidal",
    "Solar PV",
    "Hydro",
    "Landfill Gas",
    "Sewage Gas",
    "Municipal Solid Waste",
    "Cofiring",
    "Animal Biomass",
    "Anaerobic Digestion",
    "Plant Biomass",
]

LANE_TREND_COLUMNS = [
    "la_code",
    "la_name",
    "region",
    "country",
    "calendar_year",
    "programme_lane",
    "sector",
    "metric_value",
    "metric_unit",
    "population_thousands",
    "metric_per_capita",
]


def build_climate_lane(raw_ghg: pd.DataFrame) -> pd.DataFrame:
    """Aggregate the raw DESNZ LA GHG release (LA x Year x Sector x Sub-sector x Gas,
    586,765 rows) up to LA x Year x Sector (the grain this view needs), summing
    territorial emissions across sub-sector and gas. Tableau recomputes the all-sector
    total via SUM when no Sector filter/pill is applied, so no separate "All sectors"
    row is written here.
    """
    grouped = raw_ghg.groupby(
        list(RAW_GHG_COLUMNS.keys()), as_index=False
    ).agg(
        **{
            "metric_value": ("Territorial emissions (kt CO2e)", "sum"),
            "population_thousands": ("Mid-year Population (thousands)", "first"),
        }
    )
    grouped = grouped.rename(columns=RAW_GHG_COLUMNS)
    grouped["programme_lane"] = "Climate"
    grouped["metric_unit"] = "kt CO2e"
    return grouped


def parse_capacity_sheet(sheet_rows: list[tuple]) -> pd.DataFrame:
    """Parse one 'LA - Capacity, YYYY' worksheet, read via openpyxl with
    values_only=True (sheet_rows[0:3] are title/notes text, sheet_rows[3] is the header,
    data starts at sheet_rows[4]), into one row per local authority with la_code/la_name/
    region/country plus the 12 technology columns. Drops 'Estimated number of households'
    and the sheet's own 'Total' column -- Tableau recomputes the all-technology total via
    SUM across technology rows, exactly mirroring how the climate lane's sector rows work,
    so carrying a pre-summed Total through would double it.
    """
    data_rows = [row for row in sheet_rows[4:] if row and row[0]]
    frame = pd.DataFrame(data_rows, columns=range(len(sheet_rows[3])))
    technology_columns = frame.iloc[:, 5:17].copy()
    technology_columns.columns = RENEWABLE_TECHNOLOGY_COLUMNS
    out = pd.concat(
        [frame.iloc[:, [0, 1, 2, 3]].set_axis(["la_code", "la_name", "region", "country"], axis=1), technology_columns],
        axis=1,
    )
    return out


def build_renewable_lane(capacity_by_year: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """capacity_by_year[year] is one row per local authority for that year, shaped like
    parse_capacity_sheet's output. Melts the 12 technology columns into long rows (one
    per LA x year x technology), matching the climate lane's one-row-per-sector shape so
    both lanes share a single "sector" filter pill in Tableau.
    """
    melted_years = []
    for year, year_frame in capacity_by_year.items():
        melted = year_frame.melt(
            id_vars=["la_code", "la_name", "region", "country"],
            value_vars=RENEWABLE_TECHNOLOGY_COLUMNS,
            var_name="sector",
            value_name="metric_value",
        )
        melted["calendar_year"] = year
        melted_years.append(melted)
    combined = pd.concat(melted_years, ignore_index=True)
    combined["metric_value"] = pd.to_numeric(combined["metric_value"], errors="coerce")
    combined["la_code"] = combined["la_code"].replace(RENEWABLE_CODE_FIXES)
    combined["programme_lane"] = "Renewable"
    combined["metric_unit"] = "MW"
    return combined


def build_lane_trend(climate: pd.DataFrame, renewable: pd.DataFrame) -> pd.DataFrame:
    """Union the two lanes into one long table and attach a shared per-capita basis.

    Renewable rows don't carry their own population figure (the renewable release has
    "estimated households", not population, and this view uses one consistent per-capita
    basis across both lanes rather than mixing per-person and per-household). Population
    is instead joined in from the climate lane by (la_code, calendar_year) -- the same
    population basis gold_ghg_metrics.csv already uses throughout this pipeline. Renewable
    rows for years or authorities absent from the climate lane (2025, which the GHG
    release doesn't yet cover; or pre-reorg predecessor authorities, which the current-361
    GHG release doesn't carry at all) get a null population and therefore a null
    metric_per_capita -- left null deliberately, not assumed.
    """
    population_by_la_year = climate[["la_code", "calendar_year", "population_thousands"]].drop_duplicates(
        subset=["la_code", "calendar_year"]
    )
    renewable_with_population = renewable.merge(
        population_by_la_year, on=["la_code", "calendar_year"], how="left"
    )

    combined = pd.concat([climate, renewable_with_population], ignore_index=True, sort=False)
    combined["metric_per_capita"] = combined["metric_value"] / combined["population_thousands"]
    return combined[LANE_TREND_COLUMNS]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghg", required=True, type=Path, help="Raw DESNZ LA GHG emissions CSV (2005-2024)")
    parser.add_argument(
        "--renewable", required=True, type=Path, help="Renewable_electricity_by_local_authority_2014_2025.xlsx"
    )
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    raw_ghg = pd.read_csv(args.ghg)
    climate = build_climate_lane(raw_ghg)

    import openpyxl

    workbook = openpyxl.load_workbook(args.renewable, read_only=True, data_only=True)
    capacity_sheet_names = [name for name in workbook.sheetnames if name.startswith("LA - Capacity, ")]
    capacity_by_year = {}
    for sheet_name in capacity_sheet_names:
        year = int(sheet_name.rsplit(", ", 1)[1])
        rows = list(workbook[sheet_name].iter_rows(values_only=True))
        capacity_by_year[year] = parse_capacity_sheet(rows)
    renewable = build_renewable_lane(capacity_by_year)

    result = build_lane_trend(climate, renewable)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)

    climate_codes = set(climate["la_code"].unique())
    renewable_codes = set(renewable["la_code"].unique())
    print(f"Wrote {len(result)} rows -> {args.output}")
    print(f"Climate lane: {len(climate_codes)} authorities, years {climate['calendar_year'].min()}-{climate['calendar_year'].max()}")
    print(
        f"Renewable lane: {len(renewable_codes)} distinct la_code values across years "
        f"{renewable['calendar_year'].min()}-{renewable['calendar_year'].max()} "
        f"(includes pre-2023-reorg predecessor authorities -- see module docstring)"
    )
    missing_from_renewable = climate_codes - renewable_codes
    print(
        f"Current authorities with zero renewable rows under their current code "
        f"(pre-reorg years use predecessor la_codes instead): {len(missing_from_renewable)}"
    )
    print(result.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
