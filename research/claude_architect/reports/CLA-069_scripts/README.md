# CLA-069 helper files

Everything here was produced with `jq` only. Python, DuckDB and `jq -f` were refused in the headless worker, so each program was pasted inline as one line. The `.jq` files hold the same logic, reformatted over several lines, for environments where `jq -f` works. Nothing here reads a SQLite database or writes outside this directory.

## Run order

| Step | Command (with `-f` where allowed) | Output |
|---|---|---|
| 1 | `cat data/cbb/summaries/*.json \| jq -c -f q01_extract_pbp.jq` | `pbp_game_2027.jsonl`, 2,757 rows, under two minutes |
| 2 | `cat pbp_game_2027.jsonl ../CLA-044_scripts/analysis_2027.jsonl \| jq -s -c -f q02_build_feats.jq` | `game_feats_2027.jsonl`, 2,746 rows |
| 3 | `jq -c -f q03_legs.jq game_feats_2027.jsonl` | `legs_2027.jsonl` |
| 4 | `jq -s -c -f q04_legs_player_v3.jq game_feats_2027.jsonl` | `legs_p_v3.jsonl` |
| 5 | `jq -s -c -f q05_wf_cells.jq legs_2027.jsonl` | `wf_results_v2.jsonl` |
| 6 | `jq -s -c -f q06_lpm.jq legs_p_v3.jsonl` | `lpm_player.jsonl`, a few minutes |
| 7 | `jq -s -c -f q06_lpm.jq` over `legs_2027.jsonl` with the `P_` families filtered out first | `lpm_game_team.jsonl` |

## Variants run inline and not saved as separate files

- `wf_results.jsonl`: step 5 without the spread control. Baseline cell = bin of `b` only; the worst tercile is chosen on the raw training hit rate.
- `wf_results_v3.jsonl`: step 5 on `legs_p_v3.jsonl` with control `imp_rel` for 14 features, plus control `fav` for the features `imp_rel` and `ou`.
- Report §3.2, §3.3, §3.4, §5.1 to §5.4: `jq -s` passes over `game_feats_2027.jsonl` (and `../CLA-051_scripts/kenpom_wide_2026-12-26.jsonl` for §3.3) computing means, SDs, Pearson correlations, RMSEs and odd/even split-half correlations as defined in those sections.

## Row formats

- `pbp_game_2027.jsonl`: `id`, `nplays`, `agg{team_id: {n, ls, ln, tr10, tr8, trp, sD, sL, sM, sX, sP, em7, fs, fn, pts, hls, hln}}`, `box{team_id: {fga, fta, tpa, orb, drb, tov, pf}}`, `pl{team_id: [[athlete_id, starter, min, pts, reb, ast, fta, pf], …]}`.
- `game_feats_2027.jsonl`: game fields from CLA-044, league rates `L`, and for `h` and `a`: `f` (as-of features, null under 3 prior games) and `act` (this game's realised values); `pl` holds qualifying players with prior means and SDs.
- `legs_*.jsonl`: `fam`, `y` (1 = hit), `b` (baseline score), `id`, `dayn` (days since 1970-01-01, Eastern date), `x{feature: value}`.

## Known gaps

- Fold starts are hard-coded day numbers: 20780 is 2026-11-23.
- The first run of step 2 was written to `test_feats.jsonl` and renamed; no separate file remains.
- A possession split by a technical-foul free throw for the other team is counted as two.
- Player rows exist only for players with minutes above zero.
