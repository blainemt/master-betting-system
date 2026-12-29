# CLA-515 scripts (cross-sport transfer: self-created shot creation and efficiency)

Report: `research/claude_architect/reports/cla-515_cross_sport_transfer_self_created_shot_creation_and_efficien.md`.

Every [M] number in the report came from one of the inline `jq` programs below, run on December 28, 2026 (Worker 5). `python3` needed approval in this runner and was not used. `cla515_selfcreation_shadow.py` is a port that has **not been executed**.

No SQLite database, `-wal`/`-shm` file or parquet file was opened, and `data/` was not scanned recursively (only named files and `data/cbb/summaries/*.json` were read). Holdout filters:
- NHL play-by-play ends 2026-12-22.
- NHL Kalshi legs end 2026-12-26.
- NCAAB summaries are filtered to `header.competitions[0].date < "2026-12-27T08:00Z"`, and games to `day < "2026-12-27"`.
- NFL 2026 rows are filtered to `w <= 15`, because 2026 week 16 runs Dec 24–28 (see trap T1).

Paths are relative to `/workspace/master-betting/research/claude_architect/reports` unless absolute. The runs used absolute paths, because a `cd` plus `>` redirect is refused.

## Files

| File | Rows | What |
|---|---|---|
| `nhl_shots515.jsonl` | 18,228 skater-games with 1+ unblocked attempt | `n` unblocked attempts (SOG + missed + goal), `tip` tip-in/deflected/bat attempts, `sog`, `tsog` (tip SOG), `g`, `gt` (tip goals), `ug` (goals with no primary assist). 600 games, Sep 29–Dec 22 |
| `nhl_asof515.jsonl` | 7,281 `prod` + 2,398 `leg` | Strictly-prior last-20 attempt-game window (8+ games) joined to CLA-507 `nhl_prod_join.jsonl` (production SOG pmf `q`, outcome `y`) and CLA-511 `nhl_legs511.jsonl` (Kalshi `KXNHLPTS`, `cp`, `w`). Adds `tipf`, `own_eff`, `ugf`, `apg`, `an` |
| `res_nhl_tipf_prod.jsonl` | 12 | Tip-share terciles vs production SOG 1+/2+, folds Nov 15 / Dec 1 / pooled |
| `res_nhl_legs515.jsonl` | 4 | Kalshi points legs by `tipf` and `own_eff` tercile (NO 85%+, all YES) |
| `res_nhl_legs_tipf_F.json` | 1 | Forwards only: halves, rung, volume strata, top players |
| `res_nhl_tip_no_wf.json` | 1 | Dec 3–14 → Dec 15–26 walk-forward Brier of the tip-finisher NO shift |
| `res_nhl_persist515.json` | 1 | Odd/even split-half r of tip share and own-shot shooting % |
| `ncaab_tg515.jsonl` | 2,747 games | Per team: FGA, FGM, assisted FGM, threes, "self-created attempt" count by shot text |
| `ncaab_games515.jsonl` | 1,553 lined games | As-of (last 10, 4+ games, shrunk) team unassisted-make share and self-created attempt share joined to the CLA-044 DraftKings close |
| `res_ncaab515.jsonl` | 3 | Correlations and tail tercile rates (train < Dec 1, test Dec 1–26) |
| `res_ncaab_persist515.json` | 1 | Split-half r for team unassisted share, self-created attempt share, FG% |
| `nfl_yac515.jsonl` | 21,888 | As-of WR/TE/RB YAC share (last 8 games with a target, same or previous season, shrunk with 50 league yards) |
| `res_nfl_yac_preds.jsonl` | 6 | YAC tercile vs CLA-081 walk-forward M2 rung probabilities (receiving yards, receptions), 2024–2026 test |
| `res_nfl_persist515.json` | 1 | Odd/even week split-half r of YAC share and yards per target |

## Programs (as run; one line each in the session)

P1 NHL shot types:
```
cat /workspace/master-betting/research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $G | {gid:$G.id, d:$G.gameDate, sh:[$G.plays[] | select((.typeDescKey=="shot-on-goal" or .typeDescKey=="missed-shot" or .typeDescKey=="goal") and .periodDescriptor.periodType != "SO") | [(.details.shootingPlayerId // .details.scoringPlayerId), (.details.shotType // "na"), .typeDescKey, (if .typeDescKey=="goal" then (.details.assist1PlayerId == null) else false end)]] } | . as $g | ($g.sh | group_by(.[0]) | map({gid:$g.gid, d:$g.d, p:.[0][0], n:length, tip:(map(select(.[1]=="tip-in" or .[1]=="deflected" or .[1]=="bat"))|length), sog:(map(select(.[2]!="missed-shot"))|length), tsog:(map(select(.[2]!="missed-shot" and (.[1]=="tip-in" or .[1]=="deflected" or .[1]=="bat")))|length), g:(map(select(.[2]=="goal"))|length), gt:(map(select(.[2]=="goal" and (.[1]=="tip-in" or .[1]=="deflected" or .[1]=="bat")))|length), ug:(map(select(.[3]))|length)}))[]' > CLA-515_scripts/nhl_shots515.jsonl
```
Golden: n 50,054; tip 6,113; g 3,763; gt 459; ug 247; sog 32,948; tsog 3,183.

P2 NHL as-of join:
```
cat CLA-515_scripts/nhl_shots515.jsonl CLA-507_scripts/nhl_prod_join.jsonl CLA-511_scripts/nhl_legs511.jsonl | jq -n -c 'reduce inputs as $r ({S:{}, Q:[]}; if $r.tip != null then .S[$r.p|tostring] += [$r] else .Q += [$r] end) | .S |= map_values(sort_by(.d)) | . as $D | $D.Q[] | . as $x | (if $x.pb then {src:"prod", d:$x.pd} else {src:"leg", d:$x.d} end) as $m | ([($D.S[$x.p|tostring] // [])[] | select(.d < $m.d)] | .[-20:]) as $W | ($W|length) as $k | select($k >= 8) | {n:($W|map(.n)|add), tip:($W|map(.tip)|add), sog:($W|map(.sog)|add), tsog:($W|map(.tsog)|add), g:($W|map(.g)|add), gt:($W|map(.gt)|add), ug:($W|map(.ug)|add)} as $a | $x + $m + {kw:$k, an:$a.n, apg:($a.n/$k), tipf:($a.tip/$a.n), own_eff:(if ($a.sog-$a.tsog) > 0 then (($a.g-$a.gt)/($a.sog-$a.tsog)) else null end), ugf:(if $a.g > 0 then $a.ug/$a.g else null end)}' > CLA-515_scripts/nhl_asof515.jsonl
```
Golden: leg 2,398 rows (mean tipf 0.1216); prod 7,281 rows (mean tipf 0.1198).

P3 NHL tip share vs production SOG pmf: it is the CLA-507 tercile program (see `CLA-507_scripts/README.md` §3) with `.f_blk` replaced by `.tipf`. It adds the filter `.an >= 30 and .q[0] != null and .q[1] != null` and guards every average with `def av: if length > 0 then add/length else null end`. The defenceman cuts are degenerate (`[0, 0.02]`, so the bottom bin is empty); read only the F rows.

P4 NHL legs (forwards, strata): it joins `pos` from `CLA-511_scripts/nhl_pg511.jsonl`, keeps `sd=="no" and cp >= 0.85 and an >= 30 and pos=="F"`, and uses tercile cuts `[0.122, 0.19]`. Those cuts are the F production-train cuts from before Nov 15 and were fixed before any leg was read. The SE is clustered by game (`gid`). The cell function is:
```
def cell(R): (R|length) as $n | (R | group_by(.gid) | map(map(.w - .cp)|add)) as $r | {n:$n, hit:(R|map(.w)|av), cp:(R|map(.cp)|av), ex:(($r|add)/$n), se:((($r|map(.*.)|add)|sqrt)/$n)};
```

P5 NCAAB: the team extract (`ncaab_tg515.jsonl`) keeps plays with `shootingPlay == true and scoreValue >= 2` that are not free throws. A make is assisted when `participants|length > 1`. A "self-created attempt" is shot text matching `driving|pullup|pull-up|step back|stepback|turnaround|fadeaway|floating`. The as-of features use the last 10 team games before the game date, need 4 or more, and are shrunk: `uaf = (unassisted makes + 20·league) / (makes + 20)` and `sf = (self attempts + 40·league) / (FGA + 40)`. `cu` and `cs` are the sum of both teams' deviations from league, and `du` is home minus away. `res = tot − ou`, `cov = mh + spread`. Golden: league unassisted share 0.4651, self-created attempt share 0.1922; 1,553 games.

P6 NFL: the weekly CSVs for 2021–2026 have their quoted fields stripped (`gsub("\"[^\"]*\"";"")`). Fields used: `[0]` pid, `[3]` position, `[6]` season, `[7]` week, `[44]` receptions, `[45]` targets, `[46]` receiving yards, `[51]` YAC. Rows need `tgt > 0` and, for 2026, `w <= 15`. The window is the last 8 earlier games with `s >= s−1`, needing 4 or more. `yacf = (ΣYAC + 50·L) / (Σrec yards + 50)` with L = 0.4750. The join to `CLA-081_scripts/preds.jsonl` is on `pid|s|w`, using the `p2` (M2) rung probabilities. Tercile cuts `[0.325, 0.42]` come from 2022–2023 receiving-yards rows. Test seasons are 2024–2026. Bands are floor `p >= 0.85`, mid, and tail `p <= 0.25`. The SE is clustered by `s|w`.

## Traps met

- T1: 2026 NFL week 16 covers Dec 24–28 (`2026_16_HOU_PHI` on 2026-12-24). A filter of `s < 2026 or w < 17` lets Dec 27–28 games through. Use `w <= 15`, or filter on game date.
- T2: jq `add/length` on an empty tercile bin fails with "null (null) and number (0) cannot be divided". It also fails on an empty split half ("null and null"). Guard with `(map(f)|add) // 0` and a safe divide.
- T3: NHL defencemen rarely tip shots. Their 1/3 and 2/3 quantiles of tip share are 0 and 0.02, so the bottom tercile is empty and "T3 − T1" prints T3 alone. Analyse forwards only.
- T4: `nhl_legs511.jsonl` has no position. Join it from `nhl_pg511.jsonl` on `p`.
