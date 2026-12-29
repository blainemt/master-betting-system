# Alt-ladder leg finder + alt-parlay builder: preregistration (Nov 23, 2026, 6:48 PM PT, written before any blend/backtest result was viewed)

Trigger: Blaine [t1225u] "the goal should be to win not create long shot parlays... you could've put alted parlays in".
Only thing seen before writing this: rungs.parquet extraction sanity check (outcome recompute matches 100%; raw ask-vs-hit in the 75%+ band per sport).

## Data
- `rungs.parquet`: every graded Kalshi rung in master.db pick_log (venue Kalshi, result win/loss), joined to events; one row per leg_key = the LAST snapshot shown >=15 min before start (decision-time proxy). Oct 21 - Nov 23, 2026.
- Game model probability is recomputed here (pick_log has no game model_prob): joint-team-scores-recovery-v1, refit weekly on all games strictly before the week (history = box archives + master.db events scores).
- Prop model probability = pick_log model_prob (production prop model at the time). Rows without it fall back to market-only calibration.

## Split (fixed)
- TRAIN slates: 2026-10-21 .. 2026-11-08. TEST slates: 2026-11-09 .. 2026-11-23 (never used for fitting or rule tuning).
- NBA injury coefficients: fitted only on 2024-25 + 2025-26 seasons (box-score proxy: rotation player who did not play). Applied on 2026-27 with PREGAME official-report status (Out/Doubtful, latest report fetched >=15 min before tip).
- NHL goalie coefficient: fitted only on 2023-24 (+ any pre-2026-11-09 games); applied on 2026-27 using the actual starter (disclosed leak: starters are usually confirmed by T-60 but not always).
- Secondary: expanding weekly walk-forward over all slates after the first week (reported, not used for promotion).

## Models compared on TEST (per sport, per family game|prop)
M0 ask (market only), M1 raw model, M2 raw model + injury/goalie, M3 Benter blend logit(p)=a+b*logit(model)+c*logit(ask) (+ injury shift inside model), M4 market-only Platt (b=0).
Calibrated Model % = M3 where a model exists, else M4. Fitted on TRAIN only, L2=1.

## Leg rule (fixed)
cal_p >= 0.75 AND cal_p - ask >= fee + 0.01 where fee = 0.07*ask*(1-ask). One rung per (game, market, side) = the softest (largest cal_p - ask). Max 1 rung per player.

## Parlay rule (fixed)
Per slate, greedy by edge: up to 2 tickets, disjoint games, 4-7 legs each, <=2 legs per game.
Joint = product across games; within a game, pairwise P(A&B)=pA*pB + rho*sqrt(pA(1-pA)pB(1-pB)) with rho fitted on TRAIN same-game leg pairs by family pair (game-game / game-prop / prop-prop) (game-game totals/spreads computed from the score simulation when both are game lines).
Price = product of asks; executed multiplier = fill * 1/price, fill = 0.90 (ledger: multi-game 82-103% of posted); also report fill 1.0 and 0.80. Ticket placed only if cal joint * multiplier > 1.

## Promotion (fixed, Bonferroni over 6 cells = 3 sports x 2 families, alpha=0.05/6)
A sport/family is PROMOTED to the live builder only if on TEST: (1) qualifying single legs have ROI after fee > 0 with game-clustered bootstrap one-sided p < 0.0083, AND (2) M3 beats M0 on Brier for all rows in that cell, AND (3) n_games >= 20.
Parlay results are descriptive (too few tickets for significance). Cells that fail run in SHADOW (logged, not placed). If no cell is promoted the live builder places nothing and says so.
Injury adjustment is PROMOTED into the NBA game model only if M2 beats M1 on TEST log loss for NBA game rungs (game-clustered bootstrap p<0.05).

## Amendment 1 (6:52 PM PT, before any result viewed)
- NBA box scores on disk cover 2023-24 and 2024-25 (2025-26 boxes were archived to Drive). Injury coefficients are fitted on 2023-24 + 2024-25 instead. Still fully before TEST.
- NHL: only 2023-24 history is local; 2026-27 boxes fetched from api-web.nhle.com (public, 1 req/s) into nhl_box_2026/ for the current-season goalie starters.
- Current-season (2026-27) game history comes from master.db events (completed scores); prior seasons from the box/scoreboard archives.

## Amendment 2 (7:05 PM PT, after seeing TRAIN-only coefficients, before any TEST result)
- Bug fix: NBA player values used the team's last 15 games even across the off-season, so departed players counted as "absent" in the first weeks (mean lost value 22.9 pts/team-game). Values now use only team games in the prior 40 days. Refit on TRAIN seasons only.
- NHL goalie slope came out with the wrong sign on 2023-24 (k=-0.33). Not tuned further; it goes to TEST as preregistered and is reported as-is.

## Amendment 3 (7:10 PM PT, after a pooled ask-vs-hit table, before any TEST model/blend result)
- Data hygiene: ~13k game rungs carry ask 0.99 with ~55% hit rate (empty-book placeholder asks, not real offers). Rows with ask >= 0.97 or <= 0.03 are dropped everywhere; the leg finder also refuses them.
- Exploratory only (NOT promotable, because the pattern was seen in pooled train+test data): Kalshi game rungs look side-biased (NBA away spreads and overs hit below their ask, home spreads and unders at/above). A side-aware blend (M5: + side dummies) is reported as exploratory and must replicate on future slates before use.
