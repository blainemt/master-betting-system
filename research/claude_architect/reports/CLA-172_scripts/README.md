# CLA-172 scripts and extracts

Written 2026-12-27 for `research/claude_architect/reports/cla-172_walk_forward_validation_2_booster_leg_counts.md`.
Everything here reads JSONL, JSON or CSV only. No database was opened and nothing outside this folder and the report was written.

## Runner note

In this run (prompt opening "You are the frontier Chief Quant & Pre-Live Auditor (Claude) … Brief CLA-172", log `research/claude_architect/logs/CLA-172_<stamp>.json`) `python3 /abs/path/script.py` ran, with pandas, numpy, scipy, sklearn and pyarrow. Write the script with the file tool first. Refused: `mkdir … && cat > file << EOF … && python3 …` in one command, a heredoc Python body chained after `date &&`, and `git -C`. A write guard (`research/claude_architect/write_guard_hook.py`) allows writes only under `research/claude_architect/reports`, so no memory note could be saved; this README carries the reusable facts instead. The brief took about 25 minutes.

## Files

| File | Content |
|---|---|
| `build_panel.py` | Builds `panel.jsonl` from `research/forward_tracker/log.jsonl` and `results.jsonl` (about 40 s) |
| `panel.jsonl` | 32,773 tracker legs at the last pre-tip quote (31,103 graded, Dec 3–26 2026; NBA props, NHL points, NCAAB lines): `l` leg, `tk` ticker, `sp`, `mk`, `sd`, `th`, `pl` player, `tm` team, `g` ESPN game id, `ev`, `d` slate date, `tip`, `t` quote time, `lead` minutes, `a` ask, `b` bid, `mp`, `cp`, `y` (null when ungraded) |
| `analysis.py` | A slate counts; B definition reliability; C count features (terciles, walk-forward logistic); D ICC and pair table; E pseudo-tickets; F placed legs by class; G tickets by leg count; H tail totals (2026-27) |
| `analysis2.py` | I Dec 26 tracker against the GB-145 snapshot; J ticket survival and walk-forward count forecast; K tail totals by slate size (`tail_test`, five sports); L Dabble slips; M fully graded Dec 26 tickets; P payout retention by band |
| `analysis3.py` | Dec 26 game states, slate miss dispersion, quote lead time |
| `analysis4.py` | NCAAF tail totals (imports `tail_test`) |
| `analysis5.py` | Dec 26 leg-level holdout from `CLA-171_scripts/dec26_legs.jsonl` |
| `cla172_booster_inventory.py` | Prototype, executed: `--selftest` prints `SELFTEST PASS`; `--replay` writes `shadow_inventory_replay.jsonl` |
| `shadow_inventory_replay.jsonl` | 161 shadow rows (slate × sport × class) with realised misses |
| `A_slate_counts.csv`, `C_slate_expected_vs_realised.csv`, `F_placed_booster_legs.jsonl`, `G_tickets.csv`, `J_tickets_survival.csv` | Tables behind report sections 3, 4, 7, 8 |

Run each script by full path from the repo root, for example `python3 research/claude_architect/reports/CLA-172_scripts/analysis.py C D` (section letters are optional).

## Measured, so later briefs need not re-derive it

- No count feature (sides per game, player, ladder, slate; rung position; slate size for tail totals) beats the mid out of sample. Best Brier change −0.00006 on 0.069.
- Counting at the ask understates misses by 11–18%; the mid is within 3%. Sides wider than 5c asked at 80–98c hit 72% (363 legs).
- NBA 90–98c pairs, both-miss ratio to independence: same ladder 11, same player 1.5, same game other player 0.97, other game 1.00. NCAAB line residual ICC within game 0.109.
- Raw sides to independent units: 26% in the tracker replay. Dec 26 holdout: 330 in-band placed legs on 156 units; same-unit pairs double-missed 17 times against 4 expected.
- GB-145 Dec 26 counts: 7% barred YES props, 9% NO sides of `*PROT` markets, 35% game-line rungs; 1 of 8 NBA and 3 of 11 NHL games were still pre-game at the snapshot.
- Payout lift per unit of miss risk (NBA + NHL): 0.70 at 95–98c, 1.05 at 90–94c, 1.11 at 85–89c, 1.16 at 80–84c. Legs for an even chance of at most one miss: 8, 12, 19, 30 by band from 80–84c up.
- NHL NO Over 9.5 on slates of nine or more games looks 3.4 points weak inside 2026-27 and is exactly on rate over four seasons: no big-slate veto.

## Traps

- `CLA-101_scripts/tickets.jsonl`: stake and pnl are on different bases for some tickets (loss exceeds stake in two leg-count buckets).
- Partly graded tickets are biased: a NO leg finalises early only when it misses. Use fully graded tickets or CLA-171's `dec26_legs.jsonl`.
- The tracker logs only legs with model or calibrated probability ≥ 0.70 and has no size field, so it cannot reproduce a quoted-universe count or test "size ≥ 5".
- Rank-based thirds on a feature that is almost always 1 (NBA `n_lad`, `rung_pos`) split ties arbitrarily; read only the top third.
