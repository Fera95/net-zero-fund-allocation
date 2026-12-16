# Allocation Split — Option A: Match the Scoring Weights (40/30/30)

**Status: considered, not chosen.** The chosen allocation is the hybrid in Section 3 of
`docs/Written_Summary.md` (Climate 40% / Renewable 40% / Waste 20%). This document exists so that
option can be defended against the alternatives in a board presentation or interview, by showing
the road not taken was genuinely evaluated, not invented after the fact.

## What this option is

Set the £ split across the three programme lanes identically to the Priority Score's own lane
weights, decided back in Issue #11: **Climate 40% (£20M) · Renewable 30% (£15M) · Waste 30%
(£15M)**. The same three percentages that decide *who* gets prioritised would also decide *how the
money is split* between the lanes those priorities came from.

## Plan of action, had this been chosen

1. **No new computation needed.** `LANE_WEIGHTS` in `use_cases/compute_priority_index.py` is
   already `{climate: 0.40, renewable: 0.30, waste: 0.30}` — the £ split is a direct relabelling of
   a constant that already exists and is already unit-tested, not a new model.
2. **Within-lane distribution** would still use each authority's `climate_contribution` /
   `renewable_contribution` / `waste_contribution` columns (already exported in
   `gold_priority_index.csv`) to divide each lane's budget across the Top 20 shortlist
   proportionally — this mechanism doesn't change across any of the three options.
3. **Dashboard:** no changes required. The existing "Priority Score" legend and "Allocation Split
   by Lane" chart already visualise exactly this weighting, so the board-facing story and the
   board-facing numbers would be the same artifact, read two ways.
4. **Board narrative:** a single sentence covers it — "we fund in the same proportion we use to
   decide who needs funding." No second approval point is needed for a separate spending weight,
   since the board would already have signed off on the scoring weights as part of accepting the
   priority list itself.
5. **Governance going forward:** because the budget weight and the scoring weight are the same
   number, any future change to one is transparently a change to the other — there is only one
   policy knob to version-control and defend at next year's refresh, not two.

## Advantages

- **Maximum internal consistency.** One set of percentages drives both ranking and spend; there is
  no second number for a board member to reconcile against the first.
- **Fastest to communicate and audit.** A non-technical board member can verify the whole
  allocation logic in one sentence, which directly serves the brief's requirement that the
  recommendation be "explainable to a board that includes non-technical members."
- **Decided before the shortlist was known.** The 40/30/30 weighting was fixed in Issue #11, before
  the Top 20 list existed. Using it unchanged for spend as well means the allocation cannot be
  accused of being reverse-engineered to fit whichever authorities happened to top the list.

## Disadvantages

- **Ignores what the shortlist itself shows.** Summed across the actual Top 20, ~56% of the
  measured need is renewable-driven, ~30% climate, ~14% waste — Option A would under-fund the
  single largest real gap among the very areas just identified as highest-priority.
- **Looks like it isn't using the analysis.** The Fund's Director of Strategy explicitly asked for
  "an independent, data-driven view" — spending exactly at the a-priori scoring weights, after
  producing a shortlist that shows a different picture, can read as not following through on that
  evidence.
- **No adaptability signal.** If a future year's shortlist skews even further toward one lane,
  nothing about this option would prompt revisiting the spend split, since it is defined
  independently of whichever authorities are actually shortlisted that year.
