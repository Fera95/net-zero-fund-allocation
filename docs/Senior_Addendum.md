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
