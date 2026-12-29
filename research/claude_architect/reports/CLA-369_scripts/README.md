# CLA-369 scripts — leg-selection rules, gap context

Every number in the report comes from one of the inline jq programs below, run from the repository root on 2026-12-27 between 8:05 and 8:30 PM PT. No new extracts were written; inputs are earlier briefs' files:

| Input | Rows | From |
|---|---|---|
| `research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked legs, Dec 3–26 (NBA, NCAAB, NHL), last pre-game quote with bid, ask, mid, `cal_p` (`c`), result (`y`) | CLA-274 |
| `research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl` | 10,217 unique placed legs (5,957 in December), series, ask, result | CLA-359 |
| `research/claude_architect/reports/CLA-361_scripts/tickets.jsonl` | 162 placed tickets with legs, class, ask, result, target rung | CLA-361 |
| `research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl` | 227 combo fills: fill price `P`, product of asks `A`, fair multiple `F` | CLA-181 |
| `research/claude_architect/reports/CLA-274_scripts/dabble_gap_legs_graded.jsonl` | 962 graded Dabble slip legs, 39 slates, no-vig `p_anchor`, `p_model`, `y` | CLA-274 |

No Dec 27 or later result was read. Python was refused in this runner, so nothing here is Python; the report's Python is an unexecuted reference port.

## P1 Admission by anchor band (report table 3.1)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "train" else "test" end; def anc($k): if $k == "ask" then .a elif $k == "mid" then .m else (if (.a - .b) <= 0.0201 then .a elif (.a - .b) <= 0.0701 then .m else (.a - 0.37 * (.a - .b)) end) end; def band(p): if p >= 0.95 then "95+" elif p >= 0.90 then "90-95" elif p >= 0.85 then "85-90" else "lt85" end; def stats: (length) as $n | (map(.y)|add/$n) as $h | (map(.p)|add/$n) as $pm | (map((.p - .y)*(.p - .y))|add/$n) as $br | (group_by(.d) | map((map(.y - .p)|add) - (length*($h - $pm)))) as $res | {n:$n, dates:(group_by(.d)|length), hit:($h*1000|round/10), p:($pm*1000|round/10), gap:(($h - $pm)*1000|round/10), se:((($res|map(.*.)|add)|sqrt)/$n*1000|round/10), brier:($br*100000|round/100000)}; map(select(.a != null and .b != null and .b <= .a and .a <= 0.99)) as $L | [ ["ask","mid","hyb"][] as $k | $L[] | {d, sp, w: W, k: $k, y, p: anc($k)} | . + {bd: band(.p)} | select(.bd != "lt85")] | group_by([.k,.w,.bd]) | map({k: .[0].k, w: .[0].w, bd: .[0].bd} + stats) | .[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```
Check values: mid/test/90-95 n 1,892 hit 92.4 p 92.2; ask/test/95+ gap −1.6.

## P2 Quote width at ask 85c+ (table 3.2)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "train" else "test" end; def wb: ((.a - .b)*100|round) as $w | if $w <= 2 then "le2" elif $w <= 5 then "3-5" elif $w <= 7 then "6-7" else "8+" end; def stats: (length) as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $pa | (map(.m)|add/$n) as $pm | (group_by(.d) | map((map(.y - .m)|add) - (length*($h - $pm)))) as $res | {n:$n, dates:(group_by(.d)|length), hit:($h*1000|round/10), ask:($pa*1000|round/10), mid:($pm*1000|round/10), gap_ask:(($h - $pa)*1000|round/10), gap_mid:(($h - $pm)*1000|round/10), se_mid:((($res|map(.*.)|add)|sqrt)/$n*1000|round/10), frac_w: (((($h - $pm)/((map(.a - .b)|add/$n)))*100|round)/100)}; map(select(.a != null and .b != null and .b <= .a and .a <= 0.99 and .a >= 0.85)) | map(. + {w: W, wb: wb}) | group_by([.w,.wb]) | map({w: .[0].w, wb: .[0].wb} + stats) | .[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```
Check: test/3-5 n 1,083 hit 89.3 ask 92.2 mid 90.5.

## P3 Mid-anchored gap by sport x market x side (table 3.3)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "train" else "test" end; def stats: (length) as $n | (map(.y)|add/$n) as $h | (map(.m)|add/$n) as $pm | (map(.a)|add/$n) as $pa | (map(.c)|add/$n) as $pc | (group_by(.g) | map((map(.y - .m)|add) - (length*($h - $pm)))) as $res | {n:$n, games:(group_by(.g)|length), hit:($h*1000|round/10), mid:($pm*1000|round/10), gap_mid:(($h - $pm)*1000|round/10), se_g:((($res|map(.*.)|add)|sqrt)/$n*1000|round/10), gap_ask:(($h - $pa)*1000|round/10), gap_model:(($h - $pc)*1000|round/10)}; map(select(.a != null and .b != null and .b <= .a and .a <= 0.99 and .m >= 0.85)) | map(. + {w: W}) | group_by([.sp,.fam,.sd,.w]) | map(select(length >= 80) | {sp: .[0].sp, fam: .[0].fam, sd: .[0].sd, w: .[0].w} + stats) | .[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```
Check: nhl/player_points/no/test n 234 gap_mid +4.2.

## P4 Model-minus-mid disagreement (table 3.4)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "train" else "test" end; def mg: ((.c - .m)*100) as $x | if $x >= 5 then "model_ge5_above" elif $x >= 2 then "model_2to5_above" elif $x > -2 then "agree" elif $x > -5 then "model_2to5_below" else "model_ge5_below" end; def stats: (length) as $n | (map(.y)|add/$n) as $h | (map(.m)|add/$n) as $pm | (map(.c)|add/$n) as $pc | (group_by(.d) | map((map(.y - .m)|add) - (length*($h - $pm)))) as $res | {n:$n, hit:($h*1000|round/10), mid:($pm*1000|round/10), model:($pc*1000|round/10), gap_mid:(($h - $pm)*1000|round/10), se_d:((($res|map(.*.)|add)|sqrt)/$n*1000|round/10), gap_model:(($h - $pc)*1000|round/10)}; map(select(.a != null and .b != null and .b <= .a and .a <= 0.99 and .m >= 0.85 and .c != null)) | map(. + {w: W, mg: mg}) | group_by([.mg,.w]) | map({mg: .[0].mg, w: .[0].w} + stats) | .[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```
Check: model_ge5_above/test n 224 hit 88.4 mid 89.4 model 96.6.

## P5 Per-date drift at mid 90c+ (section 3.5)

```
jq -s -c 'map(select(.a != null and .b != null and .b <= .a and .a <= 0.99 and .m >= 0.90)) | group_by(.sp) | map({sp: .[0].sp, by_date: (group_by(.d) | map((length) as $n | {d: .[0].d, n: $n, gap_mid: (((map(.y)|add) - (map(.m)|add))/$n*1000|round/10), gap_model: (((map(.y)|add) - (map(.c)|add))/$n*1000|round/10)}))}) | .[] | {sp, dates: (.by_date|length), sd_gap_mid: ((.by_date|map(.gap_mid)) as $g | ($g|add/length) as $mu | (($g|map((. - $mu)*(. - $mu))|add)/(($g|length) - 1))|sqrt*10|round/10), mean_gap_mid: (.by_date|map(.gap_mid)|add/length*10|round/10), mean_gap_model: (.by_date|map(.gap_model)|add/length*10|round/10), worst_mid: (.by_date|min_by(.gap_mid)), worst_model: (.by_date|min_by(.gap_model)), dates_model_under_mid: (.by_date|map(select(.gap_model < .gap_mid))|length)}' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```
Note: `sd_gap_mid` and `mean_gap_*` are printed in tenths of a pp scaled by 10 then divided; read them as pp (NBA SD 2.1).

## P6 NCAAB model-90 set, cap and mid screens (table 3.6)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "train" else "test" end; def stats: (length) as $n | (map(.y)|add/$n) as $h | (map(.m)|add/$n) as $pm | (map(.c)|add/$n) as $pc | (map(.a)|add/$n) as $pa | {n:$n, hit:($h*1000|round/10), model:($pc*1000|round/10), ask:($pa*1000|round/10), mid:($pm*1000|round/10), br_model:(map((.c - .y)*(.c - .y))|add/$n*100000|round/100000), br_mid:(map((.m - .y)*(.m - .y))|add/$n*100000|round/100000), br_min:(map(([.c,.a]|min) as $q | ($q - .y)*($q - .y))|add/$n*100000|round/100000)}; map(select(.sp == "ncaab" and .a != null and .b != null and .b <= .a and .a <= 0.99 and .c >= 0.90)) | map(. + {w: W, scr: (if ([.c,.a]|min) >= 0.90 then "kept_min_ge90" else "dropped" end), scr2: (if .m >= 0.90 then "kept_mid_ge90" else "dropped_mid" end)}) | [ (group_by(.w) | map({set: "all_calp90", w: .[0].w} + stats)), (group_by([.w,.scr]) | map({set: .[0].scr, w: .[0].w} + stats)), (group_by([.w,.scr2]) | map({set: .[0].scr2, w: .[0].w} + stats)) ] | flatten | .[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```

## P7 Placed legs by class x ask band x window (table 4.1)

```
jq -s -c 'def bd: if .ask >= 0.96 then "96+" elif .ask >= 0.90 then "90-95" elif .ask >= 0.85 then "85-89" else "lt85" end; def cls: if (.series|test("PROT")) then (if .side == "yes" then "PROT_YES" else "PROT_NO" end) elif (.series|test("TOTAL|SPREAD|GAME")) then ("GAME_" + .side) else ("PROP_" + .side) end; map(select(.date >= "2026-12-01" and .ask != null and .y != null and .ask <= 0.99)) | map(. + {bd: bd, cls: cls, w: (if .date <= "2026-12-21" then "Dec1-21" else "Dec22-26" end)}) | group_by([.cls,.bd,.w]) | map((length) as $n | (map(.y)|add/$n) as $h | (map(.ask)|add/$n) as $pa | (group_by(.date) | map((map(.y - .ask)|add) - (length*($h - $pa)))) as $res | {cls: .[0].cls, bd: .[0].bd, w: .[0].w, n: $n, dates: (map(.date)|unique|length), hit: ($h*1000|round/10), ask: ($pa*1000|round/10), gap: (($h - $pa)*1000|round/10), se_d: ((($res|map(.*.)|add)|sqrt)/$n*1000|round/10), bin_se: ((($pa*(1 - $pa)/$n)|sqrt)*1000|round/10)}) | map(select(.n >= 15)) | .[]' research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl
```
Caveat: the class rule is a series-name regex (`PROT`, `TOTAL|SPREAD|GAME`); "PROP" therefore includes any other series.

## P8 Ticket misses by target rung (table 4.3)

```
jq -s -c 'map(select(.P != null and .f != null and .f > 0)) | map(. + {tb: (if .target >= 1000 then "1000" elif .target >= 500 then "500" elif .target >= 250 then "250" elif .target >= 100 then "100" else "lt100" end), em: (.legs | map(1 - .a) | add)}) | group_by(.tb) | map({tb: .[0].tb, tickets: length, stake: (map(.stake)|add*100|round/100), mean_legs: (map(.n)|add/length*10|round/10), exp_wins_ask: (map(.P)|add*1000|round/1000), wins: (map(select(.won))|length), exp_miss_ask: (map(.em)|add/length*100|round/100), real_miss: (map(.nm)|add/length*100|round/100)})' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```
(The `f` field was not used; its meaning was not confirmed.)

## P9 RFQ posted versus fair multiple (table 4.4)

```
jq -s -c 'map(select(.F != null and .P != null and .P > 0 and .date >= "2026-12-01")) | map(. + {post: (1/.P), fb: (if .F >= 2000 then "2000+" elif .F >= 1000 then "1000-2000" elif .F >= 400 then "400-1000" elif .F >= 100 then "100-400" elif .F >= 25 then "25-100" else "lt25" end)}) | group_by(.fb) | map({fb: .[0].fb, n: length, dates: (map(.date)|unique|length), med_fair: (map(.F)|sort|.[length/2|floor]|round), med_post: (map(.post)|sort|.[length/2|floor]|round), max_post: (map(.post)|max|round), med_add_usd: (map(.P - .A)|sort|.[length/2|floor]*100000|round/100000), med_post_over_fair: (map(.post/.F)|sort|.[length/2|floor]*100|round/100), n_post_ge_900: (map(select(.post >= 900))|length), n_won: (map(select(.won))|length)})' research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl
```

## P10 Rung calculator (table 5.1)

```
jq -c '. as $x | [ {M: 100, post_fair: 0.72}, {M: 250, post_fair: 0.62}, {M: 500, post_fair: 0.51}, {M: 1000, post_fair: 0.33} ][] | (.M / .post_fair) as $F | {posted: .M, fair_needed: ($F|round), exp_miss_at_ask: (($F|log)*100|round/100), by_r: ([0, 0.063, 0.39, 1.0][] as $r | {r: $r, p_win_pct: ((pow($F; (0 - (1 + $r))))*1000000|round/10000), ev_per_usd: ((.M * pow($F; (0 - (1 + $r))))*1000|round/1000)})}' <<< '{}'
```
`p_win_pct` is printed as a percentage times 100 divided by 100 (0.5276 means 0.53%).

## P11 Fixed-set Brier with Dec 26 holdout (table 3.7)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "A_train_Dec3-16" elif .d <= "2026-12-25" then "B_test_Dec17-25" else "C_hold_Dec26" end; def hy: if (.a - .b) <= 0.0201 then .a elif (.a - .b) <= 0.0701 then .m else (.a - 0.37*(.a - .b)) end; def sq(p): (p - .y)*(p - .y); map(select(.a != null and .b != null and .b <= .a and .a <= 0.99 and .a >= 0.85 and .c != null)) | map(. + {w: W, ba: sq(.a), bm: sq(.m), bh: sq(hy), bc: sq(.c), bn: sq([.c,.m]|min)}) | group_by(.w) | map((length) as $n | (group_by(.d) | map({k: length, s: (map(.bm - .ba)|add)})) as $D | ((map(.bm - .ba)|add)/$n) as $mu | {w: .[0].w, n: $n, dates: ($D|length), hit: ((map(.y)|add)/$n*1000|round/10), brier_ask: ((map(.ba)|add)/$n*100000|round/100000), brier_mid: ((map(.bm)|add)/$n*100000|round/100000), brier_hyb: ((map(.bh)|add)/$n*100000|round/100000), brier_model: ((map(.bc)|add)/$n*100000|round/100000), brier_min_model_mid: ((map(.bn)|add)/$n*100000|round/100000), mid_minus_ask: ($mu*100000|round/100000), se_d: ((($D|map((.s - .k*$mu)*(.s - .k*$mu))|add)|sqrt)/$n*100000|round/100000)}) | .[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```

## P12 Dabble no-vig calibration and 16-leg replay (section 6)

```
jq -s -c 'map(select(.p_anchor != null and .y != null)) as $L | {bands: ($L | map(. + {bd: (if .p_anchor >= 0.90 then "90+" elif .p_anchor >= 0.80 then "80-90" elif .p_anchor >= 0.70 then "70-80" else "lt70" end), w: (if .slate <= "2026-12-05" then "early" else "late" end)}) | group_by([.bd,.w]) | map((length) as $n | {bd: .[0].bd, w: .[0].w, n: $n, slates: (map(.slate)|unique|length), hit: ((map(.y)|add)/$n*1000|round/10), novig: ((map(.p_anchor)|add)/$n*1000|round/10), model: ((map(.p_model // empty)|add // 0)/$n*1000|round/10)})), slips: ($L | group_by(.slate) | map(select(length >= 16)) | map(. as $s | {slate: .[0].slate, n: length, nv: ($s | sort_by([(0 - .p_anchor), .leg]) | .[0:16] | {hits: (map(.y)|add), exp: ((map(.p_anchor)|add)*100|round/100)}), md: ($s | map(select(.p_model != null)) | sort_by([(0 - .p_model), .leg]) | .[0:16] | {k: length, hits: (map(.y)|add // 0), exp_model: (((map(.p_model)|add) // 0)*100|round/100)}), mn: ($s | map(select(.p_model != null)) | sort_by([(0 - ([.p_model,.p_anchor]|min)), .leg]) | .[0:16] | {hits: (map(.y)|add // 0)})})) } | {bands, slips, tot: (.slips | {slates: length, nv_hits: (map(.nv.hits)|add), nv_exp: (map(.nv.exp)|add), md_full: (map(select(.md.k == 16))|length), md_hits: (map(select(.md.k == 16)|.md.hits)|add), md_exp_model: (map(select(.md.k == 16)|.md.exp_model)|add), nv_hits_same: (map(select(.md.k == 16)|.nv.hits)|add), mn_hits: (map(select(.md.k == 16)|.mn.hits)|add), nv_16of16: (map(select(.nv.hits == 16))|length), nv_ge14: (map(select(.nv.hits >= 14))|length)})}' research/claude_architect/reports/CLA-274_scripts/dabble_gap_legs_graded.jsonl
```
Trap: early-slate `p_model` values sit near 0.35 for legs with no-vig 0.70–0.90, so on those slates the stored model value is probably for the other side. Do not read the early `model` column as a calibration result.
