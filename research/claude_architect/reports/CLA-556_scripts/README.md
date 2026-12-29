# CLA-556 scripts: cross-sport transfer of "Source status this run"

This is research only. Nothing here places orders, sends RFQs, opens a SQLite database or touches live code.
Every number in the report comes from the inline `jq` programs below. They were run from `/workspace/master-betting` with absolute paths.
Python was refused in this runner (`python3 -c "print(1)"` needs approval). `source_status_xs.py` was never executed.
No settlement for a game dated 2026-12-27 or later is used:
- `tl3.jsonl` (CLA-461) already drops every combo with a Dec 27+ leg.
- Kickoff tables keep start times only, and only through 2026-12-26.
- The NHL and NBA box extracts filter on `date < 2026-12-27`.

## Inputs reused (unchanged)

| file | what |
|---|---|
| `reports/CLA-461_scripts/tl3.jsonl` | 18,336 graded ticket-legs (572 tickets, Sep 23–Dec 26). Includes voids, v4 status join, NBA ESPN tier `tp`, phase `ph` and void kind `vk` |
| `data/raw/nfl_games.csv` | nflverse schedule. Only `gameday`, `gametime` (ET), `away_team` and `home_team` are read, for 2026 rows dated Dec 26 or earlier |
| `data/raw/cfb/games.jsonl` | 336 ESPN CFB games (`kickoff` UTC, `teams[].abbr`) |
| `data/raw/grading/espn_nhl_*.json` | 307 NHL ESPN boxes, Oct 28–Dec 26 (dressed skaters and goalies) |
| `data/raw/nba_v2/summary/*.json` | ESPN NBA summaries. Header date and competitor abbreviations only |

## Files written

| file | rows | program |
|---|---:|---|
| `ko_nfl.jsonl` | 230 | Q1 |
| `ko_cfb.jsonl` | 314 | Q2 |
| `fb_legs.jsonl` | 2,962 | Q3 |
| `fb_phase.jsonl` / `fb_phase2.jsonl` | 2,962 | Q4 / Q5 (exact, then fuzzy NCAAF match) |
| `xs_legs.jsonl` | cross-sport legs with a unified phase | Q6 |
| `nhl_dressed.jsonl` | 307 games | Q9 |
| `nhl_pg_prev.jsonl` | 1,434 NHL player-games on tickets | Q10 |
| `ko_nba.jsonl`, `ko_nhl.jsonl` | NBA and NHL start times | Q12, Q13 |
| `bk_phase.jsonl` | 14,038 NBA and NHL ticket-legs with box-based phase | Q14 |
| `res_after_start_windows.jsonl` | 15 rows | Q16 |

## Definitions

- Placement time is `oid_ms`: the UUIDv7 order-id milliseconds (CLA-459/461).
- `mtt` = (kickoff − placement) / 60 minutes.
- Phase:
  - `pre`: mtt > 0
  - `kick`: −15 < mtt ≤ 0
  - `live`: mtt ≤ −15
  - "after start" means kick or live.
- ET offset: −4 h before 2026-11-01 and −5 h after. No game falls in the one-hour boundary error.
- The statistic is hit − ask on unique legs (`mt` + `sd`, and phase where split).
  - SE is clustered by game code `g`: sqrt(Σ_g (Σ (h − a))²) / n.
- Void kinds come from `vk` in CLA-461 (DNP, LEFT_Q2, PROT_EXIT).
- NHL player key = first initial + upper-case letters of the rest of `displayName`.
  - The ticker token is matched after stripping the team prefix and the jersey digits.

## Programs (bodies exactly as run, one line each)

Q1 NFL kickoffs:
```
grep "^2026_" data/raw/nfl_games.csv | jq -R -c 'split(",") | select(.[4] <= "2026-12-26") | {k: "nfl", d: .[4], t: .[6], aw: .[7], hm: .[9], ko: ((.[4] + "T" + .[6] + ":00Z" | fromdateiso8601) + (if .[4] < "2026-11-01" then 14400 else 18000 end))}' > ko_nfl.jsonl
```

Q2 CFB kickoffs:
```
jq -c 'select(.kickoff != null and .date <= "2026-12-26") | {k: "cfb", ev: .event, kos: .kickoff, ko: (.kickoff | sub("Z";":00Z") | fromdateiso8601), ab: (.teams | map(.abbr)), hm: (.teams | map(select(.home)) | .[0].abbr), aw: (.teams | map(select(.home|not)) | .[0].abbr)}' data/raw/cfb/games.jsonl > ko_cfb.jsonl
```

Q3 football legs:
```
jq -c 'select(.sp=="nfl" or .sp=="ncaaf") | {tk, tr, n, nm, nv, oid_ms, stake, gd, sp, mt, ser, sd, o, a, prot, g, gl}' reports/CLA-461_scripts/tl3.jsonl > fb_legs.jsonl
```

Q4 exact kickoff join (`cat ko_nfl.jsonl ko_cfb.jsonl fb_legs.jsonl | jq -c -n '<Q4>' > fb_phase.jsonl`):
```
def mn: ["","JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]; def tok($d): $d[2:4] + mn[$d[5:7]|tonumber] + $d[8:10]; def var($t): ({"LA":["LA","LAR"],"WAS":["WAS","WSH"],"JAX":["JAX","JAC"],"LV":["LV","LVR"]}[$t] // [$t]); def etd($ko): (($ko - (if $ko < 1793509200 then 14400 else 18000 end)) | todate | .[0:10]); reduce inputs as $r ({K:{},out:[]}; if $r.k == "nfl" then reduce (var($r.aw)[] as $a | var($r.hm)[] as $h | [$a + $h, $h + $a][]) as $c (.; .K[tok($r.d) + $c] = $r.ko) elif $r.k == "cfb" then (etd($r.ko)) as $d0 | reduce ([$d0, (($r.ko - 86400 - 18000)|todate|.[0:10]), (($r.ko + 86400 - 18000)|todate|.[0:10])][] as $d | [($r.aw // "") + ($r.hm // ""), ($r.hm // "") + ($r.aw // "")][] as $c | [$d, $c]) as $p (.; if .K[tok($p[0]) + $p[1]] == null or $p[0] == $d0 then .K[tok($p[0]) + $p[1]] = $r.ko else . end) else .out += [$r] end) | .K as $K | .out[] | ($K[.g]) as $ko | (if $ko != null and .oid_ms != null then (($ko - .oid_ms/1000)/60 | round) else null end) as $m | . + {ko: $ko, mtt: $m, ph: (if $m == null then "unknown" elif $m > 0 then "pre" elif $m > -15 then "kick" else "live" end)}
```

Q5 fuzzy NCAAF pass (`cat ko_cfb.jsonl fb_phase.jsonl | jq -c -n '<Q5>' > fb_phase2.jsonl`). The match must be unique. Here the code starts or ends with one ESPN abbreviation on the same ET date:
```
def mn: ["","JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]; def tok($d): $d[2:4] + mn[$d[5:7]|tonumber] + $d[8:10]; reduce inputs as $r ({G:{},out:[]}; if $r.k == "cfb" then (($r.ko - 18000)|todate|.[0:10]) as $d | .G[tok($d)] += [$r] else .out += [$r] end) | .G as $G | .out[] | if .ko != null or .sp != "ncaaf" then . else (.g[0:7]) as $dt | (.g[7:]) as $c | ([$G[$dt][]? | select(. as $x | ($x.ab | map(select(length > 1)) | any(. as $a | ($c | startswith($a)) or ($c | endswith($a)))))]) as $M | if ($M|length) == 1 then ($M[0].ko) as $ko | (if .oid_ms != null then (($ko - .oid_ms/1000)/60|round) else null end) as $m | . + {ko: $ko, ko_fuzzy: true, mtt: $m, ph: (if $m == null then "unknown" elif $m > 0 then "pre" elif $m > -15 then "kick" else "live" end)} else . end end
```

Q6 unified cross-sport legs (`cat tl3.jsonl fb_phase2.jsonl | jq -c '<Q6>' > xs_legs.jsonl`):
```
select(.sp == "nba" or .sp == "nhl" or .sp == "ncaab" or ((.sp == "nfl" or .sp == "ncaaf") and has("ko"))) | {sp, tk, gd, mt, sd, o, a, g, gl, prot, ser, tr, stake, nm, n, ph: ({"tipping":"kick"}[.ph] // .ph), mtt: (.mtt // .mtt_r)}
```

Q7 hit − ask by sport × phase (`jq -s -c '<Q7>' xs_legs.jsonl`):
```
def st: (group_by(.g) | map({r: (map(.h - .a)|add)})) as $cl | {n: length, games: ($cl|length), hit: (map(.h)|add/length*1000|round/1000), ask: (map(.a)|add/length*1000|round/1000), d_pp: ((map(.h - .a)|add/length)*1000|round/10), se_pp: ((($cl|map(.r*.r)|add|sqrt)/length)*1000|round/10), brier_ask: (map((.a - .h)*(.a - .h))|add/length*10000|round/10000)} | . + {z: (if .se_pp > 0 then (.d_pp/.se_pp*100|round/100) else null end)}; map(select((.o == "hit" or .o == "miss") and .a != null and .ph != "unknown")) | map(. + {h: (if .o == "hit" then 1 else 0 end), ph2: (if .ph == "pre" then "pre" else "after_start" end)}) | unique_by([.mt, .sd, .ph2]) | [group_by([.sp, .ph2])[] | {sp: .[0].sp, ph: .[0].ph2} + st], [map(select(.gd >= "2026-12-01")) | group_by([.sp, .ph2])[] | {dec: 1, sp: .[0].sp, ph: .[0].ph2} + st], [group_by(.ph2)[] | {all: 1, ph: .[0].ph2} + st] | .[]
```

Q8 void rate by sport × class, unique legs (`jq -s -c '<Q8>' tl3.jsonl`):
```
map(select(.o == "hit" or .o == "miss" or .o == "void")) | map(. + {cl: (if .gl then "game_line" elif .sd == "yes" then "prop_yes" else "prop_no" end)}) | unique_by([.mt, .sd]) | group_by([.sp, .cl]) | map({sp: .[0].sp, cl: .[0].cl, n: length, void: (map(select(.o == "void"))|length), vr_pct: ((map(select(.o == "void"))|length)/length*1000|round/10), prot: (map(select(.prot))|length), vk: (map(select(.o == "void")|.vk)|group_by(.)|map([.[0], length])), vdates: (map(select(.o == "void")|.gd)|unique|length)})[]
```

Q8b tracked vs untracked, Dec, within date × series (`jq -s -c '<Q8b>' tl3.jsonl`):
```
def st: (group_by(.g) | map({r: (map(.h - .a)|add)})) as $cl | {n: length, games: ($cl|length), hit: (map(.h)|add/length*1000|round/1000), ask: (map(.a)|add/length*1000|round/1000), d_pp: ((map(.h - .a)|add/length)*1000|round/10), se_pp: ((($cl|map(.r*.r)|add|sqrt)/length)*1000|round/10)}; map(select((.o == "hit" or .o == "miss") and .a != null and .gd >= "2026-12-01" and (.sp == "nba" or .sp == "nhl" or .sp == "ncaab" or .sp == "nfl"))) | map(. + {h: (if .o == "hit" then 1 else 0 end), cov: (if .inv4 then "tracked" else "untracked" end)}) | unique_by([.mt, .sd]) | . as $U | [group_by([.sp, .cov])[] | {sp: .[0].sp, cov: .[0].cov} + st] + [($U | group_by([.sp, .gd, .ser]) | map(select((map(.cov)|unique|length) == 2)) | map({sp: .[0].sp, dt: ((map(select(.cov == "tracked")) | (map(.h - .a)|add/length)) - (map(select(.cov == "untracked")) | (map(.h - .a)|add/length))), w: length}) | group_by(.sp) | map({paired_within_date_series: .[0].sp, cells: length, legs: (map(.w)|add), d_tr_minus_untr_pp: ((map(.dt * .w)|add)/(map(.w)|add)*1000|round/10), se_pp: ((map(.w * .w * .dt * .dt)|add|sqrt)/(map(.w)|add)*1000|round/10)}))[]] | .[]
```

Q8c NBA tier at placement (`jq -s -c '<Q8c>' tl3.jsonl`):
```
map(select(.sp == "nba" and .player_key != null and (.o == "hit" or .o == "miss" or .o == "void"))) | unique_by([.mt, .sd]) | group_by(.tp // "NOT_JOINED") | map({tp: (.[0].tp // "NOT_JOINED"), n: length, void: (map(select(.o == "void"))|length), vr_pct: ((map(select(.o == "void"))|length)/length*1000|round/10), vk: (map(select(.o == "void")|.vk)|group_by(.)|map([.[0], length])), settled_hit_minus_ask_pp: (map(select(.o != "void" and .a != null) | (if .o == "hit" then 1 else 0 end) - .a) | if length > 0 then (add/length*1000|round/10) else null end), settled_n: (map(select(.o != "void" and .a != null))|length)})[]
```

Q9 NHL dressed players (`cat data/raw/grading/espn_nhl_*.json | jq -c '<Q9>' > nhl_dressed.jsonl`):
```
(.header.competitions[0].date) as $d | select($d != null and $d < "2026-12-27") | {gid: .header.id, ko: ($d | sub("Z";":00Z") | fromdateiso8601), teams: [.boxscore.players[]? | {t: .team.abbreviation, keys: [.statistics[]? | .athletes[]? | .athlete | (.displayName // "" | split(" ")) as $w | (($w[0] // "")[0:1] + ($w[1:] | join("") | ascii_upcase | gsub("[^A-Z]";"")))]}]}
```

Q10 NHL previous-game dressed status (`cat nhl_dressed.jsonl tl3.jsonl | jq -c -n '<Q10>' > nhl_pg_prev.jsonl`). The previous game must fall 0.5 to 3.5 days before the reference time (game date 23:00 UTC):
```
def mn: {"OCT":"10","NOV":"11","DEC":"12"}; reduce inputs as $r ({T:{},L:[]}; if $r.gid then reduce $r.teams[] as $t (.; .T[$t.t] += [{ko: $r.ko, gid: $r.gid, k: $t.keys}]) elif ($r.sp == "nhl" and ($r.gl|not) and ($r.o == "hit" or $r.o == "miss" or $r.o == "void")) then .L += [$r] else . end) | .T as $T | .L | map(. as $l | ($l.mt | split("-")) as $p | ($p[1][7:]) as $gc | ($p[2] | sub("[0-9]+$";"")) as $tok | ([3,2] | map(. as $n | $tok[0:$n]) | map(select(. as $x | ($gc | startswith($x)) or ($gc | endswith($x)))) | first) as $tm | {gd: $l.gd, g: $p[1], tm: $tm, key: ($tok[($tm|length):]), mt: $l.mt, sd: $l.sd, o: $l.o, a: $l.a, tk: $l.tk}) | group_by([.gd, .tm, .key]) | map(. as $G | $G[0] as $x | ($x.gd + "T23:00:00Z" | fromdateiso8601) as $ref | (($T[$x.tm] // []) | map(select(.ko > $ref - 43200 and .ko < $ref + 43200)) | first) as $cur | (($T[$x.tm] // []) | map(select(.ko < $ref - 43200 and .ko > $ref - 302400)) | max_by(.ko)) as $prev | {gd: $x.gd, tm: $x.tm, key: $x.key, legs: ($G|map(.mt + ":" + .sd)|unique|length), tix: length, void: ($G | any(.o == "void")), outs: ($G|map(.o)|unique), cur_box: ($cur != null), cur_dressed: (if $cur then ($cur.k | index($x.key) != null) else null end), prev: (if $prev == null then "NO_PRIOR" elif ($prev.k | index($x.key)) != null then "DRESSED_LAST" else "MISSED_LAST" end), prev_gap_d: (if $prev then (($ref - $prev.ko)/86400*10|round/10) else null end)}) | .[]
```

Q11 NHL summary (`jq -s -c '<Q11>' nhl_pg_prev.jsonl`):
```
{n: length, key_check: (map(select(.cur_box)) | {n: length, void_and_undressed: (map(select(.void and (.cur_dressed|not)))|length), void_but_dressed: (map(select(.void and .cur_dressed))|length), settled_undressed: (map(select((.void|not) and (.cur_dressed|not)))|length), settled_dressed: (map(select((.void|not) and .cur_dressed))|length)}), by_prev: (group_by(.prev) | map({prev: .[0].prev, pg: length, void: (map(select(.void))|length), vr_pct: ((map(select(.void))|length)/length*1000|round/10)})), by_prev_dec: (map(select(.gd >= "2026-11-01")) | group_by(.prev) | map({prev: .[0].prev, pg: length, void: (map(select(.void))|length)}))}
```

Q11b void share of log multiplier (`jq -s -c '<Q11b>' tl3.jsonl`):
```
map(select(.a != null and .a > 0 and .a < 1 and (.o == "hit" or .o == "miss" or .o == "void"))) | group_by(.sp) | map({sp: .[0].sp, tl: length, void_tl: (map(select(.o == "void"))|length), mult_log_total: (map(1/.a|log)|add*10|round/10), mult_log_void: ((map(select(.o == "void") | 1/.a|log)|add) // 0), tickets_with_void: (map(select(.o == "void")|.tk)|unique|length), tickets: (map(.tk)|unique|length)} | . + {void_share_pct: (.mult_log_void / .mult_log_total * 10000 | round/100), mult_log_void: (.mult_log_void*100|round/100)})[]
```

Q12 NBA tips (`cat data/raw/nba_v2/summary/*.json | jq -c '<Q12>' > ko_nba.jsonl`):
```
(.header.competitions[0]) as $c | select($c.date != null and $c.date < "2026-12-27") | {k: "nba", gid: .header.id, ko: ($c.date | sub("Z";":00Z") | fromdateiso8601), ab: [$c.competitors[]?.team.abbreviation]}
```

Q13 NHL starts: `jq -c '{k: "nhl", gid, ko, ab: (.teams | map(.t))}' nhl_dressed.jsonl > ko_nhl.jsonl`

Q14 box-based phase for NBA and NHL (`cat ko_nba.jsonl ko_nhl.jsonl tl3.jsonl | jq -c -n '<Q14>' > bk_phase.jsonl`):
```
def mn: ["","JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]; def tok($d): $d[2:4] + mn[$d[5:7]|tonumber] + $d[8:10]; def var($t): ({"GS":["GS","GSW"],"NY":["NY","NYK"],"SA":["SA","SAS"],"NO":["NO","NOP"],"UTAH":["UTAH","UTA"],"WSH":["WSH","WAS"]}[$t] // [$t]); def etd($ko): (($ko - (if $ko < 1793512800 then 14400 else 18000 end)) | todate | .[0:10]); reduce inputs as $r ({K:{},out:[]}; if $r.k == "nba" or $r.k == "nhl" then (if ($r.ab|length) == 2 then reduce (var($r.ab[0])[] as $a | var($r.ab[1])[] as $b | [$a + $b, $b + $a][]) as $c (.; .K[$r.k + tok(etd($r.ko)) + $c] = $r.ko) else . end) elif ($r.sp == "nba" or $r.sp == "nhl") then .out += [$r] else . end) | .K as $K | .out[] | ($K[.sp + .g]) as $ko | (if $ko != null and .oid_ms != null then (($ko - .oid_ms/1000)/60 | round) else null end) as $m | {sp, tk, gd, mt, sd, o, a, g, gl, prot, ph_v4: .ph, ko: $ko, mtt_box: $m, ph_box: (if $m == null then "unknown" elif $m > 0 then "pre" elif $m > -15 then "kick" else "live" end)}
```

Q15 phase validation (`jq -s -c '<Q15>' bk_phase.jsonl`):
```
group_by(.sp) | map({sp: .[0].sp, n: length, ko_found: (map(select(.ko != null))|length), cross: (map(select(.ph_v4 != "unknown" and .ph_box != "unknown")) | group_by([({"tipping":"kick"}[.ph_v4] // .ph_v4), .ph_box]) | map([.[0].ph_v4, .[0].ph_box, length])), newly_phased: (map(select(.ph_v4 == "unknown" and .ph_box != "unknown")) | group_by(.ph_box) | map([.[0].ph_box, length])), newly_dates: (map(select(.ph_v4 == "unknown" and .ph_box != "unknown") | .gd) | [min, max])})[]
```

Q16 after-start by window (`cat bk_phase.jsonl fb_phase2.jsonl | jq -s -c '<Q16>' > res_after_start_windows.jsonl`):
```
def st: (group_by(.g) | map(map(.h - .a)|add)) as $cl | {n: length, games: ($cl|length), slates: (map(.gd)|unique|length), hit: (map(.h)|add/length*1000|round/1000), ask: (map(.a)|add/length*1000|round/1000), d_pp: ((map(.h - .a)|add/length)*1000|round/10), se_pp: ((($cl|map(.*.)|add|sqrt)/length)*1000|round/10)}; map(. + {P: (if has("ph_box") then (if .ph_box != "unknown" then .ph_box else ({"tipping":"kick"}[.ph_v4] // .ph_v4) end) else .ph end)}) | map(select((.o == "hit" or .o == "miss") and .a != null and .P != "unknown" and .P != null)) | map(. + {h: (if .o == "hit" then 1 else 0 end), as: (if .P == "pre" then "pre" else "after" end), win: (if .gd < "2026-12-01" then "A_octnov" elif .gd <= "2026-12-15" then "B_dec1_15" else "C_dec16_26" end)}) | unique_by([.mt, .sd, .as]) | [group_by([.win, .as])[] | {win: .[0].win, as: .[0].as} + st], [group_by([.win, .sp, .as])[] | select(.[0].as == "after") | {win: .[0].win, sp: .[0].sp} + st] | .[]
```

Q17 walk-forward offset, fit Dec 1–15 and test Dec 16–26 (`jq -s -c '<Q17>' xs_legs.jsonl`). The body is in the report §6.3. It uses the same row filter as Q7, restricted to `gd >= 2026-12-01`. The shift is clipped to [0.01, 0.99].

## Traps met

1. The ESPN NHL box lists only dressed players. So a void is "not in the box": all 10 voids with a box present were absent from it. Only 4 of 903 settled player-games had a name-key miss.
2. Only 307 NHL boxes cover Oct 28–Dec 26 (about 73% of games). A "NO_PRIOR" label before about Nov 1 means a coverage gap, not a player who did not play.
3. ESPN CFB `games.jsonl` covers 314 games, mostly FBS. Kalshi NCAAF codes (MIZZ, BUFF, ORST) differ from ESPN abbreviations. Even after the fuzzy pass, 329 of 534 NCAAF ticket-legs have no kickoff.
4. NFL legs from Sep–Nov have asks in `tl3`, but NBA/NHL/NCAAB legs before Dec have v4 phase only where the tracker joined. Q14 fills phase from boxes, and it agrees with v4 on 3,217 of 3,273 NBA legs and 1,305 of 1,305 NHL legs. The 56 disagreements are v4 "pre" against box "kick", which is the scheduled-tip boundary.
5. In jq, `null * 100` stops a stream. Guard sums of empty void sets with `// 0` before scaling (the first run of Q11b failed this way).
