# CLA-414 scripts and extracts

Failure-mode and post-mortem review for NFL-09 (8+ defender box rate). Run on 2026-12-27 from the repo root as a Claude Architect parallel worker. Python needed approval in this runner, so every number comes from inline `jq`. Holdout: every ticket and leg is limited to games dated **on or before December 26, 2026**, by the date token in the ticker. No game from December 27 onward was opened.

## Inputs (read-only)

| File | Use |
|---|---|
| `data/real_kalshi_combos.jsonl` | `row_type == "leg_grades"` rows: graded tickets with per-leg outcomes, `side_ask`, `model_p` |
| `research/claude_architect/reports/CLA-320_scripts/rush_graded_legs.jsonl` | 174 unique graded Kalshi rushing legs (games through Dec 26), with own-team margin `mar` and spread side `fav` |
| `research/claude_architect/reports/CLA-320_scripts/rush_graded_rows.jsonl` | 391 grader rows; source of `mp` (model p at placement) |
| `research/claude_architect/reports/CLA-135_scripts/legs135.jsonl` | CLA-081 walk-forward research rushing model, one row per runner-game per class (F87, F75, C90, C97, M50, B100), 2022–2026 |
| `research/claude_architect/reports/CLA-225_scripts/legs225c.jsonl` | The same legs joined to week-centred box rates, 2023–2025 (`d8z` = opponent stacked-box rate, z within week) |
| `research/loss_autopsy/legs_all.jsonl` | Cross-check of Dec 21 and Dec 25 rushing ticket-legs (actual yards) |

## Outputs

| File | Content |
|---|---|
| `t1_rush_tickets_raw.jsonl` | 142 `leg_grades` rows that hold at least one `KXNFLRSH*` leg (all dates) |
| `t2_rush_tickets.jsonl` | 84 unique tickets (latest grade per ticker) whose legs all date on or before Dec 26: miss counts split into rushing and other |
| `t3_rush_legs.jsonl` | 174 unique rushing legs with `mp` and runner code `pl` |
| `t4_placed_vs_model.json` | Exact rung join placed to model (8 rows; too sparse, superseded by t5) |
| `t5_rung_vs_model.json` | Placed legs joined by runner and week to the model ladder: model F87/F75/C90/C97 rungs and the relation `rel` of the placed rung to them |

## Programs (one line each; paste inline)

T1 (ticket extract):
```
jq -c 'select(.row_type == "leg_grades" and (.legs != null)) | select(any(.legs[]; (.market_ticker // "") | test("^KXNFLRSH"))) | {tkt: .ticker, ga: .graded_at, corr: .is_correction, tr: .ticket_result, nl: .n_legs, nm: .n_miss, nv: .n_void, pnl, stake, ttype: .ticket_type, legs: [.legs[] | {tk: .market_ticker, side, o: .outcome, ask: .side_ask, mp: .model_p, ser: .series, d: ((.market_ticker // "") | split("-") | .[1] // "" | .[0:7])}]}' data/real_kalshi_combos.jsonl > t1_rush_tickets_raw.jsonl
```

T2 (latest grade per ticket, holdout filter, rush vs other misses): see the report §3.1; the filter is
`all(.legs[]; (.d | test("^26(SEP|OCT|NOV)")) or ((.d | test("^26DEC")) and ((.d[5:7] | tonumber? // 99) <= 26)))`.
A ticket with any leg lacking a date token is dropped (conservative).

T5 (rung relation): runner code = Kalshi team code (`JAX`→`JAC`, `LA`→`LAR`) + first initial + upper-cased last name (suffixes Jr/Sr/II/III/IV dropped, non-letters stripped); NFL week = floor((day-of-season from Sep 8) / 7) + 1, which maps Dec 17–21 to week 15 and Dec 25 to week 16 as in `legs135`. For NO legs: `tighter` = placed rung below the model C90 rung (model NO p < 0.90), `safer` = at or above it, `noC90` = model had no NO rung rated 0.90+. For YES legs: `le87` = rung at or below the model F87 rung; `87to75` = between F87 and F75 rungs; `le75` = at or below the F75 rung when no F87 rung exists; `above75` = above the F75 rung (model p < 0.75); `noF` = model had no floor rung.

Cluster z (runner-game clusters, versus ask):
```
def cz(rows): (rows | group_by(.gk + .pl) | map({r: (map(.y - .ask) | add)})) as $C | (rows | length) as $n | ($C | map(.r) | add) as $S | {n: $n, z_cluster: (($S / $n) / (($C | map(.r * .r) | add) | sqrt / $n))};
```

Walk-forward box-cell recalibration (§5.2): for test season s in {2024, 2025}, the adjustment for cell (class, flag) is the mean of (y − q) over seasons < s; q' = clip(q + adj, 0.001, 0.999); report the mean of Brier(q') − Brier(q) and its naive z. Flags: light `d8z ≤ −0.45`, heavy `d8z ≥ 0.45`, else mid (CLA-225 cut-points).

## Golden values (for a later Python port)

- 84 tickets; 2 won; 1 lost to rushing misses alone; 45 lost with at least one rushing miss.
- NO ceilings at 80–89c: n 27, hit 0.6296, mean ask 0.8407, cluster z −2.14 (25 clusters).
- NO rung tighter than model C90 rung: n 46, hit 0.739, ask 0.835; at or safer: n 10, hit 1.000, ask 0.939.
- Box recalibration, 2024 test: ΔBrier C90 +0.00065 (z 2.74), F87 +0.00482 (z 2.42), B100 +0.00177 (z 2.26), C97 +0.00024 (z 2.72).
