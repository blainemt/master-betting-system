# Exp 178 PREREG — scout-2026-12-03-171 NBA reb/ast floor bands on the 2026-27 holdout (Dec 3 2026 ~10:00 PM PT)

Claim (Web Research Scout, hypotheses.jsonl scout-2026-12-03-171): stat-specific 80% floor bands for NBA starters (reb/ast) built on 2023-25; Poisson(prior mean) overstates floor P.
Universe as scout: starter, non-DNP, min_ewm10 (EWM halflife 5 of prior minutes, all non-DNP games) >= 28, prior = expanding mean of the stat over prior starter games since 2023-24 (min 10). 2026-27 box scores (Oct 20 - Dec 2, 322 games) from the public ESPN API cache built in Exp 175 (/workspace/strategy_lab_cache/exp175_espn_nba).

Listed Wilson-safe cells (7): reb>=4|6-8, reb>=6|8-10 (borderline), reb>=6|10-12, reb>=8|12+, ast>=3|5-7, ast>=4|7-9, ast>=6|9+.
Listed not-80 cells (5, reported only): reb>=8|10-12, reb>=10|12+, ast>=4|5-7, ast>=6|7-9, ast>=8|9+.
Kill K1 (per scout): any safe cell with 2026-27 Wilson upper bound < 0.80, or point rate < 0.77 with n>=200 -> band not stable.
K2 (per scout): our model within 2 pp of empirical in those cells -> veto only. NOT TESTABLE this run (no graded 2026-27 reb/ast floor legs with model P; receipt legs carry no y yet). Reported as untested.
Calibrator test: per (stat,k) in reb {4,6,8,10}, ast {3,4,6,8}, pts {10,15}: logistic P(stat>=k | prior, log prior, min_ewm10) fit on 2023-24, validated on 2025, scored on 2026-27 vs (a) Poisson(prior), (b) scout tier-table rate (2023-25 empirical by tier). Log loss with 95% CI by bootstrap over game dates (2,000, seed 178). Plus reliability of the P>=0.80 region for each.
m: +7 (safe cells) +1 (calibrator) = +8 non-grid.
