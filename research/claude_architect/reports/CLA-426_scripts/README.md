# CLA-426 scripts: failure-mode and post-mortem review, opponent free-throw drawing and CTG usage (NBA-10)

Written 2026-12-27 (PT). Research only. No database, parquet, network source, production file or Dec 27+ result was used.
`python3` ran in this session (stdlib only), so every number in the report comes from the scripts below, run in order:

```
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/build.py      # about 2 min
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/analyze.py    > analyze_stdout.txt
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/analyze2.py   > analyze2_stdout.txt
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/analyze3.py
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/rescues.py
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/test_cla426.py  # 5 tests, all pass
python3 /workspace/master-betting/research/claude_architect/reports/CLA-426_scripts/compact.py     # one-line view of the outputs
```

(`peek.py` is the first profiling pass; it is not needed to reproduce anything.)

## Inputs

| Input | Use |
|---|---|
| `../CLA-147_scripts/g147.jsonl` | 344 NBA box games (FTA, FTM, PF, TOV) |
| `data/raw/grading/espn_nba_*.json` | ESPN summaries; 103 games g147 lacks were added (77 of them Nov 18–30, plus Dec 23, 25 and 8 games on Dec 26). Seven files dated Dec 27+ were skipped after reading only the header date; no box value from them was parsed |
| `../CLA-305_scripts/ticket_legs_rung.jsonl` | every leg of 561 graded Kalshi tickets, Sep 23 – Dec 26 |
| `../CLA-147_scripts/legs147x.jsonl` | tracked plain and *PROT NBA legs, Dec 3 – Dec 25 |
| `../CLA-088_scripts/legs_u.jsonl` | graded Dabble legs |

## Outputs

| File | Rows | Content |
|---|---:|---|
| `games426.jsonl` | 447 | game table (slate date = UTC tip − 10 h); points sum equals the score in every team-game |
| `legs426.jsonl` | 18,202 | every ticket leg; NBA legs parsed from the ticker with as-of features `f` (player) or `f_a`/`f_b` (team legs) and the realised box line |
| `trk426.jsonl` | 13,169 | tracked legs with the same as-of features |
| `dab426.jsonl` | 523 | graded Dabble NBA legs with features (467 matched) |
| `miss_causes426.jsonl` | 182 | unique placed points/PRA misses with a box and gated features: exact cause split |
| `pm426_placed_nba_points_legs_through_20261226.jsonl` | 1,425 | post-mortem shadow rows, schema `cla426.nba10.pm.v1` (report section 10) |
| `analysis_out.json`, `analysis2_out.json`, `analysis3_out.json` | | every table in the report |

## Definitions (code locations)

- League FTA rate `L` = Σ FTA / Σ FGA over all team-games strictly before the slate date (`build.py:177`).
- Opponent free-throw allowance `iD` = ((opp FTA allowed + L·440) / (opp FGA faced + 440)) / L, all earlier games (`build.py:185`, shrink `build.py:164`); `iD10` the same over the last 10. Own drawing `iO` uses the team's own FTA/FGA.
- Band (`analyze.py:59`): STINGY `iD < 0.95`, SOFT `iD > 1.05`, MID otherwise; NA unless the player has 8+ window games and the opponent 8+ team games (`analyze.py:52-57`).
- Player window = last 20 games played before the slate (`build.py:193`): means of points, minutes, FTA, FTM; `ft_share` = Σ FTM / Σ points; usage twin = Σ(FGA + 0.44 FTA + TOV) / Σ team(FGA + 0.44 FTA + TOV) × player min / (team min / 5); `pf36`; `zero_ft_share` = share of window games with no FTA.
- `xft` = mean FTM × (iD − 1) × 0.29 (CLA-237 player pass-through) (`build.py:229`).
- Cause split (`analyze.py:71`): value − window mean = MIN + FTA + FTM + FG (+ RA for PRA), exactly. A YES miss is tagged with its most negative component, a NO miss with its most positive. `fta_decisive` = the leg would have settled the other way with par free-throw attempts.
- Rules R1–R8 (`analyze.py:275`, tracked twins `analyze.py:359`); walk-forward haircut (`analyze.py:375`): flagged legs on date d get ask + (flagged − unflagged residual on earlier dates) × n/(n + 50).
- M1 (`analyze2.py:218`): p' = Φ(Φ⁻¹(ask) ± xft_pts / sd_pts), no fitted parameter.

## Check values

| Check | Value |
|---|---|
| Tickets / won / with a points or PRA leg | 561 / 10 / 325 |
| Unique placed points/PRA leg-sides / with gated features / priced | 1,425 / 1,237 / 1,101 |
| Unique misses with box and features | 182 (FG 132, MIN 33, REB_AST 9, FT_ATTEMPTS 8) |
| FT-attempt-decisive misses | 29 |
| Newest slate date in any table | 2026-12-26 |
