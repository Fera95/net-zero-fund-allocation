"""Unit tests for the trend/comparison export adapter (Issue #16).

Runs with plain pytest -- no Databricks, no Spark, no network, no real raw data.
"""

import pandas as pd

from adapters.tableau.export_lane_trend import (
    RENEWABLE_TECHNOLOGY_COLUMNS,
    build_climate_lane,
    build_lane_trend,
    build_renewable_lane,
    parse_capacity_sheet,
)


def _sample_raw_ghg() -> pd.DataFrame:
    # Two authorities, two years, two sectors, two sub-sector/gas rows each --
    # mimics the real grain (LA x Year x Sector x Sub-sector x Gas) closely enough
    # to exercise the sub-sector/gas collapse without needing 586k real rows.
    rows = [
        # Hartlepool, 2005, Agriculture: two sub-sector/gas rows -> should sum to 3.0
        ("England", "Hartlepool", "North East", "E06000001", 2005, "Agriculture", "Ag Electricity", "CO2", 2.0, 92.0),
        ("England", "Hartlepool", "North East", "E06000001", 2005, "Agriculture", "Ag Gas", "CH4", 1.0, 92.0),
        # Hartlepool, 2005, Transport: one row
        ("England", "Hartlepool", "North East", "E06000001", 2005, "Transport", "Road", "CO2", 50.0, 92.0),
        # Hartlepool, 2024: Agriculture dropped (fell to zero and stopped reporting a
        # sub-sector) -- only Transport remains, at a lower population.
        ("England", "Hartlepool", "North East", "E06000001", 2024, "Transport", "Road", "CO2", 30.0, 88.0),
        # Middlesbrough, 2005, Agriculture
        ("England", "Middlesbrough", "North East", "E06000002", 2005, "Agriculture", "Ag Gas", "CO2", 5.0, 91.0),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "Country",
            "Local Authority",
            "Region",
            "Local Authority Code",
            "Calendar Year",
            "LA GHG Sector",
            "LA GHG Sub-sector",
            "Greenhouse gas",
            "Territorial emissions (kt CO2e)",
            "Mid-year Population (thousands)",
        ],
    )


def test_climate_lane_sums_subsector_and_gas_rows_to_one_row_per_sector():
    result = build_climate_lane(_sample_raw_ghg())

    hartlepool_2005_ag = result[
        (result["la_code"] == "E06000001") & (result["calendar_year"] == 2005) & (result["sector"] == "Agriculture")
    ]
    assert len(hartlepool_2005_ag) == 1
    assert hartlepool_2005_ag.iloc[0]["metric_value"] == 3.0  # 2.0 + 1.0, two sub-sector/gas rows


def test_climate_lane_keeps_sector_rows_separate_not_pre_summed_to_one_total():
    result = build_climate_lane(_sample_raw_ghg())
    hartlepool_2005 = result[(result["la_code"] == "E06000001") & (result["calendar_year"] == 2005)]
    # Agriculture (3.0) and Transport (50.0) stay as two distinct sector rows -- Tableau
    # sums them to 53.0 via SUM() only when no Sector filter/pill is applied.
    assert set(hartlepool_2005["sector"]) == {"Agriculture", "Transport"}
    assert sorted(hartlepool_2005["metric_value"]) == [3.0, 50.0]


def test_climate_lane_carries_population_and_tags_lane_and_unit():
    result = build_climate_lane(_sample_raw_ghg())
    row = result[(result["la_code"] == "E06000001") & (result["calendar_year"] == 2024)].iloc[0]
    assert row["population_thousands"] == 88.0
    assert row["programme_lane"] == "Climate"
    assert row["metric_unit"] == "kt CO2e"


def _sample_capacity_sheet_rows() -> list[tuple]:
    header = (
        "Local Authority Code [note 1]",
        "Local Authority Name",
        "Region",
        "Country",
        "Estimated number of households",
        *RENEWABLE_TECHNOLOGY_COLUMNS,
        "Total",
    )
    # One authority with every technology at a distinct, checkable value, plus a
    # pre-computed Total that must NOT survive into the parsed output (it should be
    # dropped, not treated as a 13th technology).
    technology_values = list(range(1, len(RENEWABLE_TECHNOLOGY_COLUMNS) + 1))  # 1..12
    row = ("E06000001", "Hartlepool", "North East", "England", 40000, *technology_values, sum(technology_values))
    # A trailing blank row, as real sheets sometimes have after the data block.
    blank = (None,) * len(header)
    return [("title text",), ("notes text",), ("notes text 2",), header, row, blank]


def test_parse_capacity_sheet_extracts_la_fields_and_all_twelve_technologies():
    parsed = parse_capacity_sheet(_sample_capacity_sheet_rows())

    assert len(parsed) == 1
    row = parsed.iloc[0]
    assert row["la_code"] == "E06000001"
    assert row["la_name"] == "Hartlepool"
    assert row["region"] == "North East"
    assert row["country"] == "England"
    for i, technology in enumerate(RENEWABLE_TECHNOLOGY_COLUMNS, start=1):
        assert row[technology] == i


def test_parse_capacity_sheet_drops_households_and_total_columns():
    parsed = parse_capacity_sheet(_sample_capacity_sheet_rows())
    assert "Total" not in parsed.columns
    assert "Estimated number of households" not in parsed.columns


def test_parse_capacity_sheet_drops_trailing_blank_rows():
    parsed = parse_capacity_sheet(_sample_capacity_sheet_rows())
    assert len(parsed) == 1  # the blank trailing row must not become a NaN-filled row


def test_renewable_lane_melts_technologies_into_one_row_per_technology_per_year():
    year_frame = parse_capacity_sheet(_sample_capacity_sheet_rows())
    result = build_renewable_lane({2025: year_frame})

    assert len(result) == len(RENEWABLE_TECHNOLOGY_COLUMNS)
    assert set(result["sector"]) == set(RENEWABLE_TECHNOLOGY_COLUMNS)
    assert (result["calendar_year"] == 2025).all()
    assert (result["programme_lane"] == "Renewable").all()
    assert (result["metric_unit"] == "MW").all()
    onshore_wind_row = result[result["sector"] == "Onshore Wind"].iloc[0]
    assert onshore_wind_row["metric_value"] == 1  # first technology value in the fixture


def test_renewable_lane_remaps_barnsley_and_sheffield_to_this_project_s_codes():
    header = (
        "Local Authority Code [note 1]",
        "Local Authority Name",
        "Region",
        "Country",
        "Estimated number of households",
        *RENEWABLE_TECHNOLOGY_COLUMNS,
        "Total",
    )
    technology_values = [1] * len(RENEWABLE_TECHNOLOGY_COLUMNS)
    barnsley_row = ("E08000016", "Barnsley", "Yorkshire and the Humber", "England", 1000, *technology_values, 12)
    sheet_rows = [("t",), ("n",), ("n2",), header, barnsley_row]

    year_frame = parse_capacity_sheet(sheet_rows)
    result = build_renewable_lane({2025: year_frame})

    assert (result["la_code"] == "E08000038").all()  # this project's standard Barnsley code
    assert "E08000016" not in result["la_code"].values


def test_renewable_lane_unions_multiple_years():
    year_frame = parse_capacity_sheet(_sample_capacity_sheet_rows())
    result = build_renewable_lane({2024: year_frame, 2025: year_frame})
    assert set(result["calendar_year"]) == {2024, 2025}
    assert len(result) == 2 * len(RENEWABLE_TECHNOLOGY_COLUMNS)


def test_lane_trend_attaches_climate_population_onto_matching_renewable_rows():
    climate = build_climate_lane(_sample_raw_ghg())
    year_frame = parse_capacity_sheet(_sample_capacity_sheet_rows())
    renewable = build_renewable_lane({2024: year_frame})  # matches Hartlepool's 2024 climate row

    combined = build_lane_trend(climate, renewable)
    renewable_rows = combined[combined["programme_lane"] == "Renewable"]
    assert (renewable_rows["population_thousands"] == 88.0).all()  # Hartlepool's 2024 population


def test_lane_trend_leaves_population_and_per_capita_null_when_year_has_no_climate_match():
    climate = build_climate_lane(_sample_raw_ghg())  # only has years 2005 and 2024
    year_frame = parse_capacity_sheet(_sample_capacity_sheet_rows())
    renewable = build_renewable_lane({2025: year_frame})  # 2025 has no climate-lane row at all

    combined = build_lane_trend(climate, renewable)
    renewable_rows = combined[combined["programme_lane"] == "Renewable"]
    assert renewable_rows["population_thousands"].isna().all()
    assert renewable_rows["metric_per_capita"].isna().all()


def test_lane_trend_computes_metric_per_capita_for_climate_rows():
    climate = build_climate_lane(_sample_raw_ghg())
    year_frame = parse_capacity_sheet(_sample_capacity_sheet_rows())
    renewable = build_renewable_lane({2025: year_frame})

    combined = build_lane_trend(climate, renewable)
    hartlepool_2024_transport = combined[
        (combined["la_code"] == "E06000001")
        & (combined["calendar_year"] == 2024)
        & (combined["sector"] == "Transport")
    ].iloc[0]
    assert hartlepool_2024_transport["metric_per_capita"] == 30.0 / 88.0


def test_lane_trend_output_has_both_lanes_and_the_expected_columns():
    climate = build_climate_lane(_sample_raw_ghg())
    year_frame = parse_capacity_sheet(_sample_capacity_sheet_rows())
    renewable = build_renewable_lane({2024: year_frame})

    combined = build_lane_trend(climate, renewable)
    assert set(combined["programme_lane"]) == {"Climate", "Renewable"}
    assert list(combined.columns) == [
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
