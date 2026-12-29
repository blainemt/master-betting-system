# CLA-359 scripts

Read-only. Every program below ran as written on 2026-12-27 (7:53–8:05 PM PT) as inline `jq`
(`python3` was refused in this runner). No SQLite database was opened. No result for a game dated
Dec 27 or later was read: the leg table filters on the ticker date before grouping.

## Files

| File | What it is |
|---|---|
| `placed_legs_d26.jsonl` | One row per settled (contract, side) on a placed Kalshi ticket, ticker dates up to 2026-12-26. Same dedup rules as CLA-057 Dataset A (latest `leg_grades` row per ticket, median `side_ask`), plus `gm` (game code) and `ntk` (number of tickets that held the leg). 10,217 rows; 6,356 with an ask of 80–99¢ from Nov 1 (39 dates, 667 games) |

Fields: `t` ticker, `side`, `sport`, `series`, `date`, `gm`, `ask`, `pcal`, `y` (1 = hit), `n_inst`, `ntk`, `g` (first graded time).

## Programs

Input path for every pass: `research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl`.

1. Build (`placed_legs_d26.jsonl`): `grep '"row_type": *"leg_grades"' data/real_kalshi_combos.jsonl | jq -c -s '<CLA-057 step-1 program with tid, gm, ntk added and map(select(.date < "2026-12-27")) before group_by>' > placed_legs_d26.jsonl`. The exact body is in the CLA-359 report, appendix A.
2. Per-series calibration vs ask (report 4.1): `map(select(.ask != null and .ask >= 0.80 and .ask <= 0.99 and .date >= "2026-11-01")) | group_by(.series) | ...` with game-clustered SE `sqrt(sum_g (sum (y-ask))^2) / n`.
3. Series x side with train (<= Dec 19) / test (> Dec 19) halves (report 4.2).
4. Walk-forward series-shrinkage adjustment and veto (report 4.3): for each test date D from Dec 8, family gap `g_f = sum(y-ask)/(n_f+100)`, series gap `g_s = (sum_s + 100 g_f)/(n_s+100)`, `p_adj = clip(ask + g_s, 0.5, 0.995)`; veto when `n_s >= 40 and g_s <= -0.03`.
5. Family x band calibration with train/test and NCAAB-out columns (report 4.4).
6. Same-game pairwise dependence by family pair and same-player flag (report 5.1): standardized residual `z = (y-ask)/sqrt(ask(1-ask))`, `rho = mean(z_a z_b)` over all within-game pairs of distinct placed contracts.
7. Same-game line-line pairs by kind (TOT, TT, SPR, ML) and same series+side (report 5.2).
8. Forward-week test of the two price floors (report 6): legs Dec 20–26, NCAAB out, `drop = R1 if prot and ask < 0.96, R2 if line and ask < 0.85`.
9. Ticket structure counts (report 5.3): ladder duplicates, same-player Protected stacks, max same-game legs per ticket, Dec 1–26 graded tickets.
10. Non-NCAAB line legs by side x band x game/team (report 4.5).
11. Ladder arithmetic (report 7.1): `echo '{}' | jq -c '[ (100,250,500,1000) as $M | (0.85,0.90,0.95) as $p | ...]'`.

Tracker-panel pass (report 4.6) reads `CLA-264_scripts/panel_cls.jsonl` (`qc == "TIGHT"`), grouped by `[.se,.sd]` and mid band.
Dabble pass (report 8) reads `CLA-055_scripts/legs_graded.jsonl`.
