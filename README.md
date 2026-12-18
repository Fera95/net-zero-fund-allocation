# Local Net Zero Acceleration Fund — Allocation Recommendation

Analytics Services Technical Assessment (Senior Specialist Analytics Developer) — a Databricks → Tableau pipeline recommending how to allocate a fictional **£50M UK Local Net Zero Acceleration Fund** across local authorities and three programme lanes (Emissions Reduction, Renewable Deployment, Waste & Circular Economy).

- **Dashboard:** https://public.tableau.com/app/profile/jose.ferarios
- **Project pitch (start here):** [`docs/Project_Pitch_Overview.md`](docs/Project_Pitch_Overview.md) — problem, challenges, the three £-split plans considered, the solution, and alternative planning, in one read
- **Full write-up:** [`docs/Written_Summary.md`](docs/Written_Summary.md) · [`docs/Senior_Addendum_Submission.md`](docs/Senior_Addendum_Submission.md)

## What this is

Given only public DESNZ/Defra data and a 7-day window, the brief asks for: a reproducible Priority Score across 361 UK local authorities, a 10–20 authority shortlist, a recommended £ split across the three lanes, and a published public dashboard — all defensible to a non-technical board.

## Architecture

A medallion pipeline on Databricks feeds a Tableau Public dashboard, built with Clean Architecture's Dependency Rule: business logic never imports the frameworks that run it.

```
Bronze (raw)  →  Silver (cleaned, ONS-coded)  →  Gold (metrics + Priority Score)  →  QC gate
                                                                                        │
                                                                                        ▼
                                                                         Tableau Hyper extract → Tableau Public
```

```
adapters/
  databricks/
    bronze_ingestion_job.py / .ipynb   # raw ingestion
    notebooks/                         # exported Silver + Gold notebooks (.ipynb)
  tableau/
    hyper_extract_builder.py           # builds the .hyper extract from Gold output
    export_priority_index.py           # Top-20 shortlist + Priority Score export
    export_priority_map.py             # per-authority map/tooltip export
    export_lane_trend.py               # lane-level trend/comparison export
use_cases/
  compute_priority_index.py            # the scoring logic — no pyspark, no tableauhyperapi
tests/
  test_use_cases/                      # fast, framework-free tests (~1s for the whole suite)
  test_adapters/                       # I/O-level tests against the adapters
docs/                                  # written deliverables (see below)
```

`use_cases/compute_priority_index.py` is the one file that decides who gets funded, and it is deliberately dependency-free: it never imports `pyspark` or `tableauhyperapi`, so it is unit-tested in under a second, with no cluster and no Tableau license required. Only the `adapters/` packages are allowed to import those libraries — that's the Dependency Rule in practice, not just in theory.

The repo's as-built structure (`use_cases/` + `adapters/`) is flatter than the fuller `domain/ports/reporting/` split originally planned — a deliberate scope cut for a 7-day brief, documented as such in the Senior Addendum rather than left to be discovered.

## Key decisions (short version — full rationale in `docs/`)

| Decision | Chosen | Rejected |
|---|---|---|
| Normalisation | Min-max (0–1) | Z-score |
| Priority weights | Climate 40% / Renewable 30% / Waste 30% | Equal 33/33/33 |
| Shortlist size | 20 (upper bound of the 10–20 range) | 10 |
| £ allocation split | 40% / 40% / 20% (£20M/£20M/£10M) | Match-weights (40/30/30); match-shortlist-evidence (~30/56/14) |

The £ allocation split is the one decision in this project that is explicitly **not** AI-assisted — it's the candidate's own judgement call, as the brief requires.

## Quality assurance

Every headline total is reconciled against an independent published figure (DESNZ/Defra), not just checked for internal consistency — see `docs/Senior_Addendum_Submission.md` for the full reconciliation table. A real data-quality bug (a ranking outlier caused by a bad household-count figure for Kingston upon Thames, and a null-`la_code` issue inflating duplicate counts in `gold_ghg_metrics`) was caught by the QC gate, root-caused, and fixed — not silently patched over.

```bash
pip install -r requirements.txt
pytest tests/ -q   # 32 tests, ~1 second
```

## Documentation (`docs/`)

| File | What it is |
|---|---|
| `Project_Pitch_Overview.md` | Problem → Challenges → Action Plans → Solution → Alternative Planning → Conclusions, in one read (companion to the slide deck) |
| `Written_Summary.md` | Methodology, shortlist rationale, £-split options, AI tool usage |
| `Senior_Addendum_Submission.md` | Architecture, QA/governance, methodology trade-offs, coaching notes |
| `Allocation_Split_Option_A_*.md` / `Option_B_*.md` | Full write-ups for the two £-split options not chosen |
| `Data_Source_References.md` | Source data provenance |
| `Boundary_Mapping_Notes.md` | ONS geography / local-authority boundary handling |
| `AI_Usage_Evidence.md` | Evidence index for the AI-usage disclosure |
| `Final_Review_Checklist.md` | Re-verification against the assessment's own deliverables checklist |
| `Preparacion_Defensa_ES.md` | Personal Q&A / interview-prep notes (Spanish) — not part of the formal submission |

## AI tool usage

Used throughout for code generation, debugging, and drafting documentation from verified real data — disclosed in full in `docs/Written_Summary.md`. The priority weights, the final shortlist, and the £ allocation split are explicitly the candidate's own judgement calls, not AI-suggested.
