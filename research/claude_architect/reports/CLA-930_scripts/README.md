# CLA-930 scripts and outputs

Report: `../cla-930_walk_forward_validation_charted_transition_and_half_court_po.md`

Built December 30, 2026 with inline `jq` only (`python3 -c` is refused in this runner, and so is `jq -f`). The two `.jq` files are records of programs that were pasted inline; `cla930_ptype_guard.py` was written and never executed. Newest game outcome used: December 25, 2026. Nothing dated December 27, 2026 or later was read.

## Sources (read-only)

- `data/nba_factors/summary_slim/*.json`: 2025-26 NBA play-by-play. Plays carry `p` period, `c` clock, `t` type, `x` text, `h`/`a` running score, `tm` team id, `ath[]`.
- `../CLA-628_scripts/half_nba.jsonl`: CLA-254 possession-type table for 2026-27 by half (344 games through Dec 25).
- `../CLA-911_scripts/s5_floor_a/b.jsonl`, `s5_ceil_12/3/4/5/6.jsonl`: out-of-fold points leg rows with baseline `p0` (for ceilings `p0` is the chance of reaching the rung, so the NO side is `1 - p0` and hits when `y == 0`).
- `../CLA-628_scripts/j628.jsonl` (real Kalshi legs, `ml` last mid for the leg's side, `x` CLA-254 features) and `g628_nba.jsonl` (`tc` closing total, `ft` final total).

## Stages

| Stage | Command shape | Output |
|---|---|---|
| A | `cat summary_slim/*.json \| jq -c '<stage_a_slim.jq>'` | `s1b_2526.jsonl` (2,466 team-game rows; about 90 s) |
| A' | `jq -s` over `half_nba.jsonl`: pair the two rows of a game, sum `c1`+`c2` per type, `pts = p1+p2`, `tp = tp1+tp2` | `s1_2627.jsonl` (688 rows) |
| B | `cat s1b_2526.jsonl s1_2627.jsonl \| jq -s -c '<stage_b_asof2.jq>'` | `s2b_asof.jsonl` (35,894 rows: `rt:"t"` team-game, `rt:"p"` player-game) |
| C | `cat s2b_asof.jsonl <seven s5 files> \| jq -c -n 'foreach inputs ...'`: build a `g\|id` lookup from the `rt:"p"` rows, then emit each leg row with `tp` (= `trp_c`), `trc`, `hlc`, `oac`, `tsc`, `odc`, `opc`, `ohc`, `gp` | `legs930b.jsonl` (88,131 rows; 87,279 with features) |

Stage B filter note: the two misfiled October 2026 games in `s1b_2526.jsonl` carry `s:"2627"` and a `dr` field; stage B drops them because the same games are already in `s1_2627.jsonl`.

## Analysis passes (all `jq -s` on `legs930b.jsonl` unless stated)

Row prep used everywhere: floors `q = p0, w = y`; ceilings `q = 1 - p0, w = 1 - y`; residual `r = w - q`; season `2627` if fold `B == 6`, else `2526`; flag `tp >= 0.05`.

| Output | Definition |
|---|---|
| `a1_cells.jsonl` | Bands of `q` (0.75, 0.85, 0.90, 0.96). Contrast = mean r flagged − mean r unflagged; SE = sqrt of the sum over dates of (flagged residual sum / n_f − unflagged residual sum / n_u)² |
| `a4_s1band.json` | Same contrast on floors with 0.85 ≤ q < 0.96; pooled, by season, one leg per player-game (highest rung), stars (`m20 >= 18`), role players, rungs 5 and 10 |
| `a3_slopes.jsonl` | One-step slope: x = feature standardised within the cell; c = Σ x r / Σ x² q(1−q); SE = sqrt(Σ over dates of (Σ x r)²) / Σ x² q(1−q) |
| `a5_controls.jsonl` | Same with three features jointly (`oac`, `odc`, `opc`): 3×3 information matrix, cofactor inverse, date-clustered sandwich |
| `a2_wf.jsonl` | For test fold B = 2..6: mean and SD of `tp` on folds < B; Newton fit (8 steps, ridge 1) of one coefficient with logit(q) as offset on folds < B; apply to fold B; Brier change with date-clustered SE; printed in units of 1e-4 |
| `d1_slip16.json` | Fold 6, 0.75 ≤ q < 0.93, one leg per player-game, top 16 by q and by adjusted q (coefficients +0.017 floors, −0.020 ceilings, mean 0.0012, SD 0.0497) |
| `m1_persistence.json` | From `s2b_asof.jsonl` player rows: transition share of points per player, 150+ points per sample, cross-season and split at 2026-01-15 |
| `b1_totals.json` | From `s2b_asof.jsonl` team rows + `g628_nba.jsonl`: game tier = terciles of the mean of both teams' `trc`; model total = `P × (epp_home + epp_away)` with the season mean residual removed; close residual = final − `tc` |
| `b2_totals_close_frozen.json` | 2026-27 only, tier cuts frozen from 2025-26 (−0.0055, +0.0058), split at 2026-11-25 |
| `t1_real_legs.json`, `t2_real_aligned.json` | `j628.jsonl`, legs with `wl < 0.0501`, `0.5 <= ml < 0.99`; slopes against `hit - ml` with game-clustered SE; frozen coefficients applied per SD with 2026-27 SDs (0.0459 for `x.trp`, 0.014 for `x.trd`); `t2` multiplies the feature by +1 for YES and −1 for NO |

## Traps found

1. **Rebound time stamps changed between seasons.** 2025-26 stamps a defensive rebound after the miss (4.7% share the miss clock); 2026-27 stamps it at the miss clock (100% in the two games readable in this layout). The 8-second transition rule gives 22.9% of possessions in 2025-26 and 15.9% in 2026-27. Centre every feature on the same season's league value; never freeze a raw share.
2. **Three-pointers by text lose points.** Some made threes have no "three point" in the text (running pull-ups). Valuing makes from the text gave a team total equal to the final in 39% of team-games; valuing them from the running-score change gives 99.3%. `stage_a_slim.jq` uses the score change.
3. All-Star exhibitions 401838140–401838143 and two misfiled October 2026 games sit in the 2025-26 folder (first seen in CLA-911).
4. `jq`: a correlation helper divides null by zero on an empty cell; guard with a length test. A `;`-joined pair of long `jq` calls was refused as multiple operations.

## Parity

On games 401909088 and 401909089 (present in both sources) stage A reproduces every type count and type point total of the CLA-254 table.

## Removed

`s1_2526.jsonl` (first run, text-valued threes), `s2_asof.jsonl` and `legs930.jsonl` (no control columns) were deleted after use. `a1`–`a4` were computed from `legs930.jsonl`; `legs930b.jsonl` holds the same rows and values plus four columns.
