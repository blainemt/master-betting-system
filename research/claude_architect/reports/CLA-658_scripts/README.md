# CLA-658 scripts — sharp-recipe live/sharp gate

Written 2026-12-28 by Claude Architect worker 7. Research only. Python was refused in this runner ("requires approval"); every number in the report came from the inline jq programs below. `cla658_sharp_live_gate.py` has **never been executed** — first job for anyone with Python: `python3 cla658_sharp_live_gate.py --selftest` (expects `selftest ok`).

`R` = `/workspace/master-betting/research/claude_architect/reports`. Inputs (read-only, all saved by earlier briefs): `R/CLA-194_scripts/ncaab_bk.jsonl`, `R/CLA-285_scripts/legs_book_nba.jsonl`, `R/CLA-185_scripts/featx.jsonl`, `R/CLA-114_scripts/rx.jsonl`, `R/CLA-090_scripts/legs_fl.jsonl`. No Dec 27+ rows are used.

## P1 — NCAAB concurrent gap and book move by Kalshi quote age (report T1, T2)

```
cat R/CLA-194_scripts/ncaab_bk.jsonl | jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add/$n) as $h | (map(.mid)|add/$n) as $m | (map(.y - .mid)|add/$n) as $r | (group_by(.g)|map((map(.y - .mid)|add) - (length*$r))|map(.*.)|add|sqrt/$n) as $se | {n:$n, games:(map(.g)|unique|length), hit:($h*1000|round/10), mid:($m*1000|round/10), d:($r*1000|round/10), se:($se*1000|round/10)} end; map(select(.pbc != null and .w <= 0.05 and .mid >= 0.85)) | map(. + {hb: (if .hz <= 1 then "le1h" elif .hz <= 3 then "1-3h" else "3h+" end), gb: ((.pbc - .mid) as $x | if $x >= 0.03 then "g+3" elif $x >= 0 then "g0..3" elif $x > -0.03 then "g-3..0" else "g-3-" end), mb: ((.pbc - .pbo) as $x | if $x >= 0.02 then "mv_for" elif $x > -0.02 then "mv_flat" else "mv_against" end)}) as $A | {all: ($A|cell), gap: ($A|group_by(.hb)|map({hb:.[0].hb, cells: (group_by(.gb)|map({gb:.[0].gb} + cell))})), move: ($A|group_by(.hb)|map({hb:.[0].hb, cells: (group_by(.mb)|map({mb:.[0].mb} + cell))}))}'
```
Check: all 6,858 legs, 637 games, hit 92.3, mid 92.4; le1h g+3 49 legs 81.6 vs 89.6 (−7.9, SE 7.6); 3h+ mv_against 64 legs −8.4 (SE 5.3).

## P2 — NCAAB walk-forward gap offset, quotes ≤ 1 h before tip (T1)

```
cat R/CLA-194_scripts/ncaab_bk.jsonl | jq -s -c 'def lg(p): (p|if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) as $q | ($q/(1-$q)|log); def sg(z): 1/(1+(0-z|exp)); def fit(R): reduce range(0;25) as $i (0; . as $b | (R|map(sg(lg(.mid) + $b*.x)) ) as $P | ([R, $P]|transpose|map((.[0].y - .[1])*.[0].x)|add) as $g | ([R, $P]|transpose|map(.[1]*(1-.[1])*.[0].x*.[0].x)|add) as $h | if $h > 0 then $b + $g/$h else $b end); map(select(.pbc != null and .w <= 0.05 and .mid >= 0.85 and .hz <= 1)) | map(. + {x: ((.pbc - .mid) as $v | (if $v > 0.03 then 0.03 elif $v < -0.03 then -0.03 else $v end)*100)}) as $A | ($A|map(.d)|unique) as $D | [$D[] as $d | select($d >= "2026-12-10") | ($A|map(select(.d < $d))) as $tr | ($A|map(select(.d == $d))) as $te | fit($tr) as $b | {d:$d, b:($b*1000|round/1000), n:($te|length), dB: ($te|map((sg(lg(.mid)+$b*.x) - .y) as $e | (.mid - .y) as $f | $e*$e - $f*$f)|add)}] as $F | {folds: ($F|map([.d,.b,.n])), n:($F|map(.n)|add), dBrier: (($F|map(.dB)|add)/($F|map(.n)|add)), bylen_se: ($F|map(.dB/.n) as $v | ($v|add/length) as $mu | ($v|map((.-$mu)*(.-$mu))|add/(length-1)/length|sqrt)), full_b: (fit($A))}'
```
Check: 11 folds, n 2,401, dBrier +1.63e-05, fold SE 2.22e-04, full b 0.0972.

## P3 — NCAAB gap buckets by class, ≤ 1 h (T1)

```
cat R/CLA-194_scripts/ncaab_bk.jsonl | jq -s -c 'map(select(.pbc != null and .w <= 0.05 and .mid >= 0.85 and .hz <= 1)) | map(. + {gb: ((.pbc - .mid) as $x | if $x >= 0.03 then "g+3" elif $x >= 0 then "g0..3" elif $x > -0.03 then "g-3..0" else "g-3-" end)}) | group_by(.c) | map({c:.[0].c, cells: (group_by(.gb)|map({gb:.[0].gb, n:length, hit:((map(.y)|add/length)*1000|round/10), mid:((map(.mid)|add/length)*1000|round/10), sd: (map(.sd)|group_by(.)|map([.[0],length]))}))})'
```
Check: spr g+3 37 legs (all NO) 78.4 vs 90.2.

## P4 — NCAAB halves: big-gap bucket, stale/fresh × book against (T1, T2)

```
cat R/CLA-194_scripts/ncaab_bk.jsonl | jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, games:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.mid)|add/$n)*1000|round/10), d:((map(.y - .mid)|add/$n)*1000|round/10), se:((map(.y - .mid)|add/$n) as $r | (group_by(.g)|map((map(.y - .mid)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; map(select(.pbc != null and .w <= 0.05 and .mid >= 0.85)) | map(. + {half: (if .d <= "2026-12-13" then "h1" else "h2" end), big: ((.pbc - .mid) >= 0.03), mvag: ((.pbc - .pbo) <= -0.02), stale: (.hz > 1)}) as $A | {veto_big_by_half: ($A|group_by([.half, .big])|map({half:.[0].half, big:.[0].big} + cell)), mvag_stale_by_half: ($A|map(select(.stale))|group_by([.half, .mvag])|map({half:.[0].half, mvag:.[0].mvag} + cell)), mvag_fresh_by_half: ($A|map(select(.stale|not))|group_by([.half, .mvag])|map({half:.[0].half, mvag:.[0].mvag} + cell))}'
```
Check: big h1 42 legs −14.0 (9.6), h2 31 legs −1.8 (6.1); stale against h1 122 −3.4 (3.5), h2 104 −5.5 (5.0).

## P5 — 88M shadow maker fill × mid move (T3)

```
cat R/CLA-185_scripts/featx.jsonl | jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, hit:((map(.y)|add/$n)*1000|round/10), q:((map(.q)|add/$n)*1000|round/10), lastmid:((map(.mid)|add/$n)*1000|round/10), fa:((map(.fa)|add/$n)*1000|round/10), e_fill:((map(.y - .q)|add/$n)*1000|round/10), e_mid:((map(.y - .mid)|add/$n)*1000|round/10), se:((map(.y - .q)|add/$n) as $r | (group_by(.g)|map((map(.y - .q)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; map(select(.fa != null and .fmid != null and .fa >= 0.9 and (.fa - .fmid)*2 <= 0.0501 and .nq >= 2 and .mid != null and .w <= 0.0501)) | map((2*.fmid - .fa) as $fb | . + {q: ($fb + 0.01), fill: (.amin <= ($fb + 0.01001)), mv: ((.mid - .fmid) as $x | if $x <= -0.02 then "against" elif $x >= 0.02 then "for" else "flat" end), core: (.s != "ncaab")}) as $A | {all: ($A|length), by: ($A|group_by([.core, .fill, .mv])|map({core:.[0].core, fill:.[0].fill, mv:.[0].mv} + cell))}'
```
Check: 4,621 legs; core filled against 290 legs, hit 88.3, q 91.0, last mid 88.4, e_fill −2.7 (SE 2.0).

P5b (by period, filled core only) is the same program with `.s != "ncaab"` in the select, `per` = `p3_dec26` if `.g26 == true`, `p1` if `d ≤ 2026-12-13`, else `p2`, and `group_by([.per, .ag])` with `ag = (.mid - .fmid) <= -0.02`. Check: p1 against 156 −3.6 (2.7); p2 against 120 −0.5 (2.7); Dec 26 against 14 −11.9 (12.2).

## P6 — News pick-off window on teammate legs (T4)

```
cat R/CLA-090_scripts/legs_fl.jsonl R/CLA-114_scripts/rx.jsonl | jq -c -n 'reduce inputs as $r ({h:{}, x:[]}; if ($r|has("res")) then .h[$r.tk + ":" + $r.sd] = $r.hit elif ($r|has("eid")) then .x += [$r] else . end) | .h as $H | .x | map(select(.cls == "OUT" and .emin == 0 and .egap == 0 and .eb10 >= 20 and .npost > 0 and .sp0 != null and .sp0 <= 0.1001 and .rel != "opp" and .m0 != null and .mL != null)) | map(. + {y: $H[.tk + ":" + .sd]}) | map(select(.y != null)) | group_by(.tk + .sd) | map(sort_by(if .rel == "own" then 0 else 1 end, .d) | first) | map(select(.rel == "team")) | map(. + {hb: (if .m0 >= 0.8 then "hi80" else "lo" end)}) | group_by([.sd, .hb]) | map((length) as $n | {sd:.[0].sd, hb:.[0].hb, n:$n, games:(map(.g // .tk[0:25])|unique|length), hit:((map(.y)|add/$n)*1000|round/10), m0:((map(.m0)|add/$n)*1000|round/10), a0:((map(.a0)|add/$n)*1000|round/10), mL:((map(.mL)|add/$n)*1000|round/10), b0:((map((.m0 - .y)*(.m0 - .y))|add/$n)*10000|round/10000), bL:((map((.mL - .y)*(.mL - .y))|add/$n)*10000|round/10000), se_m0: ((map(.y - .m0)|add/$n) as $r | (group_by(.tk[0:25])|map((map(.y - .m0)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)})'
```
Check: NO hi80 510 legs, Brier 0.1038 / 0.1038; YES hi80 243 legs, hit 88.1, a0 88.1. "games" is the ticker event prefix (first 25 characters), a proxy for a game cluster.

## P7 — NBA near-concurrent gap: linear WF offset and buckets (T5)

```
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def fit($rows): ($rows | map(.yo) | add / length) as $t | (reduce range(0; 40) as $i ({lo: -3, hi: 3}; ((.lo + .hi) / 2) as $dd | if ($rows | map((.lro + $dd) | sg) | add / length) > $t then .hi = $dd else .lo = $dd end) | ((.lo + .hi) / 2)); def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, games:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.m)|add/$n)*1000|round/10), book:((map(.pb)|add/$n)*1000|round/10), d:((map(.y - .m)|add/$n)*1000|round/10), se:((map(.y - .m)|add/$n) as $r | (group_by(.g)|map((map(.y - .m)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; def fitb(R): reduce range(0;25) as $i (0; . as $b | (R|map((.m|lo) + $b*.x | sg)) as $P | ([R, $P]|transpose|map((.[0].y - .[1])*.[0].x)|add) as $g | ([R, $P]|transpose|map(.[1]*(1-.[1])*.[0].x*.[0].x)|add) as $h | if $h > 0 then $b + $g/$h else $b end); map(select(.d >= "2026-12-15" and .y != null and .a != null and .m != null and .pc != null and (.two_c | not) and (.amb | not) and .src != "plc" and (.a - .b) <= 0.0501 and .sc != null and .qt != null) | . + {ro: ((if .sd == "yes" then .pc else 1 - .pc end) * 1.07), lag: ((.sc - .qt)/60)} | . + {lro: (.ro | lo), yo: (if .sd == "yes" then .y else 1 - .y end), w: (if .d <= "2026-12-20" then "W1" else "W2" end)}) as $T | ($T|map(select(.w == "W1"))) as $F | {yes: fit($F | map(select(.sd == "yes"))), no: fit($F | map(select(.sd == "no")))} as $DL | ($T | map(select(.w == "W2" and .lag >= 0 and .lag <= 60 and .m >= 0.85)) | map(((.lro + $DL[.sd]) | sg) as $po | . + {pb: (if .sd == "yes" then $po else 1 - $po end)}) | map(. + {x: ((.pb - .m) as $v | (if $v > 0.03 then 0.03 elif $v < -0.03 then -0.03 else $v end)*100)})) as $W | ($F | map(select(.lag >= 0 and .lag <= 60 and .m >= 0.85)) | map(((.lro + $DL[.sd]) | sg) as $po | . + {pb: (if .sd == "yes" then $po else 1 - $po end)}) | map(. + {x: ((.pb - .m) as $v | (if $v > 0.03 then 0.03 elif $v < -0.03 then -0.03 else $v end)*100)})) as $Fc | fitb($Fc) as $b | {delta: $DL, n_fit: ($Fc|length), b_fit: $b, w2: ($W|cell), w2_gap: ($W|group_by(if (.pb - .m) >= 0.03 then "a+3" elif (.pb - .m) >= 0 then "b0..3" elif (.pb - .m) > -0.03 then "c-3..0" else "d-3-" end)|map({gb: (.[0]|if (.pb - .m) >= 0.03 then "a+3" elif (.pb - .m) >= 0 then "b0..3" elif (.pb - .m) > -0.03 then "c-3..0" else "d-3-" end)} + cell)), w2_dbrier_offset: ($W|map((((.m|lo) + $b*.x)|sg) as $p | ($p - .y)*($p - .y) - (.m - .y)*(.m - .y))|add/length)}'
```
Check: delta yes −0.26979, no −0.48899 (identical to CLA-285); n_fit 914; b 0.156; W2 a+3 110 legs 95.5 vs 88.4 (+7.1, SE 2.3); linear dBrier +6.79e-05.

## P8 — NBA flagged-bucket stability (window × lag, class, date) (T5)

Same row prep as P9 with `.m >= 0.85`, lag not restricted, `select((.pb - .m) >= 0.03)`, then `group_by([.w, lag bucket])`, `group_by([.w, .cls])` for lag 0–60 and `group_by(.d)` for lag 0–60. Check: W1 le60 97 legs +5.0 (2.6); W2 1–3 h 41 legs +6.4 (3.5); W2 no_ceiling 31 legs +10.1 (3.3); 7 dates, all positive.

## P9 — NBA bucket by mid band, lag and family; WF threshold offset (T5)

Band/lag/family pass:
```
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, games:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.m)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), d:((map(.y - .m)|add/$n)*1000|round/10), se:((map(.y - .m)|add/$n) as $r | (group_by(.g)|map((map(.y - .m)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; {yes: -0.26979397892409906, no: -0.4889908446575646} as $DL | map(select(.d >= "2026-12-15" and .y != null and .a != null and .m != null and .pc != null and (.two_c | not) and (.amb | not) and .src != "plc" and (.a - .b) <= 0.0501 and .sc != null and .qt != null and .m >= 0.80) | . + {lag: ((.sc - .qt)/60)} | select(.lag >= 0 and .lag <= 180) | ((((if .sd == "yes" then .pc else 1 - .pc end) * 1.07) | lo) + $DL[.sd] | sg) as $po | . + {pb: (if .sd == "yes" then $po else 1 - $po end)} | . + {gb: (if (.pb - .m) >= 0.03 then "A_ge3" else "B_lt3" end), mb: (if .m >= 0.9 then "m90+" elif .m >= 0.85 then "m85-90" else "m80-85" end), lb: (if .lag <= 20 then "l0-20" elif .lag <= 60 then "l20-60" else "l1-3h" end)}) | {by_band: (group_by([.mb, .gb])|map({mb:.[0].mb, gb:.[0].gb} + cell)), by_lag_A: (map(select(.gb == "A_ge3"))|group_by(.lb)|map({lb:.[0].lb} + cell)), fam_A: (map(select(.gb == "A_ge3"))|group_by(.fam)|map({fam:.[0].fam} + cell))}'
```
Check: m85-90 A 178 legs 94.4 vs 87.0 (+7.4, SE 1.9); m90+ A 100 legs +3.3 (2.1).

WF threshold offset:
```
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); {yes: -0.26979397892409906, no: -0.4889908446575646} as $DL | map(select(.d >= "2026-12-15" and .y != null and .a != null and .m != null and .pc != null and (.two_c | not) and (.amb | not) and .src != "plc" and (.a - .b) <= 0.0501 and .sc != null and .qt != null and .m >= 0.85) | . + {lag: ((.sc - .qt)/60), w: (if .d <= "2026-12-20" then "W1" else "W2" end)} | select(.lag >= 0 and .lag <= 180) | ((((if .sd == "yes" then .pc else 1 - .pc end) * 1.07) | lo) + $DL[.sd] | sg) as $po | . + {pb: (if .sd == "yes" then $po else 1 - $po end)} | . + {A: ((.pb - .m) >= 0.03)}) as $R | ($R|map(select(.w == "W1" and .A))) as $T1 | ($T1|map((.m|lo))|length) as $n1 | (reduce range(0;40) as $i ({lo:-3, hi:3}; ((.lo+.hi)/2) as $k | if ($T1|map(((.m|lo) + $k)|sg)|add/$n1) > ($T1|map(.y)|add/$n1) then .hi = $k else .lo = $k end) | (.lo+.hi)/2) as $k | ($R|map(select(.w == "W2"))) as $W2 | ($W2|map(select(.A))) as $A2 | {k_logodds_W1: $k, n_W1_A: $n1, W2_A_n: ($A2|length), W2_A_games: ($A2|map(.g)|unique|length), W2_A_hit: ($A2|map(.y)|add/length), W2_A_mid: ($A2|map(.m)|add/length), W2_A_shifted: ($A2|map(((.m|lo) + $k)|sg)|add/length), dBrier_A: ($A2|map((((.m|lo)+$k)|sg) as $p | ($p - .y)*($p - .y) - (.m - .y)*(.m - .y))|add/length), dBrier_all_W2: (($A2|map((((.m|lo)+$k)|sg) as $p | ($p - .y)*($p - .y) - (.m - .y)*(.m - .y))|add)/($W2|length)), W2_n: ($W2|length), game_se_dB_A: ($A2|map((((.m|lo)+$k)|sg) as $p | {g, v: (($p - .y)*($p - .y) - (.m - .y)*(.m - .y))}) | (map(.v)|add/length) as $mu | (length) as $n | (group_by(.g)|map((map(.v)|add) - length*$mu)|map(.*.)|add|sqrt/$n))}'
```
Check: k 0.6178 (127 W1 legs); W2 151 legs, 33 games, hit 0.9536, mid 0.8848, shifted 0.9342; dBrier_A −0.004852, game SE 0.00188; dBrier over all 1,396 W2 legs −0.000525.

## Traps met

- `legs_book_nba.jsonl` has a handful of negative-lag rows with implausible book probabilities (a LAC "BMILLER" NO leg with book 0.12 on a 0.67 mid); filter `lag >= 0`.
- The NBA close book is later than every Kalshi quote; every P7–P9 number is an upper bound with look-ahead.
- `ncaab_bk.jsonl` alternate spread/total book probabilities are derived from the close line plus an empirical error distribution (CLA-194 `ncaab_bk_ref.json`), not quoted alt prices.
- In P8 the `group_by(.d)` cell overwrote the `d` key with the hit − mid value; read the date order from the input.
