# CLA-190 scripts

Walk-forward tests for section A ("Modeling & Features") of `research/discovery/external_models_gap_audit_2026-12-23.md`.
Report: `../cla-190_walk_forward_validation_a_modeling_features.md`. All scripts were executed on 2026-12-27; each is
read-only on its inputs and writes only into this folder. Run with `python3 <script>` (numpy, pandas, scipy, scikit-learn).

| Script | Inputs | Outputs | What it does |
|---|---|---|---|
| `t1_nba_halflife.py` | `CLA-053_scripts/box_rows.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl` | `res_t1_halflife.json`, `nba_legs_hl.jsonl` | Rate and minutes half-life grid on four stats; half-lives frozen before Dec 3; offset-logit test on real Kalshi legs |
| `t1b_nba_halflife_ext.py` | `data/raw/nba_v2/summary/4019*.json` | `res_t1b_halflife_ext.json` | Twelve stats; per-stat vs shared split vs single half-life vs a twin of production's 3-game average; fixed-rung floor and ceiling calibration |
| `t2_nhl_goalie_start.py` | `CLA-110_scripts/tg.jsonl` | `res_t2_goalie_start.json`, `nhl_goalie_start_wf.jsonl` | Monthly walk-forward logistic for "rolling No.1 starts"; expected goalie mix vs actual starters on totals |
| `t3_nhl_talent_xg.py` | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json`, `CLA-157_scripts/mp_all.jsonl`, `CLA-120_scripts/gf26.jsonl`, `CLA-157_scripts/kl157.jsonl` | `res_t3_talent_xg.json` | Location xG refit every 14 days; as-of finishing-talent multiplier; shots, anytime goals, real points legs, totals |
| `t4_nba_team_total_anchor.py` | `CLA-053_scripts/fc_rows.jsonl`, `CLA-058_scripts/box_full.jsonl`, `CLA-078_scripts/nba_2027_ou.jsonl`, `nba_panel_box.jsonl` | `res_t4_team_anchor.json`, `nba_team_anchor.jsonl` | Raw market-total factor on player points and points legs |
| `t4b_nba_anchor_variants.py` | `nba_team_anchor.jsonl` plus the t4 inputs | `res_t4b_anchor_variants.json` | Minutes-normalised market factor (`k240`) and as-of relative factor |
| `t4c_nba_minutes_budget.py` | same | `res_t4c_minutes_budget.json` | Minutes-budget factor `c = 240 / listed projected minutes` on points, rebounds, assists and on legs in four markets |

Run `t4_…` before `t4b_…` and `t4c_…` (they read `nba_team_anchor.jsonl`).

## Notes for whoever reuses this

- Shared leg test: one coefficient fitted on earlier dates in `logit(hit) = logit(p0) + beta * s`, scored on the next
  date, with `p0` the mid, the ask or `cp`; Brier difference with a date-clustered standard error.
- `nba_team_anchor.jsonl` columns: `e` event, `tm` team, `d` date, `S` sum of projected points, `n` listed players,
  `pm` sum of projected minutes, `T` market team total, `act` actual points, `ha`, `k = T / S`.
- The stored spread in `nba_2027_ou.jsonl` is the home line (negative = home favoured).
- The MoneyPuck 2026 season rows are a Dec 24 snapshot and are excluded from the talent prior.
- The first 21 days of xG values come from a model fitted on those same days (burn-in); they are not scored.
- `PROT` substring matches in the NHL points panel are a player code, not protected series.
- Runner note: this brief ran under the serial runner, where Python executes. A shell heredoc containing braces and
  quotes was refused; scripts were saved with the file-write tool and run directly. Writes outside
  `research/claude_architect/reports` are blocked by `write_guard_hook.py`, so no memory note was saved for this brief.
