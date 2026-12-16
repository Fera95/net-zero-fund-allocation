"""Unit tests for the Tableau .hyper extract builder.

Runs with plain pytest -- no Databricks, no Spark, no network, no real Gold
data. That is the point of keeping this adapter outside a notebook: the
CSV-to-.hyper conversion logic can be verified end-to-end (including
actually opening the produced .hyper file and reading rows back) before it
is ever pointed at the real exported Gold tables.
"""

from pathlib import Path

import pandas as pd
import pytest
from tableauhyperapi import Connection, CreateMode, HyperProcess, Telemetry

from adapters.tableau.hyper_extract_builder import SCHEMA_NAME, build_hyper_extract


def _write_sample_csvs(input_dir: Path) -> None:
    ghg = pd.DataFrame(
        {
            "la_code": ["E06000001", "E06000002", "E06000003"],
            "la_name": ["Hartlepool", "Middlesbrough", "Redcar and Cleveland"],
            "emissions_per_capita_t_co2e": [3.21, 4.57, None],  # real nulls happen
            "population_thousands": [92.3, 143.8, 136.5],
            "is_english": [True, True, True],
        }
    )
    ghg.to_csv(input_dir / "gold_ghg_metrics.csv", index=False)

    waste = pd.DataFrame(
        {
            "la_code": ["E06000001", "E06000002"],
            "recycling_rate_pct_england_only": [38.2, 41.9],
        }
    )
    waste.to_csv(input_dir / "gold_waste_metrics.csv", index=False)


def test_build_hyper_extract_creates_one_table_per_csv(tmp_path):
    input_dir = tmp_path / "exported_csvs"
    input_dir.mkdir()
    _write_sample_csvs(input_dir)
    output_path = tmp_path / "net_zero_fund_gold.hyper"

    row_counts = build_hyper_extract(input_dir, output_path)

    assert output_path.exists()
    assert row_counts == {"gold_ghg_metrics": 3, "gold_waste_metrics": 2}


def test_hyper_file_opens_cleanly_and_round_trips_values(tmp_path):
    input_dir = tmp_path / "exported_csvs"
    input_dir.mkdir()
    _write_sample_csvs(input_dir)
    output_path = tmp_path / "net_zero_fund_gold.hyper"

    build_hyper_extract(input_dir, output_path)

    # This is the same engine Tableau Desktop uses to open a .hyper file --
    # if this connection and these queries succeed, Tableau Desktop opening
    # the file is not a leap of faith.
    with HyperProcess(telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
        with Connection(endpoint=hyper.endpoint, database=str(output_path)) as connection:
            tables = connection.catalog.get_table_names(SCHEMA_NAME)
            table_names = {t.name.unescaped for t in tables}
            assert table_names == {"gold_ghg_metrics", "gold_waste_metrics"}

            rows = connection.execute_list_query(
                f'SELECT "la_code", "emissions_per_capita_t_co2e" '
                f'FROM "{SCHEMA_NAME}"."gold_ghg_metrics" ORDER BY "la_code"'
            )
            assert rows[0] == ["E06000001", 3.21]
            # the real NaN in the CSV must round-trip as SQL NULL, not the
            # string "nan" or a crash
            assert rows[2][1] is None


def test_missing_input_dir_raises_clear_error(tmp_path):
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    with pytest.raises(FileNotFoundError, match="No CSV files found"):
        build_hyper_extract(empty_dir, tmp_path / "out.hyper")
