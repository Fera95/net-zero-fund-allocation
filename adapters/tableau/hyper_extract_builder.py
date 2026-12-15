"""Build a Tableau .hyper extract from the exported Gold-layer CSV files.

Why this lives outside Databricks
----------------------------------
Databricks Free Edition has restricted outbound internet and no native way
to produce a .hyper file, and `tableauhyperapi` ships its own local database
engine binary that has nothing to do with Spark. Keeping this as a plain
Python adapter, with zero Databricks/Spark imports, means:
  - it can run anywhere the exported CSVs are available (this laptop, a CI
    runner, a Databricks Repos checkout's local driver filesystem),
  - it is unit-testable with synthetic CSVs and no cluster, and
  - Tableau Desktop reads a frozen, versioned file instead of a live,
    ever-changing table connection -- which is exactly what the acceptance
    criteria ask for.

This adapter has no knowledge of the specific Gold schema (no hardcoded
column names). Column types are inferred from each CSV's pandas dtypes, so
it keeps working unchanged if a Gold column is added, renamed, or dropped
upstream -- see docs/Senior_Addendum.md for the trade-off this implies.

Usage
-----
    python3 adapters/tableau/hyper_extract_builder.py \\
        --input-dir /path/to/exported_csvs \\
        --output /path/to/net_zero_fund_gold.hyper

Every *.csv file in --input-dir becomes one table in the .hyper file
(schema "public"), named after the file, minus its extension. For example
gold_ghg_metrics.csv becomes table public.gold_ghg_metrics.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import pandas as pd
from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperProcess,
    Inserter,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)

SCHEMA_NAME = "public"


def _sql_type_for_dtype(dtype) -> SqlType:
    """Map a pandas dtype to the closest Hyper SqlType.

    Defaults to text for anything not clearly numeric/boolean. For a
    reporting extract that is the safe default: a mis-typed text column
    still displays correctly in Tableau, a mis-typed numeric column can
    silently truncate or reject rows.
    """
    kind = dtype.kind
    if kind == "b":
        return SqlType.bool()
    if kind in ("i", "u"):
        return SqlType.big_int()
    if kind == "f":
        return SqlType.double()
    return SqlType.text()


def _clean_value(value):
    """Convert a pandas/numpy scalar to a plain Python value Hyper accepts,
    turning NaN/NaT into SQL NULL instead of the literal float 'nan'."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def build_table_definition(table_name: str, df: pd.DataFrame) -> TableDefinition:
    columns = [
        TableDefinition.Column(name=col, type=_sql_type_for_dtype(df[col].dtype))
        for col in df.columns
    ]
    return TableDefinition(table_name=TableName(SCHEMA_NAME, table_name), columns=columns)


def build_hyper_extract(input_dir: Path, output_path: Path) -> dict[str, int]:
    """Build one .hyper file containing one table per CSV found in input_dir.

    Returns a {table_name: row_count} summary, so a caller (or a test) can
    verify the extract without re-opening the file.
    """
    input_dir = Path(input_dir)
    output_path = Path(output_path)

    csv_paths = sorted(input_dir.glob("*.csv"))
    if not csv_paths:
        raise FileNotFoundError(f"No CSV files found in {input_dir}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    row_counts: dict[str, int] = {}

    with HyperProcess(telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
        with Connection(
            endpoint=hyper.endpoint,
            database=str(output_path),
            create_mode=CreateMode.CREATE_AND_REPLACE,
        ) as connection:
            for csv_path in csv_paths:
                table_name = csv_path.stem
                df = pd.read_csv(csv_path)
                table_def = build_table_definition(table_name, df)
                connection.catalog.create_table(table_def)
                with Inserter(connection, table_def) as inserter:
                    for row in df.itertuples(index=False, name=None):
                        inserter.add_row([_clean_value(v) for v in row])
                    inserter.execute()
                row_counts[table_name] = len(df)

    return row_counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir",
        required=True,
        type=Path,
        help="Directory containing the exported Gold CSV files",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to write the .hyper file to",
    )
    args = parser.parse_args()

    row_counts = build_hyper_extract(args.input_dir, args.output)
    print(f"Wrote {args.output} with {len(row_counts)} table(s):")
    for table_name, count in row_counts.items():
        print(f"  {SCHEMA_NAME}.{table_name}: {count} rows")


if __name__ == "__main__":
    main()
