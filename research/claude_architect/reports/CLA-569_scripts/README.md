# CLA-569 scripts

Research only. Nothing here is imported by live code, opens a database, or talks to Kalshi. All inputs are JSONL extracts saved by earlier briefs under `research/claude_architect/reports/`. Run each with `python3 -I <script>` from this folder.

| Script | Test | Inputs | Output |
|---|---|---|---|
| `bands_xsport.py` | T1: EXT-003 price band, side, class, walk-forward band offset, Dec 26 holdout, placed contracts, per sport | `CLA-182_scripts/panel.jsonl`, `CLA-174_scripts/panel_dec26.jsonl`, `CLA-057_scripts/dataset_a_dedup.jsonl` | `bands_xsport.json` |
| `props_xsport.py` | T2: EXT-001 median vs mean centring and side-specific tails on player props. T3: EXT-002 per-stat half-lives (direct and volume x rate) | `CLA-053_scripts/box_rows.jsonl` (NBA), `CLA-069_scripts/pbp_game_2027.jsonl` + `game_feats_2027.jsonl` (NCAAB), `CLA-068_scripts/games.jsonl` (NHL), `CLA-066_scripts/pg.jsonl` (NFL 2020-25) | `props_xsport.json` |
| `halfpoint_mean_line.py` | T5: under rate at a half-point line nearest the prior mean | same as `props_xsport.py` (imports it) | `halfpoint_mean_line.json` |
| `dabble_line_anchor.py` | T4: are Dabble lines anchored on the prior mean or median; engine p vs prior-20 frequency | `CLA-055_scripts/legs_graded.jsonl`, NBA and NHL boxes | `dabble_line_anchor.json`, `dabble_line_anchor_rows.jsonl` |
| `cla569_shadow_proto.py` | Shadow row builder (`cla569.ext_transfer.v1`); `--selftest` passes | none | stdout |

Check values (Dec 28, 2026 run):
- T1: 28,537 tight tracker legs, 1,229 tight Dec 26 legs. NBA 50-70c hit 65.49% vs mid 64.81% (n 991). Walk-forward band x side offset minus mid Brier: NBA +0.000147 (SE 0.000055).
- T2: NFL recy k=2 floor 0.9907, ceiling 0.9388 (n 10,687). NHL pts k=2 ceiling 0.9211.
- T3: NFL ry best half-life 5 games; test MSE minus h=10: -35.7 (SE 9.8), n 2,199.
- T5: NHL sog under rate at the mean half-point line 0.5721 (SE 0.0062), n 6,621.
- T4: NHL Dabble lines |line - prior mean| 0.372 vs |line - prior median| 0.505 (n 301).

Conventions: SEs are clustered by date (NFL: by season-week). Tune = first half of a cell's dates, test = second half. Every feature uses the player's games on strictly earlier dates. The NBA/NCAAB/NHL boxes cover the 2026-27 season only (Oct-Dec 22), so a half-life of 40 or 80 games is effectively the season-to-date mean there.
