# CLA-686 scripts — walk-forward follow-through on CLA-658 (pass 2)

Written 2026-12-28, 07:12–07:45 AM PT, by Claude Architect worker 7. Research only. `python3 -c` needed approval in this runner, so every number came from the inline jq programs below. No SQLite, no Dec 27+ rows, no production files.

`R` = `/workspace/master-betting/research/claude_architect/reports`. Inputs (read-only, saved by earlier briefs): `R/CLA-285_scripts/legs_book_nba.jsonl`, `R/CLA-675_scripts/paths.jsonl`, `R/CLA-638_scripts/dk_join.jsonl`. Always use absolute paths (no `cd`).

| File | Rows | What |
|---|---:|---|
| `s1_rows.jsonl` | 3,985 | NBA prop legs Dec 15–26, mid ≥ 0.80, width ≤ 5c, one-sided close book, calibrated book `pb` (CLA-285 δ applied to logit of raw implied = `pc × 1.07`), `gap = pb − m`, `lag` = minutes from last Kalshi quote `qt` to book close `sc`, window `w` |
| `s2_paths.jsonl` | 3,985 | `s1_rows` + Kalshi quotes from the full tracker path: first `qf`, last-before-close `ql`, last at or before close − 1 h `q1h` and close − 3 h `q3h` (each `{ts, a, bd, mm}`), `nq` |
| `d_wf_blend.json` | 1 | Daily expanding walk-forward, Dec 21–26: blend weight and threshold shift |
| `e_placed.json` | 1 | Placed legs: calibrated close book vs placement ask |
| `f_reliability.json` | 1 | Dec 21–26 reliability by class and mid band, flagged vs not |
| `desk_check_cla658_prototype.md` | — | Fork desk-check of `CLA-658_scripts/cla658_sharp_live_gate.py` (28 defects) |
| `cla686_s658_shadow_v2.py` | — | Corrected shadow scorer, **never executed** |

## Trap found: `paths.jsonl` clock

`CLA-675_scripts/paths.jsonl` quote timestamps `q[][0]` and its `tip` are **true epoch − 28,800 s** (PT wall clock written as UTC), the same trap CLA-654 found in `e645`. Without the +28,800 s correction every quote looks 8 h earlier than the CLA-285 `qt` and every leg looks "8 h stale". With it, the path's last pre-close quote equals `qt` on 3,983 of 3,985 legs (mid equal on 3,983). `tip` in that file is not the real tip either: `sc − (tip + 28,800)` is about +6 min on 3,740 legs and −4 min on 243, so use the book close `sc` as the tip clock.

## S1 — row prep

```
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); {yes: -0.26979397892409906, no: -0.4889908446575646} as $DL | select(.d >= "2026-12-15" and .y != null and .a != null and .m != null and .pc != null and (.two_c | not) and (.amb | not) and (.a - .b) <= 0.0501 and .sc != null and .qt != null and .m >= 0.80) | . + {lag: ((.sc - .qt)/60), w: (if .d <= "2026-12-20" then "W1" else "W2" end)} | ((((if .sd == "yes" then .pc else 1 - .pc end) * 1.07) | lo) + $DL[.sd] | sg) as $po | . + {pb: (if .sd == "yes" then $po else 1 - $po end)} | . + {gap: (.pb - .m)} | {src, t, sd, a, b, m, y, g, d, fam, n, cls, qt, sc, lag, w, pb, gap, nbc}' > R/CLA-686_scripts/s1_rows.jsonl
```
Check: 3,985 rows. Placed (`plc`) rows drop out here because they carry no bid or mid.

## S2 — path join (with the clock fix)

```
cat R/CLA-686_scripts/s1_rows.jsonl R/CLA-675_scripts/paths.jsonl | jq -c -n 'reduce inputs as $r ({s:{}, out:[]}; if ($r|has("pb")) then .s[$r.t + ":" + $r.sd] = $r elif ($r|has("q")) then (.s[$r.l]) as $x | if $x == null then . else .out += [$x + {ptip: ($r.tip + 28800), qs: ($r.q | map(. as $e | ($e[0] + 28800) as $tt | select($tt <= $x.sc)) | map({ts: (.[0] + 28800), a: .[1], bd: .[2], mm: ((.[1] + .[2])/2)}))}] end else . end) | .out[] | select((.qs|length) > 0) | . as $o | . + {qf: (.qs|first), ql: (.qs|last), q3h: ($o.qs | map(select(.ts <= ($o.sc - 10800))) | last), q1h: ($o.qs | map(select(.ts <= ($o.sc - 3600))) | last), nq: ($o.qs|length)} | del(.qs)' > R/CLA-686_scripts/s2_paths.jsonl
```
Check: 3,985 rows; `ql.ts == qt` on 3,983; `q3h` present 2,415, `q1h` 3,660.

## PA — dose-response by lag (report §4.1)

```
cat R/CLA-686_scripts/s1_rows.jsonl | jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, gm:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.m)|add/$n)*1000|round/10), d:((map(.y - .m)|add/$n)*1000|round/10), se:((map(.y - .m)|add/$n) as $r | (group_by(.g)|map((map(.y - .m)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; map(select(.m >= 0.85) | . + {gb: (if .gap >= 0.03 then "A" elif .gap > -0.03 then "R" else "Z" end), lb: (if .lag < 0 then "neg" elif .lag <= 20 then "a0-20" elif .lag <= 60 then "b20-60" elif .lag <= 120 then "c60-120" elif .lag <= 180 then "d120-180" elif .lag <= 360 then "e3-6h" else "f6h+" end)}) as $A | {trk: ($A|map(select(.src != "plc"))|group_by([.lb, .gb])|map({lb:.[0].lb, gb:.[0].gb} + cell))}'
```
Check: b20-60 A 206 legs +6.0 (1.7); e3-6h A 20 legs +0.1 (6.9); f6h+ A 15 legs +2.7 (6.5).

## PB — flag at earlier Kalshi quotes, convergence (§4.2)

```
cat R/CLA-686_scripts/s2_paths.jsonl | jq -s -c 'def cell(f): (length) as $n | if $n == 0 then {n:0} else {n:$n, gm:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), pm:((map(f)|add/$n)*1000|round/10), lm:((map(.m)|add/$n)*1000|round/10), d_p:((map(.y - f)|add/$n)*1000|round/10), d_l:((map(.y - .m)|add/$n)*1000|round/10), mv:((map(.m - f)|add/$n)*1000|round/10), se_p:((map(.y - f)|add/$n) as $r | (group_by(.g)|map((map(.y - f)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; map(select(.src != "plc" and .lag >= 0 and .lag <= 180)) as $A | {at_last_A_mv: ($A|map(select(.m >= 0.85 and .gap >= 0.03 and .q3h != null))|cell(.q3h.mm)), at_last_R_mv: ($A|map(select(.m >= 0.85 and .gap < 0.03 and .q3h != null))|cell(.q3h.mm)), at3h: ($A|map(select(.q3h != null and .q3h.mm >= 0.85 and (.q3h.a - .q3h.bd) <= 0.0501)) | map(. + {g3: (.pb - .q3h.mm)}) | group_by(if .g3 >= 0.03 then "A" elif .g3 > -0.03 then "R" else "Z" end) | map({gb: (.[0].g3 | if . >= 0.03 then "A" elif . > -0.03 then "R" else "Z" end)} + cell(.q3h.mm))), at1h: ($A|map(select(.q1h != null and .q1h.mm >= 0.85 and (.q1h.a - .q1h.bd) <= 0.0501)) | map(. + {g1: (.pb - .q1h.mm)}) | group_by(if .g1 >= 0.03 then "A" elif .g1 > -0.03 then "R" else "Z" end) | map({gb: (.[0].g1 | if . >= 0.03 then "A" elif . > -0.03 then "R" else "Z" end)} + cell(.q1h.mm))), atfirst: ($A|map(select(.qf.mm >= 0.85 and (.qf.a - .qf.bd) <= 0.0501 and .nq >= 3)) | map(. + {gf: (.pb - .qf.mm)}) | group_by(if .gf >= 0.03 then "A" elif .gf > -0.03 then "R" else "Z" end) | map({gb: (.[0].gf | if . >= 0.03 then "A" elif . > -0.03 then "R" else "Z" end)} + cell(.qf.mm)))}'
```
Check: flagged at last quote, mid move T−3h → last −0.3c (157 legs); at3h A 174 legs +5.0 vs that mid (2.0), +3.9 vs last mid; atfirst A 222 legs mid move +1.3c.

## PC — as-of open main-line transmission (§4.3)

```
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, gm:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.m)|add/$n)*1000|round/10), d:((map(.y - .m)|add/$n)*1000|round/10), se:((map(.y - .m)|add/$n) as $r | (group_by(.g)|map((map(.y - .m)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; map(select(.d >= "2026-12-15" and .src != "plc" and (.amb|not) and .m != null and .a != null and .b != null and (.a - .b) <= 0.0501) | . + {pk: (.g + ":" + .fam + ":" + (.t|split("-")[2]))}) as $L | ($L | map(select(.po != null and .two_o and .o_asof)) | map(. + {myes: (if .sd == "yes" then .m else 1 - .m end), byes: (if .sd == "yes" then (.pwo // .po) else 1 - (.pwo // .po) end)}) | group_by(.pk) | map({key: .[0].pk, value: {og: (map(.byes - .myes)|add/length), nmain: length}}) | from_entries) as $O | ($L | map(select(.pc != null and .two_c)) | map(. + {myes: (if .sd == "yes" then .m else 1 - .m end), byes: (if .sd == "yes" then (.pwc // .pc) else 1 - (.pwc // .pc) end)}) | group_by(.pk) | map({key: .[0].pk, value: {cg: (map(.byes - .myes)|add/length)}}) | from_entries) as $C | ($L | map(select(.m >= 0.85 and .y != null and .po == null and (.two_c|not))) | map(. + {og: ($O[.pk].og), cg: ($C[.pk].cg), dir: (if .sd == "yes" then 1 else -1 end)})) as $T | {n_main_open: ($O|length), n_main_close: ($C|length), open: ($T|map(select(.og != null))|map(. + {s: (.og*.dir)})|group_by(if .s >= 0.03 then "A" elif .s > -0.03 then "R" else "Z" end)|map({b: (.[0].s|if . >= 0.03 then "A" elif . > -0.03 then "R" else "Z" end)} + cell)), close: ($T|map(select(.cg != null))|map(. + {s: (.cg*.dir)})|group_by(if .s >= 0.03 then "A" elif .s > -0.03 then "R" else "Z" end)|map({b: (.[0].s|if . >= 0.03 then "A" elif . > -0.03 then "R" else "Z" end)} + cell))}'
```
Check: 401 open main-line keys, 757 close; open A 82 legs +5.2 (2.5), R 311 +3.6 (1.4), Z 128 +5.3 (1.6).

## PD — daily walk-forward, blend vs threshold (§4.4) → `d_wf_blend.json`

```
cat R/CLA-686_scripts/s1_rows.jsonl | jq -s -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def br(R; $w): R | map((((1 - $w)*(.m|lo) + $w*(.pb|lo))|sg) as $p | ($p - .y)*($p - .y)) | add; def kfit(R): (R|length) as $n | (R|map(.y)|add/$n) as $t | (reduce range(0;40) as $i ({lo:-3, hi:3}; ((.lo+.hi)/2) as $k | if (R|map(((.m|lo) + $k)|sg)|add/$n) > $t then .hi = $k else .lo = $k end) | (.lo+.hi)/2); map(select(.src != "plc" and .lag >= 0 and .lag <= 180 and .m >= 0.85)) as $A | ($A|map(.d)|unique|map(select(. >= "2026-12-21"))) as $D | [ $D[] as $d | ($A|map(select(.d < $d))) as $tr | ($A|map(select(.d == $d))) as $te | ([range(0;21)] | map(./20) | map({w: ., b: br($tr; .)}) | min_by(.b) | .w) as $w | kfit($tr|map(select(.gap >= 0.03))) as $k | $te[] | . + {wf: $w, kf: $k, p_mid: .m, p_bl: ((((1 - $w)*(.m|lo) + $w*(.pb|lo))|sg)), p_th: (if .gap >= 0.03 then (((.m|lo) + $k)|sg) else .m end)} ] as $T | def dB(f): ($T|map((f - .y)*(f - .y) - (.m - .y)*(.m - .y))) as $v | ($v|add/length) as $mu | ($T|length) as $n | {dB: ($mu*1e5|round/1e5), se: ([$T, $v]|transpose|map({g: .[0].g, v: .[1]})|group_by(.g)|map((map(.v)|add) - length*$mu)|map(.*.)|add|sqrt/$n*1e5|round/1e5)}; {n: ($T|length), games: ($T|map(.g)|unique|length), w_by_fold: ($T|group_by(.d)|map([.[0].d, .[0].wf, (.[0].kf*1000|round/1000), length])), brier_mid: ($T|map((.m - .y)*(.m - .y))|add/length), blend: dB(.p_bl), thresh: dB(.p_th), flagged_n: ($T|map(select(.gap >= 0.03))|length)}'
```
Check: 1,396 legs, 33 games; fold w 1, 0.95, 1, 1; fold k 0.618, 0.759, 0.868, 0.859; blend dB −0.00022 (SE 0.00033); threshold dB −0.00054 (SE 0.00026); 151 flagged.

## PE — placed legs, book vs placement ask (§4.5) → `e_placed.json`

```
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, gm:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), book:((map(.pb)|add/$n)*1000|round/10), d:((map(.y - .a)|add/$n)*1000|round/10), se:((map(.y - .a)|add/$n) as $r | (group_by(.g)|map((map(.y - .a)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; {yes: -0.26979397892409906, no: -0.4889908446575646} as $DL | map(select(.src == "plc" and .d >= "2026-12-15" and .y != null and .a != null and .a >= 0.85 and .pc != null and (.two_c|not) and (.amb|not) and .sc != null and .qt != null and .qt < .sc)) | map(((((if .sd == "yes" then .pc else 1 - .pc end) * 1.07) | lo) + $DL[.sd] | sg) as $po | . + {pb: (if .sd == "yes" then $po else 1 - $po end)}) | map(. + {gb: ((.pb - .a) as $x | if $x >= 0.02 then "A_ge+2_vs_ask" elif $x > -0.03 then "R" else "Z_le-3" end), per: (if .d <= "2026-12-20" then "W1" else "W2" end)}) | unique_by(.t + .sd) | {all: cell, by: (group_by([.cls, .gb])|map({cls:.[0].cls, gb:.[0].gb} + cell)), by_per_A: (map(select(.gb != "R"))|group_by([.per, .gb])|map({per:.[0].per, gb:.[0].gb} + cell)), prot96: (map(select(.cls == "prot_yes" and .a >= 0.96))|group_by(.gb)|map({gb:.[0].gb} + cell))}'
```
Check: 1,143 unique placed legs, hit 91.0 vs ask 91.0; no_ceiling A 79 legs −3.7 (4.6). PE-b (by ticket lead) is the same prep restricted to `.a < 0.96 and .cls != "prot_yes"`, with `lagh = (sc − qt)/3600`, bucketed ≤ 1.5 h / 1.5–3 h / 3–6 h / 6 h+ and `A = (pb − a) >= 0.02`. Check: ≤ 1.5 h A 86 legs −0.4 (2.9); 1.5–3 h A 35 legs −5.7 (6.9).

## PF — reliability, Dec 21–26 (§4.6) → `f_reliability.json`

```
cat R/CLA-686_scripts/s1_rows.jsonl | jq -s -c 'def lo: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def rel: (length) as $n | {n:$n, hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.m)|add/$n)*1000|round/10), psh:((map(.ps)|add/$n)*1000|round/10), b_mid:((map((.m - .y)*(.m - .y))|add/$n)*10000|round/10000), b_sh:((map((.ps - .y)*(.ps - .y))|add/$n)*10000|round/10000)}; map(select(.src != "plc" and .lag >= 0 and .lag <= 180 and .m >= 0.85 and .w == "W2")) | map(. + {fl: (.gap >= 0.03), ps: (if .gap >= 0.03 then (((.m|lo) + 0.6178)|sg) else .m end), mb: (if .m >= 0.97 then "97+" elif .m >= 0.94 then "94-97" elif .m >= 0.91 then "91-94" elif .m >= 0.88 then "88-91" else "85-88" end)}) | {all_W2: rel, by_cls_flag: (group_by([.cls, .fl])|map({cls:.[0].cls, fl:.[0].fl} + rel)), by_band_flag: (group_by([.mb, .fl])|map({mb:.[0].mb, fl:.[0].fl} + rel))}'
```
Check: all 1,396, Brier mid 0.0845 vs shadow 0.0840; 85–88 flagged 73 legs 97.3 vs 86.2; 85–88 unflagged 295 legs 82.4 vs 86.5.

## PH — tracked flag split by placed ticker, book count, date (§4.5)

```
cat R/CLA-285_scripts/legs_book_nba.jsonl R/CLA-686_scripts/s1_rows.jsonl | jq -c -n 'def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, gm:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.m)|add/$n)*1000|round/10), d:((map(.y - .m)|add/$n)*1000|round/10), se:((map(.y - .m)|add/$n) as $r | (group_by(.g)|map((map(.y - .m)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; reduce inputs as $r ({p:{}, x:[]}; if ($r|has("gap")) then .x += [$r] elif $r.src == "plc" then .p[$r.t + ":" + $r.sd] = true else . end) | .p as $P | .x | map(select(.src != "plc" and .lag >= 0 and .lag <= 180 and .m >= 0.85) | . + {placed: ($P[.t + ":" + .sd] // false), A: (.gap >= 0.03), nbb: (if (.nbc // 0) >= 2 then "2+" else "1" end)}) as $X | {by_placed: ($X|group_by([.placed, .A])|map({placed:.[0].placed, A:.[0].A} + cell)), by_nbooks: ($X|group_by([.nbb, .A])|map({nbooks:.[0].nbb, A:.[0].A} + cell)), by_date_A: ($X|map(select(.A))|group_by(.d)|map({dt:.[0].d} + cell))}'
```
Check: tracked-and-placed tickers A 70 legs +5.7 (2.7); `nbc` is 0 or 1 on every one-sided row (no multi-book cell exists); all 7 dates positive.

## PG — G-MOVE on NBA props via the DraftKings game-total move (§4.7)

```
cat R/CLA-638_scripts/dk_join.jsonl | jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else {n:$n, gm:(map(.g)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.mid)|add/$n)*1000|round/10), d:((map(.y - .mid)|add/$n)*1000|round/10), se:((map(.y - .mid)|add/$n) as $r | (group_by(.g)|map((map(.y - .mid)|add) - length*$r)|map(.*.)|add|sqrt/$n)*1000|round/10)} end; map(select(.sp == "nba" and .qc == "TIGHT" and .mid >= 0.85 and .y != null and .ld != null and .d < "2026-12-27") | . + {st: (if .ld > 60 then "stale" else "fresh" end), half: (if .d <= "2026-12-14" then "h1" else "h2" end), mvag: (.ag >= 3)}) as $A | {n: ($A|length), ld_dist: ($A|map(.ld)|sort|[.[length/4|floor], .[length/2|floor], .[3*length/4|floor]]), cells: ($A|group_by([.st, .dk])|map({st:.[0].st, dk:.[0].dk} + cell)), big_by_half: ($A|map(select(.st == "stale"))|group_by([.half, .mvag])|map({half:.[0].half, mvag3:.[0].mvag} + cell))}'
```
Check: 5,000 legs; stale AGAINST 514 legs +1.8 (1.1); stale ≥ 3-pt against h1 174 +1.9 (1.9), h2 142 +4.5 (1.7).
