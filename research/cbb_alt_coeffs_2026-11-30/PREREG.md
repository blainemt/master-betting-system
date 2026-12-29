# PREREG: NCAAB alt-line coefficient tests (paper only)

Frozen: 2026-11-30, America/Los_Angeles, **before** fitting coefficients or looking at OOS scores.

Paper research only. No bets, no money movement, no live-process or live-DB changes, no edits to `NEXT_FOCUS` or `model_continuous` focus files. Does not rewrite official `data/cbb` except the already-approved feature/OOS rebuild that this study consumes. Writes only under `research/cbb_alt_coeffs_2026-11-30/`.

## Why
Official `data/cbb` was rebuilt in commit `0e0f4245f` (1,645 2026–27 finals through Nov 30, 1,302 DraftKings closes). `features.parquet` / OOS / ratings were then rebuilt with `research/cbb/model.py --through 2026-12-01` and `evaluate.py`. This study tests Blaine's Nov 30 coefficient list on that rebuilt, leak-free official track.

## Factors (each tested alone)
All inputs use **strictly earlier games** (starts before the current tip; rest/B2B use earlier starts; box stats use earlier finals only). No same-day or post-game information enters a feature.

| Factor | Construction | Pre-registered sign | Primary target |
|---|---|---|---|
| coaching_pace | Last-5 prior boxed games: home mean tempo + away mean tempo (require ≥2 prior boxed games per side; else missing) | Faster combined pace → higher totals | total |
| coaching_blowout_rest | Prior final was a win by ≥20 points. Margin factor = `away_flag - home_flag`. Total factor = `home_flag + away_flag` | After a blowout win, that team underperforms next margin (starters rest) and combined flags lower the total | margin and total, separately |
| coaching_foul_tendency | Prior boxed FTA rate (FTA per estimated possession, ≥2 prior games/side). Factor = home_fta_rate + away_fta_rate | Higher combined FTA tendency → higher totals | total |
| late_game_fouling | **Not constructed.** Historical team/player boxes have no play-by-play, no score-at-foul, no end-of-game FTA splits. ESPN substitution PBP exists only for part of 2027 and is not a 2024–26 walk-forward input. | — | Verdict: NON-EVIDENCE (not constructible) |
| fatigue_b2b | Previous tip within 30 hours (1.25 days). Factor = `away_b2b - home_b2b` | A B2B hurts that team (home B2B lowers home margin) | margin |
| fatigue_rest | `home_rest_days - away_rest_days`, rest capped at 30; first game of a team's season is missing and dropped | More rest helps that team | margin |
| fatigue_travel | `away_travel_miles - home_travel_miles` from the existing cbb_track gazetteer + leak-free last-home-venue haversine (same method as `fit_eval.py`). Missing coords stay missing (not filled with 0) | More away travel helps the home margin | margin |
| form_l3 | Last 3 prior finals: team-signed (`actual_margin - raw_margin`) mean; factor = home_l3 − away_l3. Require 3 prior finals/side | Continuation: hotter recent residual → positive next residual | margin |
| matchup_three | `home_3PAr * away_3P%_allowed + away_3PAr * home_3P%_allowed`, each from ≥2 prior boxed games | More threes against weaker 3P defense → higher totals | total |

`raw_margin` / `raw_total` are the official leak-free pregame ratings (no odds). Calibrated means use the official walk-forward rule: 2024 calibrates 2025; 2024–25 calibrate 2026; 2024–26 calibrate 2027. Form residuals use `raw_margin`, not a same-season calibrator.

## Coefficient fit (time-split OOS)
For each factor and target, fit on earlier seasons only:

`actual = a + b * model_mean + c * factor`

applied out of sample as `adj_mean = a + b * model_mean + c * factor`. One factor at a time (no joint model). Walk-forward:

- 2025 OOS: coefficients fit on 2024 finals
- 2026 OOS: coefficients fit on 2024–25 finals
- 2027 OOS: coefficients fit on 2024–26 finals

Primary reported windows: **2026 OOS** (completed season, large DK close sample) and **2027 OOS** (current season through 2026-12-01 ET, 1,645 finals). 2025 is a secondary check. Residual SD is the official calibrated `sd_*` (not refit).

## Markets and scores
For each factor, on each OOS window, score:

1. **Vs actuals:** OLS slope of residual on the factor; RMSE of adj_mean vs baseline model mean; game-clustered 1,000-draw bootstrap, seed **20261130**.
2. **DK closing prices** (official `closing_lines.parquet`, DraftKings-priority close already chosen without looking at outcomes). Main spread and main total only, paired de-vig `market_p`, plus offered-implied log loss / Brier vs the close side. Also the official **synthetic alt-line grid** (`evaluate.alternate_rows`: spreads 0.5…40.5 and totals 95.5…205.5) vs actuals only — these are unpriced calibration lines, not offered contracts.
3. **Kalshi asks:** NCAAB (`KXNCAAMBGAME` / `SPREAD` / `TOTAL`) last pre-start candle (`horizon=last` in `college_pregame_2026-11-28/kalshi_pregame_prices.parquet`; those candles are never after tip). Recompute official-model and factor-adjusted `p` at the contract strike; Brier and log loss vs the last pregame **yes ask** and vs `y`. This is a **retrospective** vs-ask look: the official rebuilt model's `p` was not captured pre-start.

Probabilities use `gt_probability` / `eq_probability` from `research/cbb/model.py` (same continuity correction as the official track).

## Pre-registered verdicts
- **NON-EVIDENCE (not constructible)** — late-game fouling, as above.
- **NON-EVIDENCE (n too small)** — unique OOS games with a finite factor and target < 200 (report the number anyway).
- **NON-EVIDENCE (T0 n_ask=0 / not a promotion look)** — this official model's probability was not recorded with a live Kalshi ask before start. Retrospective vs-ask and vs-DK-close cannot promote a factor. Any Kalshi comparison is labeled retrospective.
- **Association vs actuals** — slope 95% CI excludes 0 and n ≥ 200. This is not an edge.
- **Adds over the official baseline OOS** — RMSE or Brier(adj) − Brier(baseline) has 95% CI upper bound < 0 and n ≥ 200.
- **Beats the price OOS** — Brier(adj) − Brier(ask or DK market_p) has 95% CI upper bound < 0, unique priced games ≥ 200, and still **cannot promote** because T0 n_ask=0.

No peeking at 2027 factor scores to choose the factor list, windows, or thresholds. Seed, blowout cutoff (20), B2B window (30h), form window (3), rest cap (30), and min-prior counts are frozen here.

## Out of scope
Firecrawl, live capture pid 2353396, forever2 / watchdog, recorder, stall_watchdog, :8787, live DBs, Codex `exec` unless local Python is insufficient.
