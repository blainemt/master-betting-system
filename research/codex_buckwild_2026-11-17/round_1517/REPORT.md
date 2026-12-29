# Round 1517 — eligibility and NCAAB forward-test constraints

## Head-coach review

R1516 correctly stopped a duplicate look, but produced no priced score. Repeating the same eligibility reports does not improve the model. R1462–R1479 broke the family-wide look cap through NBA window hopping, and subsequent college rounds built numerous disconnected preparation helpers without establishing an eligible sample. R1502–R1503 also generated future forecasts outside the pre-noon fallback; retain them only for audit. The next drill is a registered, eligible forward score against observed prices, with no early access or recycled samples.

## Existing evidence and current gates

The manager's [sole authorized R1464 NBA look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was already registered and scored. For 310 games candidate, Elo and de-vigged DK-field log losses were 0.62336, 0.64255 and 0.59929. Candidate-minus-Elo and candidate-minus-DK simultaneous 95% game-clustered intervals were [−0.04268, +0.00503] and [−0.00491, +0.05440]; both Holm-adjusted p values were 0.142. The market pass bar failed, and recorded timestamps do not establish pre-tip closes. The NBA game-winner family is closed; this round did not rerun it.

The Dec 2 college freeze was reconciled in [model_continuous R441](../../model_continuous/round_441/REPORT.md). The only planned look in the central ledger, `CBB-CM-2026-12-04-PRESAFE`, has zero scored observations and follows the [existing NCAAB plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md). It starts Dec 4 and requires at least 14 distinct Pacific game dates and 200 eligible settled games, all applicable seals released, verified exclusion of overlapping sealed or closed observations, and registration before scoring. These conditions cannot be met yet. Its related family exposure and overlap remain unresolved; the [post-score audit](../../codex_manager/look_ledger/CBB_WF_20261204_POSTHOC_AUDIT.jsonl) must be considered in any later reconciliation. Prior helper modules do not establish eligibility or market fillability.

As of approximately 07:13 PT Dec 4, no other due, gate-met manager look or eligible settled or due-and-unsealed NCAAB forward sample was established. The fwd_dec3 looks cannot be scored before noon PT and still require their own gates and other seals; the NHL v1 and v2 assessments are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT. No protected outcomes or sealed cohorts were opened.

## Future hypotheses

The following are unregistered and untested ideas, not permission to open a cohort: (1) receipt-timed lineup-news repricing; (2) neutral-site event-mapping discrepancies; (3) forecast age after roster changes; (4) displayed depth versus separately observed paper fill cost; (5) same-game spread–total dependence versus independently captured combo prices. Each needs an open family, actual prospective prices, an authorized preregistration, and released outcomes.

## Outcome

New scored games / ask comparisons / forward legs / 750x+ paper tickets / paper hits: **0 / 0 / 0 / 0 / 0**. New loss, calibration, Holm-adjusted inference, ROI and fill-adjusted joint EV are unavailable; no promotion. The shared scoreboard already contains other work's uncommitted changes and was not modified or staged. No preregistration, look or report-only commit was made under the close-as-many-as-you-open and no-score/no-commit rules.

After noon PT, assess the fwd_dec3 looks against their individual gates, family-wide counts and applicable seals, then register any authorized look before scoring. Free disk was about 8.9 GiB, below 25 GB; this round created no bulky derived file suitable for compression. No files were deleted; no bet, order, RFQ, frozen-list edit, live database write or protected-process change was made.
