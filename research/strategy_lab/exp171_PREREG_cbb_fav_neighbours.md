# Exp 171 PREREG — lead neighbourhood: NCAAB winner favourites 93-99.5c (SMALL_LEADS #10 / LARGE_PARLAY E3a)

Frozen Dec 3 2026 ~4:15 PM PT, before any neighbour cell is scored. Paper/offline, read-only. Strategy Lab.
Not previously neighbour-tested (Exp 149 covered the 18 grid LEADs + Exp 143/user-named cells, not E3a).

## Data
research/cbb_track_2026-11-30/data/scored_contracts.parquet (last pre-start candle). Valid: 0 < bid <= ask < 1, y in {0,1}, ask-bid <= 0.06.
Each contract gives two sides: YES at a = ask (y), NO at a = 1 - bid (1 - y). r = y - a - 0.07a(1-a) per $1 (unrounded fee).
Slices: DEV = phase development (2025-26 season); HOLD = phase replay_2026, PT day Nov 1-27 2026.
Do NOT read any CBB outcome on or after Dec 1 2026 (IDEA-97 forward lock). No forward slice is used.
Game-cluster bootstrap B=4000, seed 171; 95% CI; z = mean / bootstrap SD.

## Cells (12, all sides with a in band unless stated)
- L0 lead: winner, a in [.93, .995]
- N1 winner [.90,.93); N2 winner [.85,.90); N3 winner [.80,.85)
- N4 spread [.93,.995]; N5 total [.93,.995]; N6 spread [.90,.93); N7 total [.90,.93)
- N8a lead YES side only; N8b lead NO side only
- N9 lead with ask-bid <= .02
- N10 lead, regular season only (min prior games of both teams >= 5, games.parquet, as Exp 166)

## Rule (fixed now)
REPLICATED only if all hold: L0 HOLD CI lower > 0; L0 DEV CI lower > 0 (independent season); >= 2/3 of N1-N7 have the same sign as L0 in HOLD; L0 HOLD |z| >= 3.73 (non-grid Bonferroni at m ~283). Else NOT REPLICATED. Neighbour CIs are reported, not pass/fail.
Also reported, not counted (already in grid m): leg_selection_grid_cells.csv period winner cells (nba 1H_WIN/1Q_WIN, nhl 1P_WIN) at ask .90-.99.
m: +12.
