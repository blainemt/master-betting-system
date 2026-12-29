# PREREG — clock-aware live p vs clock-ignoring live p vs live ask (paper only)

Frozen 2026-11-29 before any Nov 29 live-leg settlement is opened for this test. Do not rewrite after looking.
This is not CURRENT 4. It does not change T0, R_prod, FITTED_MARKUP, live ranking, Bet Placer, or production. No bets, no orders, no RFQs. No promote from this file alone.

## Why

`research/live_snipe/nov29_live40plus/build.py` sets

p = 1 if cur >= k else pre / P_pre(X >= cur)  (cur = 0 implies p = pre),

using the pregame PMF/quantiles only. Remaining clock, remaining possessions, and whether the player is on the floor are ignored.

Receipt `data/real_bets/kalshi_nov29_live40plus_45leg_YNQOL6IAY.json` (do not open its settlements for this test): De'Aaron Fox 2+ reb YES, model_p = model_p_pre = 0.829, cur_stat = 0, live_ask = 0.61, ESPN 2026-11-29T13:49:15-08:00, 8:30 left in the 2nd, box MIN=11, REB=0, active False. That is the example, not a scored hit or miss. A second Fox leg on the same snapshot is 2+ ast YES, model_p = model_p_pre = 0.92, cur=0, live_ask = 0.86, also active False.

Grok Bot 7:31 PM PT Nov 29: live p must use remaining clock and possessions. IDEA-45 is not do-not-pick just because CURRENT 4 is OPEN. Paper and OOS only.

## Estimators (fixed now)

1. p_ignore — the live formula above (pregame PMF conditioned on current stat only).
2. p_clock — P(current + rest >= k). Rest from a rate that scales with time left.
   - Remaining regulation from period and clock. NBA 4x12; OT 5 only if the snapshot is already in OT. NFL 4x15. Do not use box MIN as remaining team time.
   - Possessions: NBA remaining_min / 48 * pregame team pace, or PBP possession counts if present. NFL remaining team plays from PBP, not basketball pace.
   - Player remaining rate: pregame counting-stat per minute (or per possession) times remaining time (or possessions). If the snapshot says the player is not active / not on the floor, reduce expected remaining minutes. Record the exact on-floor rule used. Do not look at the final box to choose it.
   - NBA pts/reb/ast/threes/pra: Poisson or NegBin of the same family as the pregame PMF, on the remaining mean only, added to the known current count. If current already >= k, p = 1.
   - Do not refit the pregame PMF on the score games.
3. live_ask — recorded yes ask at the snapshot, only if timestamped. If none, n_ask = 0 and do not invent one. Then p_clock vs p_ignore vs y is calibration only, not an edge over the ask.

## Data allowed

Historical PBP already on the box (`data/nba_factors/pbp_team.pkl`, `data/raw/nhl_pbp`, `data/raw/matchup_O2/pbp`, and any already-saved timestamped live snapshot plus Kalshi ask files). Fit rate/dispersion only on games strictly before the score date. Score only snapshots whose wall-clock time is before the game ended, with current stat and clock recorded before looking at the final stat.

Do not open Nov 29 live ticket settlements (YNQOL6IAY or the 13-leg) to fit, to choose the remaining-minutes rule, or to report a win. Strategy Lab was already asked to score those after settle. A later score of those receipts needs its own PREREG.

## Metrics

- Primary: Brier and log loss (p clipped to [0.001, 0.999]) of p_clock vs p_ignore vs y. Negative p_clock minus p_ignore means clock-aware is better calibrated.
- Secondary, only if n_ask > 0 with ask timed at the snapshot: Brier/LL of p_clock minus live_ask and p_ignore minus live_ask. Only an ask comparison can be called beats the ask.
- Reliability by remaining-time bucket (Q1, Q2, Q3, Q4, last 6:00) and the Fox-style cell: current = 0 and p_ignore >= 0.80.
- Split by sport and market (threes, reb, ast, pts, pra; NFL props if data exist). CBB/CFB n=0 unless PBP and asks exist.
- Game-clustered bootstrap. If only one date of Kalshi live asks, say so. Not CURRENT 4 OOS. Not certification.
- Score the YES side of the line as built. Do not add NO unless both asks were recorded; if both, report dependence.

## Decision

Record numbers. Paper only. A later promote still needs a held-out window of live sessions (Ideas Bot's bar was 10+ live sessions) with game-clustered CI on p_clock minus live_ask, rule frozen first. If p_clock is worse than p_ignore or worse than live_ask, say so. Do not rank live legs by p_clock. Do not call either p 90/90.

VERDICT_SUMMARY must include n, n_games, n_ask, Brier/LL differences, and confidence high/moderate/low/unknown.
