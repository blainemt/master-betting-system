# CLA-900 scripts: red-zone snap share, walk-forward pass 4

Claude Architect worker 3, 2026-12-30, from 03:28 AM PT. Research and shadow prototype only.

- Every number came from inline single-line `jq` programs over CSV and JSON. `python3 <file>` and `bash research/model_researcher/cos108_offload.sh ram` both returned "requires approval", so **no Python ran and no remote job was submitted**. `cla900_td_snap_shadow.py` and `probe.py` are unexecuted.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** `data/raw/grading/espn_nfl_*.json` now includes 10 games from Dec 27–29. Only their header id, week and start time were read. Every play or drive pass starts with `select(.header.competitions[0].date < "2026-12-27T10:00Z")`. `gm900.jsonl` keeps game day < 2026-12-27.
- The NFL participation folder `research/nfl_specialist/ns9_cos028/raw/` is gone; no NFL participation file is on disk. The exact feature is still uncomputed.
- Earlier extracts (CLA-134 `pgt/tdfeat/tdpred/rzf`, CLA-081 `gm/preds`, CLA-086 `nfl_wf_legs`, CLA-413 `td_enriched`) were deleted before this session. Everything needed is rebuilt here. Copy these files before relying on them from another brief.

Paths: `S` = this directory, `W` = `data/raw/nfl_week_2020..2025.csv` plus `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`, `E` = `data/raw/grading/espn_nfl_*.json data/_guardian_backfill/2026-12-15/finals/nfl_summary/*.json data/_guardian_backfill/2026-12-10/finals_dec10/nfl_summary/401873109.json`. Type them in full (absolute) when pasting; the runner refuses shell variables.

## Files

| File | Rows | What |
|---|---:|---|
| `pgt.jsonl` | 37,778 | CLA-134 P2, unchanged |
| `gm900.jsonl` | 1,923 | `{src:"gm", g, s, gt, w, gd, away, home, as, hs, sp, tot}` from `nfl_games.csv` columns 0,1,2,3,4,7,9,8,10,26,29; `sp` positive = home favoured |
| `sn900.jsonl` | 49,838 | snap rows QB/RB/FB/WR/TE: `{g, s, w, tm, nk, pos, op, os}`; `nk` = lower-case letters of the full name |
| `snasof900.jsonl` | 46,786 | CLA-598 P1 player part on rows with `os > 0`, all seasons: `{k:"p", g, s, w, tm, nk, pos, op, n4, sn4}` |
| `tdfeat900.jsonl` | 32,385 | CLA-134 P4 with `gm900.jsonl` in place of the deleted `gm.jsonl` |
| `tdpred900.jsonl` | 21,263 | CLA-134 P5, unchanged (about two minutes, background). Brier 0.16304 on 21,258 rows |
| `td_sn900.jsonl` | 21,258 | predictions + `sn4` (join: team-game, first initial, surname) |
| `espn_rz_raw.jsonl` | 192 | CLA-134 P1 with the holdout filter first (95 games) |
| `rz_tg.jsonl`, `rzf.jsonl` | 190 / 1,515 | CLA-134 P3 and P6 (first program); `rzf` rows also carry `ry`, `recy`, `rec` |
| `j2026.jsonl` | | `src:"td"` = 2026 prediction rows with red-zone features; `src:"fl"` = 2026 player-games with `yd8`, same-game `nx` counts and yards |
| `espn_drives900.jsonl` | 190 | per team-game: `drives`, `trips` (drives with a scrimmage play starting inside the 20), `rztd`, `rzfg`, `tds`. Ignore `pts` (takes the first competitor's score) |
| `trz2026.jsonl` | | per week-team: touchdowns and short field-goal attempts from the weekly file |
| `r1_lowsnap_forward.json` | | report 4.1 and the season × position cells |
| `r2_position_and_no_bands.json` | | report 4.2 and 4.5 |
| `r3_rz2026_mechanism_and_oracle.json` | | report 5 and 6 |
| `r4_robustness_and_wf_recal.json` | | report 4.2 cuts, 4.3, 4.4 |
| `r5_team_finishing_fidelity.json` | | report 7 |

## Programs that differ from CLA-134 / CLA-598

Game table:
```
jq -R -c 'split(",") | select(.[0] != "game_id") | select((.[1] | tonumber) >= 2020) | select(.[4] < "2026-12-27") | {src: "gm", g: .[0], s: (.[1] | tonumber), gt: .[2], w: (.[3] | tonumber), gd: .[4], away: .[7], home: .[9], as: (.[8] | if . == "" or . == "NA" then null else tonumber end), hs: (.[10] | if . == "" or . == "NA" then null else tonumber end), sp: (.[26] | if . == "" or . == "NA" then null else tonumber end), tot: (.[29] | if . == "" or . == "NA" then null else tonumber end)}' data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv > S/gm900.jsonl
```

Snap rows (then CLA-598 P1 with `map(select(.os > 0) | ...)` and no season bound):
```
cat data/raw/nfl_v2/snap_counts_2020.csv ... snap_counts_2026.csv | jq -R -c 'split(",") | select(.[0] != "game_id") | select(.[7]=="QB" or .[7]=="RB" or .[7]=="FB" or .[7]=="WR" or .[7]=="TE") | {g: .[0], s: (.[2] | tonumber), w: (.[4] | tonumber), tm: .[8], nk: (.[5] | ascii_downcase | gsub("[^a-z]"; "")), pos: .[7], op: (.[11] | tonumber? // 0), os: (.[10] | tonumber? // 0)}' > S/sn900.jsonl
```

Shared cell definition (sections 4 and 5):
```
def cl: (group_by(.g+"|"+.tm) | map({a: (map(.y1 - .p) | add), n: length})) as $C | ($C | map(.n) | add) as $N | (($C | map(.a) | add) / $N) as $m | ((($C | map((.a - $m*.n)*(.a - $m*.n)) | add) | sqrt) / $N) as $se | {n: $N, tg: ($C|length), hit: ((map(.y1)|add)/$N), p: ((map(.p)|add)/$N), d_pp: ($m*100), se_pp: ($se*100), z: ($m/$se)};
```
Rows: `select(.pos != "QB" and .itt != null and .sn4 != null)`; band low `sn4 < 0.4`, high `>= 0.7`; era `s <= 2023` discovery, else forward.

Walk-forward shift (4.4): for test season S in 2023..2026, `shift = sum(y1 - p) / (n + 200)` over the same cell in seasons `< S`; `p2 = clip(p + shift, 0.001, 0.999)`; per-row `d = (y1 - p2)^2 - (y1 - p)^2`; mean and team-game-clustered SE of `d`.

2026 slopes (5): `slope(f) = sum_c sum((f - mean_f) * (e - mean_e)) / Sxx`, SE = `sqrt(sum_c s_c^2) / Sxx`, clusters = game.

Proxy floors (6): rows `src == "fl"`, RB/WR/TE, `yd8 >= 30`, `pall >= 6`, `nx.erz >= 2`; `ot = nx.prz/nx.erz - nx.pall/nx.eall`; floor A `scrim >= 0.25 * yd8`, floor B `scrim >= 0.4 * yd8`; pooled thirds; game-clustered SE per third.

Drives (7):
```
cat E | jq -c 'def fx: if . == "WSH" then "WAS" elif . == "LAR" then "LA" else . end; select(.header.competitions[0].date < "2026-12-27T10:00Z") | .header.id as $gid | .header.week as $w | [.drives.previous[]? | {tm: (.team.abbreviation | fx), res: (.result // .displayResult // ""), rz: ([.plays[]? | select(.start.yardsToEndzone != null and .start.yardsToEndzone <= 20 and (.type.text | test("Kickoff|Punt|Timeout|End|Two-minute|Extra Point|Two-Point") | not))] | length)}] | group_by(.tm)[] | {gid: $gid, w: $w, tm: .[0].tm, drives: length, trips: (map(select(.rz > 0)) | length), rztd: (map(select(.rz > 0 and (.res | test("TD|Touchdown"; "i")) and (.res | test("Fumble|Interception|INT|Punt"; "i") | not))) | length), rzfg: (map(select(.rz > 0 and (.res | test("FG|Field Goal"; "i")) and (.res | test("Miss"; "i") | not))) | length)}' | sort -u > S/espn_drives900.jsonl
```
Golden values: 2,086 drives, 618 trips, 349 touchdowns, 191 field goals.

## Golden values

- Discovery low-snap cell: 1,974 legs, −3.3 ± 0.8, z −4.24. Forward: 2,635 legs, −0.9 ± 0.7, z −1.37.
- Forward low-snap WR + TE: 1,066 legs, 11.0% vs 15.1%, −4.2 ± 0.9, z −4.48. Forward low-snap RB: 1,569 legs, +1.3 ± 0.9.
- 2026 slopes: tilt −0.31 ± 0.32; `sn4` +0.14 ± 0.05.
- Proxy floor A: 91.4% on 478 player-games; same-game tilt top − bottom +1.3 ± 3.0; as-of against same-game tilt r = 0.068.
- Team finishing: SD 0.108 against binomial 0.113; split-half r −0.04.

## Traps met

- The tracker panel `CLA-781_scripts/g781.jsonl` has no NFL legs (sport labels are lower-case `nba`, `ncaab`, `nhl`).
- The earlier snap extract kept only rows with an offensive snap; without `os > 0` the as-of mean differs on 7% of rows.
- Timing: all jq analysis took about 14 minutes; writing the report in one call took about 23 more. `j2026.jsonl` has 2,314 rows and `trz2026.jsonl` 447.
