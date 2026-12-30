# CLA-875 scripts

CLA-875, Claude Architect Worker 5. Run 2026-12-30, about 01:20 to 02:10 PT.

- Every number comes from inline single-line `jq` (jq 1.7) with absolute paths. **Python was not executed.**
- No SQLite database, `-wal` or `-shm` file was opened. No production code was edited.
- Graded rows are from games on **Dec 21–26, 2026 only** (Dabble rows: Oct 21–Dec 11). The Dec 27+ holdout stays sealed: no NBA scoreboard file dated 2026-12-27 or later was read, and `g869.jsonl` rows are filtered to `d <= "2026-12-13"` before use.
- The README was written by a packaging fork. It re-ran T1, T2, T3 and T5 and compared them with `cmp`; all four were byte-identical to the stored outputs.

## Inputs (all read-only)

| File | Source | Used for |
|---|---|---|
| `CLA-765_scripts/l765.jsonl` | CLA-765 | 10,953 placed legs with placement epoch `T`, lead, placer bid/ask, teammate-news fields |
| `CLA-811_scripts/p811.jsonl` | CLA-811 | 722 unique `*PROT` YES legs with the standard-series tracker mid `m` and width `w` |
| `CLA-641_scripts/tips.jsonl` | CLA-641 | Tip times per game token (used for Dec 26 leads and the snapshot-timing check) |
| `CLA-869_scripts/g869.jsonl` | CLA-869 | DraftKings open and close spread per ESPN game id (T7 only, rows with `d <= 2026-12-13`) |
| `CLA-055_scripts/legs_graded.jsonl` | CLA-055 | Graded Dabble slip legs (T7: NBA, cohort `delivered`) |
| `data/raw/nba_v2/scoreboard/2026-12-{21,22,23,25,26}.json` | ESPN scoreboard snapshots | DraftKings open and as-of-fetch spread and total |

Scoreboard fetch times (file mtime, PT): Dec 21 file 14:45 on Dec 21; Dec 22 file 14:45 on Dec 22; Dec 23 file 06:34 on Dec 23; **Dec 25 file 03:00 on Dec 24**; **Dec 26 file 19:33 on Dec 25**. Every event in all five files is `STATUS_SCHEDULED`, so no score was read. ESPN labels the as-of-fetch line "close".

## Outputs

| File | Rows | What it holds |
|---|---:|---|
| `g875_asof.jsonl` | 41 | One row per NBA game Dec 21–26: ESPN id, UTC start, home/away, home spread open (`spo`) and as-of fetch (`spc`), total open (`too`) and as-of fetch (`toc`) |
| `j875.jsonl` | 1,676 | Unique NBA legs Dec 21–26 (PROT_FLOOR_YES 751, STD_PROP_YES 218, PROP_CEILING_NO 707): first placement, lead, news flags, standard-series mid |
| `j875g.jsonl` | 1,676 | `j875` plus the team's as-of spread move `mv`, total move `tmv`, team spread `tsp` |
| `t1_phase.json` | – | T1: `*PROT` YES calibration by placement phase, ask band and date |
| `t2_steam_news.json` | – | T2/T6: `*PROT`, all-YES and NO-ceiling cells by spread-move bucket, news, stat, near-miss band, anchors, risk state |
| `t3_sign_by_date.json` | – | T3: YES legs by spread-move direction, by date, paired within game; NO-ceiling mirror |
| `t3b_known_at_placement.json` | – | T3b (added by the fork): the T3 split restricted to legs first placed **after** the line snapshot, and its complement |
| `t4_wf_phase_prior.json` | – | T4: walk-forward Brier of ask, pooled band prior, phase-conditional band prior |
| `t5_wf_state_offset.json` | – | T5: walk-forward spread-move state offset on the placer mid |
| `t7_dabble_spread.json` | – | T7: Dabble NBA legs by DraftKings open-to-close spread move |
| `t8_ticket_replay.json` | – | T8: ticket-level replay of the in-play and spread-against flags |
| `t9_total_boosters.json` | – | T9: NBA total boosters by as-of total move |
| `multiple_testing_ledger.jsonl` | 10 | Looks per test family (273 main thread, 299 with T3b) |

## Fields of `j875g.jsonl`

| Field | Meaning |
|---|---|
| `tk`, `sd` | Kalshi ticker and side (`yes`/`no`); one row per ticker × side |
| `cls` | `PROT_FLOOR_YES`, `STD_PROP_YES` or `PROP_CEILING_NO` (from l765) |
| `game`, `d` | Game token (`26DEC23DETATL` = away DET at home ATL) and slate date |
| `y` | Outcome, 1 hit / 0 miss |
| `a`, `b` | Placer ask and bid on the placed market at the first placement |
| `mid` | `(a + b) / 2` at the first placement (for `*PROT` legs this is the `*PROT` book mid) |
| `lead` | Minutes from first placement to tip; negative = in play. Dec 26 is computed from the placement epoch `T` and the CLA-641 tips |
| `np`, `nlive` | Number of placements of this leg, and how many of them were in play |
| `tmN` | Count of teammate Out/Doubtful news items before placement |
| `tmK` | `true` if that news was in our snapshot at placement, `false` if public but not yet in the snapshot, `null` if no news |
| `st` | Stat (3PT, AST, PTS, REB, PRA) |
| `team` | First three letters of the ticker's third segment (the player's team, Kalshi code) |
| `sm`, `sw` | Standard-series tracker mid and width in cents from CLA-811 `p811` (last quote at or before tip − 30 min); null for non-`*PROT` legs |
| `pa` | Ask stored in `p811` for the same ticker |
| `amax`, `amin` | Highest and lowest ask across placements (`amin` is null when any placement has a null ask) |
| `mv` | Team spread now minus team spread at open, from the as-of snapshot. Positive = the line moved **against** the player's team |
| `tmv` | Game total now minus total at open |
| `tsp` | The player's team spread as of the snapshot (negative = favourite) |

## Programs (verbatim, in run order)

### 1. `g875_asof.jsonl`

```bash
cat /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-21.json /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-22.json /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-23.json /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-25.json /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-26.json | jq -c 'def num: if . == null then null else (gsub("[ou+]";"")|tonumber) end; .events[] | (.competitions[0]) as $c | ($c.odds[0] // {}) as $o | ($c.competitors|map({(.homeAway):.team.abbreviation})|add) as $t | {src:"asof", id, dt:.date, st:.status.type.name, ha:$t.home, aa:$t.away, spc:($o.pointSpread.home.close.line|num), spo:($o.pointSpread.home.open.line|num), toc:($o.total.over.close.line|num), too:($o.total.over.open.line|num)}' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/g875_asof.jsonl && wc -l /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/g875_asof.jsonl
```

The same extraction over `data/raw/nba_v2/scoreboard_updates/2026-12-{21,22,23,25,26}.json` returned `STATUS_FINAL` rows with no odds at all, so its output (`g875_close.jsonl`, lines only, no scores) was deleted. No closing line is on disk for Dec 22, 23 or 26.

### 2. `j875.jsonl`

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/tips.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-811_scripts/p811.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-765_scripts/l765.jsonl | jq -n -c 'reduce inputs as $r ({T:{},P:{},L:[]}; if ($r|has("tip")) then .T[$r.g] = (($r.tip|sub("-08:00";"Z")|fromdateiso8601) + 28800) elif ($r|has("u")) then .P[$r.u] = $r elif ($r|has("ticket")) then (if ($r.sport=="nba" and $r.d >= "2026-12-21" and ($r.cls=="PROT_FLOOR_YES" or $r.cls=="STD_PROP_YES" or $r.cls=="PROP_CEILING_NO")) then .L += [$r] else . end) else . end) | . as $S | $S.L | group_by(.tk + "|" + .sd) | map( . as $g | ($g | map(. + {lead2: (if .lead != null then .lead elif (.T != null and $S.T[.game] != null) then ((($S.T[.game] - .T)/60)|round) else null end)})) as $h | ($h | map(select(.T != null)) | if length > 0 then min_by(.T) else $h[0] end) as $f | ($S.P[$f.tk]) as $p | {tk:$f.tk, sd:$f.sd, cls:$f.cls, game:$f.game, d:$f.d, y:$f.y, a:$f.a, b:$f.b, mid:$f.mid, lead:$f.lead2, np:($h|length), nlive:($h|map(select(.lead2 != null and .lead2 < 0))|length), tmN:$f.tmN, tmK:$f.tmK, st:$f.st, team:($f.tk|split("-")[2][0:3]), sm:($p.m // null), sw:($p.w // null), pa:($p.a // null), amax:($h|map(.a)|max), amin:($h|map(.a)|min)}) | .[]' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875.jsonl
```

Coverage summary (the first two summary attempts failed on a null subtraction and wrote nothing; this is the one that ran):

```bash
jq -s -c '{n:length, cls:(group_by(.cls)|map({c:.[0].cls,n:length, lead:(map(select(.lead!=null))|length), live:(map(select(.lead!=null and .lead < 0))|length), sm:(map(select(.sm!=null))|length), bid:(map(select(.b!=null))|length), anull:(map(select(.a==null))|length), ynull:(map(select(.y==null))|length)})), byd:(map(select(.cls=="PROT_FLOOR_YES"))|group_by(.d)|map({d:.[0].d,n:length,lead:(map(select(.lead!=null))|length),live:(map(select(.lead!=null and .lead < 0))|length),anylive:(map(select(.nlive > 0))|length),sm:(map(select(.sm!=null))|length), adiff:(map(select(.pa!=null and .a!=null and ((.pa - .a)|fabs) > 0.011))|length), leadq:(map(.lead|select(.!=null))|sort|[.[0], .[(length/4|floor)], .[(length/2|floor)], .[(length*3/4|floor)], .[length-1]])}))}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875.jsonl
```

### 3. T1 `t1_phase.json`

```bash
jq -s -c 'def S($R; f): ($R|length) as $N | if $N == 0 then null else (($R|map(f)|add)/$N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d:(($mu * 10000|round)/100), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end)} end; def r3: (. * 1000|round)/1000; def row($R): ($R|length) as $N | if $N == 0 then {n:0} else {n:$N, g:($R|map(.game)|unique|length), dts:($R|map(.d)|unique|length), hit:(($R|map(.y)|add)/$N|r3), ask:(($R|map(.a)|add)/$N|r3), va:S($R; .y - .a), nb:($R|map(select(.b!=null))|length), vpm:S(($R|map(select(.b!=null))); .y - .mid), ns:($R|map(select(.sm!=null))|length), vsm:S(($R|map(select(.sm!=null))); .y - .sm), vas:S(($R|map(select(.sm!=null))); .y - .a)} end; def ph: if .lead == null then "NA" elif .lead < 0 then "LIVE" elif .lead < 60 then "PRE_0_60" elif .lead < 180 then "PRE_60_180" else "PRE_180p" end; def bd: if .a < 0.85 then "80-85" elif .a < 0.90 then "85-90" elif .a < 0.93 then "90-93" elif .a < 0.96 then "93-96" else "96+" end; [.[]|select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.80 and .y != null)|. + {ph:ph, bd:bd, pl:(if (.lead != null and .lead < 0) then "LIVE" else "PRE" end)}] as $A | ($A|map(select(.a >= 0.85 and .a < 0.96))) as $M | {all:row($M), byphase:($M|group_by(.ph)|map({k:.[0].ph} + row(.))), byband:($A|group_by(.bd + "|" + .pl)|map({k:(.[0].bd + "|" + .[0].pl)} + row(.))), bydate:($M|group_by(.d + "|" + .pl)|map({k:(.[0].d + "|" + .[0].pl)} + row(.)))}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t1_phase.json; jq -c '.all, .byphase[], .byband[], .bydate[]' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t1_phase.json
```

Row fields: `va` = hit − ask, `vpm` = hit − `*PROT` mid on legs with a bid (`nb`), `vsm` = hit − standard mid on legs with one (`ns`), `vas` = hit − ask on that same standard-mid subset. Each is `{d: pp, z: game-clustered}`.

### 4. `j875g.jsonl`

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/g875_asof.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875.jsonl | jq -n -c 'def K: ({"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"}[.]) // .; reduce inputs as $r ({G:{},L:[]}; if ($r|has("src")) then ((($r.dt[0:16] + ":00Z")|fromdateiso8601) - 28800|strftime("%d")) as $dd | .G["26DEC" + $dd + ($r.aa|K) + ($r.ha|K)] = $r else .L += [$r] end) | . as $S | $S.L | map(. as $l | ($S.G[$l.game]) as $g | $l + (if ($g == null or $g.spc == null or $g.spo == null) then {mv:null, tmv:null, tsp:null} else (($g.ha|K) == $l.team) as $home | {mv:(if $home then ($g.spc - $g.spo) else ($g.spo - $g.spc) end), tmv:($g.toc - $g.too), tsp:(if $home then $g.spc else (0 - $g.spc) end)} end)) | .[]' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl; jq -s -c '{n:length, mvnull:(map(select(.mv==null))|length), nullgames:(map(select(.mv==null)|.game)|unique), mvdist:(map(select(.mv!=null))|group_by(.mv)|map({mv:.[0].mv,n:length,teams:(map(.d[8:10] + .team)|unique)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl
```

### 5. T7 `t7_dabble_spread.json`

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-869_scripts/g869.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-055_scripts/legs_graded.jsonl | jq -n -c 'def S($R; f): ($R|length) as $N | if $N == 0 then null else (($R|map(f)|add)/$N) as $mu | ($R|group_by(.event_id)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.event_id)|unique|length) as $G | {d:(($mu * 10000|round)/100), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end)} end; def r3: (. * 1000|round)/1000; reduce inputs as $r ({G:{},L:[]}; if ($r|has("spc")) then (if $r.d <= "2026-12-13" then .G[$r.g] = $r else . end) elif ($r.league == "nba" and $r.cohort == "delivered") then .L += [$r] else . end) | . as $S | [$S.L | unique_by(.key) | .[] | . as $l | ($S.G[$l.event_id]) as $g | select($g != null and $g.spc != null and $g.spo != null) | ($g.ha == $l.team) as $home | (if ($home or $g.aa == $l.team) then (if $home then ($g.spc - $g.spo) else ($g.spo - $g.spc) end) else null end) as $mv | select($mv != null) | $l + {mv:$mv, bk:(if $mv >= 2 then "AG2" elif $mv > 0 then "AG1" elif $mv == 0 then "FLAT" elif $mv > -2 then "TW1" else "TW2" end)}] as $J | {n:($J|length), legs_in:($S.L|unique_by(.key)|length), cells:($J|group_by(.side + "|" + .bk)|map({k:(.[0].side + "|" + .[0].bk), n:length, ev:(map(.event_id)|unique|length), hit:((map(.hit)|add)/length|r3), p:((map(.p)|add)/length|r3), v:S(.; .hit - .p)})), more_ag:({n:($J|map(select(.side=="more" and .mv >= 1))|length)}), less_all:S(($J|map(select(.side=="less"))); .hit - .p), less_ag2:S(($J|map(select(.side=="less" and .mv >= 2))); .hit - .p), less_tw2:S(($J|map(select(.side=="less" and .mv <= -2))); .hit - .p), less_absmv2:S(($J|map(select(.side=="less" and (.mv >= 2 or .mv <= -2)))); .hit - .p)}' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t7_dabble_spread.json; cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t7_dabble_spread.json
```

### 6. T4 `t4_wf_phase_prior.json`

```bash
jq -s -c 'def r4: (. * 10000|round)/10000; def bnd: if .a < 0.90 then "lo" else "hi" end; [.[]|select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.85 and .a < 0.96 and .y != null)|. + {bn:bnd, live:(.lead != null and .lead < 0)}] as $M | ["2026-12-22","2026-12-23","2026-12-25","2026-12-26"] | map(. as $d | ($M|map(select(.d < $d))) as $tr | ($M|map(select(.d == $d))) as $te | (def rr($X): (($X|map(.y)|add // 0) + 100)/(($X|map(.a)|add // 0) + 100); {lo:rr($tr|map(select(.bn=="lo"))), hi:rr($tr|map(select(.bn=="hi"))), plo:rr($tr|map(select(.bn=="lo" and (.live|not)))), phi:rr($tr|map(select(.bn=="hi" and (.live|not)))), lv:rr($tr|map(select(.live)))}) as $r | ($te|map(. as $x | ($x.a) as $p0 | ($x.a * (if $x.bn=="lo" then $r.lo else $r.hi end)) as $p1 | (if $x.live then ($x.a * $r.lv) else ($x.a * (if $x.bn=="lo" then $r.plo else $r.phi end)) end) as $p2 | {b0:(($p0 - $x.y)|. * .), b1:(($p1 - $x.y)|. * .), b2:(($p2 - $x.y)|. * .), live:$x.live})) as $B | {d:$d, n:($te|length), nlive:($te|map(select(.live))|length), r:($r|map_values(r4)), B0:($B|map(.b0)|add|r4), B1:($B|map(.b1)|add|r4), B2:($B|map(.b2)|add|r4), d10:((($B|map(.b1 - .b0)|add)/($te|length))|. * 100000|round), d20:((($B|map(.b2 - .b0)|add)/($te|length))|. * 100000|round), d21:((($B|map(.b2 - .b1)|add)/($te|length))|. * 100000|round)}) | . as $rows | {rows:$rows, pooled:{n:($rows|map(.n)|add), B0:(($rows|map(.B0)|add)/($rows|map(.n)|add)|r4), B1:(($rows|map(.B1)|add)/($rows|map(.n)|add)|r4), B2:(($rows|map(.B2)|add)/($rows|map(.n)|add)|r4)}, t10:($rows|map(.d10)|(add/length) as $m | (map(($m - .)|. * .)|add/(length - 1)|sqrt) as $s | ($m/($s/(length|sqrt)))|. * 100|round/100), t20:($rows|map(.d20)|(add/length) as $m | (map(($m - .)|. * .)|add/(length - 1)|sqrt) as $s | ($m/($s/(length|sqrt)))|. * 100|round/100), t21:($rows|map(.d21)|(add/length) as $m | (map(($m - .)|. * .)|add/(length - 1)|sqrt) as $s | ($m/($s/(length|sqrt)))|. * 100|round/100)}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t4_wf_phase_prior.json; cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t4_wf_phase_prior.json
```

`B0` = ask, `B1` = ask × pooled band ratio, `B2` = ask × phase-conditional ratio (pregame band ratio, or one in-play ratio). Per-date `B*` are Brier **sums**; `pooled` are means. `d10`, `d20`, `d21` are per-leg Brier differences × 1e5; the `t` values are per-date paired t on those four numbers (df 3).

### 7. T9 `t9_total_boosters.json`

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/g875_asof.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/tips.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-765_scripts/l765.jsonl | jq -n -c 'def K: ({"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"}[.]) // .; def S($R; f): ($R|length) as $N | if $N == 0 then null else (($R|map(f)|add)/$N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d:(($mu * 10000|round)/100), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end)} end; def r3: (. * 1000|round)/1000; reduce inputs as $r ({G:{},T:{},L:[]}; if ($r|has("src")) then ((($r.dt[0:16] + ":00Z")|fromdateiso8601) - 28800|strftime("%d")) as $dd | .G["26DEC" + $dd + ($r.aa|K) + ($r.ha|K)] = $r elif ($r|has("tip")) then .T[$r.g] = (($r.tip|sub("-08:00";"Z")|fromdateiso8601) + 28800) elif ($r|has("ticket")) then (if ($r.sport=="nba" and $r.d >= "2026-12-21" and ($r.cls=="TAIL_TOTAL_NO" or $r.cls=="TOTAL_FLOOR_YES")) then .L += [$r] else . end) else . end) | . as $S | [$S.L | group_by(.tk + "|" + .sd) | .[] | (map(select(.T != null)) | if length > 0 then min_by(.T) else null end) as $f | select($f != null) | ($S.G[$f.game]) as $g | select($g != null and $g.toc != null and $g.too != null and $f.a != null and $f.y != null) | (if $f.lead != null then $f.lead elif $S.T[$f.game] != null then (($S.T[$f.game] - $f.T)/60) else null end) as $ld | select($ld != null and $ld >= 0) | ($g.toc - $g.too) as $tmv | {tk:$f.tk, cls:$f.cls, game:$f.game, d:$f.d, y:$f.y, a:$f.a, mid:$f.mid, b:$f.b, tmv:$tmv, ag:(if $f.cls=="TAIL_TOTAL_NO" then $tmv else (0 - $tmv) end)} | . + {bk:(if .ag >= 2 then "AG2" elif .ag <= -2 then "TW2" else "FLAT" end)}] as $J | {n:($J|length), cells:($J|group_by(.cls + "|" + .bk)|map({k:(.[0].cls + "|" + .[0].bk), n:length, g:(map(.game)|unique|length), hit:((map(.y)|add)/length|r3), ask:((map(.a)|add)/length|r3), va:S(.; .y - .a), vm:S((map(select(.b != null))); .y - .mid)})), bycls:($J|group_by(.cls)|map({k:.[0].cls, n:length, g:(map(.game)|unique|length), hit:((map(.y)|add)/length|r3), ask:((map(.a)|add)/length|r3), va:S(.; .y - .a)}))}' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t9_total_boosters.json; cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t9_total_boosters.json
```

### 8. T2 `t2_steam_news.json`

```bash
jq -s -c 'def S($R; f): ($R|length) as $N | if $N == 0 then null else (($R|map(f)|add)/$N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d:(($mu * 10000|round)/100), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end)} end; def r3: (. * 1000|round)/1000; def row($R): ($R|length) as $N | if $N == 0 then {n:0} else {n:$N, g:($R|map(.game)|unique|length), hit:(($R|map(.y)|add)/$N|r3), ask:(($R|map(.a)|add)/$N|r3), va:S($R; .y - .a), vm:S(($R|map(select(.b!=null))); .y - .mid), ns:($R|map(select(.sm!=null))|length), vs:S(($R|map(select(.sm!=null))); .y - .sm)} end; def bk: if .mv == null then "NA" elif .mv >= 2 then "AG2" elif .mv >= 1 then "AG1" elif .mv > -1 then "FLAT" elif .mv > -2 then "TW1" else "TW2" end; def grp(f): group_by(f)|map({k:(.[0]|f)} + row(.)); [.[]|select(.a != null and .a >= 0.80 and .y != null)|. + {bk:bk, pre:(.lead != null and .lead >= 0), seen:(if (.d == "2026-12-21" or .d == "2026-12-25") then "SEEN" else "NEW" end)}] as $A | ($A|map(select(.cls=="PROT_FLOOR_YES" and .a >= 0.85 and .a < 0.96 and .pre))) as $P | ($A|map(select(.sd=="yes" and .pre))) as $Y | ($A|map(select(.cls=="PROP_CEILING_NO" and .pre))) as $N | {prot_bk:($P|grp(.bk)), prot_bk_seen:($P|map(select(.bk=="AG2" or .bk=="TW2"))|grp(.bk + "|" + .seen)), prot_ag2_teams:($P|map(select(.bk=="AG2"))|grp(.d[8:10] + .team)), yes_bk:($Y|grp(.bk)), yes_ag2_seen:($Y|map(select(.bk=="AG2"))|grp(.seen)), no_bk:($N|grp(.bk)), prot_news:($P|grp(if .tmK == null then "noNews" elif .tmK then "newsKnown" else "newsNotInSnap" end)), prot_stat:($P|grp(.st)), nm:($P|map(select(.a >= 0.93))|grp(if .sm == null then "nosm" elif .sm < 0.93 then "sm_lt93" else "sm_ge93" end)), nm_bk:($P|map(select(.a >= 0.93))|grp(.bk)), anchor_bk:($A|map(select(.cls=="PROT_FLOOR_YES" and .a >= 0.96))|grp(.bk + "|" + (if .pre then "PRE" else "LIVE" end))), risk:($A|map(select(.cls=="PROT_FLOOR_YES" and .a >= 0.85 and .a < 0.96 and .lead != null))|grp(if (.lead < 0) then "LIVE" elif .bk=="AG2" then "PRE_AG2" else "PRE_CLEAN" end)), absmv:($P|grp(if .mv == null then "NA" elif (.mv >= 2 or .mv <= -2) then "ABS2" else "LT2" end))}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t2_steam_news.json; jq -c 'to_entries[]|{k:.key, v:.value}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t2_steam_news.json
```

`SEEN` = Dec 21 and Dec 25 (dates CLA-869 already used); `NEW` = Dec 22, 23, 26.

### 9. T8 `t8_ticket_replay.json`

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/g875_asof.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/tips.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-765_scripts/l765.jsonl | jq -n -c 'def K: ({"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"}[.]) // .; def r3: (. * 1000|round)/1000; reduce inputs as $r ({G:{},T:{},L:[]}; if ($r|has("src")) then ((($r.dt[0:16] + ":00Z")|fromdateiso8601) - 28800|strftime("%d")) as $dd | .G["26DEC" + $dd + ($r.aa|K) + ($r.ha|K)] = $r elif ($r|has("tip")) then .T[$r.g] = (($r.tip|sub("-08:00";"Z")|fromdateiso8601) + 28800) elif ($r|has("ticket")) then (if $r.d >= "2026-12-21" then .L += [$r] else . end) else . end) | . as $S | [$S.L | group_by(.ticket) | .[] | . as $t | ($t | map(. as $l | (if $l.lead != null then $l.lead elif ($l.T != null and $S.T[$l.game] != null) then (($S.T[$l.game] - $l.T)/60) else null end) as $ld | ($S.G[$l.game]) as $g | ($l.tk|split("-")[2][0:3]) as $tm | (if ($g == null or $g.spc == null or $g.spo == null or $l.sport != "nba") then null elif (($g.ha|K) == $tm) then ($g.spc - $g.spo) elif (($g.aa|K) == $tm) then ($g.spo - $g.spc) else null end) as $mv | {y:$l.y, a:$l.a, live:($ld != null and $ld < 0), p96:($l.cls=="PROT_FLOOR_YES" and $l.a != null and $l.a < 0.96), ag2:(($l.cls=="PROT_FLOOR_YES" or $l.cls=="STD_PROP_YES") and $mv != null and $mv >= 2)})) as $L | {t:$t[0].ticket, d:$t[0].d, n:($L|length), ok:(($L|map(select(.y==null or .a==null))|length) == 0), win:(if ($L|map(select(.y==null))|length) > 0 then null else (if ($L|map(.y)|add) == ($L|length) then 1 else 0 end) end), ex:(if ($L|map(select(.a==null))|length) > 0 then null else ($L|map(.a|log)|add|exp) end), nlive:($L|map(select(.live))|length), np96:($L|map(select(.p96))|length), nag2:($L|map(select(.ag2))|length), miss:($L|map(select(.y==0))|length), miss_live:($L|map(select(.y==0 and .live))|length), miss_ag2:($L|map(select(.y==0 and .ag2))|length), miss_p96:($L|map(select(.y==0 and .p96))|length)}] as $T | def agg($X): {tk:($X|length), slates:($X|map(.d)|unique|length), wins:($X|map(.win // 0)|add), ex:($X|map(.ex // 0)|add|r3), legs:($X|map(.n)|add), miss:($X|map(.miss)|add), miss_live:($X|map(.miss_live)|add), miss_ag2:($X|map(.miss_ag2)|add), miss_p96:($X|map(.miss_p96)|add), one_miss:($X|map(select(.miss==1))|length)}; {all:agg($T), priced:agg($T|map(select(.ok))), any_live:agg($T|map(select(.ok and .nlive > 0))), no_live:agg($T|map(select(.ok and .nlive == 0))), any_ag2:agg($T|map(select(.ok and .nag2 > 0))), no_ag2:agg($T|map(select(.ok and .nag2 == 0))), clean_state:agg($T|map(select(.ok and .nag2 == 0 and .nlive == 0))), clean_all:agg($T|map(select(.ok and .nag2 == 0 and .nlive == 0 and .np96 == 0))), one_miss_by:{live:($T|map(select(.miss==1 and .miss_live==1))|length), ag2:($T|map(select(.miss==1 and .miss_ag2==1))|length), p96:($T|map(select(.miss==1 and .miss_p96==1))|length), all:($T|map(select(.miss==1))|length)}}' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t8_ticket_replay.json; cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t8_ticket_replay.json
```

### 10. T3 `t3_sign_by_date.json`

```bash
jq -s -c 'def S($R; f): ($R|length) as $N | if $N == 0 then null else (($R|map(f)|add)/$N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d:(($mu * 10000|round)/100), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end)} end; def r3: (. * 1000|round)/1000; def row($R): ($R|length) as $N | if $N == 0 then {n:0} else {n:$N, g:($R|map(.game)|unique|length), hit:(($R|map(.y)|add)/$N|r3), ask:(($R|map(.a)|add)/$N|r3), va:S($R; .y - .a), vm:S(($R|map(select(.b!=null))); .y - .mid)} end; def sg: if .mv == null then "NA" elif .mv >= 1 then "AG" elif .mv <= -1 then "TW" else "FLAT" end; def grp(f): group_by(f)|map({k:(.[0]|f)} + row(.)); [.[]|select(.a != null and .a >= 0.80 and .y != null and .lead != null and .lead >= 0 and .mv != null)|. + {sg:sg}] as $A | ($A|map(select(.sd=="yes"))) as $Y | {yes_sign:($Y|grp(.sg)), yes_sign_date:($Y|grp(.d[8:10] + "|" + .sg)), prot8596_sign_date:($Y|map(select(.cls=="PROT_FLOOR_YES" and .a >= 0.85 and .a < 0.96))|grp(.d[8:10] + "|" + .sg)), paired:($Y|map(select(.sg != "FLAT"))|group_by(.game)|map({g:.[0].game, ag:(map(select(.sg=="AG"))|{n:length, r:(if length > 0 then ((map(.y - .a)|add)/length * 1000|round)/10 else null end)}), tw:(map(select(.sg=="TW"))|{n:length, r:(if length > 0 then ((map(.y - .a)|add)/length * 1000|round)/10 else null end)})})), no_sign:($A|map(select(.cls=="PROP_CEILING_NO"))|grp(.sg))}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t3_sign_by_date.json; jq -c 'to_entries[]' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t3_sign_by_date.json; date
```

### 11. T5 `t5_wf_state_offset.json`

```bash
jq -s -c 'def r4: (. * 10000|round)/10000; def cl: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; def sg: if .mv >= 1 then "AG" elif .mv <= -1 then "TW" else "FLAT" end; def Z($R; f): ($R|length) as $N | (($R|map(f)|add)/$N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d:(($mu * 100000|round)/100000), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end), G:$G}; [.[]|select(.sd=="yes" and .a != null and .a >= 0.80 and .y != null and .lead != null and .lead >= 0 and .mv != null)|. + {sg:sg, pm:(if .b != null then .mid else .a end)}] as $A | [("2026-12-23","2026-12-25","2026-12-26") as $d | ($A|map(select(.d < $d))) as $tr | (reduce ("AG","TW","FLAT") as $s ({}; .[$s] = (($tr|map(select(.sg==$s))) as $X | (($X|map(.pm - .y)|add // 0)/(($X|length) + 50))))) as $off | $A[] | select(.d == $d) | . as $x | (($x.pm - (if $x.sg == "FLAT" then 0 else $off[$x.sg] end))|cl) as $p1 | (($x.pm - (if $x.sg == "AG" then ([$off.AG, 0]|max) else 0 end))|cl) as $p2 | $x + {off:$off, b0:(($x.a - $x.y)|. * .), bm:(($x.pm - $x.y)|. * .), b1:(($p1 - $x.y)|. * .), b2:(($p2 - $x.y)|. * .), p1:$p1}] as $T | {n:($T|length), offs:($T|group_by(.d)|map({d:.[0].d, n:length, off:(.[0].off|map_values(r4)), B_ask:((map(.b0)|add)/length|r4), B_mid:((map(.bm)|add)/length|r4), B_state2:((map(.b1)|add)/length|r4), B_state1:((map(.b2)|add)/length|r4)})), pooled:{B_ask:(($T|map(.b0)|add)/($T|length)|r4), B_mid:(($T|map(.bm)|add)/($T|length)|r4), B_state2:(($T|map(.b1)|add)/($T|length)|r4), B_state1:(($T|map(.b2)|add)/($T|length)|r4)}, z_state2_vs_mid:Z($T; .b1 - .bm), z_state1_vs_mid:Z($T; .b2 - .bm), z_state2_vs_ask:Z($T; .b1 - .b0), nonflat:(($T|map(select(.sg != "FLAT"))) as $U | {n:($U|length), B_mid:(($U|map(.bm)|add)/($U|length)|r4), B_state2:(($U|map(.b1)|add)/($U|length)|r4), z:Z($U; .b1 - .bm), cal_AG:(($U|map(select(.sg=="AG"))) as $V | {n:($V|length), hit:(($V|map(.y)|add)/($V|length)|r4), pm:(($V|map(.pm)|add)/($V|length)|r4), p1:(($V|map(.p1)|add)/($V|length)|r4)}), cal_TW:(($U|map(select(.sg=="TW"))) as $V | {n:($V|length), hit:(($V|map(.y)|add)/($V|length)|r4), pm:(($V|map(.pm)|add)/($V|length)|r4), p1:(($V|map(.p1)|add)/($V|length)|r4)})})}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t5_wf_state_offset.json; cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t5_wf_state_offset.json
```

`B_state2` applies the walk-forward AG and TW offsets (two-sided); `B_state1` applies only a positive AG offset. `pm` is the placer mid, or the ask when the bid is null. The FLAT offset is fitted and printed but never applied.

### 12. T3b `t3b_known_at_placement.json` (packaging fork)

A leg is `known` when its first placement came **after** the line snapshot for its slate: `lead <= (tip − snapshot) / 60`. Snapshot epochs are the file mtimes listed above.

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/tips.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl | jq -n -c 'def S($R; f): ($R|length) as $N | if $N == 0 then null else (($R|map(f)|add)/$N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d:(($mu * 10000|round)/100), z:(if ($v > 0 and $G > 1) then ((($mu * $N/((($G/($G - 1)) * $v)|sqrt)) * 100|round)/100) else null end)} end; def r3: (. * 1000|round)/1000; def row($R): ($R|length) as $N | if $N == 0 then {n:0} else {n:$N, g:($R|map(.game)|unique|length), hit:(($R|map(.y)|add)/$N|r3), ask:(($R|map(.a)|add)/$N|r3), va:S($R; .y - .a), vm:S(($R|map(select(.b!=null))); .y - .mid)} end; def sg: if .mv >= 1 then "AG" elif .mv <= -1 then "TW" else "FLAT" end; def grp(f): group_by(f)|map({k:(.[0]|f)} + row(.)); reduce inputs as $r ({T:{},L:[]}; if ($r|has("tip")) then .T[$r.g] = (($r.tip|sub("-08:00";"Z")|fromdateiso8601) + 28800) else .L += [$r] end) | . as $S | {"2026-12-21":("2026-12-21T22:45:31Z"|fromdateiso8601), "2026-12-22":("2026-12-22T22:45:32Z"|fromdateiso8601), "2026-12-23":("2026-12-23T14:34:41Z"|fromdateiso8601), "2026-12-25":("2026-12-24T11:00:39Z"|fromdateiso8601), "2026-12-26":("2026-12-26T03:33:40Z"|fromdateiso8601)} as $SN | [$S.L[] | select(.sd=="yes" and .a != null and .a >= 0.80 and .y != null and .lead != null and .lead >= 0 and .mv != null) | . as $l | ($S.T[$l.game]) as $tip | select($tip != null) | $l + {sg:sg, known:($l.lead <= (($tip - $SN[$l.d])/60))}] as $Y | {n:($Y|length), n_known:($Y|map(select(.known))|length), known_sign:($Y|map(select(.known))|grp(.sg)), known_sign_date:($Y|map(select(.known))|grp(.d[8:10] + "|" + .sg)), notknown_sign:($Y|map(select(.known|not))|grp(.sg)), notknown_sign_date:($Y|map(select(.known|not))|grp(.d[8:10] + "|" + .sg)), prot8596_known_sign:($Y|map(select(.known and .cls=="PROT_FLOOR_YES" and .a >= 0.85 and .a < 0.96))|grp(.sg)), paired_known:($Y|map(select(.known and .sg != "FLAT"))|group_by(.game)|map({g:.[0].game, ag:(map(select(.sg=="AG"))|{n:length, r:(if length > 0 then ((map(.y - .a)|add)/length * 1000|round)/10 else null end)}), tw:(map(select(.sg=="TW"))|{n:length, r:(if length > 0 then ((map(.y - .a)|add)/length * 1000|round)/10 else null end)})}))}' > /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t3b_known_at_placement.json; jq -c 'to_entries[]' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/t3b_known_at_placement.json
```

### 13. Check programs (packaging fork; printed, not saved)

Anchor, null-move and team-parse counts:

```bash
jq -s -c '{anchors_all:(map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.96 and .y != null))|length), anchors_live:(map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.96 and .lead != null and .lead < 0))|length), anchors_leadnull:(map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.96 and .lead == null))|map({tk, d, a, y, mv})), anchors_pre_known:(map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.96 and .y != null and .lead != null and .lead >= 0))|length), anchors_hits:(map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.96 and .y != null)|.y)|add), prot_leadnull:(map(select(.cls=="PROT_FLOOR_YES" and .lead == null))|map({d, a})), detchi:(map(select(.game=="26DEC26DETCHI"))|{n:length, mvnull:(map(select(.mv==null))|length)}), mvnull_other:(map(select(.mv==null and .game != "26DEC26DETCHI"))|length), team_not_in_game:(map(select(.team != .game[7:10] and .team != .game[10:13]))|{n:length, ex:(.[0:5]|map({tk, game, team}))}), game_len:(map(.game|length)|unique), preclean_mvnull:(map(select(.cls=="PROT_FLOOR_YES" and .a != null and .a >= 0.85 and .a < 0.96 and .y != null and .lead != null and .lead >= 0 and .mv == null))|length)}' /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl
```

Placement before or after the snapshot (`sub` = the T3 analysis filter; `nonflat` = `|mv| >= 1`):

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-641_scripts/tips.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl | jq -n -c 'reduce inputs as $r ({T:{},L:[]}; if ($r|has("tip")) then .T[$r.g] = (($r.tip|sub("-08:00";"Z")|fromdateiso8601) + 28800) else .L += [$r] end) | . as $S | {"2026-12-21":("2026-12-21T22:45:31Z"|fromdateiso8601), "2026-12-22":("2026-12-22T22:45:32Z"|fromdateiso8601), "2026-12-23":("2026-12-23T14:34:41Z"|fromdateiso8601), "2026-12-25":("2026-12-24T11:00:39Z"|fromdateiso8601), "2026-12-26":("2026-12-26T03:33:40Z"|fromdateiso8601)} as $SN | [$S.L[] | select(.sd=="yes" and .lead != null) | . as $l | ($S.T[$l.game]) as $tip | {d:$l.d, sub:($l.a != null and $l.a >= 0.80 and $l.y != null and $l.lead >= 0 and $l.mv != null), nonflat:($l.mv != null and ($l.mv >= 1 or $l.mv <= -1)), tipnull:($tip==null), gap:(if $tip == null then null else (($tip - $SN[$l.d])/60|round) end), before:(if $tip == null then null else ($l.lead > (($tip - $SN[$l.d])/60)) end)}] | group_by(.d) | map({d:.[0].d, n:length, tipnull:(map(select(.tipnull))|length), before:(map(select(.before==true))|length), after:(map(select(.before==false))|length), gap_minmax:(map(.gap|select(. != null))|[min, max]), sub_n:(map(select(.sub))|length), sub_before:(map(select(.sub and .before==true))|length), sub_after:(map(select(.sub and .before==false))|length), sub_tipnull:(map(select(.sub and .tipnull))|length), sub_nonflat_n:(map(select(.sub and .nonflat))|length), sub_nonflat_before:(map(select(.sub and .nonflat and .before==true))|length)})'
```

Dabble join drop-outs:

```bash
cat /workspace/master-betting/research/claude_architect/reports/CLA-869_scripts/g869.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-055_scripts/legs_graded.jsonl | jq -n -c 'reduce inputs as $r ({G:{},L:[]}; if ($r|has("spc")) then (if $r.d <= "2026-12-13" then .G[$r.g] = $r else . end) elif ($r.league == "nba" and $r.cohort == "delivered") then .L += [$r] else . end) | . as $S | ($S.L|unique_by(.key)) as $U | {delivered_rows:($S.L|length), unique_keys:($U|length), no_game:($U|map(select($S.G[.event_id] == null))|length), no_line:($U|map(. as $l | select($S.G[$l.event_id] != null and ($S.G[$l.event_id].spc == null or $S.G[$l.event_id].spo == null)))|length), team_mismatch:($U|map(. as $l | ($S.G[$l.event_id]) as $g | select($g != null and $g.spc != null and $g.spo != null and $g.ha != $l.team and $g.aa != $l.team)|{team:$l.team, ha:$g.ha, aa:$g.aa})|{n:length, ex:(unique|.[0:6])}), dup_hit_conflict:($S.L|group_by(.key)|map(select((map(.hit)|unique|length) > 1))|length), mv_values:($U|map(. as $l | ($S.G[$l.event_id]) as $g | select($g != null and $g.spc != null and $g.spo != null) | ($g.spc - $g.spo))|unique)}'
```

## Verification

| Program | Re-run vs stored output |
|---|---|
| T1 `t1_phase.json` | identical (`cmp`) |
| T2 `t2_steam_news.json` | identical |
| T3 `t3_sign_by_date.json` | identical |
| T5 `t5_wf_state_offset.json` | identical |

The `_chk` files were deleted after the comparison. T4, T7, T8 and T9 were not re-run.

## Notes and defects

**(a) The anchor count is 81, and none was in play.** `*PROT` YES legs at ask ≥ 0.96 with an outcome: **81, all hit**. In play (`lead < 0`): **0**. Known pre-game lead: **80**. Null lead: **1** (`KXNBAPRAPROT-26DEC26PHXDAL-PHXDBOOKER15-35`, Dec 26, ask 0.98, hit, `mv` 0). In `t2_steam_news.json` the `anchor_bk` key `FLAT|LIVE` (n = 1) is that null-lead leg: the cell labels "not known pre-game" as `LIVE`. T1 labels the same leg `PRE` (its `pl` field treats a null lead as pre-game), which is why T1 shows `96+|PRE` n = 81. Any count of "82 anchors" double-counts this leg. Four `*PROT` legs in all have a null lead (Dec 26, asks 0.80, 0.81, 0.83, 0.98); none is in the 85–96¢ band.

**(b) One game has no line.** `26DEC26DETCHI` has no DraftKings line in the Dec 26 snapshot, so `mv`, `tmv` and `tsp` are null on its **49** legs. No other leg has a null `mv`. In T2 the `risk` cell `PRE_CLEAN` (366 legs) includes **15** `*PROT` 85–96¢ legs from that game whose move is unknown, not flat.

**(c) T9 buckets.** `FLAT` in `t9_total_boosters.json` means |total move| < 2 points (11 of 68 legs). `AG2` is a move of 2+ against the leg (total up for NO Over, total down for YES Over).

**(d) The line snapshot post-dates most Dec 21 placements, and a majority of the Dec 23 non-flat ones.** `mv` is an as-of-snapshot value, not an as-of-placement value. YES legs (`*PROT` + standard) with a known lead:

| Slate | Snapshot (PT) | Minutes snapshot → tip | YES legs | First placed **before** snapshot | T3-filter legs | of those, before | Non-flat T3 legs | of those, before |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Dec 21 | Dec 21 14:45 | 74–284 | 326 | **227 (69.6%)** | 254 | **227 (89.4%)** | 202 | **176 (87.1%)** |
| Dec 22 | Dec 22 14:45 | 74–284 | 42 | 0 | 0 | 0 | 0 | 0 |
| Dec 23 | Dec 23 06:34 | 565–775 | 285 | **62 (21.8%)** | 159 | **61 (38.4%)** | 70 | **41 (58.6%)** |
| Dec 25 | Dec 24 03:00 | 1,949–2,429 | 111 | 0 | 73 | 0 | 52 | 0 |
| Dec 26 | Dec 25 19:33 | 866–1,436 | 201 | 0 | 151 | 0 | 0 | 0 |

(Dec 22 YES legs sit in three games: DAL–GSW 26, DET–OKC 11, TOR–WAS 5. None passes the T3 filter with a pre-game lead, so Dec 22 contributes no leg to T3 or T5.)

So T2, T3 and T5 measure "the line had moved by the snapshot", which was knowable at placement for only **349 of 637** analysed YES legs. `t3b_known_at_placement.json` restricts to those:

| Subset (pregame YES, ask ≥ 0.80) | AG (≥ 1 against) | FLAT | TW (≥ 1 toward) |
|---|---|---|---|
| All (T3) | 167 legs, −13.74 pp, z −2.91 | 313, −3.14, z −1.49 | 157, +6.58, z 3.41 |
| **Known at placement** | **62 legs / 11 games, −14.21 pp, z −1.97** | 242, +0.14, z 0.09 | 45 / 12, +5.84, z 1.80 |
| Placed before the snapshot | 105 / 10, −13.46, z −2.55 | 71 / 4, −14.32, z −3.29 | 112 / 11, +6.88, z 3.14 |
| Known, Dec 21 | 14 / 3, −29.86 | 1 | 12 / 4, +13.58 |
| **Known, Dec 23 (unseen by CLA-869)** | **14 / 5, +1.07** | 69 / 8, −2.68 | 15 / 5, +0.47 |
| Known, Dec 25 | 34 / 3, −14.06 | 21 / 1, +10.90 | 18 / 3, +5.17 |
| Known, `*PROT` 85–96¢ | 31 / 9, −12.68, z −1.24 | 147 / 15, −2.62 | 26 / 10, +1.65 |

- The Dec 23 "against" shortfall in T3 (−15.06 pp, 33 legs) is carried by the 19 legs placed **before** the 06:34 snapshot (−26.95 pp, 2 games). The 14 legs placed after it ran +1.07 pp.
- Within-game pairs on the known subset: the against side sits below the toward side in **6 of 9** games (T3, all legs: 14 of 16).
- The z of −41.83 printed for the Dec 23 not-known FLAT cell is an artefact of two game clusters with near-equal residual sums; ignore it.

**(e) Other things a reader should know.**
- `sm` (standard-series mid) is the last tracker quote at or before tip − 30 min, so it post-dates most placements. It is a reference for post-mortems, not an as-of pre-bet value.
- T2 `SEEN`/`NEW` and every `mv` on Dec 26 are flat by construction: the Dec 26 snapshot was fetched the previous evening and shows no moves.
- T4's per-date t-values have 3 degrees of freedom, and the test dates are the ones CLA-811 X3 used.
- T7 uses the true DraftKings close, which is later than the slip time. 198 unique delivered NBA legs; 18 dropped because their game has no row in `g869` with `d <= 2026-12-13`; none dropped for a team-code mismatch; no duplicate key has conflicting outcomes.
- T8 treats a leg with no computable lead as not in play. Expected wins are below 3 in every ticket group.
- Team codes parsed from the ticker match one of the two teams in the game token on all 1,676 legs.
