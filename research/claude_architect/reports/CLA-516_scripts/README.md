# CLA-516 scripts: cross-sport transfer of NBA-08 (exact self-created share of all shot attempts)

Report: `research/claude_architect/reports/cla-516_cross_sport_transfer_exact_self_created_share_of_all_shot_at.md`.

Every number marked [M] in the report came from one of the inline one-line `jq` programs below, run from the repo root in the Claude Architect parallel runner. `python3` needed approval and was not used, so `cla516_selfgen_shadow.py` is an **unexecuted** port. No SQLite database, `-wal`/`-shm` file or parquet file was opened, and `data/` was not scanned recursively. Holdout handling:
- the NHL pbp ends on 2026-12-22, and the NHL Kalshi legs (CLA-511) end on 2026-12-26;
- NCAAB attempts are filtered to `date < 2026-12-27T08:00Z` (the latest game kept is 2026-12-24);
- NFL rows are filtered to `s < 2026 or w < 17`.

Absolute paths were used on both sides of every redirect. `R` below stands for `/workspace/master-betting/research/claude_architect/reports`. The runs spelled the path out in full, because a shell variable in a redirect is refused.

## Files

| File | Rows | What it is |
|---|---|---|
| `nhl_att516.jsonl` | 600 games, 68,009 attempts | Every non-shootout regular-season attempt: `[shooter, eventOwnerTeamId, type(2 chars), shotType, goal, unassisted goal, own takeaway ≤6 s before, own attempt ≤3 s before, teammate/other attempt ≤3 s before, situationCode]` |
| `nhl_pg516.jsonl` | 19,661 | Skater-game counts: attempts `a`, tip/deflect/bat `tip`, attempts within 3 s of another player's attempt `trb`, own rebound `orb`, own takeaway `ota`, goals `gl`, unassisted goals `ug`, blocked `blk`, slap `slap` |
| `nhl_asof516.jsonl` | 13,218 | Strictly-prior (earlier date) last-20 window, ≥8 games and ≥20 attempts: `nd` (non-derivative share), `tipsh`, `ownsh`, `slapsh`, `ugsh`, `apg` |
| `nhl_sog_join516.jsonl` | 6,670 | `nhl_asof516` joined to the CLA-507 production pre-game SOG pmf (`q1`, `q2`) and outcomes |
| `nhl_ptslegs516.jsonl` | 2,399 | CLA-511 `KXNHLPTS` legs (Dec 3–26), joined to as-of features (`exact` = that game's own as-of row, else the player's latest earlier row) |
| `nhl_ptsno516.jsonl` | 1,265 | NO legs, `0.85 ≤ cp < 0.995`, with `ppg`, `gsh` (goal share of points, from CLA-511 L20 sums), `nd`, `apg` |
| `nhl_ppshare_pre1215.json` | 615 players | Share of each player's attempts at a man advantage, games before Dec 15 only (confound check) |
| `ncaab_att516.jsonl` | 2,757 games, 327,565 FGA | `[athlete, team, made, assisted, shot descriptor, 2/3]` from ESPN play text |
| `ncaab_pg516.jsonl` | player-games | `a`, `sc` (twin: sum of the league unassisted-make share of each attempt's descriptor), `mk`, `um` (unassisted non-putback makes), `pb` (putback/tip attempts), `a3`, `pts` (FG points only) |
| `ncaab_team_asof516.jsonl` | 3,539 | Team as-of last-10 twin share `s` and putback share `pbs` |
| `ncaab_games516.jsonl` | 1,553 | Games with both teams' as-of shares and CLA-061 DraftKings close total `ou`, actual `tot`, `tres` |
| `nfl_rec516.jsonl` | 36,248 | WR/TE/RB regular-season player-weeks 2020 to 2026 (week < 17): targets, receiving yards, air yards, YAC |
| `nfl_asof516.jsonl` | 24,099 | Prior-8-game YAC share `ysh` = YAC / receiving yards (needs ≥4 games, ≥60 yards), `adot8` |
| `nfl_join516.jsonl` | 65,331 | CLA-081 walk-forward receiving-yards rung rows (M2 = `p`) joined to `ysh` |
| `res_*.json` | — | Outputs quoted in the report |

## Feature definitions (as run)

- **NHL `nd`** (non-derivative attempt share) = 1 − (tip-in + deflected + bat attempts + attempts within 3 s of a different player's attempt) / all attempts, over the last 20 earlier games. In the report, low `nd` (T1) means net-front, deflection and rebound shooters.
- **NHL `tipsh`** = (tip-in + deflected + bat) / attempts. **`ownsh`** = (own rebound ≤ 3 s + own takeaway ≤ 6 s) / attempts. **`ugsh`** = unassisted goals / goals.
- Tercile cuts for the Kalshi points legs were fixed on the leg features dated before Dec 15 (no outcomes): `nd` 0.772 / 0.873, `tipsh` 0.058 / 0.128, `ownsh` 0.019 / 0.042. `ugsh` has a zero-heavy distribution, so both cuts are 0 and the terciles are degenerate.
- **NCAAB twin** `sc/a`: league unassisted share of made FGs by descriptor. It is computed from games before 2026-12-01 with a 20-make shrink to the league mean, and putbacks and tips are scored 0. The Nov rows therefore use an in-sample table; the Dec rows do not.
- **NFL `ysh`** = Σ YAC / Σ receiving yards over the prior 8 games.

## Programs (bodies exactly as run)

P1 NHL attempts:
```
cat /workspace/master-betting/research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $G | select($G.gameType == 2) | [$G.plays[] | select(.periodDescriptor.periodType != "SO") | {k:.typeDescKey, s:(((.timeInPeriod // "0:0")|split(":")|(.[0]|tonumber)*60 + (.[1]|tonumber)) + 1200*((.periodDescriptor.number // 1) - 1)), p:(.details.shootingPlayerId // .details.scoringPlayerId // .details.playerId), o:.details.eventOwnerTeamId, st:(.details.shotType // "na"), a1:.details.assist1PlayerId, sit:.situationCode}] as $P | {gid:$G.id, d:$G.gameDate, h:$G.homeTeam.id, at:[range(0; $P|length) as $i | $P[$i] as $e | select($e.k == "shot-on-goal" or $e.k == "missed-shot" or $e.k == "blocked-shot" or $e.k == "goal") | ([$P[0:$i][] | select($e.s - .s <= 6 and $e.s - .s >= 0 and .k == "takeaway" and .p == $e.p)]|length > 0) as $ta | ([$P[0:$i][] | select($e.s - .s <= 3 and $e.s - .s >= 0 and (.k == "shot-on-goal" or .k == "missed-shot" or .k == "blocked-shot") and .p == $e.p)]|length > 0) as $rb | ([$P[0:$i][] | select($e.s - .s <= 3 and $e.s - .s >= 0 and (.k == "shot-on-goal" or .k == "missed-shot" or .k == "blocked-shot") and .p != $e.p)]|length > 0) as $trb | [$e.p, $e.o, ($e.k|.[0:2]), $e.st, (if $e.k == "goal" then 1 else 0 end), (if $e.k == "goal" and $e.a1 == null then 1 else 0 end), (if $ta then 1 else 0 end), (if $rb then 1 else 0 end), (if $trb then 1 else 0 end), $e.sit]]}' > R/CLA-516_scripts/nhl_att516.jsonl
```
Golden (summary pass): `att 68009, goals 3763, unast_goals 247, own_takeaway_att 356, own_reb_att 1757, team_reb_att 5501`. Unassisted share of goals by type: wrist 0.085, snap 0.062, backhand 0.061, slap 0.036, deflected 0.043, tip-in 0.006.

P2 NHL skater-games and as-of window:
```
jq -c '. as $G | .at | group_by(.[0]) | map(select(.[0][0] != null) | {gid:$G.gid, d:$G.d, p:.[0][0], a:length, tip:(map(select(.[3]=="tip-in" or .[3]=="deflected" or .[3]=="bat"))|length), trb:(map(select(.[8]==1))|length), orb:(map(select(.[7]==1))|length), ota:(map(select(.[6]==1))|length), gl:(map(.[4])|add), ug:(map(.[5])|add), blk:(map(select(.[2]=="bl"))|length), slap:(map(select(.[3]=="slap"))|length)}) | .[]' R/CLA-516_scripts/nhl_att516.jsonl > R/CLA-516_scripts/nhl_pg516.jsonl && jq -s -c 'group_by(.p) | map(sort_by(.d) | . as $R | range(0; length) as $i | $R[$i] as $r | [$R[0:$i][] | select(.d < $r.d)] | .[-20:] as $W | select(($W|length) >= 8) | ($W|map(.a)|add) as $A | select($A >= 20) | {p:$r.p, gid:$r.gid, d:$r.d, n:($W|length), apg:($A/($W|length)), nd:(1 - (($W|map(.tip + .trb)|add)/$A)), tipsh:(($W|map(.tip)|add)/$A), ownsh:(($W|map(.orb + .ota)|add)/$A), slapsh:(($W|map(.slap)|add)/$A), ugsh:(if ($W|map(.gl)|add) > 0 then (($W|map(.ug)|add)/($W|map(.gl)|add)) else null end)}) | .[]' R/CLA-516_scripts/nhl_pg516.jsonl > R/CLA-516_scripts/nhl_asof516.jsonl
```

P3 NHL split-half reliability → `res_nhl_reliability.json` (players with 24+ games and 30+ attempts per half; odd/even games):
Golden: `players 436, r_nonderivative_share 0.744, r_tip_deflect_share 0.746, r_own_reb_takeaway_share 0.334, r_slap_share 0.781, r_attempts_pg 0.85; players_4g_each_half 137, r_unassisted_goal_share 0.217; mean_nd 0.823`.

P4 NHL Kalshi points legs join (`nhl_ptslegs516.jsonl`):
```
cat R/CLA-516_scripts/nhl_asof516.jsonl R/CLA-511_scripts/nhl_legs511.jsonl | jq -c -n 'reduce inputs as $r ({A:{}, L:{}, out:[]}; if ($r|has("nd")) then .A[($r.gid|tostring) + "_" + ($r.p|tostring)] = $r | .L[($r.p|tostring)] = ((.L[($r.p|tostring)] // []) + [$r]) elif ($r|has("cp")) then .out += [$r] else . end) | . as $S | .out[] | . as $x | ($S.A[($x.gid|tostring) + "_" + ($x.p|tostring)] // ([($S.L[($x.p|tostring)] // [])[] | select(.d < $x.d)] | max_by(.d))) as $f | select($f != null) | {d:$x.d, gid:$x.gid, p:$x.p, sd:$x.sd, th:$x.th, cp:$x.cp, ask:$x.ask, w:$x.w, exact:($S.A[($x.gid|tostring) + "_" + ($x.p|tostring)] != null), nd:$f.nd, tipsh:$f.tipsh, ownsh:$f.ownsh, apg:$f.apg, ugsh:$f.ugsh}' > R/CLA-516_scripts/nhl_ptslegs516.jsonl
```
`nhl_ptsno516.jsonl` is the same join restricted to `sd == "no"`, `0.85 ≤ cp < 0.995`, carrying `ppg = (G+A1+A2)/n20` and `gsh = G/(G+A1+A2)` (0.33 when no points) from the CLA-511 row.

P5 NHL points NO terciles → `res_nhl_pts_no_terciles.json` (game-clustered residual `w − cp`):
```
jq -s -c '. as $X | def q(a;p): (a|sort) as $s | $s[(($s|length)*p|floor)]; def cl(R): (R|length) as $n | if $n == 0 then null else (R | group_by(.gid) | map(map(.w - .cp)|add)) as $r | {n:$n, hit:((R|map(.w)|add)/$n*1000|round/10), cp:((R|map(.cp)|add)/$n*1000|round/10), res_pp:(($r|add)/$n*1000|round/10), se_pp:((($r|map(.*.)|add)|sqrt)/$n*1000|round/10)} end; ($X|map(select(.sd=="no" and .cp >= 0.85 and .cp < 0.995))) as $N | [("nd","tipsh","ownsh","ugsh") as $f | ($N|map(select(.[$f] != null))) as $NF | ($NF|map(select(.d < "2026-12-15"))|map(.[$f])) as $tr | [q($tr;0.333), q($tr;0.667)] as $c | ("T1","T2","T3") as $t | ($NF|map(select(if $t=="T1" then .[$f] < $c[0] elif $t=="T2" then (.[$f] >= $c[0] and .[$f] < $c[1]) else .[$f] >= $c[1] end))) as $R | {f:$f, t:$t, cuts:($c|map(.*1000|round/1000)), all:cl($R), h1:(cl($R|map(select(.d < "2026-12-15")))|.res_pp), h2:(cl($R|map(select(.d >= "2026-12-15")))|.res_pp), h2se:(cl($R|map(select(.d >= "2026-12-15")))|.se_pp)}]' R/CLA-516_scripts/nhl_ptslegs516.jsonl
```
Golden `nd`: T1 n 425, hit 86.8, cp 90.2, res −3.4 ± 1.9 (h1 −3.7, h2 −2.7 ± 2.7). T2 −1.8 ± 1.6. T3 n 431, hit 92.6, cp 90.8, +1.8 ± 1.3 (h1 +1.7, h2 +1.8 ± 2.3).

P6 NHL walk-forward offset (`res_nhl_pts_no_wf.json`, `res_nhl_pts_no_wf2.json`): Newton logistic on logit(cp) + b0 + b1·z(nd), train Dec 3–14 (900 legs), test Dec 15–26 (365 legs, 5 dates). Golden: `bz [-0.17, 0.132]`, Brier mid 0.07905, intercept-only 0.07907, nd 0.07883; Δ(nd − intercept) −0.00024 ± 0.00023 (date-clustered); with ppg and apg controls the nd coefficient is +0.15 and Brier 0.07883.

P7 Strata and confound checks: `res_nhl_pts_no_strata.json` (by rung, points level, price band), `res_nhl_pts_no_goalshare.json` (goal share), `res_nhl_pts_no_ppcontrol.json` (power-play share before Dec 15). Exact-join only: T1 n 363, −4.7 ± 2.2; T3 n 363, +1.9 ± 1.4.

P8 NHL SOG vs production → `res_nhl_sog_terciles.json`, `res_nhl_sog_floors.json` (cuts on rows before Nov 15, player-clustered).

P9 NCAAB attempts:
```
cat /workspace/master-betting/data/cbb/summaries/*.json | jq -c 'select((.boxscore.players|length)==2) | (.header.competitions[0].date) as $dt | select($dt < "2026-12-27T08:00Z") | {g:.header.id, d:$dt, at:[(.plays // [])[] | select((.type.text // "") != "MadeFreeThrow" and ((.text // "") | test(" (makes|misses) "))) | (.text) as $x | [(.participants[0].athlete.id // null), (.team.id // null), (if ($x|test(" makes ")) then 1 else 0 end), (if ($x|test("assists\\)")) then 1 else 0 end), ($x | (capture(" (makes|misses) (?<r>.*)") | .r) | gsub("\\(.*";"") | gsub("[0-9]+-foot ";"") | gsub("^(a |an )";"") | ltrimstr(" ") | rtrimstr(" ") | rtrimstr(".")), (if ($x|test("three point")) then 3 else 2 end)]]}' > R/CLA-516_scripts/ncaab_att516.jsonl
```
Golden: 327,565 FGA, 144,749 makes, 77,446 assisted. Unassisted share of makes: three point jumper 0.123, layup 0.488, jumper 0.66, driving layup 0.789, dunk 0.266, pullup jump shot 0.806, floating jump shot 0.758, tip in layup 0.997 (putback; scored 0 in the twin), step back jumpshot 0.907, alley oop dunk 0.049.

P10 NCAAB player-games:
```
jq -s -c '(map(select(.d < "2026-12-01"))|[.[].at[]]|map(select(.[2]==1))|group_by(.[4])|map({key:.[0][4], value:{m:length, u:(map(select(.[3]==0))|length)}})|from_entries) as $T | ($T|to_entries|map(.value)|{m:(map(.m)|add), u:(map(.u)|add)}) as $L | ($L.u/$L.m) as $lg | def isput: test("tip|putback|put back"); def uu($k): if ($k|isput) then 0 elif $T[$k] == null then $lg else (($T[$k].u + 20*$lg)/($T[$k].m + 20)) end; .[] | . as $G | [$G.at[] | select(.[0] != null)] | group_by(.[0]) | map({g:$G.g, d:$G.d, p:.[0][0], t:.[0][1], a:length, sc:(map(uu(.[4]))|add), mk:(map(.[2])|add), um:(map(select(.[2]==1 and .[3]==0 and ((.[4]|isput)|not)))|length), pb:(map(select(.[4]|isput))|length), a3:(map(select(.[5]==3))|length), pts:(map(select(.[2]==1)|.[5])|add // 0)}) | .[]' R/CLA-516_scripts/ncaab_att516.jsonl > R/CLA-516_scripts/ncaab_pg516.jsonl
```
Reliability golden (`res_ncaab_reliability.json`): players 613, r twin 0.839, r unassisted-make proxy 0.744, r attempts/g 0.736, r FG points/g 0.559, r points per attempt 0.167, twin vs proxy (full) 0.712.

P11 NCAAB totals (`res_ncaab_totals.json`): game share `gs` = mean of both teams' as-of last-10 twin; terciles cut on Nov games; date-clustered. Golden: r(gs, tot − close) −0.026; r(gs, close) −0.275; T1 +1.05 ± 0.78, T2 +0.41 ± 0.63, T3 +0.24 ± 0.87; 15+ over 18.9 / 18.0 / 15.9%, 15+ under 16.1 / 19.3 / 16.8%.

P12 NCAAB player dispersion (`res_ncaab_player_dispersion.json`, FG points, prior mean ≥ 8): CV 0.507 / 0.463 / 0.449; below mean − 1 SD 22.9 / 24.0 / 23.9%.

P13 NFL extract, as-of and join:
```
cat /workspace/master-betting/data/raw/nfl_week_2020.csv … /workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id" and (.[4] == "WR" or .[4] == "TE" or .[4] == "RB") and .[8] == "REG") | {pid:.[0], pg:.[4], s:(.[6]|tonumber), w:(.[7]|tonumber), tgt:(.[45]|tonumber? // 0), ry:(.[46]|tonumber? // 0), ay:(.[50]|tonumber? // 0), yac:(.[51]|tonumber? // 0)} | select(.s < 2026 or .w < 17)' > R/CLA-516_scripts/nfl_rec516.jsonl
jq -s -c 'group_by(.pid) | map(sort_by(.s*100+.w) | . as $R | range(0; length) as $i | $R[$i] as $r | ($R[([$i-8,0]|max):$i]) as $W | select(($W|length) >= 4) | ($W|map(.ry)|add) as $ry | select($ry >= 60) | {pid:$r.pid, s:$r.s, w:$r.w, pg:$r.pg, ysh:(($W|map(.yac)|add)/$ry), adot8:(($W|map(.ay)|add)/(([$W|map(.tgt)|add,1]|max))), ry8:$ry, n8:($W|length)}) | .[]' R/CLA-516_scripts/nfl_rec516.jsonl > R/CLA-516_scripts/nfl_asof516.jsonl
cat R/CLA-516_scripts/nfl_asof516.jsonl R/CLA-081_scripts/preds.jsonl | jq -c -n 'reduce inputs as $r ({A:{}, out:[]}; if ($r|has("ysh")) then .A[$r.pid + "_" + ($r.s|tostring) + "_" + ($r.w|tostring)] = [$r.ysh, $r.adot8] elif ($r.kind == "p" and $r.mk == "recy") then .out += [$r] else . end) | .A as $A | .out[] | . as $p | ($A[$p.pid + "_" + ($p.s|tostring) + "_" + ($p.w|tostring)]) as $f | select($f != null) | range(0; ($p.ks|length) - 1) as $j | {s:$p.s, w:$p.w, g:$p.g, pid:$p.pid, k:$p.ks[$j], y:$p.y[$j], p:$p.p2[$j], p0:$p.p0[$j], mu:$p.mu[2], ysh:$f[0], adot:$f[1], x:$p.x}' > R/CLA-516_scripts/nfl_join516.jsonl
```
(The `…` stands for the 2021 to 2025 files, which were listed in full.) Goldens: reliability `res_nfl_reliability.json` (WR r 0.592, TE 0.553, RB 0.456; aDOT 0.638 / 0.595 / 0.513); terciles `res_nfl_terciles.json`; offset `res_nfl_offset_wf.json` (Brier test model 0.19932, intercept 0.19965, offset 0.19977).

P14 NBA mirror (`res_nba_mirror_points.json`): CLA-145 `legs145.jsonl` points legs, `scs` terciles cut before Dec 15, game-clustered.

## Traps met

- `nhl_ptsno516.jsonl` has no `exact` field; run exact-only checks on `nhl_ptslegs516.jsonl`.
- `(map(.ppg)|add)/n` on an empty cell divides null; guard with `// 0` or check `length`.
- NHL `blocked-shot` events: `eventOwnerTeamId` is assumed to be the blocking team in the power-play check (P7). Only the confound check depends on it, not `nd`.
- NHL unassisted goals are 6.6% of goals, so the free make-side proxy that works in basketball (`ugsh`) is degenerate in hockey: split-half r 0.22.
