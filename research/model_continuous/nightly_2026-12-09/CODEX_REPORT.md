# Nightly deep pass — December 9, 2026
Written 2026-12-09T01:22:39-08:00.

**PROMOTED: none.** No production model or kill-switch default was changed.

**ROLLED BACK: none.** The December 8 CBB anchor has zero located post-promotion issued predictions among the 16 checked ticket receipts; its older pre-promotion bets cannot establish degradation. See PREREG_STATUS.md.

**FLAGGED for monitoring:** selected CBB moneyline, 149 sides / 148 games / six dates, model-minus-ask Brier +0.01879 [+0.00890, +0.03263] and log loss +0.05833 [+0.01884, +0.09083]. The date intervals exclude zero without multiplicity adjustment; Holm p=0.07439 / 0.31967 across 32 tests, so this is not a family-significant degradation. The tracker probability is not the promoted CBB anchor and the cohort is selected and previously exposed. No valid prior seven-date tracker window exists.

**LEARNED:** the frozen schedule-density adjustment did not improve a replay of CBB anchored probabilities on recorded ladders. The replay uses regular-season calibration buckets and same-run implied lines; it does not establish the exact probabilities or lines issued by a production builder. Totals: 5468 sides / 328 games / 8 dates, Brier +0.00004 [-0.00034, +0.00038] and log loss +0.00022 [-0.00064, +0.00095]. Spreads: 8117 / 319 / 8, Brier +0.00001 [-0.00011, +0.00010] and log loss +0.00006 [-0.00027, +0.00031]. All priced-test Holm p values are 1.0000. Closing-total MSE worsened +2.77173 [+0.58783, +5.17684] points² over 1663 games, Holm p=0.0354. See NEGATIVE_RESULTS.md for quote limitations, game-cluster sensitivity and the 161 ticker-side overlap with the repeatedly examined Dec 8 ticket cohort.

**Health:** NBA and NHL game-line reconstructions have seven-date windows through December 8; none of their deterioration tests clears Holm. NBA/NHL props and CBB have six observed selected-tracker dates and no matching prior window. NFL props and game lines have only the prior paper series through November 29 in the sources checked; CFB has no matched current rows. Full Brier/log-loss levels, paired date CIs and coverage are in HEALTH.md.

**Preregistrations:** Dec 1–4 calibration input sensitivities were scored through the located Dec 8 data; none had the required qualifying issued candidate receipts or 30 dates. December 4 goalie-out capture has one settled game: see PREREG_STATUS.md for two priced comparisons. Dec 1 crew, Dec 2 tempo and Dec 3 dispersion had no qualifying forward capture located in checked nightly folders. No claim is made that an unsearched archive has none.

**New freezes:** prior-season fatigue coefficients and plan in 3ce2f6d84; original calibration V1 in be384a302; refreshed CBB-only V2 in ddd785e90. V1 game-line weights are 0.00 NBA spread, 0.00 NBA total, 0.00 NHL spread and 0.76 NHL total; V2 CBB weights are 0.33 spread (308 sides, 107 games) and 1.00 total (1,206 sides, 219 games). These are in-sample fits, not promotions. NBA raw >=.95 is excluded by the tracker serve cap; no qualifying new high-prop refit was established. Reliability tables are in RELIABILITY.md.

Look accounting: 92 entries were appended atomically to the shared LOOK_LEDGER.jsonl and copied to look_append.jsonl. The shared ledger also contains other agents’ uncommitted changes and was not committed by this pass. The backlog entry was committed separately in 568d54d16. No sealed holdout was opened.

PROMOTED: no; COMMITS: 3ce2f6d84, be384a302, ddd785e90, 568d54d16, e965e5823
