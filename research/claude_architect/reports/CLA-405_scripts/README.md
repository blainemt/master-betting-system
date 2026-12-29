# CLA-405 scripts (follow-through on CLA-356)

Written December 27, 2026, 9:19 to 9:50 PM PT. Research only. Python ran in this session.
Run from `/workspace/master-betting`:

```
python3 -I research/claude_architect/reports/CLA-405_scripts/ft_analysis.py          # FT0-FT6 -> ft0..ft6 *.jsonl
python3 -I research/claude_architect/reports/CLA-405_scripts/ft7_prot_selection.py   # FT7 -> ft7_prot_selection.jsonl
python3 -I research/claude_architect/reports/CLA-405_scripts/cla405_rules.py \
    research/claude_architect/reports/CLA-405_scripts/pool_snapshot_latest_2114.json # self-check + Dec 28 example
```

Inputs (read-only): `../CLA-356_scripts/asof_slim.jsonl`, `../CLA-305_scripts/ticket_legs_rung.jsonl`,
and `pool_snapshot_*_2114.json`, which are copies of `data/prewarm_pool/latest_pool.json` and
`placer_compat_pool.json` taken at 9:20 PM PT, Dec 27 (quotes only). Every graded read filters slates before 2026-12-27.

| Output | Contents |
|---|---|
| `ft0_repro.jsonl` | CLA-356 calibration and κ-band reproduction |
| `ft1_width_kappa.jsonl` | Tight-leg calibration by width and κ |
| `ft2_regime.jsonl` | CLA-394 G1 gate on the unselected as-of pool, per slate; top-band cells |
| `ft3_dependence.jsonl` | Within-game co-miss by sport and relation |
| `ft4_capacity.jsonl`, `ft4_ladder_summary.jsonl` | Capacity bounds per slate; ladder variants |
| `ft5_dabble_rows.jsonl`, `ft5_dabble_summary.jsonl` | Dabble 16 variants |
| `ft6_placed.jsonl` | Placed-leg class cells (ask-anchored), totals split by sport, leave-one-date-out |
| `ft7_prot_selection.jsonl` | Placed YES floors joined to the as-of standard twin |
| `pool_snapshot_latest_2114_cla405_shadow_legs.jsonl` | v2 shadow leg rows for the Dec 28 pool |
