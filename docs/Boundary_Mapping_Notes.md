# Boundary & Naming Reconciliation (Silver)

## Summary

- **Renewable electricity**: scoped to latest year (2024/2025) only — the plan needs a snapshot metric, not a trend, so no historical boundary mapping was required.
- **Waste collection**: 287 of 321 authorities mapped to a GHG local-authority code (89%). 34 logged as genuinely out of scope, not dropped silently:
  - 21 upper-tier counties (Kent, Essex, Surrey, etc.) — cover multiple GHG LAs, no 1:1 code
  - 6 joint waste authorities (Greater Manchester WDA, London Waste Authorities, etc.)
  - 6 merged reporting pairs (e.g. "Cambridge City and South Cambs Councils")
  - 1 single LA absent from this GHG extract (Isles of Scilly)

## Root cause

Waste's 309 initial mismatches were ~90% a **naming convention** difference, not a boundary-change problem: Waste appends authority-type suffixes/prefixes (District/Borough/County Council, MBC, LB, "Royal Borough of") that GHG omits, plus 6 cases where GHG uses ONS's formal "X, City/County of" style.

GHG already reports on current (post-2023) boundaries: Cumberland Council, Somerset Council, North Yorkshire Council, and Westmorland and Furness Council all matched cleanly once naming was normalized — so the boundary reorganisation the brief warned about was a smaller risk in practice than the naming mismatch was.

## Code mismatches found

Barnsley and Sheffield carry different ONS codes between sources:
E08000016 -> E08000038 (Barnsley), E08000019 -> E08000039 (Sheffield).
Resolved with a manual `RENEWABLE_CODE_FIXES` lookup, applied at Gold-layer join time.
