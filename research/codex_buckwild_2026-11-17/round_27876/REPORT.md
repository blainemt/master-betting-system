# Round 27876 — NHL overtime home-win wedge

## Head-coach review

R27875 correctly stopped when an integrity gate failed, but it scored nothing. Across this program, repeated status reports, recycled historical samples, weak comparators and absent price custody have not established an executable edge. The next real hurdle remains an independent prospective test with authenticated contract prices and settlement. Individual substantive critiques of every preceding round remain unfinished. The five candidate drills and selected idea are in [PREREG.md](PREREG.md).

## Result: no supported improvement

For an NHL home win decided in overtime or a shootout, an expanding empirical estimate of the home team's share of post-regulation wins did **not** improve reliably over a 50/50 split. Both methods use the same expanding estimate of the probability that a game reaches overtime; the candidate replaces the baseline's fixed 50% conditional home-win probability with the smoothed prior league frequency. Lower loss is better.

The walk-forward evaluation covers **2,180 games**: 868 in 2020–21 and 1,312 in 2021–22. History initializes on the 2018–19 and 2019–20 seasons, and all games on each date are predicted before that date's results enter history. The archives were already public and may have been exposed to prior research: the evaluation is chronologically out of fit, not a blind prospective holdout.

| Metric | 50/50 baseline | Learned conditional share | Candidate − baseline | 95% game-bootstrap CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.099417 | 0.099484 | +0.000066 | [−0.000111, +0.000254] | 0.9514 |
| Log loss | 0.350615 | 0.350971 | +0.000355 | [−0.000572, +0.001333] | 0.9514 |

A post-regulation home win occurred in **244/2,180 games (11.19%)**; **22.16%** of games went past regulation. The baseline predicted a mean **11.14%**, and the candidate **10.48%**. No candidate forecasts fell in the 70–90% band. The 5,000-draw intervals resample whole games but do not separately account for repeated teams, shared dates, serial dependence, estimated history, source revisions or the broader adaptive search. Neither comparison meets the registered two-test Holm improvement rule; this does not prove that the teams have exactly equal conditional overtime chances.

The wedge is a mathematical relation between a home final-win event and a home regulation-win event **only when both use compatible settlement and void rules**. Those rules were not authenticated for any contract here. The comparison does not test a full winner model or establish the value of any quote. There are no matched Kalshi asks, fees, depth or fills, so market log loss, paper ROI and ticket EV are unavailable. Nothing is promoted or wired live.

## Data, custody and checks

All 125 historical NHL club-season responses were retained in [source_responses.tar.gz](source_responses.tar.gz), SHA-256 `ce4eebcb7b7bbdcf2796df1ff1c1dc5cf7da03a4e12e6821255b7c2a85944ce2`. Each of the 4,533 regular-season finals was present in two consistent club schedules; season counts matched the registered 1,271 / 1,082 / 868 / 1,312 gates. Validations also checked final scores, period type, date and team identity. These checks cannot prove point-in-time receipt or exclude source corrections.

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NHL_R27876_OT_WEDGE_LOOK.jsonl) were committed as `49f3c561a` before outcome retrieval; the [scorer](study.py) and synthetic tests were committed as `2f8b6521f` before the single attempt. Three tests passed for same-date isolation and probability arithmetic, loss and Holm calculations, and duplicate-club custody. The [scored look](../../codex_manager/look_ledger/NHL_R27876_OT_WEDGE_SCORED.jsonl) and [results](results.json) record the first identified family and sample look. The scorer refuses another attempt. Unindexed earlier work cannot be ruled out.

The as-of A1/A3/A4 coefficient protocol remains formally unfit and unscored under its unchanged 30-slate and coverage gates; this neither waives nor retires it. No fwd_dec3 gate, sealed outcomes, live database, placement code or protected process was accessed; no bet or order was placed. Broad regrading of all settled legs was not performed in this single-item round.

Free disk was approximately **5.6 GiB**, below 25 GiB. This round's only substantial source artifact is already compressed to approximately 1.2 MiB; no files were deleted or other process's files altered. The running scoreboard has unrelated existing changes, so this round's committed [standalone entry](SCOREBOARD_ENTRY.md) preserves its result without staging another worker's edits.
