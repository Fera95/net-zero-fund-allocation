# Written Summary — Local Net Zero Acceleration Fund: Allocating the Next £50 Million

**Dashboard:** https://public.tableau.com/app/profile/jose.ferarios/viz/net_zero_fund_gold/FundAllocationDashboard

**Repository:** https://github.com/Fera95/net-zero-fund-allocation

---

## 1. Methodology

The pipeline follows a Bronze → Silver → Gold layering on Databricks, with scoring logic kept as
pure, unit-tested Python (`use_cases/compute_priority_index.py`) separate from the I/O adapters
that feed it (`adapters/databricks`, `adapters/tableau`), so the scoring formula can be reasoned
about and tested without a cluster.

**Sources.** All three required datasets were used: DESNZ UK local authority GHG emissions
(2005–2024), DESNZ renewable electricity by local authority (2014–2025), and Defra local authority
collected waste (2024/25, England only). Per-capita metrics use each release's own mid-year
population figure rather than a separately joined source. No optional extension dataset (e.g. ONS
deprivation) was added this round — noted as a limitation below, not a hidden gap.

**Geography.** All three sources are joined on ONS GSS local authority codes, not names, after
fixing a known Barnsley/Sheffield code mismatch and standardising the 2023 unitary reorganisation
(new authorities including Cumberland Council) and the Somerset Waste Partnership → Somerset
Council rename. Mapping decisions are recorded in `docs/Boundary_Mapping_Notes.md`.

**Priority Score.** Each of the 361 UK local authorities is scored 0–1 across three weighted
lanes: **Climate 40%** (60% current per-capita emissions level, 40% recent trend, 2019–2024),
**Renewable 30%** (inverted capacity-per-capita — lower existing capacity = more need), and
**Waste 30%** (residual kg per household, England only). Every metric is min-max normalised
rather than z-scored, so a board member can read a 0–1 score directly as "how extreme is this
area" without needing standard-deviation units — the trade-off accepted is sensitivity to single
outlier authorities. An equal 33/33/33 weighting was considered and rejected: it would treat waste
collection performance as equal to the emissions reduction the fund is named for.

**Waste's England-only scope** (77 of 361 authorities have no waste data) is handled by
redistributing its 30% weight proportionally across Climate and Renewable for those rows, rather
than imputing a score from data that was never collected — each row's actual weights are kept
alongside its score, so no ranking is a black box.

**One data-quality fix changed a rank materially.** Kingston upon Thames' waste release implies
~46 people per household (vs. 1.6–4.0 for every other England-only authority), almost certainly a
source error in its household count. Treated as missing data rather than guessed at, this moved
Kingston from rank #3 to rank #105 — documented in full in `docs/Senior_Addendum.md`.

## 2. Priority list rationale

The shortlist is the **top 20** authorities by Priority Score — the upper end of the brief's
10–20 range, chosen to give the board a genuinely actionable list rather than the narrowest
defensible cut. The list is geographically broad by construction, not by design: it includes
Scottish island and mainland authorities (Na h-Eileanan Siar, rank 1; Orkney Islands, rank 10),
Welsh authorities (Neath Port Talbot, rank 2), Northern Irish authorities (Mid Ulster, Fermanagh
and Omagh, Armagh City Banbridge and Craigavon, Newry Mourne and Down), and English authorities
spanning rural, urban and London boroughs (North Lincolnshire, High Peak, Newham, Barking and
Dagenham, City of London, Tower Hamlets, Leicester, Dartford, Westmorland and Furness, Ribble
Valley). Because non-English/non-waste-covered authorities have their missing lane's weight
redistributed rather than zeroed, the methodology does not structurally exclude them — nine of
the twenty highest-priority authorities are outside England.

**Which lane matters most, per area**, is read directly off the dashboard's "Top 20 Priority
Local Authorities" stacked bar and each authority's tooltip, which breaks the score into its
climate/renewable/waste contributions. Summed across the shortlist, those contributions are not
evenly split: **Renewable accounts for ~56% of the Top 20's total weighted need, Climate ~30%,
Waste ~14%** — the highest-priority areas are disproportionately driven by a renewable-deployment
gap, not by emissions level or trend alone.

## 3. Allocation split across programme lanes

**Recommended split: Climate 40% (£20M) · Renewable 40% (£20M) · Waste 20% (£10M).**

This is a deliberate blend, not a straight read-off of either the scoring weights or the
shortlist's raw contribution mix, and it is my own judgement call (see Section 6). Three options
were compared:

| Option | Climate / Renewable / Waste | Basis |
|---|---|---|
| A — match scoring weights | 40% / 30% / 30% (£20M/£15M/£15M) | Consistent story, but doesn't reflect what the shortlist actually needs |
| B — match shortlist evidence | ~30% / ~56% / ~14% (£15.1M/£27.9M/£6.9M) | Fully data-driven, but risks Climate reading as a minor share of a fund named for net zero |
| **C — chosen** | **40% / 40% / 20% (£20M/£20M/£10M)** | Keeps Climate as a co-equal headline priority, lifts Renewable well above its 30% scoring weight to respond to the evidence, reduces Waste's share to reflect both its smaller measured contribution and its England-only reach |

Options A and B were not just considered and dropped — each has a full plan of action, with
advantages and disadvantages, written up in case either is the better fit for the board's own
priorities: `docs/Allocation_Split_Option_A_Match_Scoring_Weights.md` and
`docs/Allocation_Split_Option_B_Match_Shortlist_Evidence.md`.

Within each lane, funds should flow to the Top 20 shortlist in proportion to each authority's
lane-specific contribution score (the same `climate_contribution` / `renewable_contribution` /
`waste_contribution` columns already computed for the dashboard) — a transparent, formulaic
mechanism rather than a second, separate allocation model.

## 4. Measuring success over three years

Because the pipeline is reproducible and re-runnable, success is measured by **re-running the same
Priority Score annually** against each year's new DESNZ/Defra releases and tracking three things
for the funded cohort specifically: (1) **outcome metrics** — per-capita emissions trend, renewable
capacity per capita, and residual waste per household, each benchmarked against the national
median, not just an absolute target; (2) **rank movement** — whether funded authorities fall out of
the bottom-priority tier over time; and (3) **interim process metrics**, since three years is short
for retrofit and renewable infrastructure to show up fully in emissions data — MW of renewable
capacity connected, homes retrofitted, and waste diversion-rate change are tracked as leading
indicators alongside the lagging emissions outcome.

## 5. Dashboard, data caveats and limitations

The dashboard (link above) has three linked views — a priority map, a Top 20 ranked/lane-split
chart, and a trend/comparison view — plus a "how to read this" panel covering scope and known
gaps: Waste is England-only and reweighted elsewhere; the renewable trend has partial pre-2020
coverage (28 of 361 authorities); the Kingston correction above; and the dashboard runs off a
static extract, not a live connection. The optional extension dataset was not added this round.
Full build and trade-off detail for every issue lives in `docs/Senior_Addendum.md`.

## 6. AI Tool Usage

AI assistance (Claude, via Claude Code — Anthropic's agentic CLI) was used throughout, pairing on
nearly every phase. Evidence trail: every GitHub issue (`github.com/Fera95/net-zero-fund-allocation/issues`)
closes with a Claude-generated summary comment, and every commit message documents what was built
and why for its issue; both are timestamped and publicly inspectable in place of a separate
exported transcript.

| Tool | Phase | What it was used for |
|---|---|---|
| Claude Code | Discovery | Profiled dataset grain/structure (GHG long-format, waste question-level, renewable per-technology) and flagged the name-vs-code join risk before any transform was written |
| Claude Code | Data prep (Databricks) | Wrote the Bronze ingestion job, the Silver geography-standardisation and dedup/join steps, and the Gold per-capita/trend metric derivations |
| Claude Code | Analysis | Implemented `compute_priority_index.py` to the weighting/normalisation methodology specified for it; investigated and proposed the fix for the Kingston upon Thames household-count outlier |
| Claude Code | Visualization | Built the Tableau extract/export adapters, the map/trend/priority-index worksheets, and the combined dashboard; debugged Spanish-locale Tableau calculated-field syntax (e.g. `SUMA` vs `SUM`, `Parámetros` vs `Parameters`) |
| Claude Code | Publishing | Drove the Tableau Public publish flow on Desktop up to sign-in, which was completed manually; generated the PDF fallback from the dashboard's embed URL |
| Claude Code | Writing | Drafted `docs/Senior_Addendum.md` issue-by-issue and this Written Summary from the repo's actual commit/issue history, not from memory |

**What changed or was rejected.** The equal 33/33/33 lane-weighting alternative was raised and
rejected in favour of the stated 40/30/30, specifically to keep emissions reduction as the fund's
visible primary purpose. For the £ split above, Claude computed and presented three
evidence-grounded options (A/B/C in Section 3); Option C was chosen and adjusted deliberately to
balance the fund's stated purpose against the shortlist's actual evidence, rather than taking
either the scoring-weight option or the purely data-driven option as given.

**What was deliberately not AI-assisted.** The prioritisation weights (40/30/30 and the climate
60/40 sub-split), the final area shortlist (top 20, and the decision to use the full 10–20 range's
upper bound), and the £ allocation split across lanes (40/40/20) are my own judgement calls. Claude
computed the supporting numbers and proposed options; the decisions themselves, and the reasoning
behind them, are mine to defend.
