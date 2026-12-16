"""Unit tests for the Gold-CSV-to-priority-index join adapter.

Runs with plain pytest -- no Databricks, no Spark, no network, no real Gold
data. Verifies the join/column-mapping logic in isolation from the already-
tested scoring logic in use_cases/compute_priority_index.py.
"""

import pandas as pd

from adapters.tableau.export_priority_index import build_priority_index_input


def _sample_ghg() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "la_code": ["E06000001", "E06000002", "S12000020"],
            "la_name": ["Hartlepool", "Middlesbrough", "Moray"],
            "emissions_per_capita_t_co2e": [3.2, 4.5, 2.1],
            "pct_change_2019_2024": [-10.0, -5.0, -20.0],
        }
    )


def _sample_renewable() -> pd.DataFrame:
    # Two years and two metric types per authority -- the join must pick out
    # exactly one row (capacity, latest year) per la_code, not fan out.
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
        }
    )


def test_join_picks_one_renewable_row_per_authority_not_a_fanout():
    merged = build_priority_index_input(_sample_ghg(), _sample_renewable(), _sample_waste())

    assert len(merged) == 3  # one row per authority, not 3 x 4 renewable rows
    by_code = merged.set_index("la_code")
    assert by_code.loc["E06000001", "renewable_capacity_per_capita"] == 0.5
    assert by_code.loc["E06000002", "renewable_capacity_per_capita"] == 0.2
    assert by_code.loc["S12000020", "renewable_capacity_per_capita"] == 0.9


def test_missing_waste_data_stays_nan_not_zero():
    merged = build_priority_index_input(_sample_ghg(), _sample_renewable(), _sample_waste())

    moray = merged.set_index("la_code").loc["S12000020"]
    assert pd.isna(moray["residual_kg_per_household_england_only"])


def test_output_has_required_columns_for_compute_priority_index():
    from use_cases.compute_priority_index import REQUIRED_COLUMNS

    merged = build_priority_index_input(_sample_ghg(), _sample_renewable(), _sample_waste())
    assert set(REQUIRED_COLUMNS).issubset(set(merged.columns))


def test_known_data_quality_override_nulls_kingston_residual_waste():
    """Kingston upon Thames (E09000021) has a corrupt number_of_households figure in
    the raw Gold export that inflates residual_kg_per_household_england_only to an
    implausible 8,185.1 kg (see WASTE_DATA_QUALITY_NULLS). The adapter must null this
    specific cell -- same treatment as a non-English authority with no waste data at
    all -- regardless of whatever value the raw CSV happens to carry."""
    ghg = pd.DataFrame(
        {
            "la_code": ["E06000001", "E09000021"],
            "la_name": ["Hartlepool", "Kingston upon Thames"],
            "emissions_per_capita_t_co2e": [3.2, 1.1],
            "pct_change_2019_2024": [-10.0, -5.0],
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
        }
    )

    merged = build_priority_index_input(ghg, renewable, waste)
    by_code = merged.set_index("la_code")

    assert by_code.loc["E06000001", "residual_kg_per_household_england_only"] == 250.0
    assert pd.isna(by_code.loc["E09000021", "residual_kg_per_household_england_only"])


def test_data_quality_override_does_not_mutate_the_caller_s_waste_dataframe():
    waste = _sample_waste()
    waste_before = waste.copy()

    build_priority_index_input(_sample_ghg(), _sample_renewable(), waste)

    pd.testing.assert_frame_equal(waste, waste_before)
