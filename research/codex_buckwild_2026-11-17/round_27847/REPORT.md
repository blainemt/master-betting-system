# Round 27847 — soccer total-goal residual distribution

## Head-coach review

R27846's joint-probability candidate did not clear its Holm-adjusted gate, and its exposed data had no executable prices. The wider sequence of unpriced historical comparisons has not proved a parlay edge; weak baselines and repeatedly exposed samples make apparent gains easy to overstate. Individual substantive critiques of every earlier round remain unfinished. Six future drills and the single selected equation are in the [preregistration](PREREG.md).

## Result: no improvement established

An empirical residual CDF was compared with a normal residual distribution for the probability of at least three total goals. Both use the same pre-match anchor and strictly earlier-date residuals. The sample contains **740 EPL matches**, 365 in 2023–24 and 375 in 2024–25; 2022–23 supplies initialization. Earlier matches in the evaluation seasons update subsequent forecasts. The fixed equation is out of fit in time, but the historical seasons had already been examined, so this is **not blind or prospective validation**.

| Metric | Normal baseline | Empirical candidate | Candidate − baseline | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.242492 | 0.241970 | −0.000523 | [−0.002828, +0.001800] | 0.9294 |
| Log loss | 0.679950 | 0.678051 | −0.001899 | [−0.006896, +0.003136] | 0.9294 |

Lower is better; neither comparison meets the preregistered improvement criterion. The baseline averaged **64.43%**, the candidate **61.22%**, versus **60.81%** observed. The candidate's selected 70–90% band contained 129 matches, with mean forecast **74.35%** and **64.34%** hits; this descriptive, selected subgroup is not an independently validated haircut. The normal distribution is a simple comparator, the anchor ignores lineups and opponent-specific scoring, and prior residuals need not have the same conditional distribution at every anchor value.

The 5,000-draw percentile intervals resample matches and are unadjusted; Holm applies to the two prespecified p-values. The resampling does not separately address shared teams, dates, prequential training uncertainty, provider revisions, or the wide adaptive research search. Provider receipt times and corrections were not authenticated. There are **no matched Kalshi asks, fees, execution depth, fills or contract settlement mappings**; market loss, paper ROI and executable edge are unavailable. No promotion or live wiring follows.

## Custody and follow-through

The [protocol](PREREG.md) and [planned registration](../../codex_manager/look_ledger/EPL_R27847_LOOK.jsonl) were committed as `8d3bbc9c6` before this score. All four archived source hashes matched, and the three complete seasons passed the fixed schedule checks. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/EPL_R27847_SCORED.jsonl) preserve the result. This is conservatively the **third and final look** on the overlapping EPL 2023–25 sample after R27842 and R27844; the sample is closed, and changing its window does not reset family caps. The runner refuses another score. Three synthetic tests passed for smoothing and minimum history, same-date isolation and incomplete-schedule rejection.

The existing as-of A1/A3/A4 preregistration remains formally unfit and unscored under its original 30-slate and coverage gates, as recorded in the [Dec 8 report](../../codex_manager/builds/2026-12-08_altcoef_wf/REPORT.md); this round did not waive or retire it. No fwd_dec3 gate was checked, and no sealed outcomes, live database, real-bet files, protected process or placement code was accessed. No bet or order was placed.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the new result. The shared scoreboard already had extensive unrelated working-tree edits, so the entry was appended without staging those edits. No priced 750x+ paper ticket, verified fill, joint probability or new paper hit was produced. Gross fair break-even before fees is 0.1333% for 750x and 0.1000% for 1000x. Free space began around 6.8 GB and later reached 23 GB; this round created no bulky eligible derived files to compress, and no files were deleted.
