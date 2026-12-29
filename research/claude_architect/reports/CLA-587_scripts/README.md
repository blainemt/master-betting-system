# CLA-587 scripts (follow-through on CLA-544 "By sport")

All numbers in the report come from the inline `jq` programs below, run from `/workspace/master-betting` on Dec 28, 2026, 03:53–04:45 PT. `python3` needed approval in this runner and was not used. No SQLite database was opened. No game dated Dec 27, 2026 or later was read (ESPN scoreboard globs stop at `2026-12-26.json`). Run every program with absolute paths and no `cd`, because the runner refuses a `cd` combined with a redirect.

| File | Rows | Content |
|---|---|---|
| `ncaab_abbr.jsonl` | 2,761 | NCAAB ESPN game id, tip time (UTC), home and away abbreviations and scores, from `data/cbb/summaries/*.json` |
| `nhl_sb_times.jsonl` | 163 | NHL ESPN start time, DK total, team abbreviations (Nov 27–Dec 26) |
| `nba_sb_lines.jsonl` | 184 | NBA scoreboard finals; **no odds on final events** (unused) |
| `nba_total_legs_bookq.jsonl` | 247 (138 joined) | placed NBA total and team-total legs + DK close/open line, walk-forward σ, `q_close`, `q_open`, `q_emp` |
| `nhl_total_legs_bookq.jsonl` | 74 | placed NHL total and team-total legs + exact-score empirical tail (`q_unc`, all seasons; `q_season`, 2026-27 only) |
| `ncaab_total_legs_bookq.jsonl` | 249 (198 joined) | placed NCAAB total legs + DK close/open, σ, `q_close`, `q_open`, `q_emp` |
| `total_leg_fill_times.jsonl` | 399 | total-leg fills from `combo_fill` rows (ticker, side, `ts_pt`, order id) |
| `total_legs_timed.jsonl` | 410 | joined legs + fill time (UUIDv7 order id) + tip time; only 8 legs timed |
| `res_b1_bookq_cells.jsonl` | 19 | B1 cells: hit, ask, book q, hit − ask, q − ask, hit − q, Brier, game-clustered z |
| `res_b2_universe_sigma.jsonl` | 5 | B2 universe NO Over / Under NO at k = 1.0, 1.25, 1.5 vs Φ(k), walk-forward σ |
| `res_b3_nhlpts_rung_split.jsonl` | 9 | B3 NHL points NO by band × rung vs mid and production `cp` |
| `res_b3b_nhlpts2_fine_bands.jsonl` | 12 | B3b NHL 2+ points NO in 2.5¢ ask bands (width < 5.5¢) |

Validation: NBA ticker-strike outcome vs final score agrees 137/138; NCAAB 198/198.

## Conventions

- `KX…TOTAL-<gk>-N` = Over N − 0.5. NO hits when the total is ≤ N − 1. Team totals are `…-<TEAM>N`.
- NBA `nba_feat.sp` is the home spread (negative = home favoured). Implied home total = `(ou − sp)/2`, away = `(ou + sp)/2`.
- Normal CDF: Abramowitz–Stegun 26.2.17 (`phi`), accurate to about 1e-7.
- Game-clustered z = mean(f) / (sqrt(Σ_g F_g²)/n). The helper must be `def zc(f)` with a filter argument, not `$f`.
- jq traps met in this run: `.as` is a keyword (write `.["as"]`); `def zc($f)` evaluates `$f` against the array; fractional seconds in `ts_pt` break fixed-offset slicing (use the order-id time instead).

## Programs

E1 NCAAB abbreviations (background, about 1 minute):
```
cat /workspace/master-betting/data/cbb/summaries/*.json | jq -c '{id:.header.id, d:.header.competitions[0].date, t:[.header.competitions[0].competitors[] | {ha:.homeAway, ab:.team.abbreviation, sc:.score}]}' > /workspace/master-betting/research/claude_architect/reports/CLA-587_scripts/ncaab_abbr.jsonl
```

E2 NHL start times:
```
cat /workspace/master-betting/data/raw/nhl_v2/espn/2026-11-*.json /workspace/master-betting/data/raw/nhl_v2/espn/2026-12-[01]*.json /workspace/master-betting/data/raw/nhl_v2/espn/2026-12-2[0-6].json | jq -c '.events[]? | .competitions[0] as $c | {dt:.date, ou:($c.odds[0].overUnder // null), tm:[$c.competitors[] | .team.abbreviation]}' > …/CLA-587_scripts/nhl_sb_times.jsonl
```

B1a NBA join (input: `cat CLA-085_scripts/nba_feat.jsonl CLA-295_scripts/wf_plc.jsonl |`):
```
jq -n -c 'def phi($x): if $x < 0 then 1 - phi(0 - $x) else (1/(1 + 0.2316419*$x)) as $t | 1 - (((0 - $x*$x/2)|exp)/2.5066282746) * ($t*(0.319381530 + $t*(-0.356563782 + $t*(1.781477937 + $t*(-1.821255978 + $t*1.330274429))))) end; def mo: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; def km: {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"}; def kc: (. as $c | km[$c] // $c); def sdv: (length) as $n | (add/$n) as $m | (map(pow(. - $m;2))|add/$n|sqrt); reduce inputs as $r ({G:[],L:[]}; if ($r|has("ou")) then .G += [$r] elif ($r.kind=="leg" and $r.sp=="nba" and ($r.t|test("^KXNBA(TEAM)?TOTAL-")) and $r.a != null and $r.a >= 0.80 and $r.a < 0.995) then .L += [$r] else . end) | (.G|map(. + {kh:(.h|kc), ka:(.a|kc), rt:(.total - .ou), rto:(.total - .ouo), th:(.hs - (.ou - .sp)/2), ta:(.["as"] - (.ou + .sp)/2), tho:(.hs - (.ouo - .spo)/2), tao:(.["as"] - (.ouo + .spo)/2)})) as $G | .L | map(. as $x | ("20" + $x.gk[0:2] + "-" + mo[$x.gk[2:5]] + "-" + $x.gk[5:7]) as $D | ($x.gk[7:10]) as $t1 | ($x.gk[10:13]) as $t2 | ([$G[] | select(([.kh,.ka]|sort) == ([$t1,$t2]|sort) and ((.d|strptime("%Y-%m-%d")|mktime) - ($D|strptime("%Y-%m-%d")|mktime) | fabs) <= 86400)] | first) as $g | if $g == null then {t:$x.t, miss:true} else ([$G[] | select(.d < $D)]) as $P | ($x.t|split("-")|last) as $tok | ($x.t|test("TEAMTOTAL")) as $tt | ($tok|capture("(?<tm>[A-Z]*)(?<n>[0-9]+)")) as $c | ($c.n|tonumber) as $N | (if $tt then (if $c.tm == $g.kh then {L:(($g.ou - $g.sp)/2), Lo:(($g.ouo - $g.spo)/2)} else {L:(($g.ou + $g.sp)/2), Lo:(($g.ouo + $g.spo)/2)} end) else {L:$g.ou, Lo:$g.ouo} end) as $LL | (if $tt then ($P|map(.th,.ta)) else ($P|map(.rt)) end) as $R | (if $tt then ($P|map(.tho,.tao)) else ($P|map(.rto)) end) as $Ro | ($R|length) as $np | (if $np >= 60 then ($R|sdv) else (if $tt then 12.0 else 17.5 end) end) as $s | (if $np >= 60 then ($Ro|sdv) else (if $tt then 12.5 else 18.5 end) end) as $so | (phi(($N - 0.5 - $LL.L)/$s)) as $qn | (phi(($N - 0.5 - $LL.Lo)/$so)) as $qo | (if $np > 0 then (($R|map(select(. < ($N - 0.5 - $LL.L)))|length)/$np) else null end) as $qe | {t:$x.t, sp:"nba", sub:(if $tt then "team_total" else "total" end), sd:$x.sd, a:$x.a, y:$x.y, d:$x.d, gk:$x.gk, N:$N, L:$LL.L, Lo:$LL.Lo, np:$np, sig:($s*100|round/100), q_close:(if $x.sd == "no" then $qn else 1 - $qn end), q_open:(if $x.sd == "no" then $qo else 1 - $qo end), q_emp:(if $qe == null then null elif $x.sd == "no" then $qe else 1 - $qe end)} end) | .[]'
```

B1b NHL join (input: `cat CLA-084_scripts/feat.jsonl CLA-073_scripts/nhl_espn_odds.jsonl CLA-295_scripts/wf_plc.jsonl |`):
```
jq -n -c 'def mo: {…as above…}; def ep($d): ($d|strptime("%Y-%m-%d")|mktime); reduce inputs as $r ({F:[],O:[],L:[]}; if ($r|has("gid")) then .F += [{d:$r.d, h:$r.h, a:$r.a, tot:$r.tot, hg:$r.hg, ag:$r.ag}] elif ($r.src == "espn") then .O += [$r] elif ($r.kind=="leg" and $r.sp=="nhl" and ($r.t|test("^KXNHL(TEAM)?TOTAL-")) and $r.a != null and $r.a >= 0.80 and $r.a < 0.995) then .L += [$r] else . end) | .F as $F | .O as $O | (["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LA","MIN","MTL","NJ","NSH","NYI","NYR","OTT","PHI","PIT","SEA","SJ","STL","TB","TOR","UTA","VAN","VGK","WPG","WSH"]) as $V | .L | map(. as $x | ("20" + $x.gk[0:2] + "-" + mo[$x.gk[2:5]] + "-" + $x.gk[5:7]) as $D | ($x.gk[7:]) as $s | ([2,3] | map(. as $k | [$s[0:$k], $s[$k:]]) | map(select(($V|index([.[0]])) != null and ($V|index([.[1]])) != null)) | first) as $tm | ($x.t|test("TEAMTOTAL")) as $tt | ($x.t|split("-")|last|capture("(?<tm>[A-Z]*)(?<n>[0-9]+)")) as $c | ($c.n|tonumber) as $N | ($F|map(select(.d < $D))) as $P | (if $tt then ($P|map(.hg,.ag)) else ($P|map(.tot)) end) as $R | ($R|length) as $np | (if $x.sd == "no" then (($R|map(select(. <= ($N - 1)))|length)/$np) else (($R|map(select(. >= $N))|length)/$np) end) as $qu | ($P|map(select(.d >= "2026-10-01"))) as $P26 | (if $tt then ($P26|map(.hg,.ag)) else ($P26|map(.tot)) end) as $R26 | (if ($R26|length) > 50 then (if $x.sd == "no" then (($R26|map(select(. <= ($N - 1)))|length)/($R26|length)) else (($R26|map(select(. >= $N))|length)/($R26|length)) end) else null end) as $q26 | (if $tm == null then null else ([$O[] | select(([.h,.a]|sort) == ($tm|sort) and ((ep(.d) - ep($D))|fabs) <= 86400)] | first | .ou) end) as $ou | {t:$x.t, sp:"nhl", sub:(if $tt then "team_total" else "total" end), sd:$x.sd, a:$x.a, y:$x.y, d:$x.d, gk:$x.gk, N:$N, tm:$tm, np:$np, q_unc:$qu, q_season:$q26, ou:$ou}) | .[]'
```

B1c NCAAB join (input: `cat CLA-044_scripts/analysis_2027.jsonl CLA-587_scripts/ncaab_abbr.jsonl CLA-295_scripts/wf_plc.jsonl |`):
```
jq -n -c 'def phi…; def mo…; def ep…; def sdv…; reduce inputs as $r ({A:{},B:{},L:[]}; if ($r|has("tot_open")) then .A[$r.id] = {d:$r.day, ou:$r.ou, ouo:$r.tot_open, tot:$r.tot} elif (($r.t|type) == "array") then .B[$r.id] = $r elif ($r.kind=="leg" and $r.sp=="ncaab" and ($r.t|test("^KXNCAAMBTOTAL-")) and $r.a != null and $r.a >= 0.80 and $r.a < 0.995) then .L += [$r] else . end) | .B as $B | ([.A|to_entries[] | select(.value.ou != null and .value.tot != null and ($B[.key] != null)) | .value + {ah:($B[.key].t|map(select(.ha=="home"))|first|.ab), aa:($B[.key].t|map(select(.ha=="away"))|first|.ab)}]) as $G | .L | map(. as $x | (…$D…) as $D | ($x.gk[7:]) as $s | ([$G[] | select(((ep(.d) - ep($D))|fabs) <= 86400 and ($s == (.aa + .ah) or $s == (.ah + .aa)))] | first) as $g | if $g == null then {t:$x.t, miss:true, d:$x.d} else ($x.t|split("-")|last|tonumber) as $N | ($G|map(select(.d < $D))|map(.tot - .ou)) as $R | ($G|map(select(.d < $D and .ouo != null))|map(.tot - .ouo)) as $Ro | ($R|length) as $np | (if $np >= 100 then ($R|sdv) else 17.5 end) as $sg | (if ($Ro|length) >= 100 then ($Ro|sdv) else 18.0 end) as $so | (phi(($N - 0.5 - $g.ou)/$sg)) as $qn | (if $g.ouo != null then phi(($N - 0.5 - $g.ouo)/$so) else null end) as $qo | {t:$x.t, sp:"ncaab", sub:"total", sd:$x.sd, a:$x.a, y:$x.y, d:$x.d, gk:$x.gk, N:$N, L:$g.ou, Lo:$g.ouo, np:$np, sig:($sg*100|round/100), q_close:(if $x.sd == "no" then $qn else 1 - $qn end), q_open:(if $qo == null then null elif $x.sd == "no" then $qo else 1 - $qo end), q_emp:(if $x.sd == "no" then (($R|map(select(. < ($N - 0.5 - $g.ou)))|length)/$np) else (($R|map(select(. > ($N - 0.5 - $g.ou)))|length)/$np) end)} end) | .[]'
```
(`…` = the same helper bodies as B1a; paste them in full when re-running.)

B1 summary (input: `cat` the three `*_bookq.jsonl` files):
```
jq -s -c 'def r3: (.*1000|round/1000); def zc(f): (length) as $n | (map(f)|add/$n) as $m | (group_by(.gk)|map(map(f)|add)) as $G | (if ($G|map(.*.)|add) > 0 then ($m/(($G|map(.*.)|add|sqrt)/$n)*100|round/100) else null end); map(select(.miss|not)) | map(. + {q:(if .sp == "nhl" then .q_unc else .q_close end), q2:(if .sp == "nhl" then .q_season else .q_open end), b:(if .a >= 0.85 then "85+" else "80" end)}) | group_by([.sp,.sub,.sd,.b]) | map((length) as $n | {k:"\(.[0].sp)|\(.[0].sub)|\(.[0].sd)|\(.[0].b)", n:$n, G:(map(.gk)|unique|length), hits:(map(.y)|add), ask:(map(.a)|add/$n|r3), q:(map(.q)|add/$n|r3), q2:(if (map(select(.q2 != null))|length) == $n then (map(.q2)|add/$n|r3) else null end), hit_ask_pp:((map(.y - .a)|add/$n)*1000|round/10), z_ha:zc(.y - .a), q_ask_pp:((map(.q - .a)|add/$n)*1000|round/10), hit_q_pp:((map(.y - .q)|add/$n)*1000|round/10), z_hq:zc(.y - .q), bA:((map(pow(.y - .a;2))|add/$n)*10000|round/10000), bQ:((map(pow(.y - .q;2))|add/$n)*10000|round/10000), z_dB:zc(pow(.y - .q;2) - pow(.y - .a;2))}) | .[]'
```

B2 universe tails (input `CLA-550_scripts/a3_games_unified.jsonl`):
```
jq -s -c 'def phi…; map(select(.L != null and .r != null and .d < "2026-12-27")) | group_by(.sp) | map(.[0].sp as $sp | sort_by(.d) | group_by(.d) | reduce .[] as $day ({n:0, s:0, ss:0, out:[]}; (if .n >= 80 then (.s/.n) as $m | ((.ss/.n) - $m*$m | sqrt) as $sg | .out += ($day|map({d, r, sg:$sg})) else . end) | reduce $day[] as $g (.; .n += 1 | .s += $g.r | .ss += ($g.r*$g.r))) | .out as $O | ($O|length) as $n | {sp:$sp, n:$n, cells:([1.0, 1.25, 1.5] | map(. as $k | {k:$k, phi:(phi($k)*1000|round/1000), over_no:(($O|map(select(.r < $k*.sg))|length)/$n*1000|round/1000), under_no:(($O|map(select(.r > (0 - $k*.sg)))|length)/$n*1000|round/1000), se_pp:((phi($k)*(1 - phi($k))/$n|sqrt)*1000|round/10)}))}) | .[]'
```

B3 rung split (input `CLA-560_scripts/nhl_tl_legs.jsonl`):
```
jq -s -c 'def r3…; def zc(f)… (group_by(.g)…); map(select(.sd == "no" and .ask != null and .mid != null and .ask >= 0.80 and .ask < 0.99 and .y != null and .d < "2026-12-27")) | map(. + {g:(.k|split("-")[1]), b:(if .ask < 0.85 then "80" elif .ask < 0.90 then "85" else "90+" end)}) | group_by([.b, .th]) | map((length) as $n | {k:"\(.[0].b)|th\(.[0].th)", n:$n, G:(map(.g)|unique|length), hit:(map(.y)|add/$n|r3), ask:(map(.ask)|add/$n|r3), mid:(map(.mid)|add/$n|r3), cp:(map(.cp)|add/$n|r3), d_mid:((map(.y - .mid)|add/$n)*1000|round/10), z_mid:zc(.y - .mid), d_cp:((map(.y - .cp)|add/$n)*1000|round/10), z_cp:zc(.y - .cp), early:(map(select(.d <= "2026-12-12"))|length), late_dmid:((map(select(.d > "2026-12-12"))) as $L | if ($L|length) > 0 then (($L|map(.y - .mid)|add/($L|length))*1000|round/10) else null end)}) | .[]'
```
B3b: the same with `.th == 2`, `0.65 <= ask < 0.95`, `.w < 0.055`, and `b:((.ask*40|floor)/40)`.

Timing (input: `cat total_leg_fill_times.jsonl CLA-085_scripts/nba_feat.jsonl ncaab_abbr.jsonl nhl_sb_times.jsonl` + the three `*_bookq.jsonl` files): the fill epoch is the UUIDv7 time, `def hx: (gsub("-";"")|.[0:12]|ascii_downcase|explode|reduce .[] as $c (0; . * 16 + (if $c >= 97 then $c - 87 else $c - 48 end)))`, divided by 1000. It is joined to the tip time (NBA `ts`; NCAAB ESPN `d`; NHL ESPN `dt`) within ±36 h of the ticker date at 12:00Z. Result: 8 of 410 legs timed, all NBA, all pre-game.

Desk-check of `CLA-544_scripts/by_sport_transfer_shadow.py` (unexecuted): S544-1 membership count:
```
jq -s -c 'map(select(.kind=="leg" and .cls=="game_line" and (.t|test("TOTAL")) and .sd=="no" and .a != null and .a >= 0.85 and .a < 0.995 and .sp != "ncaab")) | {n:length, h:(map(.y)|add), s1h:(map(select(.t|test("1HTOTAL|1QTOTAL")))|length)}' …/CLA-295_scripts/wf_plc.jsonl
```
→ `{"n":107,"h":103,"s1h":0}`; the same count with `a < 0.99` is 107.
