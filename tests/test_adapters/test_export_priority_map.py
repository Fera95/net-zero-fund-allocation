"""Unit tests for the map export adapter (Issue #15).

Runs with plain pytest -- no Databricks, no Spark, no network, no real Gold data.
Checks that the map CSV carries real, labelled-unit metrics (not the abstract 0-1
scores used by the Issue #14 bar chart), and that rows missing England-only data
stay null rather than being zero-filled or dropped.
"""

import pandas as pd

from adapters.tableau.export_priority_map import build_priority_map_output
from use_cases.compute_priority_index import compute_priority_index


def _sample_ghg() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "la_code": ["E06000001", "E06000002", "S12000020"],
            "la_name": ["Hartlepool", "Middlesbrough", "Moray"],
            "emissions_per_capita_t_co2e": [3.2, 4.5, 2.1],
            "pct_change_2019_2024": [-10.0, -5.0, -20.0],
            "emissions_kt_co2e_2024": [295.0, 410.0, 180.0],
            "population_thousands": [92.0, 91.0, 95.0],
        }
    )


def _sample_renewable() -> pd.DataFrame:
    rows = []
    for la_code in ["E06000001", "E06000002", "S12000020"]:
        for year in [2024, 2025]:
            for metric_type in ["capacity", "generation"]:
                rows.append(
                    {
                        "la_code": la_code,
                        "year": year,
                        "metric_type": metric_type,
                        "capacity_or_generation_per_capita": {
                            ("E06000001", 2025, "capacity"): 0.5,
                            ("E06000002", 2025, "capacity"): 0.2,
                            ("S12000020", 2025, "capacity"): 0.9,
                        }.get((la_code, year, metric_type), 99.0),  # sentinel: must not be picked
                    }
                )
    return pd.DataFrame(rows)


def _sample_waste() -> pd.DataFrame:
    # Moray (Scotland) deliberately absent -- waste is England-only.
    return pd.DataFrame(
        {
            "la_code": ["E06000001", "E06000002"],
            "residual_kg_per_household_england_only": [250.0, 300.0],
            "recycling_rate_pct_england_only": [41.2, 38.7],
        }
    )


def _sample_centroids() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "la_code": ["E06000001", "E06000002", "S12000020"],
            "la_name_ons": ["Hartlepool", "Middlesbrough", "Moray"],
            "lat": [54.67614, 54.54467, 57.4768],
            "long": [-1.27018, -1.21099, -3.20202],
        }
    )


def test_output_has_labelled_unit_columns_not_abstract_scores():
    result = build_priority_map_output(
        _sample_ghg(), _sample_renewable(), _sample_waste(), _sample_centroids()
    )

    expected = {
        "rank", "la_code", "la_name", "priority_score",
        "emissions_kt_co2e_2024", "emissions_per_capita_t_co2e", "pct_change_2019_2024",
        "renewable_capacity_mw_per_capita", "recycling_rate_pct_england_only",
        "residual_kg_per_household_england_only", "population_thousands",
        "lat", "long",
    }
    assert expected.issubset(set(result.columns))
    # The map tooltip reads real units, not the 0-1 lane scores from Issue #14's export.
    assert "climate_score" not in result.columns
    assert "renewable_score" not in result.columns


def test_raw_metrics_pass_through_unchanged():
    result = build_priority_map_output(
        _sample_ghg(), _sample_renewable(), _sample_waste(), _sample_centroids()
    )
    by_code = result.set_index("la_code")

    assert by_code.loc["E06000001", "emissions_kt_co2e_2024"] == 295.0
    assert by_code.loc["E06000002", "renewable_capacity_mw_per_capita"] == 0.2
    assert by_code.loc["E06000001", "recycling_rate_pct_england_only"] == 41.2


def test_missing_england_only_tooltip_data_stays_nan_for_scotland():
    result = build_priority_map_output(
        _sample_ghg(), _sample_renewable(), _sample_waste(), _sample_centroids()
    )
    moray = result.set_index("la_code").loc["S12000020"]

    assert pd.isna(moray["recycling_rate_pct_england_only"])
    assert pd.isna(moray["residual_kg_per_household_england_only"])


def test_every_authority_gets_a_lat_long_even_without_england_only_waste_data():
    """Moray (Scotland) has no waste data at all, but it must still plot on the map --
    lat/long comes from the centroid lookup (joined on la_code), not from waste."""
    result = build_priority_map_output(
        _sample_ghg(), _sample_renewable(), _sample_waste(), _sample_centroids()
    )
    moray = result.set_index("la_code").loc["S12000020"]

    assert moray["lat"] == 57.4768
    assert moray["long"] == -3.20202


def test_barnsley_sheffield_centroid_code_fix():
    """Our Gold sources standardise on E08000038/E08000039 for Barnsley/Sheffield
    (docs/Boundary_Mapping_Notes.md, Issue #8), but ONS's own current centroid file
    uses the standard E08000016/E08000019. Without the fix, the join would silently
    leave these two authorities with no lat/long to plot."""
    ghg = pd.DataFrame(
        {
            "la_code": ["E08000038"],
            "la_name": ["Barnsley"],
            "emissions_per_capita_t_co2e": [4.0],
            "pct_change_2019_2024": [-8.0],
            "emissions_kt_co2e_2024": [900.0],
            "population_thousands": [245.0],
        }
    )
    renewable = pd.DataFrame(
        {
            "la_code": ["E08000038"],
            "year": [2025],
            "metric_type": ["capacity"],
            "capacity_or_generation_per_capita": [0.01],
        }
    )
    waste = pd.DataFrame(
        {
            "la_code": ["E08000038"],
            "residual_kg_per_household_england_only": [400.0],
            "recycling_rate_pct_england_only": [35.0],
        }
    )
    # The centroid lookup is keyed on ONS's standard code (E08000016), as published.
    centroids = pd.DataFrame(
        {
            "la_code": ["E08000016"],
            "la_name_ons": ["Barnsley"],
            "lat": [53.52577],
            "long": [-1.54925],
        }
    )

    result = build_priority_map_output(ghg, renewable, waste, centroids)
    barnsley = result.set_index("la_code").loc["E08000038"]

    assert barnsley["lat"] == 53.52577
    assert barnsley["long"] == -1.54925


def test_kingston_residual_waste_tooltip_is_nulled_but_recycling_rate_is_not():
    """Kingston upon Thames (E09000021) has a known-bad number_of_households figure
    upstream (see export_priority_index.WASTE_DATA_QUALITY_NULLS) that inflates
    residual_kg_per_household_england_only to an implausible 8,185.1 kg -- exactly
    the kind of number that would look glaringly wrong next to neighbouring
    authorities in a map tooltip. The override must null that specific field. It
    must NOT null recycling_rate_pct_england_only, which is derived independently
    (recycling vs. residual tonnage, not household count) and has no known defect."""
    ghg = pd.DataFrame(
        {
            "la_code": ["E06000001", "E09000021"],
            "la_name": ["Hartlepool", "Kingston upon Thames"],
            "emissions_per_capita_t_co2e": [3.2, 1.1],
            "pct_change_2019_2024": [-10.0, -5.0],
            "emissions_kt_co2e_2024": [295.0, 180.0],
            "population_thousands": [92.0, 172.7],
        }
    )
    renewable = pd.DataFrame(
        {
            "la_code": ["E06000001", "E09000021"],
            "year": [2025, 2025],
            "metric_type": ["capacity", "capacity"],
            "capacity_or_generation_per_capita": [0.5, 0.05],
        }
    )
    waste = pd.DataFrame(
        {
            "la_code": ["E06000001", "E09000021"],
            "residual_kg_per_household_england_only": [250.0, 8185.1],  # Kingston's bad figure
            "recycling_rate_pct_england_only": [41.2, 33.8],  # not known-bad; must pass through
        }
    )

    centroids = pd.DataFrame(
        {
            "la_code": ["E06000001", "E09000021"],
            "la_name_ons": ["Hartlepool", "Kingston upon Thames"],
            "lat": [54.67614, 51.39296],
            "long": [-1.27018, -0.28367],
        }
    )

    result = build_priority_map_output(ghg, renewable, waste, centroids)
    kingston = result.set_index("la_code").loc["E09000021"]

    assert pd.isna(kingston["residual_kg_per_household_england_only"])
    assert kingston["recycling_rate_pct_england_only"] == 33.8


def test_priority_score_and_rank_match_compute_priority_index_directly():
    from adapters.tableau.export_priority_index import build_priority_index_input

    merged = build_priority_index_input(_sample_ghg(), _sample_renewable(), _sample_waste())
    expected = compute_priority_index(merged).set_index("la_code")

    result = build_priority_map_output(
        _sample_ghg(), _sample_renewable(), _sample_waste(), _sample_centroids()
    )
    actual = result.set_index("la_code")

    for la_code in expected.index:
        assert actual.loc[la_code, "priority_score"] == expected.loc[la_code, "priority_score"]
        assert actual.loc[la_code, "rank"] == expected.loc[la_code, "rank"]
