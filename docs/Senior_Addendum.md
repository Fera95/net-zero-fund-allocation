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

## Data-quality correction: Kingston upon Thames's waste figure, and its effect on Issue #14's reported ranking (Issue #15)

**What was found.**
While building the Issue #15 map export's unit-labelled tooltip data, `residual_kg_per_household_england_only` for Kingston upon Thames (`E09000021`) was 8,185.1 kg — against a dataset mean of 592.4 and a next-highest value of 1,050.8 (Newham). Tracing it back: `gold_waste_metrics.csv` gives Kingston a `number_of_households` of 3,723 against a `population_thousands` of 172.7, i.e. ~46.4 people per household. Every other England-only authority (283 rows) falls between 1.6 and 4.0 people per household, median 2.76. This is a single, isolated, implausible value — almost certainly an error in the source household count (e.g. a dropped digit; a population of 172,700 at the UK's ~2.3-person average household size implies roughly 70-75k households, not 3,723), not a genuine extreme.

**Why this isn't just a tooltip cosmetics issue.**
`residual_kg_per_household_england_only` feeds the waste lane directly (`use_cases/compute_priority_index.py`). With the bad figure, Kingston's `waste_score` normalises to 1.000 (the dataset maximum), giving `priority_score = 0.663530` and **rank #3** — the exact ranking already reported as a deliverable in Issue #14. Left uncorrected, it would also have surfaced as a glaringly implausible 8,185.1 kg/household figure on the Issue #15 map's tooltip, next to neighbouring authorities in the hundreds.

**Correction applied, and the alternative rejected.**
`residual_kg_per_household_england_only` is nulled for Kingston specifically (`adapters/tableau/export_priority_index.py::WASTE_DATA_QUALITY_NULLS`), which triggers the same climate/renewable reweighting `compute_priority_index` already applies to the 77 non-English authorities with no waste data at all — rather than guessing a corrected household count we have no source for, or leaving the figure as-is with a caveat. **Rejected**: leaving it as-is and documenting it as a known caveat was considered, but a board-facing ranking and map should not knowingly carry a number known to be wrong when the honest alternative (treat as missing, like every other gap in this same column) was already a precedent set by this pipeline. `recycling_rate_pct_england_only` — Kingston's other waste-derived tooltip field — is **not** touched by this override: it's derived from recycling vs. residual tonnage, not household count, and has no known defect.

**Effect on Kingston's reported result**: `priority_score` 0.663530 → 0.519329, **rank #3 → #105**. The fix is applied at the adapter boundary (not by editing the Gold CSV), since the Gold export is treated as an immutable external source this pipeline doesn't own.

## Map view: Tableau Public's built-in geocoding covers only 44% of current UK local authorities (Issue #15)

**Live-tested, not assumed.** Before building the map sheet, `La Name` was assigned the
"Provincia/Municipio/Condado" (County) Geographic Role in the real Tableau Public 2026.3
workbook, with "País/Región" fixed to Reino Unido, and Tableau's own "Editar
ubicaciones" dialog was opened to read the match count directly. Result: 201 of 361
authorities (56%) came back "No reconocido" -- only 160 (44%) matched Tableau Public's
free built-in place database. This lines up with the reorganisation risk flagged in
`Boundary_Mapping_Notes.md`: the May-2023 unitary authorities (Cumberland, Westmorland
and Furness, North Yorkshire, Somerset) and Scottish/Northern Irish naming conventions
are exactly the kind of geography Tableau's consumer-grade geocoder tends to miss.

**Rejected: a filled/symbol map built on Tableau's own geocoding.** 56% of UK local
authorities missing from a map whose entire point is "regional patterns visible at a
glance" (US-15) would be a worse deliverable than no map at all, and manually resolving
201 "No reconocido" rows one by one in the Edit Locations dialog has no reproducible
record of what was matched to what -- the opposite of this project's standard for
traceable, re-runnable transformations.

**Chosen: join exact lat/long from ONS's own published centroid lookup, by la_code.**
`adapters/tableau/reference_data/lad23_centroids.csv` is ONS's Local Authority District
(May 2023) Boundaries UK BUC dataset (see `Data_Source_References.md`), keyed on the
same GSS `la_code` already used throughout this pipeline -- not on name matching, so
boundary-reorg naming differences can't cause a miss. Joined in
`adapters/tableau/export_priority_map.py::build_priority_map_output`. One further
mismatch surfaced here: Barnsley/Sheffield's ONS centroid codes (`E08000016`/
`E08000019`) differ from the codes our Gold sources already standardised on
(`E08000038`/`E08000039`, from the Issue #8 fix) -- handled with
`CENTROID_CODE_FIXES`, the same pattern as that earlier fix, rather than re-deriving it.
**Result: 0 of 361 authorities missing lat/long** (verified by the export script's own
output, not assumed) -- every authority plots, full stop. The map in Tableau is built
as a symbol map (one point per authority, sized/coloured by `priority_score`) rather
than a filled/polygon map, since only coordinates -- not boundary geometry -- were
pulled in; a filled map would additionally need the full polygon boundaries, which
wasn't necessary to satisfy US-15's criteria (shading/sizing by score, colour-blind-safe
palette, labelled units in every tooltip).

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

## Map sheet build: symbol encoding and tooltip (Issue #15)

With the centroid join in place (previous section), the "Priority Map" worksheet was built in
the real Tableau Public workbook as follows, each choice tied back to a specific US-15 acceptance
criterion:

**Mark type: filled circle, not the default "Automatic" shape.** `long`/`lat` on
Columnas/Filas (as the continuous, non-aggregated-in-practice measures they are — one row per
authority means `SUM` and the raw value coincide) with `La Name` on Detalle breaks the view into
one mark per authority (361 marks, confirmed via the status bar), rendering recognisably as the
shape of Great Britain against the base map. The mark type was set explicitly to Círculo so every
authority renders identically regardless of how Tableau's "Automatic" heuristic might otherwise
guess.

**Colour-blind-safe palette, chosen explicitly, not left on default.** `priority_score` on the
Color shelf, with the palette changed from Tableau's default single-hue "Automático" to
**Naranja-azul divergente** (Orange-Blue Diverging) — a ColorBrewer-derived, colour-blind-safe
diverging palette — via Marcas → Color → Editar colores. "Inverso" was checked so the mapping
reads intuitively for this audience (high `priority_score` / most funding need → red/hot; low
need → blue/cool), rather than the library default direction. This directly satisfies US-15's
"colour-blind-safe palette used" criterion as an explicit, visible choice rather than an
accidental default.

**Dual encoding: size as well as colour.** `priority_score` was also dragged onto the Tamaño
shelf, so the highest-need authorities are both the reddest *and* the largest marks — redundant
encoding that keeps the map legible for anyone who can't distinguish the colour ramp, and
satisfies the "shaded **or** sized" criterion with both rather than a single channel.

**Tooltip: every field, every unit, explicitly authored — not Tableau's auto-generated default.**
All nine remaining fields (`la_code`, `emissions_kt_co2e_2024`, `emissions_per_capita_t_co2e`,
`pct_change_2019_2024`, `renewable_capacity_mw_per_capita`, `recycling_rate_pct_england_only`,
`residual_kg_per_household_england_only`, `priority_score`, `rank`) were added to the Detalle
shelf so they're addressable in the tooltip, then the tooltip text itself was rewritten from
Tableau's auto-generated field-name dump into a labelled, grouped layout with the unit named next
to every number: `kt CO2e`, `t CO2e/capita`, `%`, `MW/capita`, `kg/household`. Fields are grouped
by the same climate/renewable/waste lanes (with their weights, 40/30/30) used in
`compute_priority_index`, plus `la_code` alongside the authority name and `rank` alongside
`priority_score`, so a reviewer can see at a glance both *how much* an authority needs funding and
*why* — directly satisfying US-15's "units labelled (kt CO2e, %, etc.) in every tooltip"
criterion. Verified live against a real mark (Peterborough, E06000031: priority score 0.5641,
rank 37 of 361, emissions 1,077 kt CO2e, 4.81 t CO2e/capita, -13.7% change, 0.00050 MW/capita
renewable capacity, 41.30% recycling rate, 775.1 kg/household residual waste) before saving.

The worksheet was renamed from the default "Hoja 2" to **"Priority Map"** and the workbook saved
locally (File → Guardar — the plain local save, not "Guardar en Tableau Public...", which would
prompt a cloud sign-in this environment doesn't need).

## Trend/comparison view: data architecture, scope, and a bounded renewable-lane gap (Issue #16)

**Why a new export, not a second pass through `gold_ghg_metrics.csv`.** US-16 asks "is this
getting better or worse" — a *time-series* question — but every existing `gold_*.csv` carries a
*snapshot* grain (one row per authority, for whichever single year a metric is computed against).
`gold_ghg_metrics.csv` specifically only has three years baked in as separate columns
(`emissions_kt_co2e_2005`, `_2019`, `_2024`), confirmed by reading it directly: not a trend line,
three points. Rather than force a second, awkward pass through a table that was never shaped for
this, `adapters/tableau/export_lane_trend.py` aggregates directly from the same raw DESNZ
emissions and renewable-electricity national-statistics releases that `bronze_ingestion_job.py`
already loads into this project's Bronze layer. This repo has no committed Silver/Gold *trend*
job to extend — only Bronze ingestion — and there is no live Databricks cluster in this
environment to build and verify one against, so the new adapter is framed explicitly (in its own
module docstring) as the tested, run-against-real-data equivalent of that notional Gold job,
consistent with the trade-off already made for the `.hyper`/CSV limitation and the
Barnsley/Sheffield fix below.

**Two programme lanes, not three.** US-16's own wording — "trend line(s) 2005–2024 for *at least*
emissions" — anticipates partial coverage beyond the mandatory lane. Two lanes were built:
**Climate** (emissions, the full 2005–2024 window, by LA GHG Sector) and **Renewable** (capacity,
2014–2025, by technology). **Waste was deliberately excluded**: the only waste dataset available
(`Waste+Collection+data+England+2024-25.csv`) is a single year, England-only — there is no second
point to draw a line through, and fabricating one would be worse than the gap itself. This is a
data-availability limit, stated plainly rather than papered over.

**The emissions lane has no boundary-continuity problem — verified, not assumed.** Local
authority boundaries changed materially over 2005–2024 (the May-2023 unitary reorganisation of
Cumbria, North Yorkshire, and Somerset chief among them — see `Boundary_Mapping_Notes.md`). Before
building anything, the raw GHG release was checked directly: every one of 2005–2024's 20 years
carries exactly 361 distinct local authority codes, the *current* post-reorg set — `Cumberland`
and `Westmorland and Furness` appear as far back as 2005, while predecessor names (`Cumbria`,
`Allerdale`, `Carlisle`, `Craven`) do not appear at all. DESNZ retrospectively restates this
release onto the current boundary for its entire historical window, so the mandatory Climate lane
needed no remapping.

**The renewable lane does have one — bounded, quantified, and documented rather than hidden.**
The renewable-electricity release reports each year's *actual* contemporary authority structure,
so pre-reorg years show predecessor authorities instead of today's names. Of the 361 current
authorities, **336 have full 12-year (2014–2025) renewable coverage** and **28 have partial
coverage** (0 have none), broken down by cause:

- 4 are the May-2023 unitary group — `Cumberland`, `Westmorland and Furness`, `North Yorkshire`,
  `Somerset` — covering 2020–2025 (6 years).
- 5 are the 2019 unitary group — `Bournemouth, Christchurch and Poole`, `Dorset`,
  `Buckinghamshire`, `East Suffolk`, `West Suffolk` — covering 2016–2025 (10 years).
- All 11 Northern Ireland councils and 4 Scottish councils (`Fife`, `Perth and Kinross`,
  `Glasgow City`, `North Lanarkshire`) cover 2019–2025 (7 years) — not a boundary reorganisation,
  but a DESNZ reporting/data-availability gap specific to those nations in the earlier years of
  this release.
- 4 further England authorities (`Northumberland`, `North Northamptonshire`,
  `West Northamptonshire`, `Gateshead`) also cover only 2019–2025 (7 years), with no boundary
  reorganisation to explain it — the same kind of plain reporting gap.

Predecessor-authority rows (e.g. `Allerdale`) are kept under their own legacy `la_code`/`la_name`
rather than silently remapped or dropped, so no data is lost — but the Renewable line for these 28
current authorities will show a gap before their first available year, against a clean,
continuous line for the other 333.

**Barnsley/Sheffield — the same Issue #8 fix, reused rather than re-derived.** The renewable
workbook uses the standard ONS codes (`E08000016`/`E08000019`) for Barnsley/Sheffield, while this
project's Gold sources standardised on `E08000038`/`E08000039` (see `export_priority_map.py`'s
`CENTROID_CODE_FIXES`). Confirmed directly: before the fix, those two authorities had zero
renewable-lane rows under their current code; `RENEWABLE_CODE_FIXES` in `export_lane_trend.py`
resolves it, verified by re-running the adapter against real data (zero authorities missing,
down from two) and by a dedicated unit test.

**A unified long-format schema, so one filter and one parameter drive both lanes.**
`gold_lane_trend.csv` (113,032 rows) shares a single `sector` column across both lanes
(LA GHG Sector for Climate, technology for Renewable — these are unrelated category sets that
happen to share one column so Tableau needs only one filter pill), and a single, consistently
computed per-capita basis: population is always sourced from the Climate lane's own
`population_thousands` and joined onto Renewable rows by `(la_code, calendar_year)`, rather than
mixing a per-person basis (Climate) with the renewable release's own per-household basis.
Renewable rows for year 2025 (outside Climate's 2005–2024 coverage) or for pre-reorg predecessor
`la_code`s get a deliberately null population and `metric_per_capita` — left null, not estimated.

**Worksheet build ("Trend and Comparison"), on real Tableau Public data.** `gold_lane_trend.csv`
was added as a new data source, and the Climate/Renewable unit mismatch (kt CO2e vs. MW) was
caught immediately on first build — `Calendar Year` on Columnas and `SUM([Selected Authority
Value])` on Filas, with no Programme Lane filter, summed CO2e and MW together into a single
meaningless number that fell off a cliff in year 2025 (where only Renewable data exists). A
`Programme Lane` quick filter, defaulted to **Climate** alone (satisfying the "at least emissions"
criterion directly), fixed this. Two calculated fields drive the comparison itself, both plain
aggregate expressions — no LOD calculations, so every result is already correct under whichever
Region/Sector/Programme Lane filters are active, with no "add to context" workaround needed:

- `Selected Authority` = `IF [La Name] = [Selected Authority] THEN [Metric Value] END` (the
  `[Selected Authority]` parameter, a string parameter pre-populated with all 361 authority
  names, default `Birmingham`), summed per year.
- `National Average Metric` = `SUM([Metric Value]) / COUNTD([La Code])` — the mean per authority
  across whatever's currently in view, so it automatically re-weights correctly if Region or
  Sector is filtered down to a subset, with no separate calculation needed per filter state.

Both were merged onto one shared axis (dragging `National Average Metric` onto the existing
`Selected Authority` axis, which Tableau combines into a `Valores de medidas`/`Nombres de medidas`
pair) — satisfying "compare a selected area against peers or the national average" as two
colour-coded lines on one chart rather than a separate reference line disconnected from the
comparison it's meant to support. `Region` and `Sector` were added as quick filters alongside
`Programme Lane`, covering the issue's third criterion ("filter/drill-down by region, sector, and
programme lane") directly. The shared Y axis was retitled to spell out that its unit depends on
the Programme Lane filter (`kt CO2e` for Climate, `MW` for Renewable), since one axis now serves
two differently-united lanes. The workbook was saved locally the same way as Issue #15's map
sheet — via "Guardar como..." to the existing local `.twb` path, not the plain "Guardar", which in
this Tableau Public build prompts for a cloud sign-in even for a file that was opened from local
disk.

## Dashboard assembly: retrofitting tooltip consistency, and what the caveats panel does (and
doesn't) cover (Issue #17)

**Tooltip audit surfaced one sheet built before the project's labelling convention existed, and
one Spanish-locale gotcha fixed twice.** Issue #17's "tooltips, labels, and formatting consistent
across every view" criterion was treated as a genuine audit, not a box to tick. "Priority and Lane
Split" (built in Issue #14, before Issue #15 established the fully-labelled, unit-aware tooltip
convention used on the map) still shipped Tableau's bare default tooltip — unlabelled field names
and a raw, unformatted number for the stacked measure. `La Code`, `Priority Score`, and `Rank`
were added to the Detail shelf to make them addressable, and the tooltip was rewritten to match
the map's convention (name, code, score, rank, then the hovered lane's labelled contribution).
Two distinct locale issues surfaced while doing this, both confirmed via the tooltip editor's own
live preview rather than assumed: aggregate function names inside `<FieldName>` bracket syntax
must match the UI's display language (`<SUMA(...)>`, not `<SUM(...)>`, since this Tableau
install's UI is in Spanish) for ordinary scalar fields — but the generated `Valores de medidas`
(Measure Values) pseudo-field must *not* be wrapped in an aggregation function at all:
`<Valores de medidas>` alone, since it is already a per-mark aggregate. `<SUMA(Valores de
medidas)>` parses without error but silently fails to resolve, in both the static preview and a
live on-sheet hover — a trap that would be easy to ship unnoticed without checking the live
tooltip, not just the dialog's preview. The "Trend and Comparison" sheet's tooltip was similarly
upgraded from Tableau's bare default (unlabelled year/value pairs) to a version that names which
series is which (`"Selected Authority" = <Parámetros.Selected Authority>` — again needing the
Spanish parameter-namespace keyword, not the English `Parameters.`) and states the unit ambiguity
inherent in a shared axis (`kt CO2e for Climate · MW for Renewable — see Programme Lane filter`)
rather than leaving a viewer to guess which unit a given line is in.

**Layout: a 2x2-ish tile, not three stacked views.** The three sheets were assembled as a tiled
grid — map and bar chart side by side on top, trend chart spanning the full height of the left
column underneath the map, legends/filters/parameter control in a right-hand column — rather than
one long vertical scroll, so a board member sees priority ranking (the bar chart), geographic
distribution (the map), and historical trend in one screen without scrolling, directly serving the
issue's "trust the numbers without reading the Written Summary first" framing. `Sector` and
`Region` quick filters (present on the standalone "Trend and Comparison" worksheet) were
deliberately removed from the dashboard instance only, not from the underlying worksheet, since
they add analyst-level drill-down depth that isn't needed for a board member's first read;
`Programme Lane` (Climate vs. Renewable) and the `Selected Authority` parameter were kept, since
switching the compared authority and lane is central to what the trend chart is for.

**The caveats panel states scope and known gaps; it does not restate the Written Summary's
reasoning.** The "how to read this / data caveats" text panel is deliberately short, sized to fit
the dashboard's remaining vertical space rather than claiming a full-width banner, trading
completeness for something a board member will actually read before the charts. It covers:
Priority Score's three-lane composition and weights (Climate 40%, Renewable 30%, Waste — England
only — 30%); the map's centroid-based plotting, not administrative boundaries (Issue #15); the
renewable-lane trend's partial pre-2020 source coverage, 28 of 361 authorities (Issue #16); the
already-corrected Kingston upon Thames emissions figure (Issue #14/#15); and that the dashboard
runs off a static CSV/.hyper extract rather than a live connection (Issue #13). It intentionally
does not re-explain *why* each trade-off was made — that is what this Addendum and the Written
Summary are for — only *that* each one exists, so a reader knows where to look twice before
trusting a specific number.

**Save.** As with Issues #15 and #16, the workbook was saved locally via "Guardar como..." to the
existing local `.twb` path, not the plain "Guardar", which in this Tableau Public build prompts
for a cloud sign-in this environment doesn't need.

## Publishing to Tableau Public, and getting a usable PDF fallback (Issue #18)

**Publishing itself is a single manual step**, as the issue's acceptance criteria anticipated:
Archivo -> "Guardar en Tableau Public..." opens an embedded Tableau Public sign-in dialog, then
uploads the workbook straight from the Desktop application. The published workbook,
`net_zero_fund_gold`, is live at
https://public.tableau.com/app/profile/jose.ferarios/viz/net_zero_fund_gold/FundAllocationDashboard

**The sign-in step was deliberately left to a human.** Entering an account password through
automated desktop control is a hard constraint on this workflow, not a preference, so the publish
flow was driven up to the point the sign-in dialog appeared and then handed off entirely. The
dialog closed once on its own before any credentials were entered (most likely an embedded-webview
timeout, not anything related to the credentials themselves) and was reopened from the same File
menu item with no further issues once sign-in was retried.

**Verifying the "opens in a private/incognito browser window" criterion used a second, independent
browser session rather than literally opening an InPrivate window**, since what the criterion is
actually checking is that a cold session with no prior Tableau Public login can load the link
successfully. That second session loaded the dashboard with its title, all three worksheets,
filters, and legends intact on the first attempt, which is the behaviour the criterion exists to
confirm.

**Tableau Public has no File -> Print or File -> Export-to-PDF option at all**, confirmed by
reading the full File menu listing and by Ctrl+P producing no dialog inside the application. This
is a real limitation of the free Tableau Public edition, not an oversight, so the required PDF
fallback had to be generated from the published web page instead, via a browser's own
print-to-PDF, rather than from Tableau itself.

**The first PDF attempt, printed from the public profile page
(`.../app/profile/<user>/viz/<workbook>/<view>`), came out unusable**: that page embeds the
dashboard in a narrow column next to a "Explorar visualizaciones" recommendations sidebar, so the
print output split the dashboard across three portrait pages with the Top-20 chart cut off
mid-column. Switching to Tableau Public's dedicated embed URL
(`.../views/<workbook>/<view>?:showVizHome=no&:embed=true`), which renders only the dashboard with
none of the surrounding profile-page chrome, and printing that in landscape with "fit to page"
produced a single clean page with the map, the Top-20 chart, the trend chart, every filter and
legend, and the caveats panel all visible.

**The caveats panel's text is very slightly clipped at the bottom in the PDF** compared with the
live interactive view — a browser print-rendering difference in how the fixed-size floating text
object's font metrics get measured, not a change to the panel's actual content. The live published
link is the primary deliverable and shows the caveats panel in full; the PDF is the required
fallback, not the canonical view, so this was accepted rather than chased further.

**Submission folder structure.** `/01_Dashboard` did not exist yet, so it was created fresh on the
Desktop (`Submission/01_Dashboard`) to hold the PDF fallback (`Fund_Allocation_Dashboard.pdf`),
ahead of the remaining `02`-`05` folders that later issues will populate.
