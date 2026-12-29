# CLA-092 scripts

Research prototype for the report `../cla-092_pff_niche_micro_stats_integration_for_nfl_and_ncaaf_breakout.md`.
Both scripts read CSV and JSONL only, refuse database paths, and write only under `out/`.

Run from the repo root, one command at a time (the session's permission layer refuses chained commands):

```
PYTHONDONTWRITEBYTECODE=1 nice -n 15 python3 research/claude_architect/reports/CLA-092_scripts/pff_features.py
PYTHONDONTWRITEBYTECODE=1 nice -n 15 python3 research/claude_architect/reports/CLA-092_scripts/backtest_flag_analogs.py
```

## pff_features.py

Inputs (all overridable by flag):

- `--pff-dir` `data/_guardian_paid_feeds/pff/2026-12-26`
- `--crosswalk` `research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_players_2026-12-26.csv`
- `--weekly`, `--games`, `--snaps`: the 2026-12-26 nflverse backfill under `data/_guardian_backfill/2026-12-26/nfl/`

Outputs in `out/`: `inventory.json`, `through_week.json`, `receiver_features.csv`, `qb_features.csv`,
`team_units.csv`, `shadow_rows.jsonl`, `summary.json`.

Checks worth re-running after any change:

- stat audit: 469 `pass`, 1 `no_weekly_row` of 470 receiver rows
- through-week 16 for BUF, CHI, DEN, GB, HOU, LA, PHI, SEA and 15 for the rest
- denominator band fails for ARI, ATL, BAL, IND, LV, MIN only
- shrink constants within one unit of the CLA-050 table (`summary.json` → `shrink`)

Notes:

- `shadow_rows.jsonl` stamps `written_at_utc`. A row is a forward record only when `written_before_decision` is true.
- Free-data reads are filtered to `week <= through_week[team]`, so a later re-download of the weekly or snap file does not leak.
- `exp_tgt_pg_pff`, `exp_rec_pg`, `exp_yds_pg` are ranking aids in PFF-target units, not leg probabilities.

## backtest_flag_analogs.py

Tests the flags that have a free nflverse analog against the CLA-081 walk-forward probabilities
(`../CLA-081_scripts/preds.jsonl`, model M2), seasons 2022-2026. Season-to-date features use strictly
earlier weeks; cut-points come from earlier seasons; standard errors are clustered by season-week.
Output: `out/backtest_flag_analogs.json`. It cannot test `rp`, `tprr_post`, `blk_share`, alignment,
contested share or drops, because PFF has one snapshot.
