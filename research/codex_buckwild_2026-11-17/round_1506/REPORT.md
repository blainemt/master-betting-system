# Round 1506 — Forward-look eligibility

## Head-coach review

R1505 has no completed report. R1504 correctly stopped after finding no eligible settled college cohort; R1503 acknowledged that its Dec 16–17 forecast capture exceeded the pre-noon restriction. R1502's Dec 15 capture has the same issue. More future forecasts or another synthetic helper would not establish a priced, settled edge. Keep those forecasts for audit, not use, and do not manufacture another look by shifting windows.

## Existing results and gates

At approximately 06:42 PT on Dec 4, the [one authorized NBA R1464 look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) had already been registered and scored. For 310 games, candidate / Elo / de-vigged DK-field log loss was 0.62336 / 0.64255 / 0.59929. Candidate-minus-Elo and candidate-minus-DK simultaneous 95% game-clustered intervals were [-0.04268, 0.00503] and [-0.00491, 0.05440], respectively; each Holm-adjusted p was 0.142. The market comparison failed its pass bar, and the source timestamps do not prove pre-tip closing prices. The NBA game-winner family is closed. No replay or new window was run.

The [planned NCAAB forward cohort](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) begins Dec 4 and requires at least 14 distinct Pacific game dates and 200 eligible settled games, release of applicable seals, verified overlap exclusions, and a registered look before outcomes are accessed. These gates are not yet met. The already-scored college analyses identified in the [post-score audit](../../codex_manager/look_ledger/CBB_WF_20261204_POSTHOC_AUDIT.jsonl) have unresolved family exposure and seal overlap; do not rescore or treat uncertain overlap as unsealed. The Dec 2 freeze was previously reconciled in model_continuous R441. No separate settled, unsealed NCAAB forward sample with established eligibility was identified.

The fwd_dec3 looks remain embargoed until noon PT and require their individual gates. The NHL initial and v2 looks are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT, respectively, with their other preregistered conditions. Other manager notes have unmet date or sample gates. No sealed or held-out sample was opened. No look was registered or scored.

## Untested ideas

Five possibilities for genuinely eligible future data are lineup-news timing versus actual asks, neutral-site contract identity, forecast age after roster changes, displayed depth versus observed fill cost, and same-game spread/total dependence versus actual combo prices. These are neither preregistered nor tested here. Each would require an open family, a permitted forward sample, and independent price and settlement custody.

## Outcome

New scored games, Kalshi-ask comparisons, forward legs, 750x+ paper tickets and hits: **0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and actual-fill joint EV are unavailable; no promotion. At or after noon PT, assess each fwd_dec3 look against its own gates and all applicable seals, then register before scoring if eligible. The pre-noon fallback identified no eligible NCAAB sample to prepare or score. Under the close-as-many-as-you-open and no-score/no-commit rules, no new preregistration or commit was made.

Free space was about 9.2 GB, below the requested threshold. This round created no bulky derived files to compress. Existing files and active logs were left intact; none were deleted. No bet, order, RFQ, protected-process change, frozen-list edit, or live database write was made.
