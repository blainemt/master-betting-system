# CLA-718 scripts: programs and outputs

Every number in the CLA-718 report comes from the inline `jq` programs below. Each was run as a single line with absolute paths. `R` stands for `/workspace/master-betting/research/claude_architect/reports`; type it out in full when pasting, because the runner refuses shell variables. `python3` was not used, so `cla718_leg_rules.py` is a port that **has never been executed**. I opened no SQLite database, `-wal`/`-shm` file or parquet file. Every graded leg is dated 2026-12-26 or earlier, and ticker date tokens are filtered below `26DEC27`.

## Inputs (reused, not rebuilt)

| File | From | Use |
|---|---|---|
| `R/CLA-689_scripts/n689.jsonl` | CLA-689 | 15,312 NBA tracker legs (Dec 3–26): first/last quotes, news counts, 4 h coverage bit, outcome |
| `R/CLA-675_scripts/paths.jsonl` | CLA-675 | Full pre-tip quote path per tracker leg (`q` = [t, ask, bid, cal_p, inj, proj_min, model_t]) |
| `R/CLA-645_scripts/e645.jsonl` | CLA-645 | All tracker legs, all three tracker sports, first/last quotes, outcome |
| `R/CLA-638_scripts/placed_drift.jsonl` | CLA-638 | 2,614 placed Kalshi ticket-legs with mid at fill |

## Outputs

| File | Rows | What |
|---|---:|---|
| `x718.jsonl` | 15,312 | n689 legs joined to their quote paths: rise index, rise lead, width at and before the rise, held flag, peak, trough, `m3h` |
| `placed718.jsonl` | 1,764 | Placed NBA ticket-legs (ticker tokens ≤ 26DEC26) with first tracker mid `m0`, fill mid `mp`, `dc` in cents, `lead_fill` minutes |
| `p3_against_float_correct.json` | — | S653 AGAINST cells recomputed with integer-cent drift |
| `p4_upsteam_path_features.json` | — | True-2c up-steam legs at 90c+: held, widening (Sora's pre-registered test), width at place, jump, rise lead, side, market, ≥2.5c and exact 2c |
| `p5_same_game_clustering.json` | — | Same-game pair joint misses by steam class |
| `p5b_same_player_pairs.json` | — | Same-player pairs at 90c+ flat: by same/different market and side |
| `p6_shadow_brier_by_date.json` | — | Per-date Brier of `min(m0, m1)` against `m1` on true-2c risers |
| `p8_dabble16_sim.json` | — | Per-date NBA 16-leg slip simulation, three policies × two bands |
| `p9_cross_sport_float_correct.json` | — | NBA / NHL / NCAAB up-steam cells, bugged and corrected thresholds |
| `p10_walkforward_upsteam.json` | — | Expanding-window offset and `min` arms for ≥2c and ≥2.5c risers |
| `p11_ticket_lint_placed.json` | — | Ticket lint over 131 placed NBA tickets |
| `shadow_cla718_dec03_26.jsonl` | 15,312 | Executed rule stage, schema `cla718.leg_rules.v1` |
| `multiple_testing_ledger.jsonl` | 12 | Cells per pass |
| `cla718_leg_rules.py` | — | Unexecuted stdlib port of the leg stage and ticket lint |

## Shared helpers (used in P2–P4, P9)

```
def cse(f): (map(f)|add/length) as $mu | (group_by(.g) | map((map(f)|add) - (length*$mu))) as $s | ($s|length) as $G | (if $G > 1 then ((($s|map(.*.)|add) * $G/($G-1)) | sqrt) / (.|length) else null end); def r1: . * 1000 | round / 10; def cell: if length == 0 then {n:0} else {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r1), pm:(map(.m1)|add/length|r1), r:(map(.y-.m1)|add/length|r1), se:((cse(.y-.m1) // 0)|r1)} end;
```

Screen set (CLA-653/689, unchanged): `(.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .m0 >= 0.85 and .a0 <= 0.99 and .cov4h > 0`. The S689-1 subsets use `.m0 >= 0.90`. `dc = (((.m1-.m0)*1000|round)/10)` is the drift in cents, which is exact on half-cent mids.

## P1 join (`x718.jsonl`)

```
cat R/CLA-675_scripts/paths.jsonl R/CLA-689_scripts/n689.jsonl | jq -n -c 'reduce inputs as $r ({P:{}, L:[]}; if ($r|has("q")) then (if $r.s == "nba" then .P[$r.l] = {q:$r.q, tip:$r.tip, tm:$r.tm, pl:$r.pl} else . end) else .L += [$r] end) | .P as $P | .L[] | . as $x | ($P[$x.l]) as $p | select($p != null) | ($p.q | map({t:.[0], a:.[1], b:.[2], m:((.[1]+.[2])/2), w:(.[1]-.[2])})) as $Q | ($Q|length) as $k | ([range(0;$k)] | map(select($Q[.].m >= $x.m0 + 0.0199)) | first) as $ri | {l, d, g, mk, sd, y, a0, b0, a1, b1, m0, m1, cov4h, nws, nw, nwsL, nwL, pt, lead1, tip:$p.tip, tm:$p.tm, pl:$p.pl, k:$k, pm0:$Q[0].m, pm1:$Q[$k-1].m, peak:($Q|map(.m)|max), trough:($Q|map(.m)|min), wmax:($Q|map(.w)|max), ri:$ri, rise_lead:(if $ri == null then null else (($p.tip - $Q[$ri].t)/60|round) end), rise_w:(if $ri == null then null else $Q[$ri].w end), rise_wprev:(if $ri == null or $ri == 0 then null else $Q[$ri-1].w end), rise_jump:(if $ri == null or $ri == 0 then null else ($Q[$ri].m - $Q[$ri-1].m) end), held:(if $ri == null then null else ($Q[$ri:] | map(.m >= $x.m0 + 0.0149) | all) end), nq_after:(if $ri == null then null else ($k - $ri) end), m3h:([$Q[] | select(.t <= $p.tip - 10800) | .m] | last)}' > R/CLA-718_scripts/x718.jsonl
```

Check: 15,312 rows; the first and last path mids equal n689 `m0`/`m1` on every screened leg (`pm0_mismatch` 0).

## P2 float-threshold check (printed, not saved)

```
jq -s -c '<helpers> map(select(<screen set with m0 >= 0.90>) | . + {w:(if .d <= "2026-12-21" then "IS" else "OOS" end), dc:(((.m1-.m0)*1000|round)/10)}) | {float_bug_with:(map(select((.m1-.m0) >= 0.02))|cell), true_2c_with:(map(select(.dc >= 2))|cell), exact_2c_only:(map(select(.dc == 2))|cell), exact2_dropped_by_bug:(map(select(.dc >= 2 and ((.m1-.m0) >= 0.02 | not)))|cell), by_w_true:[group_by(.w)[] | {w:.[0].w, with:(map(select(.dc >= 2))|cell), flat:(map(select(.dc > -2 and 2 > .dc))|cell)}], by_dc:[map(select(.dc >= 1)) | group_by(if .dc >= 4 then 4 else .dc end)[] | {dc:.[0].dc} + cell]}' R/CLA-718_scripts/x718.jsonl
```

Output: float_bug_with n 114, r −5.6 (SE 3.1), which reproduces CLA-689 exactly; true_2c_with n 145, r −3.3 (2.5); exact2_dropped_by_bug n 31, hit 100%.

## P3 AGAINST cells, float-correct (`p3_…`)

Same helpers and the m0 ≥ 0.85 screen set, `map(select(.dc <= -2))`, grouped by `[w, nc]`, `[w, ncL]` and `[w, (.m1 >= 0.90), nc]`, with `nc`/`ncL` as in CLA-689 README.

## P4 path features (`p4_…`)

Screen set with m0 ≥ 0.90, `select(.dc >= 2)`, then cells grouped by `held`; widening (`rise_w` against `rise_wprev`, ±0.001); `w1c = round((a1-b1)*100)`; jump (`rise_jump >= 0.0199` = single step); rise lead bucket (6 h+, 3–6 h, 1–3 h, 0–1 h); `peak > m1 + 0.009`; side; market; `dc >= 2.5`; `dc == 2`.

## P5 same-game clustering (`p5_…`)

```
jq -s -c 'def r1: . * 1000 | round / 10; map(select(<screen set m0 >= 0.90>) | . + {dc:(((.m1-.m0)*1000|round)/10)} | . + {cls:(if .dc >= 2 then "with" elif .dc > -2 then "flat" else "against" end)}) | [group_by(.cls)[] | .[0].cls as $c | (group_by(.g) | map(select(length >= 2))) as $G | ($G | map(. as $L | [range(0; $L|length) as $i | range($i+1; $L|length) as $j | {mi:(1-$L[$i].y), mj:(1-$L[$j].y), pi:(1-$L[$i].m1), pj:(1-$L[$j].m1), samepl:($L[$i].pl == $L[$j].pl), sameteam:($L[$i].pt == $L[$j].pt)}]) | add // []) as $P | {cls:$c, legs:length, games:(group_by(.g)|length), legs_per_game:(length/(group_by(.g)|length)*100|round/100), max_per_game:(group_by(.g)|map(length)|max), pairs:($P|length), both_miss:($P|map(.mi*.mj)|add), exp_both_miss:($P|map(.pi*.pj)|add|.*100|round/100), pairs_samepl:($P|map(select(.samepl))|length), both_miss_samepl:($P|map(select(.samepl))|map(.mi*.mj)|add), exp_samepl:($P|map(select(.samepl))|map(.pi*.pj)|add|.*100|round/100), both_miss_diffpl:($P|map(select(.samepl|not))|map(.mi*.mj)|add), exp_diffpl:($P|map(select(.samepl|not))|map(.pi*.pj)|add|.*100|round/100), games_with_miss:(group_by(.g)|map(select(map(.y)|min == 0))|length), misses:(map(1-.y)|add), miss_conc_top3:(group_by(.g)|map(map(1-.y)|add)|sort|reverse|.[0:3])}]' R/CLA-718_scripts/x718.jsonl > R/CLA-718_scripts/p5_same_game_clustering.json
```

`exp_*` is the joint miss count expected under independence at the placement mids.

## P5b same-player pairs (`p5b_…`)

Screen set m0 ≥ 0.85 (pairs restricted to both legs m0 ≥ 0.90 and |dc| < 2), pairs within game with equal `pl`, grouped by `[same_mk, same_side]`: pairs, both_miss, exp_indep, P(miss j | miss i), base miss. Also `share_with_of_90` (0.055) and `share_ge25_of_90` (0.022) over 2,641 legs.

## P6 per-date Brier, min(m0, m1) (`p6_…`)

Screen set m0 ≥ 0.90, `dc >= 2`, grouped by date: Σ(m1−y)², Σ(min(m0,m1)−y)², better/worse days at ±1e-7.

## P7 placed legs (`placed718.jsonl`)

```
cat R/CLA-645_scripts/e645.jsonl R/CLA-638_scripts/placed_drift.jsonl | jq -n -c 'reduce inputs as $r ({E:{}, P:[]}; if ($r|has("ticket")) then .P += [$r] elif $r.s == "nba" then .E[$r.l] = {t0:$r.t0, a0:$r.a0, b0:$r.b0, tip:$r.tip} else . end) | .E as $E | .P[] | select(.se | test("^KXNBA")) | (.l|split(":")[0]|split("-")[1][0:7]) as $tok | select("26DEC27" > $tok) | ($E[.l]) as $e | select($e != null) | ((.ts[0:19]+"Z")|fromdateiso8601) as $tf | (($e.a0+$e.b0)/2) as $m0 | {l, d, ticket, sd, y, qc, se, tok:$tok, a, mp:.mid_place, m0:$m0, a0:$e.a0, ok0:((($e.a0-$e.b0) <= 0.0501) and $e.b0 >= 0.30), pre:($tf >= $e.t0), lead_fill:((($e.tip - $tf)/60)|round), dc:(((.mid_place - $m0)*1000|round)/10)}' > R/CLA-718_scripts/placed718.jsonl
```

Both clocks are PT clock strings parsed as Z, so they are comparable. Summaries: classes on `qc == "TIGHT" and ok0 and pre` (printed); the pregame version adds `lead_fill > 0`: 1,108 legs, 95 tickets, 9 flagged legs on 5 tickets, 9/9 hit.

## P8 Dabble-16 simulation (`p8_…`)

```
jq -s -c 'map(select((.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .a1 <= 0.99 and .m1 >= 0.90) | . + {dc:(((.m1-.m0)*1000|round)/10)} | . + {f2:(.m0 >= 0.90 and .dc >= 2), f25:(.m0 >= 0.90 and .dc >= 2.5)}) | group_by(.d) | map(. as $D | [["A_all", "none"], ["B_drop_f2", "f2"], ["C_drop_f25", "f25"]][] as $pol | [[0.90, 0.99], [0.90, 0.95]][] as $band | ($D | map(select(.m1 >= $band[0] and $band[1] >= .m1)) | map(select(if $pol[1] == "f2" then (.f2|not) elif $pol[1] == "f25" then (.f25|not) else true end)) | sort_by(0 - .m1, .l) | reduce .[] as $x ({S:[], P:{}, G:{}}; if (.S|length) >= 16 or (.P[$x.pl] != null) or ((.G[$x.g] // 0) >= 3) then . else .S += [$x] | .P[$x.pl] = 1 | .G[$x.g] = ((.G[$x.g] // 0) + 1) end) | .S) as $S | {d:$D[0].d, pol:$pol[0], band:($band|map(tostring)|join("-")), n:($S|length), hits:($S|map(.y)|add), em:($S|map(.m1)|add), nf2:($S|map(select(.f2))|length), win:(($S|length) == 16 and ($S|map(.y)|min) == 1)}) | map(select(.n == 16)) | group_by([.band, .pol]) | map({band:.[0].band, pol:.[0].pol, slips:length, hits:(map(.hits)|add/length*100|round/100), exp:(map(.em)|add/length*100|round/100), wins:(map(select(.win))|length), flagged_per_slip:(map(.nf2)|add/length*100|round/100)})' R/CLA-718_scripts/x718.jsonl > R/CLA-718_scripts/p8_dabble16_sim.json
```

(The saved run also carried an unused `def pick` and a `dates` field deleted at the end; both are inert.)

## P9 cross-sport (`p9_…`)

e645, all sports, clean books at both quotes, `a0 <= 0.99`, `t1 < tip`, `m0 >= 0.90`; per sport × window: `dc >= 2` (true), `(m1-m0) >= 0.02` (bugged), `dc >= 2.5`, flat.

## P10 walk-forward (`p10_…`)

```
jq -s -c 'def b5: . * 100000 | round / 100000; def cl: [([.,0.995]|min),0.005]|max; map(select(<screen set m0 >= 0.90>) | . + {dc:(((.m1-.m0)*1000|round)/10)}) | . as $A | ($A|map(.d)|unique|sort) as $D | [["f2", 2], ["f25", 2.5]][] as $c | [100, 0][] as $k | [$D[] as $t | select($t >= "2026-12-10") | ($A|map(select(.d < $t and .dc >= $c[1]))) as $tr | (if ($tr|length) > 0 then (($tr|map(.y-.m1)|add/length) * (($tr|length)/(($tr|length)+$k))) else 0 end) as $off | ($A|map(select(.d == $t and .dc >= $c[1]))) as $te | select(($te|length) > 0) | {d:$t, n:($te|length), off:$off, bm:($te|map((.m1-.y)*(.m1-.y))|add), bo:($te|map(((.m1+$off)|cl) - .y | .*.)|add), bs:($te|map(((if .m0 < .m1 then .m0 else .m1 end) - .y) | .*.)|add)}] as $R | {cell:$c[0], k:$k, dates:($R|length), n:($R|map(.n)|add), brier_mid:…, brier_offset:…, brier_min:…, off_better_days, off_worse_days, min_better_days, min_worse_days, off_on_dec22, oos:{…}}' R/CLA-718_scripts/x718.jsonl > R/CLA-718_scripts/p10_walkforward_upsteam.json
```

## P11 ticket lint over placed tickets (`p11_…`)

```
jq -s -c 'map(. + {ent:(.l|split(":")[0]|split("-")[2]), gm:(.l|split(":")[0]|split("-")[1])}) | group_by(.ticket) | map(. as $T | {ticket:.[0].ticket, n:length, won:(map(.y)|min == 1), f2:(map(select(.qc == "TIGHT" and .ok0 and .pre and .lead_fill > 0 and .m0 >= 0.90 and .dc >= 2))|length), same_side_pairs:([range(0;$T|length) as $i | range($i+1;$T|length) as $j | select($T[$i].ent == $T[$j].ent and $T[$i].sd == $T[$j].sd)]|length), opp_side_pairs:([range(0;$T|length) as $i | range($i+1;$T|length) as $j | select($T[$i].ent == $T[$j].ent and $T[$i].sd != $T[$j].sd)]|length), max_per_game:(group_by(.gm)|map(length)|max)}) | {tickets:length, won:…, with_same_side_pair:…, with_opp_side_pair:…, over3_per_game:…, with_f2:…}' R/CLA-718_scripts/placed718.jsonl > R/CLA-718_scripts/p11_ticket_lint_placed.json
```

## Rule stage (`shadow_cla718_dec03_26.jsonl`), executed

```
jq -c 'def hc(x): (x * 200 | round); (.l|split(":")[0]) as $tk | ($tk|split("-")[0]) as $se | ((.a0-.b0) <= 0.0501 and .b0 >= 0.30) as $ok0 | ((.a1-.b1) <= 0.0501 and .b1 >= 0.30) as $ok1 | (hc(.m1) - hc(.m0)) as $dh | ($se|endswith("PROT")) as $prot | ([ (if ($ok1|not) then "R_BOOK_NOT_TIGHT" else empty end), (if .m1 < 0.90 then "R1_FLOOR_FAIL_AT_PLACE" else empty end), (if $prot and .sd == "yes" and .a1 < 0.96 then "R5_PROT_UNDER_96" else empty end), (if $ok0 and $ok1 and .m0 >= 0.90 and $dh >= 4 then "S689_1_UPSTEAM90" else empty end), (if $ok0 and $ok1 and .m0 >= 0.90 and $dh >= 5 then "S718_1_UPSTEAM90_GE25" else empty end), (if $ok0 and $ok1 and $dh <= -4 and .m1 < 0.90 then "F_BELOW_90_AFTER_DRIFT" else empty end) ]) as $F | {schema:"cla718.leg_rules.v1", leg:.l, series:$se, sport:"nba", date:.d, game:.g, entity:($tk|split("-")[2]), side:.sd, is_prot_yes:($prot and .sd == "yes"), mid_screen:.m0, mid_place:.m1, drift_halfcents:$dh, steam:(if $dh >= 4 then "with" elif $dh <= -4 then "against" else "flat" end), floor:0.90, eligible:((($F - ["S689_1_UPSTEAM90","S718_1_UPSTEAM90_GE25"]) | length) == 0), flags:$F, p_leg:.m1, p_shadow:(if ($F|index("S689_1_UPSTEAM90")) != null then ([.m0,.m1]|min) else .m1 end), action:"log_only", shadow_stake_usd:0.0, y:.y}' R/CLA-718_scripts/x718.jsonl > R/CLA-718_scripts/shadow_cla718_dec03_26.jsonl
```

Summary check: S689_1 163 legs, hit 90.8 vs p_leg 94.3 (the same 163-leg count as CLA-693's F2); S718_1 65 legs, 83.1 vs 94.6; eligible 3,675 legs, 93.3 vs 93.2. The series carries no `*PROT` rows, because the tracker logs standard series only, so R5 never fires here.

`drift_halfcents` is an integer: `round(m*200)` on each mid, then the difference. Thresholds are 4 (2c) and 5 (2.5c). That is the fix for the float defect.

## Ladder arithmetic (calculator)

```
jq -c '[100, 250, 500, 1000][] as $M | [0.92, 0.94][] as $p | (($M|log) / ((1/$p)|log)) as $n | {M:$M, pbar:$p, legs:($n|ceil), exp_f2:($n*0.055*100|round/100), exp_f25:($n*0.022*100|round/100), p_any_f25:((1 - pow(0.978; $n))*1000|round/10), factor_f2:(pow(1 - 0.033/0.943; $n*0.055)*1000|round/1000), factor_f25:(pow(1 - 0.116/0.946; $n*0.022)*1000|round/1000), exp_f2_placed:($n*0.021*100|round/100)}' <<< '{}'
```
