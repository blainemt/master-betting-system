# CLA-090 scripts and reproduction

Everything measured in the CLA-090 report was computed with single-line `jq` programs pasted inline (the runner refuses `python3`, DuckDB and `jq -f`). No database was opened and no parquet was read. Run from the repo root. `R=research/claude_architect/reports`, `S=$R/CLA-090_scripts`, `H=data/odds_api_historical/_probes` are written out in full when pasting, because the runner also refuses shell variables.

## Files

| File | What it is |
|---|---|
| `steam_scanner_proto.py` | Prototype detector, leg signal builder and credit governor. **Not executed in the authoring run.** First test: its `replay-probe` output must equal `expected_events.tsv` |
| `expected_events.tsv` | Output of P1 (13 steam events). Columns: interval, detection snapshot, `market|player`, reference line, fresh families, families with, families against, sharp family among movers, consensus before, consensus move, severity, families that did not follow (book key of the family representative), retention at the last snapshot (`na` for the last interval) |
| `legs_fl.jsonl` | Output of P4. One row per graded Kalshi leg: `s` sport, `m` market, `e` Kalshi event, `tk` ticker, `sd` side, `gid` ESPN game id, `team`, `thr` threshold, `fm`/`fa`/`ft` first mid, ask, time, `pm`/`pt` previous quote, `lm`/`la`/`lt` last quote, `c0`/`c1` model `cal_p` at first and last quote, `tip`, `n` quotes, `res`, `hit` |

Tie rule to remember when diffing the Python against P1: where two books of one family have the same absolute move (usually both zero), `jq`'s `max_by` keeps the later one in response order, and so does `detect_interval` (`>=`).

## P1. Detector on the four prop snapshots (report 1.1)

```
cat H/probes/open_*.json H/probe_nba_event.json | jq -s -r 'def imp: if . < 0 then (0 - .)/((0 - .)+100) else 100/(.+100) end; def r4: (. * 10000 | round) / 10000; def ab: if . < 0 then (0 - .) else . end; def med: sort | if length == 0 then null else (if length % 2 == 1 then .[(length/2|floor)] else ((.[length/2 - 1] + .[length/2]) / 2) end) end; def slope: {"player_points":0.053,"player_rebounds":0.125,"player_assists":0.16,"player_threes":0.30}; def fam: {"betonlineag":"betonline","lowvig":"betonline","circasports":"circa","williamhill_us":"caesars"}[.] // .; def sharp: (. == "pinnacle" or . == "circa" or . == "betonline"); def quotes: [ .data.bookmakers[] | .key as $b | .markets[] | select(.key|startswith("player_")) | select(.key|endswith("_alternate")|not) | .key as $m | select(slope[$m] != null) | (.outcomes | group_by(.description)[] | select(length==2) | (map(select(.name=="Over"))[0]) as $o | (map(select(.name=="Under"))[0]) as $u | select($o != null and $u != null and $o.point == $u.point) | {k: ($m+"|"+$o.description), b:$b, f:($b|fam), m:$m, line:$o.point, p: (($o.price|imp)/(($o.price|imp)+($u.price|imp)))}) ]; map(quotes) as $Q | (map(.timestamp)) as $T | range(0;3) as $i | ($Q[$i] | group_by(.k))[] | . as $g0 | .[0].k as $k | .[0].m as $m | (map(.line)|med) as $L0 | ($Q[$i+1] | map(select(.k == $k))) as $g1 | [ $g0[] | . as $a | ($g1 | map(select(.b == $a.b))[0]) as $n | select($n != null) | {b:$a.b, f:$a.f, q0: ($a.p + slope[$m]*($a.line - $L0)), q1: ($n.p + slope[$m]*($n.line - $L0))} | . + {dq: (.q1 - .q0)} ] as $P | ($P | group_by(.f) | map(max_by(.dq|ab))) as $F | select(($F|length) >= 4) | ($F|map(select(.dq >= 0.015))) as $up | ($F|map(select(.dq <= (0 - 0.015)))) as $dn | (if ($up|length) >= ($dn|length) then {s:$up, o:$dn, dir:1} else {s:$dn, o:$up, dir:(0 - 1)} end) as $S | ($F|map(.q0)|med) as $c0 | ($F|map(.q1)|med) as $c1 | ($c1 - $c0) as $cons | ($S.s|map(.f)|any(sharp)) as $sh | (($S.s|length) >= 3 and ($S.o|length) <= 1 and ($sh or ($S.s|length) >= 4)) as $quorum | select($quorum and (($cons|ab) >= 0.02) and (($cons * $S.dir) > 0)) | ($Q[3] | map(select(.k == $k)) | map(.p + slope[$m]*(.line - $L0)) | med) as $cf | [$i, $T[$i+1], $k, $L0, ($F|length), ($S.s|length), ($S.o|length), $sh, ($c0|r4), ($cons|r4), (if ($cons|ab) >= 0.06 then "S3" elif ($cons|ab) >= 0.035 then "S2" else "S1" end), ([$F[] | select((.dq * $S.dir) < 0.0075) | .b] | join(",")), (if $i < 2 and $cf != null then (($cf - $c0)/($c1 - $c0)|r4) else "na" end)] | @tsv'
```

## P2. Interval denominators (report 1.1)

Same `imp`, `ab`, `med`, `slope`, `fam`, `quotes` definitions as P1, then:

```
map(quotes) as $Q | (map(.timestamp)) as $T | range(0;3) as $i | [ $Q[$i] | group_by(.k)[] | . as $g0 | .[0].k as $k | .[0].m as $m | ($Q[$i+1] | map(select(.k == $k))) as $g1 | [ $g0[] | . as $a | ($g1 | map(select(.b == $a.b))[0]) as $n | select($n != null) | {f:$a.f, dq: (($n.p - $a.p) + slope[$m]*($n.line - $a.line))} ] | group_by(.f) | map(max_by(.dq|ab)) ] as $K | ($K | map(select(length >= 4))) as $K4 | ($K4 | map(.[])) as $all | ["DENOM", $i, $T[$i], $T[$i+1], ($K|length), ($K4|length), ($all|length), ($all|map(select((.dq|ab) >= 0.015))|length), ($all|map(select(.dq >= 0.015))|length), ($all|map(select(.dq <= (0 - 0.015)))|length), ([$Q[$i][] | .f] | unique | join(","))] | @tsv
```

## P3. Featured dispersion against the sharp median (report 1.2)

```
jq -r 'def imp: if . < 0 then (0 - .)/((0 - .)+100) else 100/(.+100) end; def ab: if . < 0 then (0 - .) else . end; def r4: (. * 10000 | round) / 10000; def med: sort | if length == 0 then null else (if length % 2 == 1 then .[(length/2|floor)] else ((.[length/2 - 1] + .[length/2]) / 2) end) end; .timestamp as $ts | ($ts|fromdateiso8601) as $t | .data[] | select(.commence_time > $ts) | . as $e | [ .bookmakers[] | .key as $b | .last_update as $lu | (.markets[] | select(.key == "h2h") | .outcomes) as $o | select(($o|length) == 2) | ($o | map(select(.name == $e.home_team))[0].price | imp) as $h | ($o | map(select(.name != $e.home_team))[0].price | imp) as $a | {b:$b, p: ($h/($h+$a)), hold: ($h+$a - 1), age: ($t - ($lu|fromdateiso8601))} ] as $B | ($B|map(.p)|med) as $m | ($B | map(select(.b == "pinnacle" or .b == "circasports" or .b == "betonlineag" or .b == "lowvig"))) as $SH | ($SH|map(.p)|med) as $ms | [($e.away_team + "@" + $e.home_team), ($B|length), ($SH|length), ($m|r4), ($ms|r4), ($B|map((.p - $ms)|ab)|med|r4), ($B|map((.p - $ms)|ab)|sort|.[(length*0.9|floor)]|r4), ($B|map(select(((.p - $ms)|ab) >= 0.02))|length), ([$B[] | select(((.p - $ms)|ab) >= 0.02) | .b + ":" + ((.p - $ms)*1000|round|tostring) + "/" + (.age|tostring) + "s"] | join(" "))] | @tsv' H/probe_nba_game.json
```

## P4. Leg panel extract (report 1.3; writes `legs_fl.jsonl`)

```
cat research/forward_tracker/results.jsonl research/forward_tracker/log.jsonl | jq -n -c 'reduce inputs as $r ({legs:{}, R:{}}; if $r.leg == null then (if $r.result != null then .R[$r.ticker] = $r.result else . end) elif ($r.ask != null and $r.bid != null and ($r.logged_at < $r.tip) and (($r.ask - $r.bid) <= 0.0501)) then (($r.ask + $r.bid)/2) as $mid | (.legs[$r.leg]) as $L | if $L == null then .legs[$r.leg] = {s:$r.sport, m:$r.market, e:$r.event, tk:$r.ticker, sd:$r.side, gid:$r.game_id, team:$r.team, thr:$r.threshold, fm:$mid, fa:$r.ask, ft:$r.logged_at, c0:$r.cal_p, pm:$mid, pt:$r.logged_at, lm:$mid, la:$r.ask, lt:$r.logged_at, c1:$r.cal_p, tip:$r.tip, n:1} else .legs[$r.leg] = ($L + {pm:$L.lm, pt:$L.lt, lm:$mid, la:$r.ask, lt:$r.logged_at, c1:$r.cal_p, n:($L.n + 1)}) end else . end) | . as $S | $S.legs[] | select(.n >= 2) | . + {res: $S.R[.tk]} | select(.res == "yes" or .res == "no") | . + {hit: (if .res == .sd then 1 else 0 end)}' > S/legs_fl.jsonl
```

Assumptions: the log is append-only in time order; `logged_at` and `tip` carry the same UTC offset, so they compare as strings; `ask` and `bid` are on the leg's own side. Game cluster key: `.e | split("-")[1]`.

## P5. Move table with game-clustered errors and Brier (report 1.3, context)

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def bk: (. * 1000 | round) as $m | if $m <= -50 then "1_fall>=5c" elif $m <= -20 then "2_fall2-5c" elif $m < 20 then "3_flat" elif $m < 50 then "4_rise2-5c" else "5_rise>=5c" end; def gk: (.e | split("-")[1]); def stats: length as $n | (map(.hit)|add/$n) as $h | (map(.hit - .fm)|add/$n) as $rf | (map(.hit - .lm)|add/$n) as $rl | (map(.hit - .c1)|add/$n) as $rc | (group_by(gk) | map({sf:(map(.hit - .fm - $rf)|add), sl:(map(.hit - .lm - $rl)|add), sc:(map(.hit - .c1 - $rc)|add)})) as $c | [$n, ($c|length), (map(.fm)|add/$n|r4), (map(.lm)|add/$n|r4), (map(.c1)|add/$n|r4), ($h|r4), ($rf|r4), ((($c|map(.sf*.sf)|add)|sqrt)/$n|r4), ($rl|r4), ((($c|map(.sl*.sl)|add)|sqrt)/$n|r4), ($rc|r4), ((($c|map(.sc*.sc)|add)|sqrt)/$n|r4), (map((.hit - .fm)*(.hit - .fm))|add/$n|r4), (map((.hit - .lm)*(.hit - .lm))|add/$n|r4), (map((.hit - .c1)*(.hit - .c1))|add/$n|r4)]; map(select(.c1 != null)) | . as $A | ($A | group_by((.lm - .fm)|bk) | .[] | (["ALL", (.[0]|(.lm - .fm)|bk)] + stats) | @tsv), ($A | map(select(.fm >= 0.80 and .fm < 0.95)) | group_by((.lm - .fm)|bk) | .[] | (["B80-95", (.[0]|(.lm - .fm)|bk)] + stats) | @tsv), ($A | (["ALL","all"] + stats) | @tsv), ($A | map(select(.fm >= 0.80 and .fm < 0.95)) | (["B80-95","all"] + stats) | @tsv)' S/legs_fl.jsonl
```

Output for reference (label, bucket, n, games, first mid, last mid, cal_p, hit, hit − first, SE, hit − last, SE, hit − cal, SE, Brier first / last / cal):

```
ALL	1_fall>=5c	612	241	0.7325	0.6611	0.7657	0.6748	-0.0576	0.0276	0.0138	0.0277	-0.0909	0.03	0.2093	0.2066	0.2311
ALL	2_fall2-5c	2870	682	0.799	0.7714	0.807	0.7767	-0.0223	0.0101	0.0053	0.0101	-0.0303	0.0104	0.1634	0.1628	0.1701
ALL	3_flat	18411	889	0.8482	0.8487	0.8548	0.8521	0.0039	0.0034	0.0034	0.0034	-0.0027	0.0034	0.1165	0.1165	0.1198
ALL	4_rise2-5c	3283	705	0.7858	0.8131	0.8234	0.8172	0.0314	0.0086	0.0042	0.0086	-0.0062	0.0088	0.1408	0.1397	0.1449
ALL	5_rise>=5c	536	236	0.7076	0.7789	0.8049	0.7892	0.0816	0.0207	0.0103	0.0204	-0.0157	0.0206	0.1672	0.1558	0.1618
B80-95	1_fall>=5c	201	118	0.8577	0.7893	0.8198	0.7811	-0.0766	0.0338	-0.0082	0.0346	-0.0387	0.0359	0.1739	0.1695	0.1784
B80-95	2_fall2-5c	1489	532	0.8716	0.8446	0.8538	0.8442	-0.0274	0.012	-0.0004	0.012	-0.0096	0.012	0.1325	0.1317	0.1338
B80-95	3_flat	10762	855	0.8819	0.8823	0.8792	0.883	0.0011	0.0036	0.0007	0.0036	0.0038	0.0037	0.1015	0.1014	0.1033
B80-95	4_rise2-5c	1579	534	0.864	0.8901	0.8759	0.8936	0.0297	0.0086	0.0035	0.0086	0.0177	0.0089	0.0956	0.0946	0.0981
B80-95	5_rise>=5c	113	82	0.8435	0.9058	0.8886	0.8938	0.0503	0.0306	-0.012	0.0304	0.0052	0.0308	0.0983	0.0945	0.0981
ALL	all	25712	907	0.829	0.8296	0.8423	0.8337	0.0047	0.0032	0.0041	0.0032	-0.0086	0.0033	0.1281	0.1276	0.1321
B80-95	all	14144	865	0.8782	0.8781	0.8754	0.8787	0.0005	0.0034	0.0007	0.0034	0.0033	0.0034	0.1051	0.1048	0.107
```

## P6. Walk-forward pass-through, per test day (report 1.3)

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def r6: (. * 1000000 | round) / 1000000; def clip: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; map(. + {day: .tip[0:10], d: (.lm - .fm)}) | group_by(.day) | . as $D | reduce range(0; length) as $i ({sxy:0, sxx:0, out:[]}; ($D[$i]) as $g | (if .sxx > 0 then .sxy/.sxx else 0 end) as $b | (if $i >= 7 then .out += [{day:$g[0].day, n:($g|length), b:$b, bf:($g|map((.hit - .fm)*(.hit - .fm))|add), bl:($g|map((.hit - .lm)*(.hit - .lm))|add), bw:($g|map((.hit - ((.fm + $b*.d)|clip)) as $e | $e*$e)|add), nfl:($g|map(select(.d <= -0.02))|length), hf:($g|map(select(.d <= -0.02)|.hit)|add // 0), pf:($g|map(select(.d <= -0.02)|.fm)|add // 0), pw:($g|map(select(.d <= -0.02)|((.fm + $b*.d)|clip))|add // 0), pl:($g|map(select(.d <= -0.02)|.lm)|add // 0)}] else . end) | .sxy += ($g|map(.d*(.hit - .fm))|add) | .sxx += ($g|map(.d*.d)|add)) | .out | (.[] | [.day, .n, (.b|r4), (.bf/.n|r4), (.bl/.n|r4), (.bw/.n|r4), .nfl, (if .nfl > 0 then (.hf/.nfl|r4) else "na" end), (if .nfl > 0 then (.pf/.nfl|r4) else "na" end), (if .nfl > 0 then (.pw/.nfl|r4) else "na" end)] | @tsv), (["TOTAL", (map(.n)|add), "brier_first", ((map(.bf)|add)/(map(.n)|add)|r6), "brier_last", ((map(.bl)|add)/(map(.n)|add)|r6), "brier_wf", ((map(.bw)|add)/(map(.n)|add)|r6), "flag_n", (map(.nfl)|add), "flag_hit", ((map(.hf)|add)/(map(.nfl)|add)|r4), "flag_first", ((map(.pf)|add)/(map(.nfl)|add)|r4), "flag_wf", ((map(.pw)|add)/(map(.nfl)|add)|r4), "flag_last", ((map(.pl)|add)/(map(.nfl)|add)|r4)] | @tsv), ((map((.bf - .bw)/.n)) as $x | (map((.bf - .bl)/.n)) as $y | ($x|length) as $k | ($x|add/$k) as $mx | ($y|add/$k) as $my | ["DAYDIFF", $k, "first_minus_wf", ($mx|r6), "se", ((($x|map((. - $mx)*(. - $mx))|add)/($k*($k - 1)))|sqrt|r6), "first_minus_last", ($my|r6), "se", ((($y|map((. - $my)*(. - $my))|add)/($k*($k - 1)))|sqrt|r6)] | @tsv)' S/legs_fl.jsonl
```

The first seven days (group index 0–6) only train. `$b` for day `i` uses sums accumulated over days `0..i-1`, so no leg informs its own prediction.

## P7. Out-of-sample scoring of flagged sets and calibration bins (report 1.3)

Same walk-forward loop as P6, emitting one record per test leg `{s, hit, fm, lm, d, pw}`, then `sm` = `[n, hit, mean fm, mean pw, mean lm, Brier fm, Brier pw, Brier lm]` over: all; `d <= -0.02`; `d <= -0.05`; each within `fm` in [0.80, 0.95); not flagged in band; `d >= 0.02`; flagged by sport; flagged by `pw` bin; all by `pw` bin. Bins: under 0.60, 0.60–0.70, 0.70–0.80, 0.80–0.85, 0.85–0.90, 0.90 and over.

## P8. Clustered errors in the test window (report 1.3)

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def gk: (.e | split("-")[1]); def st(base; key): length as $n | (map(.hit - base)|add/$n) as $r | (group_by(key) | map(map(.hit - base - $r)|add)) as $c | [$n, ($c|length), ($r|r4), ((($c|map(.*.)|add)|sqrt)/$n|r4)]; map(select(.tip[0:10] >= "2026-12-10") | . + {d: (.lm - .fm)}) | (["T_fall2_first_game"] + (map(select(.d <= -0.02)) | st(.fm; gk)) | @tsv), (["T_fall2_first_day"] + (map(select(.d <= -0.02)) | st(.fm; .tip[0:10])) | @tsv), (["T_fall2_last_game"] + (map(select(.d <= -0.02)) | st(.lm; gk)) | @tsv), (["T_fall2_B_first_game"] + (map(select(.d <= -0.02 and .fm >= 0.80 and .fm < 0.95)) | st(.fm; gk)) | @tsv), (["T_fall2_B_first_day"] + (map(select(.d <= -0.02 and .fm >= 0.80 and .fm < 0.95)) | st(.fm; .tip[0:10])) | @tsv), (["T_fall2_B_last_game"] + (map(select(.d <= -0.02 and .fm >= 0.80 and .fm < 0.95)) | st(.lm; gk)) | @tsv), (["T_fall5_B_first_game"] + (map(select(.d <= -0.05 and .fm >= 0.80 and .fm < 0.95)) | st(.fm; gk)) | @tsv), (["T_noflag_B_first_game"] + (map(select(.d > -0.02 and .fm >= 0.80 and .fm < 0.95)) | st(.fm; gk)) | @tsv)' S/legs_fl.jsonl
```

## P9. By sport, and against the model probability at first and last quote (report 1.3, 1.4)

Group `legs_fl.jsonl` by `.s`; for `d <= -0.02`, the same within the band, `d >= 0.02`, and band legs with `(.c1 - .la) >= 0`: `[n, games, mean fm, mean lm, mean c0, mean c1, hit]` and `st(.fm)`, `st(.lm)`, `st(.c0)`, `st(.c1)` with `st` as in P8 clustered on `gk`.

## P10. One-step moves and edge selection (report 1.4, 1.5)

One-step: legs with `n >= 3`; `ds = lm - pm`; minutes between `pt` and `lt` via `(.[0:19] + "Z") | fromdateiso8601`; buckets `ds <= -0.02`, within, `ds >= 0.02`; `st(.pm)`, `st(.lm)`. Edge selection: band legs grouped by first-to-last move; count of `(c0 - fa) >= 0` and `(c1 - la) >= 0`, and hit, mean `c1`, mean `la` over the latter.

## P15. The audit's 7 pp disagreement check, Kalshi mid as stand-in (report 1.9)

Group `legs_fl.jsonl` by `.s`: share of legs with `(c1 - lm) > 0.07 or (c1 - lm) < -0.07`; for each tail `[n, mean c1, mean lm, hit]` plus `st(.c1)` and `st(.lm)` clustered on `gk` (helpers as in P8). A last row takes all sports with `lm` in [0.80, 0.95) and `(c1 - lm) > 0.07`. NBA returns zero legs in either tail out of 11,914.

## P11. NCAAB legs joined to DraftKings open and close (report 1.7)

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def gk: (.e | split("-")[1]); def Phi: . as $x | (if $x < 0 then (0 - $x) else $x end) as $a | (1/(1+0.2316419*$a)) as $t | (1 - (((0 - ($a*$a))/2 | exp) / 2.5066282746) * ($t*(0.319381530 + $t*((0 - 0.356563782) + $t*(1.781477937 + $t*((0 - 1.821255978) + $t*1.330274429)))))) as $c | if $x < 0 then 1 - $c else $c end; def bk3: (. * 1000 | round) as $m | if $m <= -20 then "1_book_against>=2pp" elif $m < 20 then "2_book_flat" else "3_book_for>=2pp" end; def st(base): length as $n | (map(.hit - base)|add/$n) as $r | (group_by(gk) | map(map(.hit - base - $r)|add)) as $c | [($r|r4), ((($c|map(.*.)|add)|sqrt)/$n|r4)]; def row: [length, (map(gk)|unique|length), (map(.dp)|add/length|r4), (map(.lm - .fm)|add/length|r4), (map(.fm)|add/length|r4), (map(.hit)|add/length|r4)] + st(.fm) + st(.lm); (map(select(.tk == null)) | reduce .[] as $g ({}; .[$g.id] = {h:$g.h, a:$g.a, pho:$g.ph_open, phc:$g.ph_prop, so:$g.sp_h_open, sc:$g.spread, to:$g.tot_open, tc:$g.ou})) as $G | map(select(.tk != null and .s == "ncaab")) | . as $L | [ $L[] | . as $l | $G[$l.gid] as $g | select($g != null) | (if $l.m == "moneyline" then (if $g.pho == null or $g.phc == null then null elif $l.team == $g.h then ($g.phc - $g.pho) elif $l.team == $g.a then ($g.pho - $g.phc) else null end) elif $l.m == "spread" then (if $g.so == null or $g.sc == null then null elif $l.team == $g.h then ((((0 - $g.sc) - $l.thr)/11)|Phi) - ((((0 - $g.so) - $l.thr)/11)|Phi) elif $l.team == $g.a then ((($g.sc - $l.thr)/11)|Phi) - ((($g.so - $l.thr)/11)|Phi) else null end) else (if $g.to == null or $g.tc == null then null else ((($g.tc - $l.thr)/17.5)|Phi) - ((($g.to - $l.thr)/17.5)|Phi) end) end) as $dy | select($dy != null) | $l + {dp: (if $l.sd == "no" then (0 - $dy) else $dy end)} ] as $J | (["JOIN", "ncaab_legs", ($L|length), "game_found", ($L|map(select($G[.gid] != null))|length), "with_book_move", ($J|length), "games", ($J|map(gk)|unique|length), "slope_kalshi_on_book", (($J|map(.dp*(.lm - .fm))|add)/($J|map(.dp*.dp)|add)|r4)] | @tsv), ($J | group_by(.dp|bk3) | .[] | (["ALL", (.[0].dp|bk3)] + row) | @tsv), ($J | map(select(.fm >= 0.80 and .fm < 0.95)) | group_by(.dp|bk3) | .[] | (["B80-95", (.[0].dp|bk3)] + row) | @tsv), ($J | map(select(((.lm - .fm) < 0.02) and ((.lm - .fm) > -0.02))) | group_by(.dp|bk3) | .[] | (["KALSHI_FLAT", (.[0].dp|bk3)] + row) | @tsv)' R/CLA-044_scripts/analysis_2027.jsonl S/legs_fl.jsonl
```

Sign convention: the DraftKings home spread is negative when the home team is favoured, so the expected home margin is `-spread`. A spread leg "team wins by over thr" is `Phi((margin - thr)/11)`; a total leg "over thr" is `Phi((total_line - thr)/17.5)`; NO legs take the negative of the change.

## P12. MLB multi-book walk-forward by season (report 1.6)

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def ab: if . < 0 then (0 - .) else . end; def clip: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; def pb: if . < 0.35 then "p<.35" elif . < 0.45 then "p.35-.45" elif . < 0.55 then "p.45-.55" elif . < 0.65 then "p.55-.65" else "p.65+" end; def sm: length as $n | if $n < 2 then [$n] else (map(.hit - .po)) as $x | ($x|add/$n) as $m | [$n, (map(.hit)|add/$n|r4), (map(.po)|add/$n|r4), (map(.pw)|add/$n|r4), (map(.pc)|add/$n|r4), ($m|r4), ((($x|map((. - $m)*(. - $m))|add)/($n - 1)/$n)|sqrt|r4), (map(.hit - .pc)|add/$n|r4), (map((.hit - .po)*(.hit - .po))|add/$n|r4), (map((.hit - .pw)*(.hit - .pw))|add/$n|r4), (map((.hit - .pc)*(.hit - .pc))|add/$n|r4)] end; map(select(.mlb != null and ((.mlb|length) >= 4))) | map(. as $g | ([.mlb[]]) as $B | . + {nb: ($B|length), up: ($B|map(select((. - $g.mlo) >= 0.01))|length), dn: ($B|map(select((. - $g.mlo) <= -0.01))|length), cm: (.mlc - .mlo)}) | group_by(.s) | . as $S | reduce range(0; length) as $i ({sxy:0, sxx:0, out:[]}; ($S[$i]) as $g | (if .sxx > 0 then .sxy/.sxx else 0 end) as $b | (if $i >= 1 then .out += [$g[] | . as $r | (($r.mlo + $b*$r.cm)|clip) as $pw | (if $r.cm > 0 then {hit:(1 - $r.y), po:(1 - $r.mlo), pw:(1 - $pw), pc:(1 - $r.mlc)} else {hit:$r.y, po:$r.mlo, pw:$pw, pc:$r.mlc} end) + {s:$r.s, b:$b, acm:($r.cm|ab), q:(if $r.cm > 0 then ($r.up >= 3 and $r.dn <= 1) else ($r.dn >= 3 and $r.up <= 1) end), nb:$r.nb}] else . end) | .sxy += ($g|map(.cm*(.y - .mlo))|add) | .sxx += ($g|map(.cm*.cm)|add)) | .out | . as $T | (["N_games", ($T|length), "seasons", ($T|map(.s)|unique|join(",")), "books_med", ($T|map(.nb)|sort|.[(length/2|floor)])] | @tsv), (["ALL_folded"] + ($T|sm) | @tsv), (["STEAM_q_ge2pp"] + ($T|map(select(.q and .acm >= 0.02))|sm) | @tsv), (["S1"] + ($T|map(select(.q and .acm >= 0.02 and .acm < 0.035))|sm) | @tsv), (["S2"] + ($T|map(select(.q and .acm >= 0.035 and .acm < 0.06))|sm) | @tsv), (["S3"] + ($T|map(select(.q and .acm >= 0.06))|sm) | @tsv), (["NOQ_cons_ge2pp"] + ($T|map(select((.q|not) and .acm >= 0.02))|sm) | @tsv), (["MID_1to2pp"] + ($T|map(select(.acm >= 0.01 and .acm < 0.02))|sm) | @tsv), (["SMALL_lt1pp"] + ($T|map(select(.acm < 0.01))|sm) | @tsv), ($T|map(select(.q and .acm >= 0.02))|group_by(.s)|.[]|(["STEAM_season_" + .[0].s, (.[0].b|r4)] + sm)|@tsv), ($T|map(select(.q and .acm >= 0.02))|group_by(.pw|pb)|.[]|(["CAL_" + (.[0].pw|pb)] + sm)|@tsv)' R/CLA-046_scripts/sbr_clean.jsonl
```

Each game is folded onto the side the consensus moved against. `sm` columns: n, won, opening no-vig, walk-forward, closing, won − opening, SE, won − closing, Brier open / walk-forward / close.

## P13. Monthly credit budget (report 2.3)

Per-event credits `[nba, nhl, nfl, ncaab, ncaaf, mlb] = [1404, 828, 2436, 156, 924, 1116]`. Each month row is `[name, events[6], game days[6], days in season[6]]`; featured = `game days × 3960 + (season days − game days) × 864` (2880 instead of 3960 for the pilot); bundles = `events × per-event`.

```
jq -n -r '[1404,828,2436,156,924,1116] as $pe | [["Jan",[225,220,30,1200,8,0],[30,30,9,31,5,0],[31,31,31,31,20,0]],["Feb",[170,170,1,1150,0,0],[24,24,1,28,0,0],[28,28,8,28,0,0]],["Mar",[225,225,0,800,0,80],[30,30,0,28,0,6],[31,31,0,31,0,6]],["Apr",[130,150,0,20,0,390],[28,28,0,4,0,30],[30,30,0,7,0,30]],["May",[45,40,0,0,0,420],[25,25,0,0,0,31],[31,31,0,0,0,31]],["Jun",[8,8,0,0,0,400],[8,8,0,0,0,30],[20,22,0,0,0,30]],["Jul",[0,0,0,0,0,370],[0,0,0,0,0,27],[0,0,0,0,0,31]],["Aug",[0,0,0,0,10,420],[0,0,0,0,3,31],[0,0,0,0,8,31]],["Sep",[0,0,56,0,240,380],[0,0,13,0,14,28],[0,0,30,0,30,30]],["Oct",[80,190,62,0,230,40],[11,25,14,0,14,20],[12,27,31,0,31,31]],["Nov",[210,215,60,1150,240,0],[29,29,13,28,16,0],[30,30,30,28,30,0]],["Dec",[205,205,68,950,45,0],[29,28,15,29,15,0],[31,31,31,31,31,0]]] | map(. as $m | ([range(0;6) | ($m[2][.]*3960 + ($m[3][.] - $m[2][.])*864)] | add) as $f | ([range(0;6) | ($m[2][.]*2880 + ($m[3][.] - $m[2][.])*864)] | add) as $f60 | ([range(0;6) | $m[1][.]*$pe[.]] | add) as $p | {mo:$m[0], f:$f, f60:$f60, p:$p, by:[range(0;6) | $m[1][.]*$pe[.]]}) | (.[] | [.mo, .f, .f60, .p, (.f + .p), (.f + .p + 216000)] + .by | @tsv), (["YEAR", (map(.f)|add), (map(.f60)|add), (map(.p)|add), (map(.f + .p)|add), ((map(.f + .p)|add) + 12*216000)] | @tsv), ([215,212,45,1150,25,0] as $ev | [30,30,10,31,14,0] as $gd | [31,31,31,31,26,0] as $se | ([range(0;6) | ($gd[.]*3960 + ($se[.] - $gd[.])*864)] | add) as $f30 | ([range(0;6) | ($gd[.]*2880 + ($se[.] - $gd[.])*864)] | add) as $f60 | ([range(0;3) | $ev[.]*$pe[.]] | add) as $p3 | ([range(0;6) | $ev[.]*$pe[.]] | add) as $pall | ["CYCLE1", "f30", $f30, "f60", $f60, "props_nba_nhl_nfl", $p3, "props_all", $pall, "pilot", ($f60 + $p3), "full", ($f30 + $pall), "full_burst", ($f30 + $pall + 216000)] | @tsv)'
```

The event, game-day and season-day arrays are planning assumptions. Per-event credits: NBA `36×12 + 54×5 + 18×7 + 90×5 + 18×7`; NHL `36×7 + 54×3 + 18×4 + 90×3 + 18×4`; NFL `48×14 + 36×14 + 54×7 + 18×7 + 90×7 + 18×7`; NCAAF `48×5 + 36×5 + 54×3 + 18×2 + 90×3 + 18×2`; NCAAB `18×2 + 30×2 + 30×2`; MLB `36×8 + 54×5 + 18×3 + 90×5 + 18×3`.

## P14. Manifest arithmetic (report 2.3)

```
jq -r '(.max_spend - .credits_spent_by_harvester) as $hleft | (70772 + 1000000 + 1150000 - .credits_spent_by_harvester) as $hcaps | ["remaining", .credits_remaining_api, "outside_harvester", (5000000 - .credits_remaining_api - .credits_spent_by_harvester), "harv_left_to_ceiling", $hleft, "harv_left_phase_caps", $hcaps, "after_ceiling", (.credits_remaining_api - $hleft), "floor_safe_scanner", (.credits_remaining_api - $hleft - .floor), "after_followups", (.credits_remaining_api - $hleft - 1360000), "after_scanner_1M", (.credits_remaining_api - $hleft - 1360000 - 1000000)] | @tsv' data/odds_api_historical/manifest.json
```

Run against the manifest stamped 2026-12-26 17:40:50 PT. The harvester was still running, so the figures move.
