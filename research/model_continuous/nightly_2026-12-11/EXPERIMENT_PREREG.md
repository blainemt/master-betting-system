# Experiment prereg — NBA vacated teammate usage (teammate-out redistribution) on player props vs real Kalshi asks
Written 2026-12-11T01:06:12-08:00 (PT). Freeze = first commit containing this file. Nothing below has been fit or scored yet. Author: Grok Bot nightly deep pass (Codex CLI unavailable).
Backlog: B-INJ-01 / X-04 / P6 (on/off and teammate-out usage shifts; Blaine Dec 10 "figure out who's going to have an off game and who's going to have an on game"). Prior work NOT duplicated: VACATED_USAGE_RESULTS.md tested this on synthetic lines and real closes (2024-25 discovery / 2025-26 confirmation), never against Kalshi asks or the served tracker p; P6 was BLOCKED for lack of a priced 2026-27 cohort. Refs (context/factor_tests.md Dec 8), NHL goalie (research/nhl Dec 8), pace (R498), travel (Dec 10) are excluded as already tested.

## Feature (all inputs from games on strictly earlier dates, same season)
- Rotation member of team T for game g: appeared (minutes > 0) in >= 3 of T's previous 5 games, mean minutes in those appearances >= 15.
- Absent: rotation member with no minutes in g (not in box, inactive, or DNP). PROXY: box-score absence is treated as known before the last pre-tip quote (inactives are posted ~30 min pre-tip); sensitivity below restricts to absences listed "Out" in an ESPN injury snapshot captured before the quote (data/raw/nba_v2/injuries).
- Usage U_j = mean over j's last 10 appearances of FGA + 0.44*FTA + TOV. Vacated share V_Tg = sum(U_j, absent) / sum(U_j, all rotation members).
- For present player i with >= 5 prior same-season appearances, stat s in {pts, reb, ast, 3pm}: baseline m = mean of last 10 appearances, residual y = stat - m, feature x = V * m. Model: y = a + b*x by OLS; the SHIFT applied is b*x only (intercept = generic baseline bias, not applied; MR-50 level-shift lesson).
## Fit
- Train 2023-24 + 2024-25 + 2025-26 regular seasons (data/nba_factors/player_features.pkl, season labels 2023-2025); report per-season b for sign stability. b per stat frozen in frozen_vacated.json and committed BEFORE any 2026-27 scoring.
- 2026-27 box scores: ESPN public summary endpoint (free GET), Oct 20 - Dec 10 2026, saved under /workspace/overnight_dec11 (scratch).
## Endpoints (Holm across all 12, alpha .05; 10,000 game-cluster bootstrap, seed 20261211; negative = shift better)
- E1-E4 held-out 2026-27 player-games (all present eligible players, through Dec 10): MSE(y - b*x) - MSE(y), per stat.
- E5-E8 Kalshi, forward-tracker NBA prop rows (src=live, last pre-tip quote per ticker-side, Dec 3-10, native results): Brier(p') - Brier(served cal_p), per stat, where p' = Phi(Phi^-1(p) + sgn*b*x/sigma), sgn = +1 YES (stat >= X), -1 NO, sigma = sd of last 10 appearances (floors pts 3, reb 1.5, ast 1.2, 3pm 0.8), p clipped [.001,.999].
- E9-E12 same rows: Brier(ask') - Brier(ask), ask' = same shift applied to the ask (tests whether the market under-reacts).
- Secondary (not in Holm): log loss for the same contrasts; subset V > 0 only; injury-snapshot-known absences only.
## Decision rule
Positive only if E5-E8 (or E9-E12) Brier CI excludes 0 on the improving side with Holm p < .05 AND the held-out E-test for that stat improves (same sign). Even then, with only ~8 tracker dates, the result is a frozen forward candidate (scored on games after the freeze, >= 30 dates / >= 100 games like the calibration gate), not a live promotion. Otherwise logged as a negative result in NEGATIVE_RESULTS-style text in REPORT.md. No live model, daemon, or DB is changed; no bets.
