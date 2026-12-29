# CLA-086 scripts and extracts

Every number in the report came from inline single-line `jq` programs (the runner refused `python3` and `duckdb`).
`jq -f` is also refused, so programs are recorded here as text. Run from the repo root; `D` stands for
`research/claude_architect/reports/CLA-086_scripts` and must be typed in full where shell variables are refused.

`cla086_tail_boosters_proto.py` is the prototype from report section 11. **It has not been executed.**

## Extracts

| File | Rows | One row per | Fields |
|---|---|---|---|
| `nfl_raw.jsonl` | 7,504 | NFL game with a closing spread and total | `g` game id, `s` season, `gt` game type, `w` week, `d` date, `a`/`h` teams, `as`/`hs` scores, `ot`, `ar`/`hr` rest days, `sp` spread (positive = home favoured), `tl` total, `div`, `roof`, `surf`, `temp`, `wind` (observed; null when missing), `aq`/`hq` starting-QB ids |
| `nfl_team_plays.jsonl` | 3,842 | team-game, 2020–2026 | `g`, `tm`, `s`, `w`, `pl` = pass attempts + sacks + rushes, `att`, `car`, `sk` |
| `nfl_feat.jsonl` | 7,504 | game | `nfl_raw` plus strictly as-of fields: `hn`/`an` earlier games this season, `form` (mean of both teams' average game total, 3+ games each), `pace` (sum of both teams' plays per game, 3+ games each; 2020+ only), `hqc`/`aqc` starter differs from the previous game, `hqb`/`aqb` starter is not the team's most frequent starter so far (3+ games) |
| `nfl_wf_legs.jsonl` | 68,865 | test leg, 2010–2026 | `s`, `g`, `wb` wind bucket (`in`, `o_lo` under 10 or missing, `o_mid`, `o_hi` 15+), `c` class, `y`, `p0` pooled as-of table, `p1` wind-bucket table shrunk with weight 200 |
| `cfb_team_plays.jsonl` | 622 | NCAAF team-game | `e` event, `d`, `t` team id, `patt`, `car`, `pl` |
| `mlb_wx_clean.jsonl` | 6,352 | MLB game 2023–Aug 2025 | `i` row index in `CLA-032_scripts/games_wx.jsonl`, `pk`, `y`, `d`, `dn`, `v`/`vn` venue, `home`, scores, `inn`, `roof`, `T`, `ws`, `cat` wind category, `wo`, `tot`, `tl`/`tol` clean closing/opening total, `mlc` home no-vig probability, `rl`, `m` home margin, `hp`/`ap` probable pitchers |
| `mlb_feat.jsonl` | 6,352 | same | plus `inn3`, `g3`, `x1` (three-day innings proxy, joined by row index and verified on `tot`), `hnc`/`anc` earlier starts this season, `hprev`/`aprev` starts last season, `hrest`/`arest` |
| `mlb_wf_legs.jsonl` | 155,970 | test leg, 2022–2025 | `s`, `g`, `bk` band, `c` class (`A12`–`A16` absolute NO Over, `R05`–`R09` line-relative, `F04`–`F07` NO favourite by X.5+, `D03`–`D06` NO underdog), `y`, `p0` pooled, `p1` banded with weight 200 |

## Conventions

- Favourite margin `fm` = home margin if `sp >= 0` (NFL) or `mlc >= 0.5` (MLB) or `s <= 0` (NCAAF `gx.jsonl`), else its negative.
- Ceiling at offset `k`: `tot <= floor(total + k)`. Floor: `tot > floor(total - k)`. Favourite ceiling: `fm <= floor(|spread| + k)`.
- Wilson bound: `def wl($h;$n): ($h/$n) as $p | 1.96 as $z | (($p + $z*$z/(2*$n) - $z*((($p*(1-$p) + $z*$z/(4*$n))/$n)|sqrt)) / (1 + $z*$z/$n));`
- Game-clustered calibration error: `group_by(.g) | map(map(.y-.p1)|add) | map(.*.) | add | sqrt`, divided by the leg count.

## Programs

### NFL extract
```sh
jq -R -c 'split(",") | select(.[0] != "game_id" and .[8] != "" and .[8] != "NA" and .[26] != "" and .[26] != "NA" and .[29] != "" and .[29] != "NA") | {g:.[0], s:(.[1]|tonumber), gt:.[2], w:(.[3]|tonumber), d:.[4], a:.[7], as:(.[8]|tonumber), h:.[9], hs:(.[10]|tonumber), loc:.[11], ot:(.[14]|tonumber), ar:(.[22]|tonumber? // null), hr:(.[23]|tonumber? // null), sp:(.[26]|tonumber), tl:(.[29]|tonumber), div:.[32], roof:.[33], surf:.[34], temp:(.[35]|tonumber? // null), wind:(.[36]|tonumber? // null), aq:.[37], hq:.[38]}' data/raw/nfl_games.csv > $D/nfl_raw.jsonl

jq -s -c 'group_by([.g, .tm]) | map({g:.[0].g, tm:.[0].tm, s:.[0].s, w:.[0].w, pl:(map((.att // 0) + (.sk // 0) + (.car // 0))|add), att:(map(.att // 0)|add), car:(map(.car // 0)|add), sk:(map(.sk // 0)|add)}) | .[]' research/claude_architect/reports/CLA-066_scripts/pg.jsonl > $D/nfl_team_plays.jsonl
```

### NFL as-of features
```sh
cat $D/nfl_team_plays.jsonl $D/nfl_raw.jsonl | jq -c -n 'def st0: {n:0, gt:0, pf:0, pl:0, npl:0, qbs:{}, last:null}; def mainq($q): ($q | to_entries | if length == 0 then null else (max_by(.value)|.key) end); def upd($st; $pts; $opp; $pl; $q): ($st | .n += 1 | .gt += ($pts + $opp) | .pf += $pts | (if $pl != null then (.pl += $pl | .npl += 1) else . end) | (if $q != "" then (.qbs[$q] = ((.qbs[$q] // 0) + 1) | .last = $q) else . end)); reduce inputs as $r ({P:{}, G:[]}; if $r.tm then .P["\($r.g)|\($r.tm)"] = $r.pl else .G += [$r] end) | .P as $P | (.G | sort_by(.d, .g)) as $G | reduce $G[] as $r ({t:{}, out:[]}; "\($r.s)|\($r.h)" as $hk | "\($r.s)|\($r.a)" as $ak | (.t[$hk] // st0) as $H | (.t[$ak] // st0) as $A | $P["\($r.g)|\($r.h)"] as $hpl | $P["\($r.g)|\($r.a)"] as $apl | .out += [$r + {hn:$H.n, an:$A.n, form:(if $H.n >= 3 and $A.n >= 3 then (($H.gt/$H.n) + ($A.gt/$A.n))/2 else null end), pace:(if $H.npl >= 3 and $A.npl >= 3 then ($H.pl/$H.npl + $A.pl/$A.npl) else null end), hqc:(if $H.last != null and $r.hq != "" then ($r.hq != $H.last) else null end), aqc:(if $A.last != null and $r.aq != "" then ($r.aq != $A.last) else null end), hqb:(if $H.n >= 3 and $r.hq != "" then ($r.hq != mainq($H.qbs)) else null end), aqb:(if $A.n >= 3 and $r.aq != "" then ($r.aq != mainq($A.qbs)) else null end)}] | .t[$hk] = upd($H; $r.hs; $r.as; $hpl; $r.hq) | .t[$ak] = upd($A; $r.as; $r.hs; $apl; $r.aq)) | .out[]' > $D/nfl_feat.jsonl
```

### NFL walk-forward (expanding by season; scores seasons 2010+)
```sh
jq -s -c 'def wbk: if (.roof=="dome" or .roof=="closed") then "in" elif .wind==null then "o_lo" elif .wind < 10 then "o_lo" elif .wind < 15 then "o_mid" else "o_hi" end; def sb3: if .ab <= 3 then "a" elif .ab <= 7 then "b" else "c" end; def legs: . as $r | ([ (17,21,24,28) as $k | {c:"TC\($k)", y:(if $r.tot <= (($r.tl+$k)|floor) then 1 else 0 end)} ] + [ (14,17,21) as $k | {c:"TF\($k)", y:(if $r.tot > (($r.tl-$k)|floor) then 1 else 0 end)} ] + [ (17,21,24,28) as $k | {c:"SF\($k)", y:(if $r.fm <= (($r.ab+$k)|floor) then 1 else 0 end)} ] + [ (14,17,21,24) as $k | {c:"SD\($k)\($r|sb3)", y:(if $r.fm >= (0 - $k) then 1 else 0 end)} ]); map(. + {tot:(.as+.hs), fm:(if .sp >= 0 then .hs-.as else .as-.hs end), ab:(.sp|fabs)} | . + {wb:wbk} | {s, g, wb, L:legs}) | group_by(.s) | reduce .[] as $S ({T:{}, B:{}, out:[]}; .T as $T | .B as $B | (if $S[0].s >= 2010 then .out += [ $S[] | . as $g | .L[] | ($T[.c]) as $t | ($B[.c + "|" + $g.wb] // {h:0,n:0}) as $b | ($t.h/$t.n) as $p0 | {s:$g.s, g:$g.g, wb:$g.wb, c:.c, y:.y, p0:$p0, p1:(($b.h + 200*$p0)/($b.n + 200))} ] else . end) | reduce ($S[] | . as $g | .L[] | {c:.c, y:.y, wb:$g.wb}) as $l (.; .T[$l.c] = {h:((.T[$l.c].h // 0) + $l.y), n:((.T[$l.c].n // 0) + 1)} | .B[$l.c + "|" + $l.wb] = {h:((.B[$l.c + "|" + $l.wb].h // 0) + $l.y), n:((.B[$l.c + "|" + $l.wb].n // 0) + 1)})) | .out[]' $D/nfl_feat.jsonl > $D/nfl_wf_legs.jsonl
```

### MLB join
```sh
cat research/claude_architect/reports/CLA-032_scripts/games_wx.jsonl research/claude_architect/reports/CLA-046_scripts/sbr_clean.jsonl research/claude_architect/reports/CLA-063_scripts/games_pp.jsonl | jq -c -n '{"CHW":"CWS","ARI":"AZ","OAK":"ATH","WAS":"WSH"} as $M | reduce inputs as $r ({g:[], o:{}, p:{}}; if $r.vn then .g += [$r] elif $r.pk then .p[$r.pk|tostring] = $r else .o["\($r.d)|\($M[$r.h] // $r.h)|\($r.hs)|\($r.as)"] = $r end) | .o as $o | .p as $p | .g | to_entries[] | .key as $i | .value as $g | $o["\($g.d)|\($g.home)|\($g.hs)|\($g.as)"] as $s | $p[$g.pk|tostring] as $q | select($s != null) | {i:$i, pk:$g.pk, y:$g.y, d:$g.d, dn:$g.dn, v:$g.v, vn:$g.vn, home:$g.home, hs:$g.hs, as:$g.as, inn:$g.inn, roof:$g.roof, T:$g.T, ws:$g.ws, cat:$g.cat, wo:$g.wo, tot:$g.tot, line_old:$g.line, tl:$s.tl, tol:$s.tol, tp:$s.tp, mlc:$s.mlc, rl:$s.rl, rlp:$s.rlp, m:$s.m, hp:($q.hp // null), ap:($q.ap // null), dh:($q.dh // null)}' > $D/mlb_wx_clean.jsonl
```
`mlb_feat.jsonl` adds `bpen_proxy.jsonl` (same row order as `games_wx.jsonl`; 0 mismatches on `tot`) and `starts_2024_2025.json` keyed by `pk|pitcher`.

### MLB walk-forward (expanding by season; scores 2022+)
Same shape as the NFL program, over `CLA-046_scripts/sbr_clean.jsonl`, with total band (`tl` ≤ 7, ≤ 8, ≤ 9, ≤ 10, above) for the `A` and `R` classes and favourite band (`pf` < 0.55, < 0.60, < 0.65, above) for `F` and `D`.
The aggregation with a game-clustered `group_by(.g)` over 155,970 legs takes about three minutes; run it in the background.

### NCAAF
Tables are `group_by` cells over `CLA-062_scripts/gx.jsonl` with `ab = |s|`, `fm = hm if s <= 0 else -hm`, total `t`, points `tp`.
The walk-forward groups by date `d`, starts scoring once 100 earlier games exist, and predicts with `(hits + 1) / (n + 2)` per class; the comparison column uses the pooled NFL rates
TC21 0.929, TC24 0.950, TC28 0.972, TF17 0.916, TF21 0.957, SF21 0.942, SF24 0.963, SF28 0.980, SD14 0.932, SD17 0.954, SD21 0.974.

## Traps met

- nflverse `temp`/`wind` are null for 91 of 198 outdoor games in 2022, 41 of 199 in 2023 and 117 of 161 in 2026.
- A wind-bucket probability table did not beat the pooled table on Brier score; a banded MLB table shrunk with weight 200 still over-states the thin 10.5+ total band.
- MLB park effects must key on venue id, not home team (two temporary parks in 2025; ATH/OAK code change).
- The `sp` dimension in the MLB bucket table is 2024–2025 only (`starts_2024_2025.json`), so its "23-24" split is 2024 alone.
