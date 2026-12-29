# CLA-749 scripts: cross-sport transfer of CLA-721 leg rules

Every number came from inline `jq` run on Dec 28, 2026, 09:06–09:20 PT. Python was not used. No SQLite DB was opened, and no result for a game on or after Dec 27, 2026 was read (pool snapshots hold quotes only). Run with absolute paths and no `cd`. Paths below are relative to `research/claude_architect/reports/`.

## Files

| File | Built from | Fields |
|---|---|---|
| `u749.jsonl` | `CLA-461_scripts/tl3.jsonl` (hit/miss only, gd ≤ 2026-12-26), grouped by (mt, sd) | gd, sp, g, mt, sd, ser, stat (PROT removed), prot, pl (ticker token 3 for nba/nfl/nhl), side (A/H from game token), a (mean ask over tickets), y, ntk |
| `p1_placed_pair_dependence.jsonl` | u749, within-game pairs of legs with an ask | sp, rel, pairs, games, r, se (game-clustered), dm, edm |
| `p2_same_player_group_allhit.json` | u749, (g, pl) groups of ≥ 2 legs | groups, allhit_obs, allhit_exp_ask, allhit_exp_cal, z_cal |
| `nfl_pg.jsonl` | `data/raw/nfl_week_2023..2025.csv`, REG season, QB/RB/WR/TE. Quoted fields are stripped with `gsub("\"[^\"]*\"";"")`, and columns are taken by index (0 player_id, 3 position, 6 season, 7 week, 8 season_type, 9 game_id, 10 team, 14 passing_yards, 32 carries, 33 rushing_yards, 44 receptions, 45 targets, 46 receiving_yards) | pid, pos, s, wk, gid, tm, py, car, ry, rec, tg, rcy |
| `nfl_z.jsonl` | nfl_pg: in-season prior mean/SD over ≥ 4 earlier games; eligibility thresholds QB py 180, RB ry 40, rcy 35, rec 3 | z_py, z_ry, z_rcy, z_rec |
| `nfl_box_pairs.jsonl` | nfl_z: within-game item pairs (n ≥ 150) | k (relation:pos.stat~pos.stat), n, r, se, lowtail_ratio, hightail_ratio, r_2025 |
| `nba_box_pairs.jsonl` | `CLA-067_scripts/pg.jsonl`, same z method (pts 10, reb 4, ast 3, tpm 1.5) | k, n, r, se, lowtail_ratio |
| `pool_supply_by_sport.jsonl` | `data/prewarm_pool/pool_*.json` (92 snapshots) | ts, out[] per sport: n_anc, L_anc, n_bst, L_bst (log multiplier), k_anc, k_bst, prot_lt96 |

## Programs, as run

Key programs, in report order:
- **§4.1 pair table:** the `p1` command.
- **§4.2 stat-pair detail:** the same pair loop keyed by `stat/side~stat/side`, ≥ 60 pairs.
- **§4.4.1 group tests:** the `p2` command, plus the NHL team PTS-NO variant grouped by `[.g,.side]` with ≥ 2 distinct players.
- **§4.4.2 marginal by stack type:** grouped by `[.g,.pl]`; single, cross_stat or nested; pre-Dec vs Dec.
- **§4.4.3 walk-forward:** c and r fitted on gd < 2026-12-01; December groups forecast with Π p · Π(1 + r√(q_i q_j / p_i p_j)), p capped at 0.995 and the product at 0.999; paired Brier difference with SE.
- **§4.4.3 markup:** `ticket_px.jsonl` + `tl3.jsonl` streamed together and branched on `has("px")`; tickets with every ask known and ≥ 4 legs; m = (ln px − Σ ln a)/n.
- **§4.6 supply:**
  - Anchors: kind `prot_prop`, side yes, ask ≥ 0.96, width ≤ 2¢ (variants: any width; ask ≥ 0.90), the max-mid rung per player token.
  - Boosters: non-prop, mid ≥ 0.90, width ≤ 4¢, τ ≤ 1.25 (variants: no τ cap; no game cap), the min-τ leg per (game, series), at most 2 per game by τ.

The full one-line programs are in the session transcript. They can be rebuilt from the definitions above. Every one is a single-line `jq -s -c` with no `#` and no single quotes inside.

## Look count (multiple-testing ledger)

About 210 cells were inspected:
- 25 placed pair cells;
- ~95 stat-pair cells;
- 50 NFL box cells;
- 14 NBA box cells;
- 20 game-line series-pair cells;
- 7 group tests;
- 18 marginal cells;
- 4 walk-forward fits;
- 1 markup slope.

Holm's first step needs |z| > ~3.7. Survivors are listed in report §8.7.
