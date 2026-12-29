# CLA-645 scripts (inline jq; python3 refused in this runner)

Report: `../cla-645_live_and_sharp_market_integration_gap_context_from_masterfin.md`. Research only. No SQLite opened, no RFQ, no order, no Dec 27+ result read: outcomes come only from `CLA-637_scripts/legs637.jsonl`, which ends on Dec 26.

`R` = `/workspace/master-betting/research/claude_architect/reports` and `S` = `R/CLA-645_scripts`. Type both out in full when pasting, because the runner refuses shell variables. Every program is a single line.

## Files

| File | Rows | What |
|---|---:|---|
| `e645_raw.jsonl` | 34,356 | One row per tracker leg. Fields: `l`, `s`, `mk`, `g`, `tip`, `n` quotes, `t0/a0/b0/c0/mp0/mg0` (first pre-tip quote: time, ask, bid, cal_p, model_p, model snapshot time), the same with suffix 1 for the last pre-tip quote, `nmg` distinct snapshots, `mv1`, `cmax`, `cmin`. Includes Dec 27+ legs **without outcomes** |
| `e645.jsonl` | 32,356 | Plus `y` (leg hit) and `d` (local date). Dec 3–26 only |
| `shadow_gate645_dec03_26.jsonl` | 32,356 | Gate replay, schema `cla645.gate_leg.v1` |
| `p1 … p9 *.json` | — | Result tables cited in the report |

Times: `logged_at` and `tip` are local −08:00 strings parsed as Z. `model_generated` is UTC and is shifted by −28,800 s, so all three share one clock.

## Programs

**P0 extract** (background, about 1 minute)
```
jq -c 'select(.ask != null and .bid != null and .tip != null and .logged_at != null) | ((.logged_at[0:19]+"Z")|fromdateiso8601) as $t | ((.tip[0:19]+"Z")|fromdateiso8601) as $tip | select($t < $tip) | {l:.leg, s:.sport, mk:.market, g:.game_id, tip:$tip, t:$t, a:.ask, b:.bid, c:.cal_p, mp:.model_p, mg:(if .model_generated == null then null else (((.model_generated[0:19]+"Z")|fromdateiso8601) - 28800) end), mv:.model_version}' /workspace/master-betting/research/forward_tracker/log.jsonl | jq -s -c 'group_by(.l) | map(sort_by(.t) | (first) as $f | (last) as $z | {l:$f.l, s:$f.s, mk:$f.mk, g:$f.g, tip:$f.tip, n:length, t0:$f.t, a0:$f.a, b0:$f.b, c0:$f.c, mp0:$f.mp, mg0:$f.mg, t1:$z.t, a1:$z.a, b1:$z.b, c1:$z.c, mp1:$z.mp, mg1:$z.mg, nmg:(map(.mg)|unique|length), mv1:$z.mv, cmax:(map(.c)|max), cmin:(map(.c)|min)}) | .[]' > S/e645_raw.jsonl
```

**P0b outcome join**
```
cat R/CLA-637_scripts/legs637.jsonl S/e645_raw.jsonl | jq -n -c 'reduce inputs as $r ({Y:{}, L:[]}; if ($r|has("y")) then .Y[$r.l] = $r.y else .L += [$r] end) | .Y as $Y | .L[] | select($Y[.l] != null) | . + {y:$Y[.l], d:((.tip - 0)|todate|.[0:10])}' > S/e645.jsonl
```
Check: 32,356 rows; NBA 15,312, NCAAB 14,615, NHL 2,429; 22 dates; median last-quote model age 27.65 min.

**P1 last-quote 90c+ by drift** (`p1_last90_by_drift.json`)
```
jq -s -c 'map(select(.a1>=0.90 and .a1<=0.99 and (.a1-.b1)<=0.0501 and .b1>=0.30) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | . + {dr:(.m1-.m0)} | . + {db:(if .dr <= -0.02 then "against" elif .dr >= 0.02 then "with" else "flat" end)}) | (group_by([.s,.db]) + group_by(.db)) | map((map(.y - .m1)|add/length) as $r | {s:(if (map(.s)|unique|length)==1 then .[0].s else "all" end), db:.[0].db, n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length*1000|round/1000), m1:(map(.m1)|add/length*1000|round/1000), a1:(map(.a1)|add/length*1000|round/1000), m0:(map(.m0)|add/length*1000|round/1000), r_m1:($r*1000|round/1000), r_a1:(map(.y-.a1)|add/length*1000|round/1000), r_m0:(map(.y-.m0)|add/length*1000|round/1000), se:((group_by(.g)|map(map(.y-.m1-$r)|add|.*.)|add|sqrt)/length*1000|round/1000)})' S/e645.jsonl
```
Check: all/against n 451, r_m1 +0.010, SE 0.014.

**P1b** is P1 with the selection on `a0/b0` (first quote) and the SE taken about `m0`. Check: all/against n 359, hit 0.877, r_a0 −0.054.

**P2 cap screens** (`p2_cap_screens.json`): legs with `c1 >= 0.90`, grouped by sport × window (training ≤ Dec 16). Screens: all; `a1>=0.90`; `min(c1,a1)>=0.90`; `min(c0,a0)>=0.90`; both. Output: n, keep share, hit, mean c1/m1/a1, and Brier of c1, m1, `min(c1,a1)` and a1. Check: NCAAB te all n 2,064, hit 0.915; cap_last keep 0.82, hit 0.936; cap_first keep 0.90, hit 0.927.

**P2b transitions** (`p2b_cap_transitions.json`): NCAAB `c1>=0.90`, classed by pass at first (`min(c0,a0)>=0.90`) × pass at last. Check: te pass_first_fail_last n 177, hit 0.836; tr n 382, hit 0.801.

**P3a** (`p3a_model_predicts_drift.json`): clean at both quotes; x0 = c0 − m0; OLS slope of (m1 − m0) on x0, per sport. Check: NBA slope 0.114, corr 0.057.

**P3b walk-forward blend** (`p3b_wf_blend.json`)
```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; map(select((.a1-.b1)<=0.0501 and .b1>=0.30) | . + {m1:((.a1+.b1)/2)} | . + {x:(.c1-.m1), e:(.y-.m1)}) | group_by(.s) | map(. as $S | ($S|map(.d)|unique|map(select(. >= "2026-12-10"))) as $D | [ $D[] as $d | ($S|map(select(.d < $d))) as $tr | ($S|map(select(.d == $d))) as $te | ($tr|length) as $n | ($tr|map(.x)|add/$n) as $mx | ($tr|map(.e)|add/$n) as $me | (($tr|map((.x-$mx)*(.e-$me))|add)/($tr|map((.x-$mx)*(.x-$mx))|add)) as $w | ($me - $w*$mx) as $al | (($tr|map(.x*.e)|add)/($tr|map(.x*.x)|add)) as $w0 | {d:$d, w:$w, al:$al, w0:$w0, nte:($te|length), bm:($te|map((.m1-.y)*(.m1-.y))|add), bb:($te|map(((.m1+$al+$w*.x)|clip) as $p | ($p-.y)*($p-.y))|add), bb0:($te|map(((.m1+$w0*.x)|clip) as $p | ($p-.y)*($p-.y))|add), bc:($te|map((.c1-.y)*(.c1-.y))|add)} ] as $R | ($R|map(.nte)|add) as $N | {s:$S[0].s, ntest:$N, brier_mid:(($R|map(.bm)|add)/$N), brier_blend:(($R|map(.bb)|add)/$N), brier_blend_noint:(($R|map(.bb0)|add)/$N), brier_model:(($R|map(.bc)|add)/$N)})' S/e645.jsonl
```
Check: NCAAB mid 0.11800, blend 0.11807, model 0.12842.

**P4 model age** (`p4_model_age.json`): clean last book; age = (t1 − mg1)/60 in four buckets (≤30, 30–120, 120–720, >720 min) × `c1 >= 0.90` or not × sport. Output: hit, c1, m1, y − c1 with game-clustered SE, y − m1. Check: NCAAB c90 ≤30 min n 3,413, r_c1 −0.025.

**P5 RFQ markup** (`p5_rfq_live_markup.json`): join `CLA-181_scripts/fills_sp.jsonl` (sport count, keyed on `S2026…-SUFFIX`) to `CLA-641_scripts/fills_rows.jsonl` (key = parts 2 and 3 of the `mve` split on `-`). y = ln r, x = ln post. OLS on fills dated ≤ Dec 16, then residual means by in-play share > 0 (only where `known >= 0.8·n`) and by sport count. Check: a −0.541, b 0.203; te live +0.303 (21); te 1-sport −0.241 (15).

**P6 / P6b sixteen** (`p6_*.json`): per date, clean book at the chosen quote, mid band [0.80, 0.97] (P6) or [0.80, 0.90] (P6b), best leg per game, top 16 by mid; hits vs Σ mid at the first and at the last quote.

**P7 gate stage** (the prototype; writes the shadow file)
```
jq -c '((.a0+.b0)/2) as $m0 | ((.a1+.b1)/2) as $m1 | ((.a0-.b0)<=0.0501 and .b0>=0.30) as $ok0 | ((.a1-.b1)<=0.0501 and .b1>=0.30) as $ok1 | (if .s=="ncaab" then ([.c0,.a0]|min) else $m0 end) as $q0 | (if .s=="ncaab" then ([.c1,.a1]|min) else $m1 end) as $q1 | ($ok0 and $q0 >= 0.90) as $p0 | ($ok1 and $q1 >= 0.90) as $p1 | (if ($p0 and $p1) then "KEEP" elif ($p0 and ($ok1|not)) then "DROP_BOOK" elif $p0 then "DROP_REQUOTE" elif $p1 then "ADD_LATE" else "NONE" end) as $act | {schema:"cla645.gate_leg.v1", leg:.l, sport:.s, market:.mk, game:.g, date:.d, tip_ts:.tip, t_screen:.t0, t_place:.t1, lead_min_place:((.tip-.t1)/60|round), live:(.t1 >= .tip), ask_screen:.a0, bid_screen:.b0, ask_place:.a1, bid_place:.b1, width_place:((.a1-.b1)*100|round/100), one_sided:(.b1 < 0.30), mid_screen:$m0, mid_place:$m1, drift:(($m1-$m0)*1000|round/1000), steam_flag:(if ($m1-$m0) <= -0.02 then "AGAINST" elif ($m1-$m0) >= 0.02 then "WITH" else "FLAT" end), cal_p_place:.c1, model_age_min:((.t1-.mg1)/60|round), model_minus_mid:((.c1-$m1)*1000|round/1000), qual_screen:$q0, qual_place:$q1, floor:0.90, p_leg:$m1, action:$act, y:.y}' S/e645.jsonl > S/shadow_gate645_dec03_26.jsonl
```
Trap: `(.a0+.b0)/2 as $m0 | …` without the outer parentheses parses as `(.a0+.b0) / (2 as $m0 | …)` and fails on every row. Also, `--argjson` is refused by the runner, so the floor is a literal.

**P7 summary** (`p7_gate_actions.json`): group by window × sport × action; n, hit, `p_leg`, screen and place ask. **P7b** (`p7b_drop_by_steam.json`): KEEP and DROP_REQUOTE by `steam_flag` × window, with the residual against the screen ask. Check: DROP_REQUOTE AGAINST te n 47, hit 0.894.

**P8 up-steam walk-forward** (`p8_upsteam_wf.json`): shadow rows with a clean 90–99c screen, clean place book and `steam_flag == "WITH"`; for each date ≥ Dec 10, offset = mean(y − `p_leg`) on earlier dates; Brier of `p_leg` vs `clip(p_leg + off)`. Check: ntest 204, both Brier 0.0855.

**P9** (`p9_first90_class_steam.json`): same selection as P8 but all steam flags, grouped by class (`prop_`/`game_` + side) × steam flag.
