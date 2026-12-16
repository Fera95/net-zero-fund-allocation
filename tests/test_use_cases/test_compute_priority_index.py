"""Unit tests for the priority index use case.

Runs with plain pytest -- no Databricks, no Spark, no network. That is the point of
keeping this logic in use_cases/ instead of inline in a notebook: it can be verified in
isolation before it ever touches real data.
"""

import pandas as pd
import pytest

from use_cases.compute_priority_index import compute_priority_index


def _sample_metrics() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "la_code": ["E01", "E02", "S01"],
            "emissions_per_capita_t_co2e": [10.0, 2.0, 6.0],
            "pct_change_2019_2024": [-5.0, -40.0, -20.0],
            "renewable_capacity_per_capita": [0.1, 0.9, 0.5],
            # S01 is a non-English (Scottish) authority: no waste data by design.
            "residual_kg_per_household_england_only": [300.0, 100.0, None],
        }
    )


def test_highest_need_authority_ranks_first():
    result = compute_priority_index(_sample_metrics())
    # E01 has the worst value on every single lane (highest emissions, slowest
    # improvement, lowest renewable capacity, highest residual waste) -- it must rank 1.
    assert result.loc[result["la_code"] == "E01", "rank"].iloc[0] == 1


def test_missing_waste_data_reweights_instead_of_scoring_zero():
    result = compute_priority_index(_sample_metrics())
    s01 = result.loc[result["la_code"] == "S01"].iloc[0]
    assert pd.isna(s01["waste_score"])
    assert s01["waste_weight_used"] == 0.0
    # climate + renewable weights must absorb the missing 0.30 waste weight exactly.
    assert s01["climate_weight_used"] + s01["renewable_weight_used"] == pytest.approx(1.0)


def test_priority_score_is_bounded_zero_to_one():
    result = compute_priority_index(_sample_metrics())
    assert (result["priority_score"] >= 0).all()
    assert (result["priority_score"] <= 1).all()


def test_missing_required_column_raises_clear_error():
    bad_input = _sample_metrics().drop(columns=["renewable_capacity_per_capita"])
    with pytest.raises(ValueError, match="renewable_capacity_per_capita"):
        compute_priority_index(bad_input)
