# PREREG — model-feature leg-selection grid (Model Researcher, Dec 2 2026, evening PT)
Committed BEFORE any outcome (`y`) is scored for any cell. Paper only; no bets, no RFQ, no live DB / daemon / builder / predict / cal_prob change. Strategy Lab's grid files are not edited (as of writing `research/strategy_lab/leg_selection_grid.py` and `LEG_SELECTION_LEADERBOARD.md` do NOT exist on disk yet, so scoring/fee conventions are taken from Strategy Lab's Exp 136 and the `experiment_batch_2026-12-02` common.py).

## Pre-scoring exposure disclosure (blunt)
- Universe = `research/mass_search/data/k_legs.parquet` (Nov 6-29). It is an EXPOSED, re-used file: aggregate hit/ask/model_p of it, NHL points YES, rest/b2b, hot-streak, no-side ladder, low-floor, leg-count and same-game-D were already looked at in earlier rounds (see LOOK_COUNTS.md). Before writing this file I looked ONLY at: row counts, coverage of feature columns, the distribution of `proj_min`, and join coverage — no outcome by feature. Nothing here can be certified or promoted; best possible label is "CANDIDATE (TOO SHORT), paper only".
- Fixed `proj_min` cuts (25, 31) were set after seeing the proj_min quartiles (25.0 / 29.2 / 32.2) but before any outcome.

## Universe and filters (same as experiment_batch common.load())
NBA + NHL legs from k_legs; real Kalshi asks at quote time (pregame), settled `y`. Excluded: saturated rows (`model_p_raw >= 0.999` or `<= 0.001`) and `model_p > 0.9` (the closed PROP-TAIL family — no new looks there). NFL excluded (closed). No model_p is used as a feature. (ticker, side) unique (verified 0 dups). Voids: none present.
Score per contract: `r = y - ask - 0.07*ask*(1-ask)` (after-fee, per $1 payout). Return per $1 staked: `sum(r)/sum(ask+fee)`. hit-ask in points = 100*(mean y - mean ask).
Windows: MAIN = Nov 6-27 (17 NBA dates). BARRED Nov 28-29 shown separately, never used for cuts, tests, Holm or early/late. Early = first half of the distinct main-window dates in the whole universe, late = second half (cut fixed by the date list, not by any cell). Halves <14 distinct dates are flagged TOO SHORT (the 17-date main window gives ~8/9-date halves, so every early/late result is TOO SHORT; the whole main window is >=14 dates only for NBA, NHL has fewer).

## Features (all pregame-observable)
| id | feature | source | levels |
|---|---|---|---|
| PACE | trailing in-season pace of both teams, `pace_sum = h_pace + a_pace` (EWMA of prior games, contiguous, from `alt_factors_2026-11-30/amendment_1_games.parquet`) | NBA only; known from ~Nov 13 (earlier games NaN -> excluded from PACE cells) | terciles T1/T2/T3 (cuts = 33.3/66.7 pct of distinct games, Nov 6-20 only) |
| OPPDEF | opponent defence = opponent's `rating_against` (points allowed EWMA, hl 20) from `games_scored.parquet`. NOTE: for 2026-27 games this is the END-OF-2025-26 value (static preseason prior, not in-season) — it is leak-free but stale | NBA only; games Nov 6-27 (barred games not in that file -> OPPDEF barred empty) | terciles (cuts on distinct (game, opp team), Nov 6-20 only): D1 = stingiest opp, D3 = weakest |
| MINS | `proj_min` (pregame projected minutes, role proxy) | NBA only | fixed cuts: <25, 25-31, >=31 |
| HOME | `is_home` | NBA and NHL separately | home / away |
| BLOW | `blowout_high` (|spread|>=10 or P(15+ margin)>=.35, from pregame spread/total via engine/blowout.py) | NBA only; binary only (continuous spread/total not in k_legs) | True / False |
Player's team (for OPPDEF) = team code in ticker segment 3 vs away/home codes in segment 2; own/opponent consistency is checked against `is_home` where known.
NOT RUN (declared): REST / back-to-back — `klegs_rest_b2b_nov6_27` is CLOSED (6 looks, E4 own/opp/away b2b); no new cells (E4 numbers cited in README). NCAAB — no Kalshi-priced unsealed pregame history with these features outside the closed Dec 1 shadow; the sealed hourly capture is not peeked (earliest look ~Dec 14). Coaching/travel: no join.

## Cell list (the whole family: 120 cells)
cell = feature level x side {yes, no} x ask bucket {[0.10,0.50), [0.50,0.70), [0.70,0.85), [0.85,0.99]}.
Levels: PACE 3 + OPPDEF 3 + MINS 3 + HOME-NBA 2 + HOME-NHL 2 + BLOW 2 = 15; 15 x 2 x 4 = **120 cells**. Every one is scored and counted; a cell with n<30 or <10 games is "untestable" and enters Holm with p=1 (counted, non-evidence). (NO asks in k_legs only run to ~0.90, so NO 0.85-0.99 is effectively 0.85-0.90; many NO low-ask cells may be thin.)
Cell id format: `FEATURE:level|side|bucket`.

## Statistic, test, family
- Per cell, main window: n legs, n_games (cluster = k_legs `game`), n_days, hit, mean ask, hit-ask pp, mean r, return per $1 staked, 95% percentile CI of mean r and of hit-ask (game-clustered bootstrap, B=2000, seed 20261202).
- Primary test: H0 mean r = 0, two-sided. p = normal approximation from the bootstrap SE (z = mean/SE), because a percentile-bootstrap p floors at 1/B=0.0005 and 120*0.0005=0.06 would make Holm-5% impossible at B=2000. Holm step-down across ALL 120 cells.
- Early/late: mean r, n in each half, sign.
- Barred Nov 28-29: n, hit, ask, hit-ask, r, shown separately; not used for anything.
- Descriptive (NOT in the Holm family): same-league/side/bucket complement difference in mean r with joint game-clustered CI, to show whether the feature adds anything beyond the generic chalk bias.
## "Interesting" rule
A cell is INTERESTING only if (1) Holm-adjusted p < 0.05 across all 120, AND (2) early and late both testable (n>=30 each) and both the same sign as the main mean r. Direction is reported (positive = beats price after fees; negative = priced against us / fade-check). Every interesting cell still carries TOO SHORT and exposed-sample labels; none is a promotion.
## Ledger
All 120 primary cells are registered as looks under sample `legfeat_klegs_nov6_27`, round `legfeat_20261202` (effect = mean r in pp, CI as above; untestable -> missing, which Holm counts as p=1). After this the sample has >=3 looks and is CLOSED: no variants, no re-cuts, no extra thresholds. A re-run is only allowed on genuinely new forward data.
## Not allowed after seeing results
Changing cuts, buckets, adding cells, dropping cells, swapping the statistic. Anything else = new family, new prereg, and counted.
