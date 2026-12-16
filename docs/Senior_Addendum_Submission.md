# Senior Addendum — Local Net Zero Acceleration Fund Allocation

**Candidate track:** Senior Specialist Analytics Developer. This addendum covers the four required
areas — solution architecture, QA & governance, methodology trade-offs, and coaching &
socialization — against the pipeline actually built, not a hypothetical one.

## 1. Solution Architecture

The pipeline follows **Clean Architecture's Dependency Rule**: the code that decides which local
authorities get funded and why never imports `pyspark` or `tableauhyperapi`. That logic lives in a
framework-free core (`use_cases/compute_priority_index.py`), with Databricks and Tableau pushed to
the outer edge as adapters (`adapters/databricks/`, `adapters/tableau/`). The payoff is concrete:
the entire prioritisation logic is unit-tested with plain `pytest` in about a second, with no
cluster and no Tableau license — which matters directly against Databricks Free Edition's daily
compute quota. The top-level package names are **Screaming Architecture** in practice too —
`use_cases`, `adapters` — naming the solution's layers rather than a generic `src/`.

**Three stages, one quality gate.** (1) **Databricks medallion**: Bronze lands each raw DESNZ/Defra
file as-is (schema-on-read, no transformation); Silver standardises geography onto ONS GSS codes
and conforms types; Gold derives per-capita/trend metrics and runs the priority index. A **QC
gate** sits before Gold is considered final — see Section 2 — and a failed check routes back to
Silver rather than shipping silently. (2) **Tableau**: `hyper_extract_builder.py` builds the data
extract only, schema-agnostic by design, from whatever Gold CSV it's pointed at; the dashboard's
sheets, filters and layout are hand-built in Tableau Desktop against that extract, and publishing
to Tableau Public is a manual Desktop action — Tableau's REST API documents Server/Cloud
publishing, not Public, so this step is stated here as manual rather than implied to be scripted.
(3) **Documentation**: the Written Summary and this addendum are drafted from the same Gold output
and the project's real commit/issue history.

**As-built note, stated plainly.** The architecture originally proposed a fuller split
(`domain/`, `ports/`, `reporting/` packages). The repo as built uses a flatter `use_cases/` +
`adapters/` split — the Dependency Rule is preserved (no framework import ever appears in
`use_cases/`), but the explicit `ports` abstraction layer and a dedicated `domain` entity module
were scoped out for a 6-day brief rather than treated as an oversight.

**Operationalising as an annual refresh** (not yet built, proposed here): a Databricks Workflow
triggered on each year's DESNZ/Defra release date, running Bronze → Silver → Gold → QC gate →
Hyper-extract rebuild in sequence, failing the job (not just logging a warning) if the QC gate
fails, and leaving the prior year's `.hyper` extract live until a new one passes. The dashboard
itself needs no change each year beyond re-pointing at the refreshed extract, since its worksheets
read Gold's column names, not a specific year's values.

## 2. QA & Governance

**Two-tier test suite, real not aspirational.** `tests/test_use_cases/` holds the scoring-logic
tests (`test_compute_priority_index.py`) — fast, deterministic, hand-built `pandas` fixtures, no
Databricks or network access required. `tests/test_adapters/` holds the adapter-boundary tests
(extract-building, Gold-CSV-join mapping, schema inference) — these also run under plain `pytest`
with sample data rather than a live cluster, because the adapters here are thin enough that their
correctness is almost entirely about column mapping and type inference, not business logic. All 32
tests across both folders pass in about a second — the concrete answer to "how would you test this
without a live Databricks cluster": nearly all of it, directly.

**Reconciliation is real, with a caught bug.** Issue #12's QC gate checked every Gold table against
an independent published headline figure:

| Source | Our total | Published figure | Diff |
|---|---|---|---|
| GHG 2024 | 351.7 Mt CO2e | 351.0 Mt CO2e (DESNZ) | 0.2% |
| Renewable capacity 2024 | 61.8 GW | 60.6 GW (DESNZ) | 1.9% (expected, see note below) |
| Waste residual 2024/25 | 12.01 Mt | 12.3 Mt (Defra) | 2.4% |

All within stated tolerance; the renewable gap is explained, not hand-waved — our sum is
LA-attributed capacity only, and some national capacity (large offshore wind) isn't assigned to a
single authority. The first QC run also **failed** two checks (apparent duplicate `la_code`s and
missing population) that traced to 3 grid-level accounting rows (`"Unallocated electricity NI"`
and similar) that had leaked into `gold_ghg_metrics` with a null authority code. Fixed with an
explicit `la_code IS NOT NULL` filter at the Gold layer — a deliberate layer choice, since Silver
was correct to preserve those rows at their original grain. This is the standard a junior's work,
AI-assisted or not, should be held to: a check that fails gets root-caused, not silenced.

**Data dictionary.** Not yet a standalone artifact; it is close to mechanically derivable from the
column names and docstrings already present in `adapters/*.py` and
`use_cases/compute_priority_index.py` — each exported column already has a one-line comment stating
its unit and derivation. Generating it is a half-day task, not a redesign.

**Version control.** One commit per GitHub issue throughout, each message naming the issue and the
specific decision made, not just the file changed (e.g. `fee3948`, "Join ONS centroids for the map
instead of Tableau's built-in geocoding (Issue #15)" — stating *why*, not only *what*).

**Signing off AI-assisted work.** This project's own two real near-misses set the standard: a
Tableau tooltip formula (`<SUMA(Valores de medidas)>`) that parsed without error but silently
failed to resolve, caught only by checking a live hover rather than the editor's static preview;
and the Kingston upon Thames ranking outlier, which needed tracing to its actual source column
(an implausible household count) rather than being accepted because the computed rank "looked
plausible." The rule for sign-off: verify AI-produced output against a live result, a test run, or
an independent number — never on the basis that it looks reasonable.

## 3. Methodology Trade-offs

**1. Normalisation — min-max, not z-score.** Every metric is scaled 0-1 across all 361
authorities. A board member reads a 0-1 score directly as "how extreme is this area, best to worst
in this dataset"; a z-score needs standard-deviation units explained first. **Trade-off accepted:**
min-max is sensitive to a single outlier authority compressing everyone else toward the low end —
accepted over the interpretability cost of z-scores, and mitigated in practice by the Kingston fix
above (an outlier caught and corrected rather than left to distort the scale).

**2. Lane weighting — 40/30/30, not equal.** Climate is weighted highest because emissions
reduction is the fund's stated purpose; renewable and waste are equal supporting levers. **The
rejected alternative, equal 33/33/33 weighting**, was considered and dropped because it would treat
waste-collection performance as equal in importance to the emissions reduction the fund is named
for, making "why did a 1-point emissions gap lose to a wider waste gap" a harder sentence to defend
to a non-technical board than a methodology that names its primary concern up front.

## 4. Coaching & Socialization

**What I would delegate to a junior analyst:** extending `use_cases/compute_priority_index.py`
(e.g. adding a fourth lane, or a new sub-weight) — the existing test suite gives immediate,
Databricks-free feedback, so this is safe work for someone without cluster or Tableau license
access yet.

**Checkpoints I would set:** after Bronze (row counts sane, nothing silently dropped — compare
against the three source files' own row counts); after Gold (QC gate green against the published
headline figures, Section 2's table); after the first Tableau worksheet (tooltip verified against a
**live hover**, not the calculated-field editor's static preview — the exact mistake this project
caught in itself).

**Common mistakes I'd watch for**, drawn from real ones this project hit, not generic advice:
trusting a tooltip's static preview over a live render; joining authorities by name instead of ONS
GSS code (the Barnsley/Sheffield mismatch this project hit in Issue #8); accepting a ranking
outlier without tracing it to its source column, the way Kingston upon Thames was.

**Coaching AI tool use specifically:** the same standard applied to this project's own AI-assisted
work applies to a junior's — require them to re-verify generated output against a live result or an
independent number before accepting it, and to be able to say which existing column, test, or
document a suggestion was grounded in, rather than accepting a plausible-looking answer unchecked.

**Socializing with leadership and local-authority stakeholders:** lead with the dashboard's
executive-summary view — the priority list and lane split — before any methodology detail, the same
"business answer first" principle the solution's own package naming follows. For local authorities
whose area ranks lower, the message is explicitly two-track: the reweighting and data-caveats panel
(Section 2 of the Written Summary) exist precisely so a low rank reads as "not the highest-evidenced
need this round," not "we don't think your area needs help."
