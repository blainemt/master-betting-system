# Round 1501 — NCAAB forward-test exposure accounting

## Head-coach review

R1500 correctly identified that a pre-tip quote may precede the forecast, so its existence does not establish an executable opportunity. It added another isolated helper but still produced no real priced score. More importantly, planning a forward look without accounting for a concurrent historical analysis can undercount family exposure. The repeated NBA window hops were a family-cap breach; changing dates does not create a fresh family. The next drill is to reconcile prior exposure before any NCAAB look, not run another historical replay.

## Eligibility and work

At approximately 06:32 PT on December 4, the manager's [sole authorized R1464 2026–27 look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was already scored. Its candidate / Elo / de-vigged DK-field log losses were 0.62336 / 0.64255 / 0.59929 for 310 games; both paired Holm-adjusted p values were 0.142. The recorded timestamps do not establish pre-tip closes. No promotion; the NBA game-winner family remains closed.

The Dec 3 forward looks are not available before noon PT. The planned [NCAAB forward test](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) requires at least 14 distinct Pacific game dates and 200 eligible settled games, release of all applicable seals, exclusion of closed or sealed overlaps, and registration before outcome access. The date and seal conditions are not met. The NHL assessments have later scheduled gates. No new look was scored or registered, no outcome file or sealed cohort was opened, and no new preregistration was written.

For the existing NCAAB forward-test preparation, a recent [manager build report](../../codex_manager/builds/2026-12-04_ncaab_wf/REPORT.md) describes two overlapping historical market analyses whose pre-score registration was kept locally inside the build rather than the manager ledger. A new [post-score audit record](../../codex_manager/look_ledger/CBB_WF_20261204_POSTHOC_AUDIT.jsonl) identifies both analyses, their source hashes and their limitations. This preserves an audit trail only: it is **not advance registration**, does not validate the original selection or imply that either sample or family is open, and must not be used to justify another look. Family membership and the number of prior related looks remain unresolved; reconcile them across all windows before any future scoring. The generated `ledger.json` is not automatically known to ingest this new record; a reviewer must include it when reconciling the ledger rather than assuming a rebuild will do so.

The existing report's 49-game timestamped quote sample gives model / market log loss 0.5534 / 0.5287, with Holm-adjusted p = 1.00 for each of its two reported loss comparisons. Only two dates are represented. Its 6,862-game retrospective provider-labeled-close comparison is exposed and lacks verified pre-tip retrieval; it is not a prospective executable-price test. The two samples overlap and should not be added as independent games or counted as one clean holdout. The report also describes scoring existing Dec 1–3 NCAAB captures: their overlap with other protected or closed studies is not established here. Resolve that from permitted metadata without opening sealed observations; treat uncertain overlap as excluded. No claim is made here that any specific seal was broken.

## Future ideas, not preregistered or tested

1. Compare timestamp-verified NCAAB lineup news with subsequent ask changes.
2. Examine whether neutral-site naming creates mismatched event contracts.
3. Measure forecast age against later forecast error on a fresh permitted cohort.
4. Compare separately recorded displayed depth with actual paper fill evidence.
5. Test same-game spread/total dependence against independently captured combo prices.

Each requires a permitted open family, suitable forward data, a predeclared test and the applicable release gates; none was opened this round.

## Scoreboard and next action

New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and actual-fill joint EV are unavailable. No promotion. After noon PT, assess the fwd_dec3 looks under their own gates and seals. This pre-noon NCAAB preparation is not a scored economic test; no report-only commit was made. No bet, order, RFQ, protected-process change or frozen-file edit was made.

Available disk was about 14 GiB. This round created no bulky derived files to compress. No raw data or other people's files were deleted or altered.
