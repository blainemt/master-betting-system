# Deep-NO-rung combo: live status, backtest, scale-up options (written Sun Nov 22 2026, ~3:40 PM PT)
Paper/read-only. No orders, no RFQs. Code + raw output: `no_combo/backtest_no_combo.py`, `no_combo/backtest_no_combo.json`, `no_combo/tiers.txt`.

## 1. Live status of Nov 22 tickets (Kalshi API GETs, ~3:30 PM PT)
Balance <redacted> cash; open positions = T3 (6.49 payout) and T2 (6.23 payout). Blaine's screenshot "$6.49 / $6.23" = our T3 and T2.
| Ticket | Legs | Hit | Lost | Pending | Combo | Remaining games |
|---|---|---|---|---|---|---|
| T1 (4.23x, $1.40 -> $5.94) | 21 (19 NO, 2 YES) | 15 | 1 | 5 | **finalized NO (lost)** | lost on the YES floor leg "Kyle Monangai 20+ rush yds" |
| T2 (4.16x, $1.50 -> $6.23) | 22 (all NO) | 14 | 0 | 8 | active | NYJ@LAC, LV@DEN, JAX@NYG (late), MIN@SF (SNF 5:20 PM PT) |
| T3 (4.33x, $1.50 -> $6.49) | 22 (21 NO) | 15 | 0 | 7 | active | NYJ@LAC, LV@DEN, JAX@NYG, MIN@SF (SNF) |
Note: the only loss so far is a YES "floor" leg, consistent with the YES-floor -5.8% finding.

## 2. Backtest: NO legs on high player-prop rungs (last pregame ask <=6h before start, settled; props only)
Per leg, cost = ask + 0.07*P*(1-P). SE clustered by game. Split: NFL disc < Nov 13 <= hold; NBA/NHL split Nov 10.
| League | NO ask band | n | games | hit | avg ask | hit - cost | 90% LCB | hit/ask |
|---|---|---|---|---|---|---|---|---|
| NFL | 0.90-0.98 all | 1,922 | 116 | 93.6% | 93.9% | -0.72pp | -1.78pp | 0.9966 |
| NFL | 0.90-0.98 disc / hold | 1,023 / 899 | 60 / 56 | 93.8 / 93.3% | 93.9 / 94.0% | -0.45 / -1.02pp | -2.0 / -2.4 | |
| NFL | 0.90-0.94 | 835 | 115 | 92.2% | 91.7% | +0.02pp | -1.24 | 1.006 |
| NFL | 0.94-0.97 | 760 | 113 | 94.3% | 95.1% | -1.06pp | -2.31 | 0.992 |
| NFL | 0.97-0.99 | 623 | 108 | 96.6% | 97.5% | -1.02pp | -1.98 | 0.991 |
| NFL receptions NO 0.90-0.98 | | 585 | | 95.2% | 94.1% | +0.76pp | -0.72 | 1.012 (post-hoc subgroup) |
| NFL pass yds NO 0.90-0.98 | | 119 | | 91.6% | 94.0% | -2.83pp | -7.7 | |
| NBA | 0.90-0.98 | 5,424 | 774 | 90.3% | 93.6% | -3.76pp | -4.35 | 0.964 (both splits negative) |
| NHL | 0.90-0.98 | 4,423 | 324 | 91.2% | 94.0% | -3.11pp | -3.71 | 0.971 (both splits negative) |
NBA deep-NO markets carry ~6c of combined spread (yes_ask+no_ask = 1.063 vs 1.021 NFL); buying the NO side there pays that vig.
**Big caveat on NFL:** the snapshot DB has only two full Sundays (Nov 1, Nov 15; Nov 8 missing) plus primetime games -> effectively ~2 slates.

### Combo simulation (real joint outcomes, random 15-45 leg tickets per slate, <=2 or <=4 legs/game, 1 leg/player)
Every tier lost money in every league and split. Examples (hold split, <=2/game):
- NFL 22 legs 0.90-0.98: avg 3.8x, win 19.5% vs 26.3% implied, EV -27% (1 slate only, no real CI).
- NBA 22 legs: 4.2x, win 10.7% vs 23.9%, EV -56% +/-7% (12 slates). NHL 22 legs: 3.95x, win 14% vs 25%, EV -46% +/-12% (7 slates).
- 30-45 leg (6-39x) tickets: EV -30% to -78% everywhere.

## 3. Scale-up options (NFL; EV = r^k scaled by the price, RFQ fill ~98.3% of product-of-asks, combo fee once)
r = per-leg hit/ask. Point r = 0.9966 (NFL all); +/-1 SE = 0.9878 / 1.0054; optimistic 1.0117 = receptions-only subgroup.
| Tier | Legs @ avg NO 0.938 | Payout | True win p (point) | EV point | EV range (-1SE .. +1SE) |
|---|---|---|---|---|---|
| (a) ~4x, bigger stake | 22 | ~3.8-4.3x | ~23% | **-13%** | -29% .. +5% |
| (b) 10x | 36 (or 22 @ avg 0.90) | ~9.3x | ~9% | -18% (-14%) | -41% .. +12% |
| (b) 25x | 50 | ~23x | ~3.4% | -22% | -50% .. +21% |
| (b) 50x | 61 (needs ~5/game) | ~46x | ~1.6% | -25% | -56% .. +28% |
Longer tickets compound the per-leg shortfall; reaching 50x on one NFL Sunday forces ~5 legs/game (same-game correlation, worse fills).
(a) Scaling stake on a -13% point-EV ticket just scales the expected loss; cash is <redacted> now anyway.

### (c) Tomorrow (Mon Nov 23)
- NFL: only MNF CIN @ WAS: 55 deep-NO rungs (27 rec yds, 16 rec, 8 rush, 4 pass) — all one game = same-game stack, fills ~12% of posted historically. Not usable for this construction.
- NBA / NHL Nov 23 props not listed yet as of 3:35 PM PT, and historically both are clearly negative (-3 to -4pp per leg). Do not use.
- Next viable slate: Sun Nov 29 NFL main slate (~680 deep-NO rungs, 13ish games).

## Recommendation / construction rule (if Blaine keeps playing this for fun)
1. NFL only, multi-game Sunday slates; NO ask 0.90-0.95 (the 0.95+ rungs underperform); prefer receptions / receiving-yds NO; avoid pass-yds NO.
2. Max 2 legs per game, 1 leg per player, ~20-22 legs (~4x). No YES floor legs mixed in.
3. Keep $1.50 fee-inclusive stakes; do not scale stake or extend to 10-50x until P4 passes.
4. Skip MNF-only and NBA/NHL versions.

## Verdict
**Not an edge. Unproven at best, and the point estimate is negative** (NFL per-leg -0.72pp, LCB -1.78pp; ticket EV ~ -13%).
Today's T2/T3 running well is consistent with the ~23% win rate a fair 4x ticket has; it isn't evidence of edge.
NBA/NHL versions are negative with n>4,000 each.

## P4 preregistration (frozen Sun Nov 22 2026 ~3:40 PM PT, before MNF Nov 23 kickoff)
Cohort: every NFL Kalshi player-prop ladder NO with last pregame ask in [0.90, 0.98), quote <=6h pre-kickoff, kickoff >= 2026-11-23T00:00Z (after tonight) through 2026-12-21.
Primary: all such legs; secondary: receptions-only. Go rule: n >= 200 forward legs AND >= 3 Sunday slates AND ROI at ask+fee > 0 AND one-sided 90% LCB (game-clustered) of (hit - cost) > 0.
Grade with ladder_calib.py-style settlement pulls (public endpoint). Paper only.
