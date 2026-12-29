# Wave27 post-mortem: Oct 28 PT slate (graded 10:2x PM PT)

PAPER analysis. No bets placed. Grades from ESPN finals after a forced score refresh + models.iterate.grade_pending (pick_log 6,1xx Oct 28-slate rows graded).

## Case study 1: Austin Reaves (the only miss on the $122 Kalshi soft stack)

- Bet: Kalshi soft stack, order 01a1851a-cea8-78ec-ae59-719ec6d3c8ee, 42 legs, cost $2.33 + $0.16 fee, max payout $122.54. **41/42 legs hit**; lone miss: Reaves 2+ Assists (KXNBAAST-26OCT28LALLAC-LALAREAVES15-2), Model 80.7%, ask 99¢.
- Box: LAL 103 @ LAC 87 (won by 16). Reaves 31 min (expected 35.4 from last 10), 16 pts, 6-16 FG, 1-6 3PT, 6 reb, **1 ast, 8 turnovers**.
- Why the model had it at 80.7%: assists mean 5.05, but NB dispersion r=2 (fit at median pseudo-lines) puts ~20% mass on 0-1 assists. The market (99¢) was more confident than us; the model was *under*-confident on this floor, not over.
- Root cause: **plain noise / variance** (1 assist in 31 min with 8 TOs; a ~5-8% tail outcome) with a mild minutes dip in a 16-pt game. Not systematic. Note: on the Less board the same game paid: Reaves u7.5 assists (Model 82.8%) and u2.5 threes both WON.
- Systematic check: soft-floor backtest on 17,070 held-out player-games shows the v1 dispersion is too fat at floors (assists≥2: model 84% bucket hit 95.6%; points≥10: 82% → 95%). Re-fit by full-distribution likelihood (r: pts 3, reb 8, ast 8, 3pm 6) is calibrated at floors (assists≥2 0.93→0.94, 0.97→0.97). Under the refit Reaves 2+ ast = 91.8% (still not 99%). Refit **hurts** main-line contracts (Oct 28 NBA unders Brier .2404→.2445), so it is used only for soft floors (scripts/daily_plan.py), not for main lines.
- Rules from Reaves: soft-floor legs need ≥28 expected minutes; skip games with |spread| > 10.5 (blowout minutes cuts — tonight's live-soft misses Herro/Black came in 30-pt games); one leg per player.

## Blaine's Dabble 16-pick Less slip (entry 01a1850b-1bcd-72c8-81ee-223c07b546c9)

Result: **10/16 won** · mean Model 77.8% · mean walk-forward calibrated 73.2% · actual 62.5%. Root causes: {'variance/minutes/TOI': 2, 'market qualification': 4}

| Player | Leg | Model % | Books no-vig | Cal % (walk-fwd) | Actual | Min / exp | Cause | Detail |
|---|---|---:|---:|---:|---:|---|---|---|
| Auston Matthews | under 1.5 points | 84.6 | 63.0 | 80.7 | 3.0 | 20 / — | market qualification | unqualified NHL market; Model 85% vs no-vig 63% |
| Evan Bouchard | under 3.5 shots_on_goal | 84.5 | 61.6 | 80.4 | 4.0 | 22 / — | market qualification | unqualified NHL market; Model 84% vs no-vig 62% |
| Kobe Sanders | under 3.5 rebounds | 80.0 | 61.5 | 68.2 | 4.0 | 27 / 17.4 | variance/minutes/TOI | 27 min vs 17.4 expected |
| Nico Hischier | under 2.5 shots_on_goal | 77.3 | 60.2 | 74.1 | 3.0 | 17 / — | market qualification | unqualified NHL market; Model 77% vs no-vig 60% |
| Matt Coronato | under 2.5 shots_on_goal | 76.1 | 60.4 | 73.1 | 3.0 | 18 / — | market qualification | unqualified NHL market; Model 76% vs no-vig 60% |
| Ajay Mitchell | under 1.5 threes | 74.4 | 65.4 | 69.5 | 2.0 | 28 / 23.9 | variance/minutes/TOI | 28 min vs 23.9 expected |

## Oct 28 Less board (81 rows)

Result: **53/81 won** · mean Model 60.3% · mean walk-forward calibrated 62.6% · actual 65.4%. Root causes: {'plain noise': 22, 'variance/minutes/TOI': 4, 'model bias': 2}

| Player | Leg | Model % | Books no-vig | Cal % (walk-fwd) | Actual | Min / exp | Cause | Detail |
|---|---|---:|---:|---:|---:|---|---|---|
| Wendell Carter Jr. | under 2.5 assists | 77.4 | 64.8 | 69.6 | 3.0 | 26 / 28.0 | plain noise | normal minutes, small gap |
| Tristan da Silva | under 2.5 threes | 74.7 | 57.0 | 64.6 | 4.0 | 31 / 25.2 | variance/minutes/TOI | 31 min vs 25.2 expected |
| Ajay Mitchell | under 1.5 threes | 74.4 | 63.8 | 68.5 | 2.0 | 28 / 23.9 | variance/minutes/TOI | 28 min vs 23.9 expected |
| LeBron James | under 1.5 threes | 73.5 | 64.8 | 69.0 | 2.0 | 33 / 31.0 | plain noise | normal minutes, small gap |
| Cooper Flagg | under 6.5 assists | 72.8 | 56.6 | 64.0 | 8.0 | 33 / 30.3 | model bias | Model 73% vs no-vig 57% (+16); market was right |
| LaMelo Ball | under 7.5 assists | 72.2 | 54.6 | 62.7 | 8.0 | 28 / 28.5 | model bias | Model 72% vs no-vig 55% (+18); market was right |
| Karl-Anthony Towns | under 1.5 threes | 70.0 | 57.0 | 63.8 | 3.0 | 28 / 31.6 | plain noise | normal minutes, small gap |
| Cooper Flagg | under 1.5 threes | 66.3 | 58.3 | 64.0 | 2.0 | 33 / 30.3 | plain noise | normal minutes, small gap |
| Christian Braun | under 1.5 threes | 65.5 | 62.8 | 66.6 | 3.0 | 36 / 32.4 | plain noise | normal minutes, small gap |
| Desmond Bane | under 3.5 assists | 64.9 | 54.8 | 61.7 | 4.0 | 34 / 28.9 | variance/minutes/TOI | 34 min vs 28.9 expected |
| Derrick Jones Jr. | under 1.5 threes | 63.7 | 60.1 | 64.7 | 3.0 | 28 / 26.0 | plain noise | normal minutes, small gap |
| RJ Barrett | under 3.5 assists | 62.4 | 57.1 | 62.7 | 6.0 | 32 / 31.8 | plain noise | normal minutes, small gap |
| Immanuel Quickley | under 2.5 threes | 61.7 | 53.4 | 60.4 | 4.0 | 29 / 26.3 | plain noise | normal minutes, small gap |
| Jabari Smith Jr. | under 2.5 threes | 60.8 | 64.8 | 67.1 | 3.0 | 30 / 34.4 | plain noise | normal minutes, small gap |
| Andrew Nembhard | under 8.5 assists | 60.4 | 57.4 | 62.6 | 14.0 | 35 / 31.0 | plain noise | normal minutes, small gap |
| Tyrese Maxey | under 2.5 threes | 59.6 | 56.0 | 61.6 | 3.0 | 36 / 35.9 | plain noise | normal minutes, small gap |
| Ja'Kobe Walter | under 2.5 threes | 58.2 | 62.8 | 65.5 | 3.0 | 28 / 27.5 | plain noise | normal minutes, small gap |
| Caleb Wilson | under 1.5 threes | 58.1 | — | 61.1 | 3.0 | 38 / 33.8 | plain noise | normal minutes, small gap |
| Sion James | under 2.5 assists | 57.9 | — | 61.0 | 3.0 | 23 / 23.1 | plain noise | normal minutes, small gap |
| Matisse Thybulle | under 1.5 threes | 54.5 | — | 60.1 | 4.0 | 28 / 23.2 | variance/minutes/TOI | 28 min vs 23.2 expected |
| Pelle Larsson | under 3.5 assists | 53.7 | — | 59.9 | 8.0 | 31 / 30.6 | plain noise | normal minutes, small gap |
| Keaton Wagler | under 1.5 threes | 52.4 | — | 59.6 | 3.0 | 28 / 26.3 | plain noise | normal minutes, small gap |
| Quenton Jackson | under 3.5 assists | 50.3 | — | 59.0 | 6.0 | 14 / 24.0 | plain noise | normal minutes, small gap |
| Ryan Rollins | under 4.5 assists | 47.5 | 55.7 | 59.8 | 5.0 | 17 / 29.9 | plain noise | normal minutes, small gap |
| Aaron Gordon | under 2.5 assists | 47.2 | 50.1 | 56.2 | 3.0 | 31 / 29.8 | plain noise | normal minutes, small gap |
| Yaxel Lendeborg | under 1.5 threes | 46.6 | 51.1 | 56.8 | 2.0 | 35 / 33.2 | plain noise | normal minutes, small gap |
| Jalen Brunson | under 6.5 assists | 45.9 | 53.6 | 58.2 | 7.0 | 35 / 35.0 | plain noise | normal minutes, small gap |
| LeBron James | under 6.5 assists | 45.6 | 51.1 | 56.6 | 10.0 | 33 / 31.0 | plain noise | normal minutes, small gap |

## Kalshi stacks (real, placed earlier by Blaine)

- **soft_stack_$122**: 41/42 legs hit (mean ask 90%). Misses: Austin Reaves 2+ Assists (ask 99¢, actual 1.0, 31 min, margin 16)
- **soft_pg_2000x**: 29/42 legs hit (mean ask 77%). Misses: Brook Lopez 1+ Threes (ask 73¢, actual 0.0, 22 min, margin 16); Jake LaRavia 1+ Threes (ask 70¢, actual 0.0, 35 min, margin 16); Quentin Grimes 1+ Threes (ask 79¢, actual 0.0, 38 min, margin 16); Sandro Mamukelashvili 1+ Threes (ask 77¢, actual 0.0, 30 min, margin 16); Julian Champagnie 2+ Assists (ask 82¢, actual 0.0, 31 min, margin 6); Ace Bailey 2+ Assists (ask 69¢, actual 0.0, 40 min, margin 6); Keyonte George 4+ Assists (ask 86¢, actual 3.0, 37 min, margin 6); Darius Garland 2+ Rebounds (ask 75¢, actual 1.0, 26 min, margin 16); Aday Mara 4+ Rebounds (ask 80¢, actual 3.0, 21 min, margin 24); Cale Makar 1+ Points (ask 62¢, actual 0.0, 26 min, margin 3); Martin Necas 1+ Points (ask 65¢, actual 0.0, 20 min, margin 3); Jack Hughes 1+ Points (ask 62¢, actual 0.0, 21 min, margin 3); William Nylander 1+ Points (ask 66¢, actual 0.0, 22 min, margin 1)
- **live_soft_33x**: 15/20 legs hit (mean ask 86%). Misses: Brandin Podziemski 1+ Threes (ask 76¢, actual 0.0, 32 min, margin 5); Tyler Herro 2+ Assists (ask 77¢, actual 0.0, 27 min, margin 32); Anthony Black 2+ Assists (ask 87¢, actual 1.0, 22 min, margin 30); Trey Murphy III 2+ Rebounds (ask 90¢, actual 1.0, 30 min, margin 13); Jamal Murray 2+ Rebounds (ask 93¢, actual 1.0, 38 min, margin 13)

The 2000x stack died on 13 legs: NHL 1+ points at 62-66¢ (4 misses) and 1+ threes at 70-79¢ (4 misses) are NOT soft legs; they are near coin-flips. Rule: soft = ask ≥ 80¢ AND floor Model ≥ 90%; NHL 1+ point legs excluded.

## Root causes found (systematic) and fixes

1. **Stale NBA baselines (data gap)** — `update_data` only looked back 3 days; scheduler downtime Oct 22–24 lost 45 of 68 2026-27 games, so last-10 windows were mostly March/April 2026 games (e.g. Reaves had 2 current-season games). Fix: backfilled 45 games; lookback now 14 days (`NBA_BOX_LOOKBACK_DAYS`). Counterfactual on Oct 28 NBA contracts: unders Brier .2450 → .2404, overs .2555 → .2543.
2. **Model-vs-market disagreement is mostly model error (winner's curse)** — unders with Model − no-vig ≥ +15: n=318, Model 77.5%, hit **61.6%**, books 54.2%. Big gaps DO beat the books (+7 pts) but are not 80% bets. Where model and books agree (gap 0–8, Model ≥70%) hit 79%. Fix (PROMOTED): `engine/cal_blend.py` logistic blend of logit(Model) and logit(no-vig) per side×league; the unders board now ranks by Calibrated %.
3. **Unqualified NHL markets on the slip** — 4 of 6 slip misses were NHL SOG/points unders (markets failing the Wilson ≥60% gate; NHL SOG LB 55.9%, points 45.4%). Keep them off Less lists.
4. **Soft-floor shape** — see Reaves; floor-specific dispersion used only for alt floors.
5. NBA points unders at Model ≥70% hit only 55% (n=71) vs assists 76% (n=96): lean Less on assists/threes (the two qualified markets), avoid points/PRA unders unless Calibrated % says otherwise.

## Walk-forward OOS (Brier gain vs comparator, event-clustered bootstrap 90% CI)

- holdout 2026-10-22 (n=922, 15 games) blend_side_league_vs_v1_model: +0.0021 [+0.0004, +0.0038], P(gain>0)=0.98
- holdout 2026-10-22 (n=922, 15 games) blend_side_league_vs_market_nv: +0.0016 [+0.0001, +0.0030], P(gain>0)=0.96
- holdout 2026-10-28 (n=1546, 16 games) blend_side_league_vs_v1_model: +0.0050 [+0.0010, +0.0088], P(gain>0)=0.98
- holdout 2026-10-28 (n=1546, 16 games) blend_side_league_vs_market_nv: +0.0005 [-0.0018, +0.0030], P(gain>0)=0.65

See calibration_tables.md for bucket tables (raw vs calibrated, OOS only).
