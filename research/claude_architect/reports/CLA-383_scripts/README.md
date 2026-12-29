# CLA-383 scripts — leg-selection rules from reverse-engineered top traders

Built 2026-12-27, 8:50–9:30 PM PT, in the Claude Architect parallel runner (worker 4).
`python3` was refused in this session, so every pass is a single-line `jq` program run from the
repository root. `S=` stands for `/workspace/master-betting/research/claude_architect/reports`;
write the full path when running (shell variables are refused in the runner).

No database, `-wal`/`-shm` file or protected app was opened. No result for a game on
Dec 27, 2026 or later was read: every input stops at Dec 26.

No new extract files were written. All programs read existing extracts.

## Inputs (built by earlier briefs, read only)

| File | Rows | Built by | Used for |
|---|---|---|---|
| `S/CLA-285_scripts/legs_book_nba.jsonl` | 21,366 | CLA-285 | Kalshi NBA prop legs (`src` trk = tracked Dec 3–25, d26 = tracked Dec 26, plc = placed) with ask `a`, bid `b`, mid `m`, result `y`, side `sd`, Kalshi quote epoch `qt`, book close our-side probability `pc` and its snapshot epoch `sc`, `amb` name-collision flag |
| `S/CLA-359_scripts/placed_legs_d26.jsonl` | 10,217 | CLA-359 | Settled placed contract × side up to Dec 26 with `series`, `side`, `ask`, `y`, `date` |

## P1 — Quote-to-book lag distribution (tight tracked legs, mid 0.85–0.985, book close present)

```
jq -s -c 'map(select(.src != "plc" and .m >= 0.85 and .m <= 0.985 and .b != null and (.a - .b) <= 0.055 and .pc != null and .sc != null and .qt != null and (.amb|not))) | {n:length, bysrc:(group_by(.src)|map({s:.[0].src,n:length})), lag_h:(map((.sc - .qt)/3600) | sort | {p10:.[(length*0.1|floor)], p25:.[(length*0.25|floor)], p50:.[(length*0.5|floor)], p75:.[(length*0.75|floor)], p90:.[(length*0.9|floor)]}), le1h:(map(select((.sc - .qt) <= 3600))|length), le2h:(map(select((.sc - .qt) <= 7200))|length), cls:(group_by(.cls)|map({c:.[0].cls,n:length})), two:(map(select(.two_c))|length)}' S/CLA-285_scripts/legs_book_nba.jsonl
```

Check values: n 2,901 (all `trk`), lag p10 0.37 h, p50 0.88 h, p90 2.97 h; 1,959 within 1 h; 860 YES, 2,041 NO; 6 two-sided closes.

## P2 — Book-gap quartile split within date × side × mid-band cells (zero fitted parameters)

`g = pc − m`. Cells with at least 8 legs; bottom quartile `g ≤ q1`, top `g ≥ q3`. Halves Dec 16–20 / Dec 21–25.

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .m)|add/$n) as $mu | ($X|group_by(.d)|map({c:length, s:(map(.y - .m)|add)})) as $g | ($g|length) as $k | {n:$n, mid:(($X|map(.m)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), diff:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def band: if .m < 0.90 then 0 elif .m < 0.95 then 1 else 2 end; map(select(.src == "trk" and .m >= 0.85 and .m <= 0.985 and .b != null and (.a - .b) <= 0.055 and .pc != null and .sc != null and .qt != null and (.amb|not)) | . + {g:(.pc - .m), lag:((.sc - .qt)/3600)}) as $A | [["all",999],["le1h",1]][] as $L | ($A|map(select(.lag <= $L[1]))) as $B | ($B | group_by([.d,.sd,band]) | map(select(length >= 8) | (map(.g)|sort) as $v | ($v|length) as $n | $v[($n/4|floor)] as $q1 | $v[(3*$n/4|floor)] as $q3 | map(. + {qt4:(if .g <= $q1 then "bot" elif .g >= $q3 then "top" else "mid" end)})) | add) as $C | {lag:$L[0], n:($C|length), bot:cl($C|map(select(.qt4=="bot"))), midq:cl($C|map(select(.qt4=="mid"))), top:cl($C|map(select(.qt4=="top"))), bot_h1:cl($C|map(select(.qt4=="bot" and .d < "2026-12-21"))), bot_h2:cl($C|map(select(.qt4=="bot" and .d >= "2026-12-21"))), top_h1:cl($C|map(select(.qt4=="top" and .d < "2026-12-21"))), top_h2:cl($C|map(select(.qt4=="top" and .d >= "2026-12-21"))), bot_yes:cl($C|map(select(.qt4=="bot" and .sd=="yes"))), bot_no:cl($C|map(select(.qt4=="bot" and .sd=="no"))), fix_m3:cl($B|map(select(.g <= -0.03))), fix_m6:cl($B|map(select(.g <= -0.06))), fix_ge0:cl($B|map(select(.g >= 0))), dates:($B|map(.d)|unique|[first,last,length])}' S/CLA-285_scripts/legs_book_nba.jsonl
```

Check values (hit − mid, pp ± date-cluster SE), all lags: bottom +0.4 ± 1.2 (749), middle −0.2 ± 0.8 (1,397), top +4.4 ± 0.9 (738); top h1 +5.0, h2 +3.8; bottom h1 +1.8, h2 −0.9. Fixed `g ≤ −0.03`: −0.4 ± 1.0 (1,086). Dates Dec 16–25 (7 slates).

## P3 — Same split by lag bin (all sides)

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .m)|add/$n) as $mu | ($X|group_by(.d)|map({c:length, s:(map(.y - .m)|add)})) as $g | ($g|length) as $k | {n:$n, hit:(($X|map(.y)|add/$n*1000|round)/10), diff:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def band: if .m < 0.90 then 0 elif .m < 0.95 then 1 else 2 end; def lb: if .lag <= 0.5 then "a_le30m" elif .lag <= 1 then "b_30_60m" elif .lag <= 2 then "c_1_2h" else "d_gt2h" end; map(select(.src == "trk" and .m >= 0.85 and .m <= 0.985 and .b != null and (.a - .b) <= 0.055 and .pc != null and .sc != null and .qt != null and (.amb|not)) | . + {g:(.pc - .m), lag:((.sc - .qt)/3600)}) | group_by(lb) | map(. as $B | ($B | group_by([.d,.sd,band]) | map(select(length >= 6) | (map(.g)|sort) as $v | ($v|length) as $n | $v[($n/4|floor)] as $q1 | $v[(3*$n/4|floor)] as $q3 | map(. + {qt4:(if .g <= $q1 then "bot" elif .g >= $q3 then "top" else "mid" end)})) | add) as $C | {lag:($B[0]|lb), n:($B|length), all:cl($B), bot:cl($C|map(select(.qt4=="bot"))), midq:cl($C|map(select(.qt4=="mid"))), top:cl($C|map(select(.qt4=="top"))), top_yes:cl($C|map(select(.qt4=="top" and .sd=="yes"))), top_no:cl($C|map(select(.qt4=="top" and .sd=="no")))})[]' S/CLA-285_scripts/legs_book_nba.jsonl
```

Check values (top / bottom, pp): ≤30 min +3.3 / +3.2 (177 / 185); 30–60 min +5.0 / −1.3 (330 / 344); 1–2 h +1.7 / +3.6 (127 / 135); >2 h +4.3 / +0.8 (122 / 123).

## P4 — YES-only split by lag bin (cells date × band, at least 6 legs)

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .m)|add/$n) as $mu | ($X|group_by(.d)|map({c:length, s:(map(.y - .m)|add)})) as $g | ($g|length) as $k | {n:$n, hit:(($X|map(.y)|add/$n*1000|round)/10), diff:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def band: if .m < 0.90 then 0 elif .m < 0.95 then 1 else 2 end; def lb: if .lag <= 0.5 then "a_le30m" elif .lag <= 1 then "b_30_60m" else "c_gt1h" end; map(select(.src == "trk" and .sd == "yes" and .m >= 0.85 and .m <= 0.985 and .b != null and (.a - .b) <= 0.055 and .pc != null and .sc != null and .qt != null and (.amb|not)) | . + {g:(.pc - .m), lag:((.sc - .qt)/3600)}) | group_by(lb) | map(. as $B | ($B | group_by([.d,band]) | map(select(length >= 6) | (map(.g)|sort) as $v | ($v|length) as $n | $v[($n/4|floor)] as $q1 | $v[(3*$n/4|floor)] as $q3 | map(. + {qt4:(if .g <= $q1 then "bot" elif .g >= $q3 then "top" else "mid" end)})) | add) as $C | {lag:($B[0]|lb), n:($B|length), bot:cl($C|map(select(.qt4=="bot"))), midq:cl($C|map(select(.qt4=="mid"))), top:cl($C|map(select(.qt4=="top"))), h1top:cl($C|map(select(.qt4=="top" and .d < "2026-12-21"))), h2top:cl($C|map(select(.qt4=="top" and .d >= "2026-12-21"))), h1bot:cl($C|map(select(.qt4=="bot" and .d < "2026-12-21"))), h2bot:cl($C|map(select(.qt4=="bot" and .d >= "2026-12-21")))})[]' S/CLA-285_scripts/legs_book_nba.jsonl
```

Check values (YES top / bottom, pp): ≤30 min +9.3 / +4.4 (52 / 54); 30–60 min +7.1 / +0.2 (95 / 101); >1 h +4.5 / +2.3 (78 / 80).

## P5 — Dec 26 forward slate, same frozen split (cells side × band)

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 1 then {n:$n} else {n:$n, mid:(($X|map(.m)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), diff:(((($X|map(.y - .m)|add)/$n)*1000|round)/10)} end; def band: if .m < 0.90 then 0 elif .m < 0.95 then 1 else 2 end; map(select(.src == "d26")) as $D | {d26:($D|length), withb:($D|map(select(.b != null))|length), withpc:($D|map(select(.pc != null))|length), y:($D|map(select(.y != null))|length)} as $s | ($D|map(select(.m != null and .m >= 0.85 and .m <= 0.985 and .pc != null and .y != null and (.amb|not) and (.b == null or (.a - .b) <= 0.055))) | map(. + {g:(.pc - .m)})) as $B | ($B | group_by([.sd,band]) | map(select(length >= 6) | (map(.g)|sort) as $v | ($v|length) as $n | $v[($n/4|floor)] as $q1 | $v[(3*$n/4|floor)] as $q3 | map(. + {qt4:(if .g <= $q1 then "bot" elif .g >= $q3 then "top" else "mid" end)})) | add // []) as $C | {s:$s, n:($B|length), yes_top:cl($C|map(select(.sd=="yes" and .qt4=="top"))), yes_mid:cl($C|map(select(.sd=="yes" and .qt4=="mid"))), yes_bot:cl($C|map(select(.sd=="yes" and .qt4=="bot"))), no_top:cl($C|map(select(.sd=="no" and .qt4=="top"))), no_bot:cl($C|map(select(.sd=="no" and .qt4=="bot")))}' S/CLA-285_scripts/legs_book_nba.jsonl
```

Check values: 417 legs; YES top 28 of 30 (+4.5 vs mid 88.8), middle 45 of 55 (−7.5), bottom 26 of 31 (−6.2); NO top +2.7 (77), NO bottom +3.5 (76).

## P6 — Tracked NBA price-band table (entry-band test)

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .m)|add/$n) as $mu | ($X|group_by(.d)|map({c:length, s:(map(.y - .m)|add)})) as $g | ($g|length) as $k | {n:$n, mid:(($X|map(.m)|add/$n*1000|round)/10), ask:(($X|map(.a)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), dmid:(($mu*1000|round)/10), dask:(((($X|map(.y - .a)|add)/$n)*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end), brier_mid:((($X|map((.m - .y)*(.m - .y))|add)/$n*100000|round)/100000), kap_real:(if (($X|map(.y)|add/$n) < 1) then ((($X|map(.a|log)|add/$n) / (($X|map(.y)|add/$n)|log))*100|round/100) else null end)} end; map(select(.src == "trk" and .b != null and (.a - .b) <= 0.055 and (.amb|not))) as $A | [[0.5,0.7],[0.7,0.85],[0.85,0.9],[0.9,0.95],[0.95,0.98],[0.98,1.0]][] as $b | ($A|map(select(.m >= $b[0] and .m < $b[1]))) as $X | {b:$b, all:cl($X), h1:cl($X|map(select(.d < "2026-12-15"))), h2:cl($X|map(select(.d >= "2026-12-15"))), yes:cl($X|map(select(.sd=="yes"))), no:cl($X|map(select(.sd=="no")))}' S/CLA-285_scripts/legs_book_nba.jsonl
```

Check values (hit − mid / hit − ask, realised κ): 50–70c +0.8 / 0.0, 1.01 (913; h1 +2.8, h2 −0.9); 70–85c −0.3 / −1.2, 0.95 (5,717); 85–90c +1.4 / +0.6, 1.05 (2,589; h1 +1.3, h2 +1.5); 90–95c +0.2 / −0.7, 0.91 (2,254); 95–98c 0.0 / −1.0, 0.74 (765); 98c+ 36 of 36.

## P7 — Placed legs, all core sports except NCAAB, Dec 1–26: hit − ask by class × side × ask band

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .ask)|add/$n) as $mu | ($X|group_by(.date)|map({c:length, s:(map(.y - .ask)|add)})) as $g | ($g|length) as $k | {n:$n, ask:(($X|map(.ask)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), dask:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def cls: if (.series|test("PROT")) then "prot" elif (.series|test("GAME|SPREAD|TOTAL|ML")) then "line" else "prop_std" end; def bd: if .ask < 0.85 then "a_lt85" elif .ask < 0.90 then "b_85_90" elif .ask < 0.93 then "c_90_93" elif .ask < 0.96 then "d_93_96" elif .ask < 0.98 then "e_96_98" else "f_98p" end; map(select(.ask != null and .y != null and .date >= "2026-12-01" and (.sport|IN("nba","nfl","nhl","cfb","mlb")))) | group_by([cls, .side, bd]) | map(select(length >= 30) | {k:[(.[0]|cls), .[0].side, (.[0]|bd)], all:cl(.), h1:cl(map(select(.date < "2026-12-15"))), h2:cl(map(select(.date >= "2026-12-15")))})[]' S/CLA-359_scripts/placed_legs_d26.jsonl
```

Check values (hit − ask, pp): `*PROT` YES <85c −9.2 (192), 85–90c −3.0 (206), 90–93c −7.0 (165), 93–96c −7.9 (121), 96–98c 44 of 44, 98c+ 48 of 48. Line legs <85c YES −1.8 (67), NO −1.7 (122). Standard prop YES 93–96c −3.5 ± 1.7 (102).

## P8 — Worked ticket arithmetic

Leg mid = ask − h (h = 0.009 by default: CLA-280/CLA-103 ask runs about 0.9 pp over the hit rate at mid ≥ 0.85). Posted rung M needs fair F (CLA-369 RFQ map 100→140, 250→400, 500→1,000, 1,000→3,000).

```
jq -c '. as $T | $T[] | . as $t | ($t.legs | map(.k * (0 - (.a|log))) | add) as $L | ($t.legs | map(.k * ((.a - .h)|log)) | add | exp) as $P | ($t.legs | map(.k * (1 - (.a - .h))) | add) as $EM | {name:$t.name, legs:($t.legs|map(.k)|add), lnmult:(($L*1000|round)/1000), mult_fair:(($L|exp)|round), need:(($t.F|log)*1000|round/1000), pwin_pct:(($P*100000|round)/1000), exp_miss:(($EM*100|round)/100), ev_usd:(((($t.stake) * ($P * $t.M - 1))*100|round)/100)}' <<< '[{"name":"B_250x","M":250,"F":400,"stake":2.5,"legs":[{"k":10,"a":0.97,"h":0.009},{"k":40,"a":0.90,"h":0.009},{"k":6,"a":0.92,"h":0.009},{"k":7,"a":0.87,"h":0.009}]}]'
```

Check values: A_100x 52 legs, P(win) 0.352%, 5.33 expected misses, EV −$1.62 per $2.50; B_250x 63 legs, 0.133%, 6.26, −$1.67; B with 93.5c `*PROT` at h 0.079: 0.053%, −$2.17; C_500x 73 legs, 0.051%, −$1.86; D_1000x 84 legs, 0.013%, −$2.18.

## P9 — Dabble 16-leg miss distribution (exact Poisson-binomial by convolution)

```
jq -c '.[] | . as $s | (reduce $s.p[] as $q ([1]; . as $d | [range(0; ($d|length)+1)] | map(((if . < ($d|length) then $d[.] else 0 end) * $q) + ((if . > 0 then $d[.-1] else 0 end) * (1 - $q))))) as $dist | {name:$s.name, n:($s.p|length), p_all:(($dist[0]*10000|round)/10000), p_le1miss:((($dist[0]+$dist[1])*10000|round)/10000), exp_miss:((($s.p|map(1 - .)|add)*100|round)/100)}' <<< '[{"name":"D16_good","p":[0.95,0.95,0.94,0.94,0.93,0.93,0.92,0.92,0.92,0.91,0.91,0.90,0.90,0.89,0.88,0.88]}]'
```

Check values: D16_good P(16/16) 0.2483, P(≤1 miss) 0.611, 1.33 expected misses; with three legs replaced by "model 3+ pp over no-vig" legs at their realised 65.3%: 0.1003, 0.367, 2.02.

## Traps met

- `legs_book_nba.jsonl` book prices for 85c+ legs are **close only** (alt-Over ladders, ~4 min before tip). The open snapshot has main lines only, so only 1 leg at mid ≥ 0.85 has an as-of open price. Every book-gap number here is therefore look-ahead to some degree; P3 bins by how far.
- One-sided alt-Over closes under-state our side (CLA-285), so the split uses within-cell ranks, not a fixed threshold. The fixed thresholds in P2 are shown only to make that point.
- `d26` rows have a bid but no `sc`/`qt`, so the Dec 26 forward check cannot bin by lag.
