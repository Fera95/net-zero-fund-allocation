# Local Net Zero Acceleration Fund — Project Pitch Overview

*A companion read to the slide deck. Same narrative, text form: Problem → Challenges → Action Plans Considered → The Solution → Alternative Planning → Conclusions. Not part of the formal JLL submission — this is the "sell it as a project" framing, for anyone reading the repo top to bottom or prepping to present it.*

---

## 1. The Problem

Where should the next £50 million go? A fictional UK **Local Net Zero Acceleration Fund** has to be split across **361 local authorities** and **three programme lanes** — Emissions Reduction, Renewable Deployment, Waste & Circular Economy — using only public DESNZ/Defra data, in **7 days**, with a recommendation a board can defend publicly.

There's no official formula for "net zero priority." DESNZ and Defra publish the raw data, not a ranking. Any credible answer has to be built, justified, and able to survive a hostile question in a public meeting — that's what makes this harder than a standard reporting task, and it's the lens every decision below was made through.

**What "done" meant:** a transparent, reproducible Top 10–20 shortlist; a £ allocation recommendation by lane (not per authority); a published, no-login dashboard; a 5-folder submission package; strict page limits; a 7-day deadline.

## 2. What Made It Hard

Four real problems changed the pipeline, not just the retrospective:

- **Names don't join, codes do.** Barnsley and Sheffield silently mismatched when joined by name. Fixed by joining on ONS GSS codes everywhere, standardising the 2023 unitary reorganisation along the way.
- **Tableau Public has no publish API.** The REST API documents Server/Cloud publishing, not Public — that step is manual by necessity, stated as such rather than implied to be scripted.
- **Databricks Free Edition quotas.** Restricted outbound internet and a daily compute quota — a direct reason the scoring logic is framework-free and unit-tested outside the cluster.
- **A ranking outlier that "looked fine."** Kingston upon Thames implied ~46 people per household — a source error. Traced, not trusted: rank moved from #3 to #105 once corrected.

## 3. Three Action Plans Considered (for the £ split)

Every option below was fully modelled and costed before a recommendation was made — each has its own write-up in `docs/`.

| Plan | Split (Climate / Renewable / Waste) | For | Against |
|---|---|---|---|
| **A — Match the Scoring Weights** | 40% / 30% / 30% | Fully consistent with how areas are scored — easiest to explain | Ignores what the shortlist actually needs — renewable gaps dominate the evidence |
| **B — Match the Shortlist Evidence** | ~30% / ~56% / ~14% | Purely data-driven — funds exactly where the Top 20's need is concentrated | Climate becomes under a third of a fund named for net zero — hard to defend publicly |
| **C — Hybrid** | 40% / 40% / 20% | Keeps Climate co-equal while responding to the renewable evidence | Introduces a judgement element not 100% derivable from the data alone |

## 4. The Solution

**Zoomed out (black box):** Inputs — DESNZ emissions & renewable-capacity data, Defra waste data, the brief's own constraints — go into the Priority Allocation Engine (Databricks + Tableau). Outputs — a Top-20 shortlist, a £ split recommendation, a public dashboard. A board doesn't need to know what a medallion architecture is to trust the recommendation; it needs to trust the inputs and verify the outputs.

**Zoomed in (the process):** Bronze (raw ingestion) → Silver (cleaned, ONS-coded) → **QC gate** (fail → back to Silver, never ships silently) → Gold (per-capita metrics + Priority Score) → **QC gate** (fail → pipeline stops, prior extract stays live) → Hyper extract → publish to Tableau Public. Built on Clean Architecture's Dependency Rule: `use_cases/compute_priority_index.py` never imports `pyspark` or `tableauhyperapi`, so the logic that decides who gets funded is unit-tested in about a second, with no cluster and no Tableau license.

**Methodology, on purpose:** Min-max normalisation (0–1 scale) over z-score, because a board reads "0.9" as "very high need" without needing standard deviations explained. Priority Score = 0.4 × Climate (60% level + 40% trend) + 0.3 × Renewable + 0.3 × Waste — equal-weight 33/33/33 was considered and rejected because it treats waste performance as equal to the fund's own stated purpose.

**The decision — Plan C, recommended:** Climate 40% / Renewable 40% / Waste 20% → **£20M / £20M / £10M**. This is the one decision in the whole project not attributed to AI assistance — the brief itself requires it to be a human judgement call. Plan A ignores where the need actually is; Plan B undersells the fund's own stated purpose; Plan C is the only one of the three defensible from both a climate-policy angle and a data-scrutiny angle at once.

**Findings that support it:**
- Lane contribution across the Top 20 shortlist: Climate 30% / Renewable 56% / Waste 14% — the shortlist is disproportionately renewable-gap driven, which is why Plan C lifts Renewable to 40%.
- 9 of the Top 20 authorities are outside England (Scottish, Welsh, Northern Irish) — the shortlist is geographically broad, not London-centric.
- Every headline number is reconciled against an independent published figure, not just internally consistent: GHG 2024 — 351.7 Mt CO2e vs 351.0 Mt DESNZ (0.2%); Renewable capacity 2024 — 61.8 GW vs 60.6 GW DESNZ (1.9%, explained by LA-attribution scope — large offshore wind isn't assigned to a single authority); Waste residual 2024/25 — 12.01 Mt vs 12.3 Mt Defra (2.4%).
- A real bug the QC gate caught: three grid-level accounting rows with a null authority code were inflating apparent duplicates in `gold_ghg_metrics` — fixed with a Gold-layer filter, a deliberate layer choice since Silver correctly preserves the original data grain.
- 32 automated tests, two tiers (`use_cases/` fast, framework-free; `adapters/` I/O), full suite in ~1 second.

## 5. Alternative Planning — If Another Plan Were Needed

Plans A and B are not discarded — they're costed and ready:

- **Plan A would make sense if** the board prioritises visible internal consistency over responsiveness to evidence ("the money should mirror the scoring, full stop"). **Execution cost: effectively zero** — the Gold layer already outputs per-lane weighted contributions; only the final £ multiplier changes, no pipeline rebuild.
- **Plan B would make sense if** the board wants a purely evidence-driven split with no judgement overlay. **Execution cost: effectively zero**, same mechanism — the real cost is communications, explaining why Climate drops below a third of a fund named for net zero.

Because the pipeline already computes lane-level contributions independently of which split is chosen, switching plans is a policy decision, not an engineering one.

## 6. Conclusions

- **361** authorities scored, reproducibly, in 7 days.
- **3** full action plans reasoned, costed and documented — one recommended, two kept ready.
- **32** automated tests guarding the logic that decides funding.

Evidence-based (every number reconciled against an independent source), judgement-aware (the one decision the brief asks a human to make, made and documented as such), and production-minded (tested, QC-gated, and built so switching plans or refreshing data doesn't mean rebuilding the pipeline).

**Honest gap:** if there were another month, the two things built next would be the automated annual refresh and a standalone data dictionary — both already designed, neither yet built. Said plainly, rather than letting the project look more finished than it is.

---

*See also: `Written_Summary.md` and `Senior_Addendum_Submission.md` for the full formal write-ups; `Allocation_Split_Option_A_*.md` / `Option_B_*.md` for the two £-split options not chosen; `Preparacion_Defensa_ES.md` for Q&A-style interview prep in Spanish.*
