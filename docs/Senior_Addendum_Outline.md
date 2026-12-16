# Senior Addendum — Outline (Issue #20)

Skeleton for Issue #21's full write-up (max 4 pages / 8 slides). Each section below names what it
will cover and exactly which existing artifact, doc, or repo evidence backs it, so Day 6 is
writing and trimming to the page budget, not re-deriving content from scratch.

## 1. Solution architecture

**Point to:** [Package Diagram — Solution Components](https://claude.ai/artifact/4zwWnYnRSkQvf3SE18Up1v)
and [Solution BPMN — Proposed Technical Architecture](https://claude.ai/artifact/UVDkjeLVmrLwSN34ntaM1x)
(both pre-dated any code, kept as reference per `Home.md`).

- Clean Architecture (Dependency Rule: business logic never imports `pyspark`/`tableauhyperapi`)
  + Screaming Architecture (folder names announce the fund, not the tools) — why both were chosen.
- Three swimlanes from the BPMN doc: **Databricks medallion** (Bronze raw landing → Silver
  clean/conform/geography-standardise → Gold derive metrics + priority index) **with a QC gate**
  before Gold is final → **Tableau** (Hyper Extract script builds the data extract only; dashboard
  layout and Tableau Public publish are manual Desktop steps — state this plainly, not as
  automated) → **Documentation/Packaging** (Senior-role branch adds this Addendum before the ZIP).
- **As-built note, stated honestly:** the Package Diagram proposed a fuller split
  (`domain/`, `ports/`, `reporting/`); the actual repo uses a flatter `use_cases/` + `adapters/`
  split. Worth one sentence on why (time-scoped for a 6-day brief) rather than leaving the gap
  unexplained if an interviewer compares the plan to the repo.
- **Gap to write fresh on Day 6 (not in either planning doc):** scheduling for an annual refresh —
  e.g. a Databricks Workflow/Job triggered on each year's DESNZ/Defra release, re-running
  Bronze→Silver→Gold→QC→Hyper-extract, with the dashboard re-pointed at the new extract.
- How the dashboard consumes the output: Gold CSVs → `hyper_extract_builder.py` → `.twb` built
  against that extract in Tableau Desktop → published to Tableau Public (already built end to end,
  describe as-is with a link to the live dashboard).

## 2. QA & governance

**Point to:** the "Testing Strategy & Why This Matters for the Senior Addendum" section of the
Package Diagram doc (linked above), and Issue #12's QC gate comment on GitHub.

- **Two-tier testing**, already real in this repo, not just planned: `tests/test_compute_priority_index.py`
  and the other `tests/test_*.py` files run in milliseconds under plain `pytest`, no Databricks
  cluster or Tableau license needed — the concrete answer to "how would you test this without a
  live cluster?"
- **Real reconciliation evidence (Issue #12):** Gold totals checked against independent published
  headline figures (GHG, renewable capacity, waste) within stated tolerances, plus null/duplicate/
  outlier checks — pull the actual results table from Issue #12's comment rather than describing
  this abstractly.
- **A check that failed, was traced, and fixed — not waved through:** 3 grid-accounting rows
  (`la_code = NULL` by source design) inflated what looked like duplicate-key failures; root-caused
  and fixed with a Gold-layer filter, re-run confirmed green. This is the concrete "how would you
  sign off a junior's work" example — require the same trace-to-root-cause standard, not "the
  numbers look about right."
- **Data dictionary:** not yet built — flag as a Day 6 task. Can be generated close to mechanically
  from the column names and docstrings already present in `adapters/*.py` and
  `use_cases/compute_priority_index.py`, rather than written from scratch.
- **Version control:** already demonstrated throughout, not just asserted — one commit per issue,
  descriptive messages tied to acceptance criteria, cite 2-3 real commit hashes as evidence.
- **Reviewing AI-assisted work before sign-off:** use this project's own real examples as the
  template — a Tableau tooltip formula that parsed without error but silently failed to resolve
  live (caught only by checking a real hover, not the static preview); a data-quality outlier
  (Kingston upon Thames) that needed tracing to its source column, not just accepting the computed
  rank. The sign-off standard: verify AI output against a live result or an independent number,
  never accept it on plausibility alone.

## 3. Methodology trade-offs (from Issue #11 — at least 2 required)

Already fully written in `docs/Senior_Addendum.md`; Day 6 work is selecting and trimming to the
page budget, not drafting new content.

1. **Normalisation: min-max vs. z-score** (lines 9-16) — min-max chosen for board readability
   ("how extreme is this area, 0 to 1"); trade-off accepted is outlier sensitivity.
2. **Lane weighting: 40/30/30 vs. equal 33/33/33** (lines 18-28) — named weights chosen to keep
   climate as the fund's stated primary purpose; equal weighting rejected as harder to defend
   ("why did a 1-point emissions gap lose to a wider waste gap").
3. *(Optional third, if space allows):* climate sub-weight, level 60% vs. trend 40% (lines 30-33).

## 4. Coaching & socialization

- **What to delegate:** a junior analyst can safely extend `use_cases/compute_priority_index.py`
  (e.g. add a fourth lane) and get immediate, cheap feedback from the existing test suite, with no
  Databricks or Tableau access needed to iterate on the core logic.
- **Checkpoints:** after Bronze (row counts sane, nothing silently dropped), after Gold (QC gate
  green against Issue #12's reconciliation table), after the first Tableau worksheet (tooltip
  verified live via hover, not just the editor's static preview).
- **Common mistakes to watch for — drawn from real ones hit this project, not generic advice:**
  trusting a calculated field's static preview over a live hover result; joining on authority name
  instead of ONS GSS code; accepting a ranking outlier (Kingston) without tracing it back to its
  source column.
- **Coaching AI tool use specifically:** require the same standard this project actually used —
  re-verify generated output against a live render, a test run, or an independent published number,
  never accept it on plausibility; ask the tool to point at which existing column/doc/function it's
  using rather than letting it invent one.
- **Socializing findings:** lead with the dashboard's executive-summary view (priority list +
  lane split) before any methodology detail, mirroring the BPMN doc's own "lead with the business
  answer" principle. Two-track message: the board gets outcomes and £; local-authority stakeholders
  whose area ranked lower get the reweighting/data-caveats explanation, so a low rank reads as "not
  funded this round by this evidence" rather than "we don't think you need help."
