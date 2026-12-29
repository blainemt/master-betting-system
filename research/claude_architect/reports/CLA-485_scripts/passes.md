# CLA-485 jq passes

All passes are read-only. Inputs: CLA-454 extracts in `../CLA-454_scripts/` (`legs454.jsonl`, `a4_tickets.jsonl`, `a5_target_trim.jsonl`, `a3_out.json`) and `data/real_kalshi_combos.jsonl` (placement rows only for Dec 27; no `leg_grades` rows were selected or printed). `python3` needed approval in this worker, so everything ran as single-line `jq` programs. Absolute paths are shortened to `$R` = `research/claude_architect/reports` below; the commands themselves used absolute paths.

## P1. Slate-clustered re-test of CLA-454's counterfactual table (§2)

Input `a4_tickets.jsonl` (302 tickets, 36 slates). Per rule k and slate s: dW_s = wins_k − wins_ACTUAL, dE_s = Σ pw_k − Σ pw_ACTUAL, dV_s = Σ pw_k·F_k − Σ pw_ACTUAL·F_ACTUAL (each ticket at $1). t = mean_s / (sd_s / √S).

```
jq -s -c '(map(.rules | keys) | .[0] | map(select(startswith("ORACLE") | not))) as $ks | group_by(.ld) as $g | ($g | length) as $S | [$ks[] as $k | ($g | map({dw: ((map(if .rules[$k].win then 1 else 0 end) | add) - (map(if .rules.ACTUAL.win then 1 else 0 end) | add)), dpw: ((map(.rules[$k].pw) | add) - (map(.rules.ACTUAL.pw) | add)), de: ((map(.rules[$k].pw * .rules[$k].F) | add) - (map(.rules.ACTUAL.pw * .rules.ACTUAL.F) | add))})) as $r | {k: $k, S: $S, dW: ($r|map(.dw)|add), dEwins: (($r|map(.dpw)|add)*100|round/100), dEback: (($r|map(.de)|add)*100|round/100)} + ([ "dw","dpw","de" ] | map(. as $f | ($r | map(.[$f])) as $x | ($x|add/$S) as $m | ($x | map((. - $m)*(. - $m)) | add / ($S-1)) as $v | {key: ("t_"+$f), value: (if $v > 0 then (($m / (($v/$S)|sqrt)) * 100 | round / 100) else null end)}) | from_entries)] | .[]' $R/CLA-454_scripts/a4_tickets.jsonl
```

## P2. Like-for-like swap replay → `swap485.jsonl` (§3)

For every ticket with at least one R4 leg (`PROT_YES`, ask < 0.96, not NCAAB): each R4 leg is replaced by the mean outcome of compliant same-slate unique legs (`PROT_YES` ≥ 0.96, `NO_CEIL`, `TAIL`, `ML`; not NCAAB; not already on the ticket) within ±2c of its ask, widened to ±4c then ±6c until at least 5 candidates. Placebo: same draw from R4-class legs. `base_ok` = every non-R4 leg on the ticket hit or voided. P_swap = base_ok × Π q_swap.

```
jq -s -c 'def comp: (.sp != "cbb") and (((.cls == "PROT_YES") and (.a >= 0.96)) or (.cls == "NO_CEIL") or (.cls == "TAIL") or (.cls == "ML")); def plc: (.sp != "cbb") and (.cls == "PROT_YES") and (.a < 0.96); (map(select(.a != null and .o != "void")) | group_by([.d, .m, .s]) | map(.[0] | {d, m, s, a, cls, sp, y})) as $U | ($U | group_by(.d) | map({key: .[0].d, value: {c: map(select(comp)), p: map(select(plc))}}) | from_entries) as $P | def q($pool; $a; $mk): ([2, 4, 6] | map(. as $w | [$pool[] | select((((.a - $a) | fabs) <= ($w / 100 + 0.0001)) and ((.m + .s) as $x | $mk | index($x) | not))]) | map(select(length >= 5)) | first // []) as $c | if ($c | length) == 0 then null else {q: ($c | map(.y) | add / length), n: ($c | length)} end; group_by(.tk) | map(. as $L | ($L | map(select(.cls == "PROT_YES" and .a != null and .a < 0.96 and .sp != "cbb"))) as $R | select(($R | length) > 0) | ($L | map(.m + .s)) as $mk | ($R | map(. as $r | {a: $r.a, y: (if $r.o == "hit" then 1 elif $r.o == "miss" then 0 else null end), sw: q($P[$r.d].c; $r.a; $mk), pl: q($P[$r.d].p; $r.a; $mk)})) as $rr | {tk: $L[0].tk, ld: $L[0].ld, n: $L[0].n, nR: ($R | length), posted: $L[0].posted, F: $L[0].fillmult, stake: $L[0].stake, won: ($L[0].tn_miss == 0), base_ok: ($L | map(select((.cls == "PROT_YES" and .a != null and .a < 0.96 and .sp != "cbb") | not)) | all(.o != "miss")), r_hit: ($rr | map(.y // 1) | add), miss_r: ($rr | map(select(.y == 0)) | length), Psw: (if ($rr | all(.sw != null)) then ($rr | map(.sw.q) | reduce .[] as $x (1; . * $x)) else null end), Ppl: (if ($rr | all(.pl != null)) then ($rr | map(.pl.q) | reduce .[] as $x (1; . * $x)) else null end), qsw: ($rr | map(.sw.q // null)), qpl: ($rr | map(.pl.q // null)), ask_r: ($rr | map(.a))}) | .[]' $R/CLA-454_scripts/legs454.jsonl > $R/CLA-485_scripts/swap485.jsonl
```

Summaries: by period, by G1 state, by posted < / ≥ 100x, top-3 dollar share (programs in the session log; each is a `group_by` over `swap485.jsonl`).

## P3. Placed-leg G1 regime gate (§3.3)

Unique YES floors (`PROT_YES` or `YES_PROP`, ask 85–96c, not NCAAB) per slate; G1 is ON for slate d if the previous three slates pool to n ≥ 60 and hit − ask ≤ −2.5 pp.

```
jq -s -c '(map(select(.a != null and .o != "void" and (.cls == "PROT_YES" or .cls == "YES_PROP") and .a >= 0.85 and .a < 0.96 and .sp != "cbb")) | group_by([.d, .m, .s]) | map(.[0] | {d, a, y})) as $U | ($U | group_by(.d) | map({d: .[0].d, n: length, gap: (map(.y - .a) | add / length)})) as $D | [range(0; $D | length) as $i | $D[$i] as $x | ($D[([0, $i - 3] | max):$i]) as $prev | {d: $x.d, n_d: $x.n, gap_d: ($x.gap * 1000 | round / 10), trail_n: ($prev | map(.n) | add // 0), trail_gap: (if ($prev | length) > 0 then (($prev | map(.gap * .n) | add) / ($prev | map(.n) | add) * 1000 | round / 10) else null end)} | . + {G1: ((.trail_n >= 60) and (.trail_gap != null) and (.trail_gap <= -2.5))}] | map(select(.d >= "2026-11-20"))[]' $R/CLA-454_scripts/legs454.jsonl
```

## P4. Within-wave nested rung pairs, Dec 12–26 (§4.1)

Labels `D<day>_<family>_<rung>[X][A|B]` from `a5_target_trim.jsonl`; family = label with the rung token removed; adjacent target levels paired. `TODAY` and `NFLNBA70_100` labels were dropped because their label rung disagrees with the logged target.

```
jq -s -c 'map(select(.tag | test("^D[0-9]+"))) | map(select((.tag | test("TODAY|NFLNBA70_100")) | not)) | map(. + {fam: (.tag | sub("_?(250|500|1000)X?[AB]?"; ""))}) | group_by([.ld, .fam]) | map(select(length >= 2)) | [.[] | (map(.T) | unique) as $Ts | . as $g | range(0; ($Ts | length) - 1) as $i | $g[] | select(.T == $Ts[$i]) as $lo | $g[] | select(.T == $Ts[$i + 1]) as $hi | {d: $lo.ld, pair: "\($lo.tag)>\($hi.tag)", Tlo: $lo.T, Thi: $hi.T, dn: ($hi.n0 - $lo.n0), lF: (($hi.F0 / $lo.F0) | log), lM: (($hi.M0 / $lo.M0) | log), lP: (($hi.pw0 / $lo.pw0) | log), lEV: (($hi.pw0 * $hi.F0 / ($lo.pw0 * $lo.F0)) | log)}] | {pairs: length, dates: (map(.d) | unique | length), hi_ev_lower: (map(select(.lEV < 0)) | length), mean_lEV: (map(.lEV) | add / length), sd_lEV: ((map(.lEV) | add / length) as $m | map((.lEV - $m) * (.lEV - $m)) | add / (length - 1) | sqrt), mean_lF: (map(.lF) | add / length), mean_lM: (map(.lM) | add / length), slope_med: (map(select(.lM > 0.05) | .lF / .lM) | sort | .[length / 2 | floor]), Fratio_med: (map(.lF | exp) | sort | .[length / 2 | floor]), top_pairs: (map(select(.Thi == 1000)) | {n: length, below_lower: (map(select(.lF <= 0.0488)) | length), lEV_mean: (map(.lEV) | add / length), Fr: (map(.lF | exp * 100 | round / 100))}), by_date: (group_by(.d) | map({d: .[0].d, k: length, m: (map(.lEV) | add / length)}))}' $R/CLA-454_scripts/a5_target_trim.jsonl
```

## P5. Dec 27 placement fills only → `d27_fills_only.jsonl` (§4.2)

Selects rows with no `leg_grades` key; keeps tag, target, posted, gross fill, leg count and stake. No outcome field is read.

```
grep "26DEC27" data/real_kalshi_combos.jsonl | jq -c 'select((has("leg_grades") | not) and .fill_multiple != null and .slate_date == "2026-12-27") | {tag, slate_date, target_multiple, posted_mult, fill_multiple_gross: .fill_multiple, n_legs, stake}' | sort -u > $R/CLA-485_scripts/d27_fills_only.jsonl
```

Forward curve check: ln g(M) from `a3_out.json` `curve_full_beta` (fills through Dec 26), envelope at 3,000x; net fill = gross / 1.07. Pair check: predicted ln(F_hi/F_lo) = ln g(M_hi) − ln g(M_lo). The programs are the `lg($M)` one-liners in the session log; the same function is `ln_g` in `rfq485_shadow.py`.
