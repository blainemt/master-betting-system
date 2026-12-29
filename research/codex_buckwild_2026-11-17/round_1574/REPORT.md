# Round 1574 — scope correction; no eligible scored look

## Head-coach review

R1573 prepared code for the NCAAB PRESAFE plan, but that cohort is not yet due and unsealed. R1567 had already recorded that preparing its scorer violated the pre-noon fallback. I repeated that mistake before reading the R1567 correction: synthetic-only preparation still exceeds the permitted scope when aimed at this cohort. That work cannot be treated as progress toward a score. The next drill is a due, unsealed cohort with a registered look and genuine prices, not more work on an ineligible cohort.

## Corrective action

The attempted [contract probability helper](contract_probability.py) is disabled at its public entry point before it accesses a forecast. Its synthetic parity tests passed before the scope correction; they are now skipped and do not authorize use. A separate synthetic test confirms the disabled entry point fails before reading the supplied forecast. Keep the file only for audit; do not use it without applicable later authorization. No real cohort forecasts, quote rows, results or held-out outcomes were consumed. No new preregistration, look, historical replay, or score was opened. The similar R1572–R1573 preparation is not established as eligible by those reports; this round does not modify their files.

## Gates and existing evidence

At 08:42 PT on December 4 the one authorized R1464 NBA look had already been scored and the family is closed. The [manager report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) records 310 games, candidate log loss 0.62336 versus provider-labeled de-vigged DK 0.59929, difference +0.02407, simultaneous 95% game-clustered interval [−0.00491, +0.05440], Holm-adjusted p=0.142. The market criterion failed; the price observation timestamps do not establish pre-tip closes. This round did not rescore it.

The Dec 2 college freeze's 54 priced games were already accounted for by [model_continuous round 441](../../model_continuous/round_441/REPORT.md). The planned [PRESAFE forward study](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) requires 14 Pacific game dates, 200 eligible settled games, applicable seal releases and verified overlap exclusions before its one registered look. The separate Elo/margin/rest NCAAB family has two scored looks; its Dec 4–5 freeze is incomplete. No other settled or due-and-unsealed NCAAB forward sample was established. The fwd_dec3 looks remain sealed until noon PT and retain their other gates thereafter. No preregistration was written because no eligible new test could be opened under the priority rules. No status-only commit was made.

## Scoreboard and limits

New scored games, Kalshi-ask comparisons, legs, 750x+ paper tickets and paper hits: **0**. New model/market log loss, calibration, paper ROI, Holm-adjusted inference and actual-fill joint EV are unavailable. No promotion. A 750x payout requires a joint win probability above 0.1333% for positive gross expected value; 1000x requires above 0.1000%, before any unaccounted costs. No calibrated joint probability was produced here.

Disk free was approximately 8.3 GiB, below the 25 GB threshold. This round created no bulky completed derived artifact eligible for compression; other people's files and raw data were not touched. No bets, orders, RFQs, deletions, live database writes, protected-process changes or sealed-outcome peeks.
