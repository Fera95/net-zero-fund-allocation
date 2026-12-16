# Senior Addendum

A running log of methodology trade-offs made while building this pipeline — judgment calls a
senior candidate is expected to make explicitly and be able to defend to a non-technical board,
rather than bury as an unexplained constant in code.

## Priority index: normalisation, weighting, and the alternative rejected (Issue #11)

**Normalisation — min-max, not z-score.**
Every metric (emissions per capita, emissions trend, renewable capacity per capita, residual
waste per household) is scaled to a 0-1 range using min-max across all local authorities. A
board member can read a 0-1 score directly as "how extreme is this area, from the best to the
worst in the dataset," whereas a z-score requires explaining standard deviations to be useful.
**Trade-off accepted**: min-max is sensitive to a single outlier authority, which can compress
everyone else's score toward the low end of the scale. We accepted this over the interpretability
cost of z-scores.

**Lane weights — climate 40% / renewable 30% / waste 30%, named explicitly, not equal.**
Climate is weighted highest because emissions reduction is the fund's stated purpose (it is a
"Net Zero Acceleration Fund," not a general infrastructure fund). Renewable and waste are
weighted equally as the two supporting decarbonisation levers.

**Alternative considered and rejected: equal weighting (33/33/33).**
An equal split across climate, renewable and waste was considered. It was rejected because it
would treat waste-collection performance as equally important as the emissions reduction that
gives the fund its name — diluting the fund's primary purpose, and making "why did area X
outrank area Y on a 1-point emissions difference but a wider waste gap" a harder sentence to
defend to a board than a methodology that names climate as primary from the outset.

**Within climate: level (60%) outweighs recent trend (40%).**
An area can show a fast recent improvement (2019-2024) and still be the UK's highest absolute
per-capita emitter that most needs support — so level is the headline signal, trend a meaningful
but secondary one.

**Missing waste data is reweighted, not imputed or dropped.**
Waste data only covers England (287 of 364 UK local authorities — see
`Boundary_Mapping_Notes.md`). For the 77 non-English authorities, the waste lane's 30% weight is
redistributed proportionally across climate and renewable (so those two lanes sum to 100% of the
score for that authority) rather than imputing a waste figure from data that was never collected
there, or silently scoring them 0 on a lane that doesn't apply. Every row's actual weights used
are returned alongside the score (see `use_cases/compute_priority_index.py`), so "why did X rank
above Y" can always be answered by pointing at real, visible numbers rather than a black box.

## Gold export and the .hyper extract: versioned data, schema-agnostic adapter (Issue #13)

**CSV, not Parquet, as the export format.**
Both satisfy the acceptance criterion. CSV was chosen because it is human-readable and
git-diffable (a reviewer can open it without tooling) and because the `.hyper` builder can read
it with plain `pandas.read_csv`, with no `pyarrow`/columnar dependency to install on a machine
that only needs to run this one script. The cost is a slightly larger file and looser type
information than Parquet carries natively — acceptable at this data volume (low thousands of
rows per table).

**The `.hyper` builder infers schema from the CSV instead of hardcoding Gold's columns.**
`adapters/tableau/hyper_extract_builder.py` has no knowledge of `la_code`,
`emissions_per_capita_t_co2e`, or any other specific Gold column — it maps whatever columns and
pandas dtypes it finds in each CSV to the closest Hyper `SqlType`. **Trade-off accepted**: an
unrecognised or mixed-type column silently falls back to text rather than failing loudly, which
would hide a genuine upstream type regression. The alternative — a fixed schema per Gold table,
validated explicitly — was rejected for v1 because it would require editing this adapter every
time a Gold column is added or renamed, coupling an infrastructure/adapter concern to a domain
schema that is still evolving. Revisiting this (an explicit schema contract, checked at export
time) is reasonable follow-up work once the Gold schema stabilises.

**Why this step runs locally, not inside Databricks.**
Databricks Free Edition has restricted outbound internet and no built-in way to produce a
`.hyper` file; `tableauhyperapi` also bundles its own database engine binary that has nothing to
do with Spark. Splitting the work — export Gold to CSV from Databricks, build the `.hyper` file
from those CSVs anywhere else — keeps the Databricks side simple (one `toPandas().to_csv()` per
table) and makes the Tableau-specific logic unit-testable with `pytest` and zero cluster
dependency (see `tests/test_hyper_extract_builder.py`, which opens the produced `.hyper` file
with the same engine Tableau Desktop uses and reads rows back, including a real null round-tripping
correctly as SQL `NULL`).

**Finding: Tableau Public refuses a locally-built `.hyper` file, so the dashboard connects to CSV instead.**
Opening `net_zero_fund_gold.hyper` in Tableau Public 2026.3 (the free edition available for this
assessment) fails with *"Este libro de trabajo no se puede abrir con Tableau Public. Actualice a
Tableau Professional para abrir este archivo"* — a licensing restriction of Tableau Public, not a
defect in the file: the same file opens and reads back correctly through the Hyper API itself
(`tests/test_hyper_extract_builder.py` proves this independently of any Tableau product). Opening
`gold_ghg_metrics.csv` directly in Tableau Public, by contrast, works cleanly (361 rows, 11 fields,
verified against the Data Source preview). Since the user story marks the `.hyper` build as
"optional but recommended" and the required criterion is that the *exported* file opens cleanly,
the dashboard work from Issue #14 onward connects Tableau to the exported CSVs directly. The
`.hyper` builder and its tests stay in the repo as working, verified infrastructure — the adapter
component of the user story is delivered and correct — but the CSV, not the `.hyper` file, is what
actually gets consumed by Tableau Public in this environment. Revisit this only if the project
moves to a full Tableau Desktop/Server license, where `.hyper` extracts are fully supported.
