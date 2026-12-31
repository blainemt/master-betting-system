# CLA-878 scripts

Everything that produced a number ran as inline `jq` on 2026-12-30. `python3` needed approval in this runner and was not used; the Python sketch in the report (§5) is **not executed**. Paths are relative to `research/claude_architect/reports/CLA-878_scripts/`.

No file here holds a result from a game on or after Dec 27, 2026. Pool files were read for quotes only.

| File | Rows | What |
|---|---|---|
| `nfl_team878.jsonl` | 5,980 | One row per NFL team-game, 2016 to Dec 26, 2026, from `CLA-800_scripts/nfl_g800.jsonl`. `mu` = production's implied team mean (exact replica of `prewarm_pool.py:800-905`: total SD 13.5, margin SD 13.5, share clamp 0.2-0.8), `sc` = final score, `ha` = home or away |
| `lat878.jsonl` | 8 | Kernel score-lattice tables: kernel width `h` (1.5, 2.5) x test season `cut` (2023-2026). Each has `tab[]` with bin centre `c` (6 to 40, step 0.5), Kish effective sample `neff`, and `S[k]` = weighted share of earlier-season team-games scoring k or more |
| `nfl_tt_test878.jsonl` | 78,119 | NFL team-total strike-legs for seasons 2023-2026, filtered from `CLA-800_scripts/nfl_leg800.jsonl` (fields as there: `a` = team mean, `L` = line, `p0` = production p, `y` = outcome) |
| `q1_nfl_lattice_eval.jsonl` | 2 | Lattice vs production vs walk-forward SD refit, by side: production band, own band, common set, paired game-clustered log loss, by season, 90% floor crossings, by strike. Note: in `ownband_l15_by_season` the `se` key holds the SE; rows are in season order 2023 to 2026 |
| `q2_nba_spread_tail.json` | 1 | NBA spread NO, Dec 1-25: calibration by refit probability bucket, strike size and favourite status; profile of the 816 legs production puts over 90% and the refit does not |
| `pool_sharp878.jsonl` | 20,206 | Every sharp-priced leg snapshot in `data/prewarm_pool/pool_2026122[6-9]T*.json` (215 builds). `st` build time, `M` method, `imp` = recovered parameter under production SDs (win z-score, team mean, or under z-score), `s0` = production `sharp_p`, `mid`, `ask`, `bid`, `age`, `books`, `best`, `ph` phase |
| `q3_mid_anchor_fit.jsonl` | 17 | SD ratio per sport, method and side that minimises squared (translator - mid) on Dec 26-28 slates; mean and mean-absolute gap on train slates and on Dec 29-30 slates |
| `q4_staleness_edge.json` | 1 | Age, book-count and in-play counts by sport; `best_p` equality; edge-rule and floor counts on the last pregame snapshot of Dec 29-30 markets |
| `nhl_odds878.jsonl` | 168 | DraftKings moneyline, total and over/under prices for NHL events with status `STATUS_SCHEDULED`, from `data/raw/nhl_v2/espn/*.json`. `d` = start date in US Eastern time |
| `nhl_g878_raw.jsonl`, `nhl_g878.jsonl` | 140 / 139 | Join to `CLA-073_scripts/nhl26_actual.jsonl` on date and teams (ESPN TB, SJ, LA, NJ mapped to TBL, SJS, LAK, NJD). The raw file's first line lists the 11 unmatched Dec 26 games |
| `q5_nhl_outcome_eval.jsonl` | 5 | NHL outcome test: production normal (`p0`), mid-anchored normal (`fit`: team SD x 1.15, margin SD x 1.25) and Poisson/Skellam (`poi`), by leg type |
| `t878_gate.jq` | | **The prototype stage.** Run as `cat previous_pool.json current_pool.json \| jq -c -s '<body>'` (the runner refuses `jq -f`, so paste the body inline) |
| `shadow_t878_pool2353.json` | 242 rows | T878 on the Dec 29 23:39 and 23:53 PT builds: `rows[]` and `summary` |
| `multiple_testing_ledger.jsonl` | 7 | Looks counted in this pass (226) |

## Model definitions

- **Lattice:** P(score >= k | mu) = sum of w_i * 1[score_i >= k] / sum of w_i over earlier-season team-games, w_i = exp(-(mu_i - mu)^2 / (2 h^2)); then shrunk as (neff * S + 20 * p_prod) / (neff + 20). mu is rounded to the nearest 0.5.
- **NHL Poisson/Skellam:** team goals ~ Poisson(team mean); puck line uses the difference of two independent Poissons truncated at 15 goals; game total ~ Poisson(game mean). Means come from production's own formulas. No fitted parameter.
- **Clustered SE of a calibration gap:** sqrt(G/(G-1) * sum over games of (r_g - gap * n_g)^2) / N, where r_g is the game's summed residual. The paired log-loss test uses the same form on per-game summed differences.

## Traps met

- `sharp_age_min` is null-free but can be 0.0 on in-play legs; check `phase` first.
- On the first evening of pool files (Dec 26) a few NBA "pregame" rows are 8c or more from the mid. The likely cause is a phase flag that had not yet changed at tip-off; this was not verified. Those rows are left out of the slate table.
- `t878_gate.jq` is a saved copy of the program that was run inline. Before relying on it, re-run it on the two Dec 29 builds and compare with `shadow_t878_pool2353.json`.
- `{se: season} + stats` overwrote the season key with the SE in one output block (noted above).
