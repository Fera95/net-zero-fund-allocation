# Allocation Split — Option B: Match the Shortlist's Own Evidence (~30/56/14)

**Status: considered, not chosen.** The chosen allocation is the hybrid in Section 3 of
`docs/Written_Summary.md` (Climate 40% / Renewable 40% / Waste 20%). This document exists so that
option can be defended against the alternatives in a board presentation or interview, by showing
the road not taken was genuinely evaluated, not invented after the fact.

## What this option is

Set the £ split across the three programme lanes to exactly match where the Top 20 shortlist's own
measured need actually lies, rather than the a-priori scoring weights: **Climate ~30% (£15.1M) ·
Renewable ~56% (£27.9M) · Waste ~14% (£6.9M)**. These percentages come from summing
`climate_contribution`, `renewable_contribution` and `waste_contribution` across the 20 shortlisted
authorities in `gold_priority_index.csv` and normalising to 100% — not a separate model, a direct
read of the numbers already produced for the dashboard.

## Plan of action, had this been chosen

1. **Compute once, from existing output.** The three lane-contribution sums are already available
   per authority in `gold_priority_index.csv`; summing them for the Top 20 and dividing by the
   grand total is a single aggregation, with no new scoring logic to write or test.
2. **Round for board communication**, e.g. Climate 30% / £15M, Renewable 56% / £28M, Waste 14% /
   £7M — close enough to the exact figures to be defensible, round enough to present cleanly.
3. **Re-derive it every year**, not treat it as a fixed policy. Because this split is a direct
   function of whichever 20 authorities are shortlisted that year, it would need recomputing at
   each annual refresh alongside the priority index itself, and the Written Summary / board deck
   would need to show the new figures each time, not carry forward last year's.
4. **Add one supplementary dashboard element**: a short annotation or tooltip making explicit that
   this year's £ split is evidence-derived from the shortlist and is expected to differ from the
   40/30/30 scoring weights, so a board member comparing the two numbers doesn't read the
   difference as an inconsistency or an error.
5. **Written Summary would need one extra paragraph** explicitly separating two questions that
   Option A collapses into one: "how do we decide *who* needs help" (the scoring weights) versus
   "once we know who needs help, *where* does their need actually lie" (the spend split) — a more
   sophisticated argument that has to be made explicitly for a board with non-technical members.

## Advantages

- **Most directly evidence-based.** Every pound is traceable, step by step, to the same numbers
  already used to build the dashboard — the strongest possible answer to "show your working" from
  a technically literate board member or auditor.
- **Adapts automatically.** If a future year's shortlist skews differently — say waste issues
  become more prevalent among newly-shortlisted authorities — the spend split shifts with it
  without any separate policy decision being required.
- **Avoids any appearance of "window dressing."** The money goes exactly where the analysis says
  the gap is, with no discretionary adjustment layered on top.

## Disadvantages

- **Communication risk with the fund's own name.** A "Net Zero Acceleration Fund" putting only
  ~30% of its money toward emissions reduction is a harder sentence to say to a board — even when
  it is correct, it invites a "why are we barely funding the thing we're named for" question that
  Option A and the chosen hybrid both avoid.
- **Decouples ranking from spending entirely.** Internally consistent on inspection, but looks
  inconsistent at a glance: the 40/30/30 used to decide the priority list and the ~30/56/14 used to
  spend the money are two different numbers for the same three lanes, which needs active
  explaining rather than being self-evident.
- **Less stable for multi-year budget planning.** Because the split is a mechanical function of
  whichever authorities happen to be shortlisted, it isn't a fixed "policy" the Fund could quote to
  a renewable-deployment contractor as a multi-year commitment without re-deriving it annually.
