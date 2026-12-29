# CLA-521 scripts (opponent shot-blocking rate, cross-sport transfer)

Run Dec 28, 2026, 12:27–1:10 AM PT in the Claude Architect parallel runner. Every program is inline single-line `jq` (python3 needed approval). Report: `../cla-521_cross_sport_transfer_opponent_shot_blocking_rate.md`. Paths are relative to `/workspace/master-betting`; the runner needs absolute paths on both sides of a redirect. No Dec 27+ results are used: the NCAAB extract filters `d < 2026-12-27T08:00Z`, the NBA leg panel ends Dec 25, NFL 2026 ends week 16, NCAAF max start 2026-12-27T00:30Z (Dec 26 PT).

## Extract programs (run order)

1. NCAAB team-games (`ncaab_tg.jsonl`, 2,754 games, background, about 2 min)
```
cat data/cbb/summaries/*.json | jq -c 'select(.boxscore.teams != null and (.boxscore.teams|length)==2) | (.header.competitions[0].date) as $d | select($d < "2026-12-27T08:00Z") | (.header.id) as $gid | ([.header.competitions[0].competitors[] | {key:.id, value:(.score|tonumber? // null)}] | from_entries) as $sc | [.boxscore.teams[] | (.statistics | map({key:.name, value:.displayValue}) | from_entries) as $s | {t:.team.id, ha:.homeAway, blk:($s.blocks|tonumber? // null), fga:($s["fieldGoalsMade-fieldGoalsAttempted"]|split("-")[1]|tonumber? // null), tpa:($s["threePointFieldGoalsMade-threePointFieldGoalsAttempted"]|split("-")[1]|tonumber? // null), pip:($s.pointsInPaint|tonumber? // null), pts:$sc[.team.id]}] as $T | {g:$gid, d:$d, T:$T}'
```
2. NFL team-games (`nfl_tg.jsonl`, 3,842): `cat data/raw/nfl_week_2020..2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -n -c '[inputs | select(startswith("player_id") | not) | gsub("\"[^\"]*\"";"") | split(",") | {s:(.[6]|tonumber), w:(.[7]|tonumber), st:.[8], g:.[9], tm:.[10], op:.[11], att:(.[13]|tonumber? // 0), tgt:(.[45]|tonumber? // 0), rec:(.[44]|tonumber? // 0), pd:(.[75]|tonumber? // 0)}] | group_by(.g + "|" + .tm) | map({s:.[0].s, w:.[0].w, st:.[0].st, g:.[0].g, tm:.[0].tm, op:.[0].op, att:(map(.att)|add), tgt:(map(.tgt)|add), rec:(map(.rec)|add), pd:(map(.pd)|add)}) | .[]'` (column indices 6,7,8,9,10,11,13,44,45,75 verified identical in 2025 and 2026 headers).
3. NFL defence as-of (`nfl_def521.jsonl`): `jq -s -c 'group_by(.g) | map(select(length==2)) | map(. as $p | [0,1] | map({s:$p[.].s, w:$p[.].w, st:$p[.].st, g:$p[.].g, dfn:$p[.].tm, off:$p[1-.].tm, pd:$p[.].pd, att:$p[1-.].att, tgt:$p[1-.].tgt, rec:$p[1-.].rec})) | add | group_by(.dfn + "|" + (.s|tostring)) | map(sort_by(.w) | . as $a | range(0; length) as $i | ($a[0:$i]) as $h | ($h|map(.pd)|add // 0) as $hp | ($h|map(.att)|add // 0) as $ha | ($h|map(.rec)|add // 0) as $hr | ($h|map(.tgt)|add // 0) as $ht | $a[$i] + {n:$i, half:($i % 2), pdr:(($hp + 0.125*150)/($ha + 150)), cra2:(($hr + 0.66*60)/($ht + 60)), rpd:(if $a[$i].att > 0 then $a[$i].pd/$a[$i].att else null end), rcr:(if $a[$i].tgt > 0 then $a[$i].rec/$a[$i].tgt else null end)}) | .[]' nfl_tg.jsonl`. Trap hit on the first try: a trailing `| add` after the second `map` merged every row into one object.
4. NFL legs join (`nfl_rec_legs521.jsonl`): `cat nfl_def521.jsonl ../CLA-512_scripts/nfl_rec_legs.jsonl | jq -n -c 'reduce inputs as $r ({M:{}, R:[]}; if $r.dfn != null then .M[$r.dfn + "|" + ($r.s|tostring) + "|" + ($r.w|tostring)] = $r elif $r.tk != null then .R += [$r] else . end) | .M as $M | .R[] | . as $r | ($r.gid|split("_")) as $p | $M[$r.opp + "|" + $p[0] + "|" + ($p[1]|tonumber|tostring)] as $d | $r + {pdr:($d.pdr // null), cra2:($d.cra2 // null), dn2:($d.n // null)}'`
5. NCAAB as-of (`ncaab_def521.jsonl`): per team-game rows from `ncaab_tg.jsonl`, `dbr = (Σprior blk + 0.10·200)/(Σprior opp 2PA + 200)`, `obr` the same for blocks suffered, `papg`/`pfpg`, prior = `d[0:10] <` this game's date.
6. NCAAB game panel (`ncaab_games521.jsonl`): join to `../CLA-061_scripts/feat.jsonl` on `id` and home/away; favourite = home if `fav == "h"`; `gbi = dbr_home + dbr_away`.
7. NBA defence (`nba_def521.jsonl`): from `../CLA-150_scripts/nba_tg150.jsonl`, `o2pa` = opp FGA − opp 3PA from the `fg`/`tp` strings, `dbr` shrunk 300 2PA to league 0.0993, prior = earlier timestamp.
8. NBA rim share (`nba_rim521.jsonl`): from `../CLA-067_scripts/pg.jsonl` players, key team + letters-only lowercase name, `rs = (Σprior rim + 0.30·40)/(Σprior FGA + 40)` over games with minutes > 0.
9. NBA legs (`nba_legs521.jsonl`, 10,685): `../CLA-053_scripts/nba_panel_box.jsonl` joined on `gid|opp` (opp = other side of `teams` split on `@`) and `gid|team|name`; `mid = (ask+bid)/2`; `ov = hit − mid` (YES) or `mid − hit` (NO); `sr = hit − mid`. `nba_legs521b.jsonl` adds `opa` (as-of opponent points allowed from `nba_pa521.jsonl`).
10. NCAAF (`cfb_def521.jsonl`): `cat data/raw/cfb/summary/4*[0-9].json | jq -c '… defensive totals[4] (PD), passing totals[0] (C/ATT) …'`, as in the report §3.4.

## Analysis passes → result files

| File | Pass |
|---|---|
| `res_nfl_persist.json` | split-half PD and catch rate; game-level correlations; PD terciles (n ≥ 4 prior games) |
| `res_nfl_dsort.json` | PD terciles inside catch-rate-allowed terciles; per-season r |
| `res_nfl_legs.json` | 350 real receiving legs with ask: over residual / YES / NO by PD tercile, game-clustered |
| `res_ncaab_persist.json` | split-half defence and offence block rates (≥ 8 games) |
| `res_ncaab_wf.json` | train < Dec 1, test Dec 1–23; totals and margin by tercile; ±15 tails; SD |
| `res_nba_legs.json` | four markets by opp tercile, train Dec 3–13 / test Dec 14–25; rim interaction |
| `res_nba_floors.json` | YES mid ≥ 0.85, NO mid ≥ 0.90 by tercile |
| `res_nba_no90.json` | NO 90+ by market, train/test; points-allowed double sort |
| `res_nba_ast.json` | assists mirror, double sort, mid band, miss concentration |
| `res_nba_ast_stress.json` | assists NO 90+: tight quotes, `cp`, ask, weekly |
| `res_nba_ast_ou.json` | assists NO 90+ inside closing-total terciles |
| `res_nba_totals.json` | 220 NBA games total residual by block environment |
| `res_nba_wf_brier.json` | walk-forward tercile-shift Brier with game-clustered SE |
| `res_nba_tail.json` | right-tail YES (mid ≤ 0.35): none in panel |
| `res_cfb_persist.json` | NCAAF PD split-half (18 teams) |

Helper defs used in every pass: `cl(f)` = mean and game-clustered SE of `f` (group_by gid, sqrt of the sum of squared cluster sums / n); `tb(x;c)` tercile bucket; `corr(a;b)` Pearson.

## Golden values

- NBA: league 0.0993 blocks/2PA, split-half r 0.682, cuts 0.09567 / 0.10540; 10,685 legs.
- Assists NO mid ≥ 0.90 (opp n ≥ 8): T1 n 158 hit 0.886 mid 0.939; T3 n 161 hit 0.981 mid 0.940; WF ΔBrier −0.00127 ± 0.00152.
- NCAAB: 5,508 team-games, league 0.0970, split-half 0.534; test n 931.
- NFL: 3,842 team-games; split-half PD 0.276; r(pdr, cra) −0.625; 350 legs with ask.
