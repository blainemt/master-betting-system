# CLA-668 scripts: linked blogs / Substack / papers x live and sharp-market integration

Report: `../cla-668_live_and_sharp_market_integration_linked_blogs_substack_pape.md`. Research only. No SQLite file opened, no RFQ, no order, no daemon touched, no Dec 27+ result read. Outcomes come only from `CLA-645_scripts/e645.jsonl` (Dec 3-26, built from `CLA-637_scripts/legs637.jsonl`) and `CLA-638_scripts/placed_drift.jsonl` (Dec 3-26 placed legs).

`python3 -c` needed approval in this runner, so every number below came from inline single-line jq. `cla668_linked_live_gate.py` is a port of the T8 stage and the CLV audit; it was **not executed** here.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-668_scripts`. Type both in full when pasting; the runner refuses shell variables.

## Inputs reused (no new extraction)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tracker legs: first pre-tip quote (t0, a0, b0, c0, mp0) and last pre-tip quote (t1, a1, b1, c1, mp1), tip, outcome y, date d |
| `R/CLA-653_scripts/n653.jsonl` | 15,312 | NBA legs with ESPN Out-news counts between quotes (`nw`, `nws`), before the first quote (`npre`), and minutes from the latest same-team Out event to the last quote (`age_news_s`) |
| `R/CLA-638_scripts/placed_drift.jsonl` | 2,614 | Unique placed legs: fill ask `a`, last pre-tip tracker mid `mid_last`, placement lead `lead_place_min` |

## Outputs

| File | What |
|---|---|
| `t0` (printed only) | Tracker cadence by sport: median gap between quotes NBA 115 min, NCAAB 137, NHL 91; 10th percentile 60-84 min |
| `t1_clv_bins.json` | CLV = last pre-tip mid minus screen ask, five bins, all / by half / by sport |
| `t2_clv_slope_stability.json` | Slope of (y - screen ask) and (y - last mid) on CLV, game-clustered SE, variance ratio, day-level correlation |
| `t3_alert_x_news.json` | NBA cal_p gap x news state (cal_p is ask-anchored: only 90 of 5,568 legs had a gap of 2 pp or more) |
| `t4_rawmodel_alert_x_news.json` | Raw model gap (mp1 - last mid) x sport, and x news state for NBA |
| `t5_placed_clv.json` | Placed-leg CLV by phase, placement lead, CLV bin, series |
| `t6_wf_brier_and_class.json` | Walk-forward Brier (screen ask, screen mid, last mid, last mid + WF offset) and CLV by leg class |
| `t7_game_against3.json` | Game-line legs (all NCAAB in the tracker) with CLV of -3c or worse |
| `shadow_cla668_dec03_26.jsonl` | T8 gate stage output, schema `cla668.linked_live_gate.v1`, 5,620 screen-qualified legs |
| `t8_gate_actions.json`, `t9_gate_by_half.json` | Gate action summaries, overall, by sport, by half |
| `multiple_testing_ledger.jsonl` | Every test cell counted in this brief |

## Programs (each one line; paste inline)

Clean book everywhere = width at most 5c (`<= 0.0501`) and bid at least 0.30.

**T0 cadence**
```
jq -s -c 'map(select(.n > 1)) | group_by(.s) | map({s:.[0].s, n:length, gap_med_min:(map((.t1-.t0)/(.n-1)/60) | sort | .[length/2|floor] | round), gap_p10:(map((.t1-.t0)/(.n-1)/60) | sort | .[length/10|floor] | round), nq_med:(map(.n)|sort|.[length/2|floor]), lead1_med_min:(map((.tip-.t1)/60)|sort|.[length/2|floor]|round), lead1_p10:(map((.tip-.t1)/60)|sort|.[length/10|floor]|round), span_med_h:(map((.t1-.t0)/3600)|sort|.[length/2|floor]*10|round/10)})' R/CLA-645_scripts/e645.jsonl
```
Check: nba gap_med_min 115, ncaab 137, nhl 91.

**T1 CLV bins** (`t1_clv_bins.json`)
```
jq -s -c 'def cell: (length) as $n | (map(.y - .a0)|add/$n) as $ra | (map(.y - .m1)|add/$n) as $rm | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), a0:(map(.a0)|add/$n*1000|round/10), m1:(map(.m1)|add/$n*1000|round/10), clv:(map(.clv)|add/$n*1000|round/10), r_a0:($ra*1000|round/10), se_a0:((group_by(.g)|map(map(.y-.a0-$ra)|add|.*.)|add|sqrt)/$n*1000|round/10), r_m1:($rm*1000|round/10), se_m1:((group_by(.g)|map(map(.y-.m1-$rm)|add|.*.)|add|sqrt)/$n*1000|round/10)}; map(select(.a0 >= 0.85 and .a0 <= 0.99 and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30) | . + {m1:((.a1+.b1)/2)} | . + {clv:(.m1 - .a0), h:(if .d <= "2026-12-13" then "H1" else "H2" end)} | . + {cb:(if .clv <= -0.0299 then "a_le-3" elif .clv <= -0.0099 then "b_-3to-1" elif .clv < 0.0099 then "c_flat" elif .clv < 0.0299 then "d_+1to+3" else "e_ge+3" end)}) as $R | {all:($R|cell), by_bin:($R|group_by(.cb)|map({cb:.[0].cb} + cell)), by_sport_bin:($R|group_by([.s,.cb])|map({s:.[0].s, cb:.[0].cb} + cell)), by_half_bin:($R|group_by([.h,.cb])|map({h:.[0].h, cb:.[0].cb} + cell))}' R/CLA-645_scripts/e645.jsonl > S/t1_clv_bins.json
```
Check: all n 8,616, hit 90.7, r_a0 -1.0; a_le-3 n 1,085, r_a0 -3.5, r_m1 +0.7.

**T2 slope and stability** (`t2_clv_slope_stability.json`)
```
jq -s -c 'def ols(xs; ys): (xs|length) as $n | (xs|add/$n) as $mx | (ys|add/$n) as $my | ([range(0;$n)] | map((xs[.]-$mx)*(ys[.]-$my)) | add) / ([range(0;$n)] | map((xs[.]-$mx)*(xs[.]-$mx)) | add); map(select(.a0 >= 0.85 and .a0 <= 0.99 and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30) | . + {m1:((.a1+.b1)/2)} | . + {clv:(.m1 - .a0), ra:(.y - .a0), rm:(.y - .m1)}) as $R | ($R|length) as $n | ($R|map(.clv)|add/$n) as $mc | ($R|map(.ra)|add/$n) as $mr | (($R|map(.clv)) as $X | ($R|map(.ra)) as $Y | ols($X;$Y)) as $b | (($R|map(.clv)) as $X | ($R|map(.rm)) as $Y | ols($X;$Y)) as $bm | ($R|map(.clv)|add/$n) as $mx | ($R|map((.clv-$mx)*(.clv-$mx))|add) as $sxx | ($R|group_by(.g)|map(map((.clv-$mx)*(.ra - $mr - $b*(.clv-$mx)))|add|.*.)|add|sqrt/$sxx) as $seb | ($R|group_by(.g)|map(map((.clv-$mx)*(.rm - ($R|map(.rm)|add/$n) - $bm*(.clv-$mx)))|add|.*.)|add|sqrt/$sxx) as $sebm | (($R|group_by(.g)|map(map(.clv-$mc)|add|.*.)|add|sqrt)/$n) as $se_clv | (($R|group_by(.g)|map(map(.ra-$mr)|add|.*.)|add|sqrt)/$n) as $se_ra | ($R|map((.clv-$mc)*(.clv-$mc))|add/$n|sqrt) as $sd_clv | ($R|map((.ra-$mr)*(.ra-$mr))|add/$n|sqrt) as $sd_ra | ($R|group_by(.d)|map({d:.[0].d, n:length, clv:(map(.clv)|add/length), ra:(map(.ra)|add/length)})) as $D | ($D|length) as $k | ($D|map(.clv)|add/$k) as $dc | ($D|map(.ra)|add/$k) as $dr | {n:$n, slope_ra_on_clv:($b*1000|round/1000), se:($seb*1000|round/1000), slope_rm_on_clv:($bm*1000|round/1000), se_m:($sebm*1000|round/1000), mean_clv_c:($mc*1000|round/10), se_clv_c:($se_clv*1000|round/100), mean_ra_c:($mr*1000|round/10), se_ra_c:($se_ra*1000|round/100), n_mult_clustered:(($se_ra/$se_clv)|.*.|round), sd_clv:($sd_clv*1000|round/1000), sd_ra:($sd_ra*1000|round/1000), n_mult_iid:(($sd_ra/$sd_clv)|.*.|round), dates:$k, day_corr:(($D|map((.clv-$dc)*(.ra-$dr))|add)/((($D|map((.clv-$dc)*(.clv-$dc))|add)*($D|map((.ra-$dr)*(.ra-$dr))|add))|sqrt)*1000|round/1000), days:($D|map([.d, .n, (.clv*1000|round/10), (.ra*1000|round/10)]))}' R/CLA-645_scripts/e645.jsonl > S/t2_clv_slope_stability.json
```
Check: slope_ra 0.811 (SE 0.232), slope_rm -0.189 (SE 0.232), n_mult_clustered 78, n_mult_iid 307, day_corr 0.464. (`se_clv_c` and `se_ra_c` are printed in units of 0.1 cent and round to 0 and 0.04; use the ratio fields.)

**T3 cal_p alert x news** (`t3_alert_x_news.json`): selection on n653 with `c1 != null`, mid 0.85-0.99, clean books at both quotes; gap class on c1 - m1 at +-0.05 and +-0.02; news class `fresh_same_60` (`age_news_s` at most 60), `between_same` (`nws > 0`), `between_opp` (`nw > 0`), `pre_only` (`npre > 0`), `none`. Same `cell` as T1 with m1 residual.

**T4 raw model alert x news** (`t4_rawmodel_alert_x_news.json`)
```
cat R/CLA-645_scripts/e645.jsonl R/CLA-653_scripts/n653.jsonl | jq -n -c 'def cell: (length) as $n | (map(.y - .m1)|add/$n) as $rm | {n:$n, g:(map(.g)|unique|length), hit:(map(.y)|add/$n*1000|round/10), m1:(map(.m1)|add/$n*1000|round/10), mp1:(map(.mp1)|add/$n*1000|round/10), r_m1:($rm*1000|round/10), se_m1:((group_by(.g)|map(map(.y-.m1-$rm)|add|.*.)|add|sqrt)/$n*1000|round/10), r_mp1:(map(.y-.mp1)|add/$n*1000|round/10), dm:(map(.m1-.m0)|add/$n*1000|round/10)}; reduce inputs as $r ({N:{}, L:[]}; if ($r|has("nws")) then .N[$r.l] = {nws:$r.nws, nw:$r.nw, npre:$r.npre, age:$r.age_news_s} else .L += [$r] end) | .N as $N | [.L[] | select(.mp1 != null and .y != null and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | select(.m1 >= 0.85 and .m1 <= 0.99) | . + {gp:(if (.mp1 - .m1) >= 0.10 then "a_up10" elif (.mp1 - .m1) >= 0.05 then "b_up5" elif (.mp1 - .m1) <= -0.10 then "e_dn10" elif (.mp1 - .m1) <= -0.05 then "d_dn5" else "c_agree" end), nz:($N[.l])}] as $R | {by_sport_gap:($R|group_by([.s,.gp])|map({s:.[0].s, gp:.[0].gp} + cell)), nba_gap_news:($R|map(select(.s == "nba" and .nz != null) | . + {nc:(if (.nz.age != null and 60 >= .nz.age) then "fresh60" elif .nz.nws > 0 then "between_same" elif .nz.nw > 0 then "between_opp" else "quiet" end)})|group_by([.gp,.nc])|map({gp:.[0].gp, nc:.[0].nc} + cell)), nba_news_share_by_gap:($R|map(select(.s == "nba" and .nz != null))|group_by(.gp)|map({gp:.[0].gp, n:length, share_news:((map(select(.nz.nws > 0 or .nz.nw > 0))|length)/length*1000|round/10), share_fresh60:((map(select(.nz.age != null and 60 >= .nz.age))|length)/length*1000|round/10)}))}' > S/t4_rawmodel_alert_x_news.json
```
Check: nba e_dn10 n 282, hit 89.4, m1 88.8, mp1 75.4; news share 19.1 vs agree 18.7.

**T5 placed CLV** (`t5_placed_clv.json`)
```
jq -s -c 'def cell: (length) as $n | (map(.y - .a)|add/$n) as $ra | (map(.y - .mid_last)|add/$n) as $rm | {n:$n, g:(map(.g)|unique|length), tk:(map(.ticket)|unique|length), hit:(map(.y)|add/$n*1000|round/10), a:(map(.a)|add/$n*1000|round/10), mid_last:(map(.mid_last)|add/$n*1000|round/10), clv:(map(.mid_last - .a)|add/$n*1000|round/10), r_a:($ra*1000|round/10), se_a:((group_by(.g)|map(map(.y-.a-$ra)|add|.*.)|add|sqrt)/$n*1000|round/10), r_mid:($rm*1000|round/10), se_mid:((group_by(.g)|map(map(.y-.mid_last-$rm)|add|.*.)|add|sqrt)/$n*1000|round/10)}; map(select(.y != null and .a != null and .mid_last != null and .lead_place_min != null) | . + {ph:(if .lead_place_min > 0 then "pre" else "inplay" end), lb:(if .lead_place_min > 360 then "a_6h+" elif .lead_place_min > 120 then "b_2-6h" elif .lead_place_min > 30 then "c_30-120m" elif .lead_place_min > 0 then "d_0-30m" else "e_inplay" end), cb:(if (.mid_last - .a) <= -0.0299 then "a_le-3" elif (.mid_last - .a) <= -0.0099 then "b_-3to-1" elif (.mid_last - .a) < 0.0099 then "c_flat" else "d_ge+1" end)}) as $R | {all:($R|cell), by_phase:($R|group_by(.ph)|map({ph:.[0].ph} + cell)), pre_by_lead:($R|map(select(.ph == "pre"))|group_by(.lb)|map({lb:.[0].lb} + cell)), pre_by_clv:($R|map(select(.ph == "pre"))|group_by(.cb)|map({cb:.[0].cb} + cell)), pre90_by_clv:($R|map(select(.ph == "pre" and .a >= 0.90))|group_by(.cb)|map({cb:.[0].cb} + cell)), pre_by_series_top:($R|map(select(.ph == "pre"))|group_by(.se)|map({se:.[0].se} + cell)|sort_by(0 - .n)|.[0:10])}' R/CLA-638_scripts/placed_drift.jsonl > S/t5_placed_clv.json
```
Check: inplay n 194, clv -4.7, r_a -3.8; pre n 2,420, clv -0.8, r_a -0.3.

**T6 walk-forward Brier and class** (`t6_wf_brier_and_class.json`): T1 selection; for each test date from Dec 10, offsets are the mean of y - m1 (and y - a0) on all earlier dates; Brier of a0, m0, m1, clip(m1 + off), clip(a0 + off). Class = `prop`/`game` (from `mk`) + side. Check: ntest 7,020, Brier a0 0.08275, m1 0.08235, m1+off 0.08237.

**T7 game-line CLV against** (`t7_game_against3.json`): T1 selection restricted to `mk` in spread / total / moneyline (all NCAAB in this tracker), CLV at or below -3c vs the rest, by market, half and last-quote lead. Check: ncaab against3 n 188, hit 84.0, m1 87.9, r_m1 -3.9 (SE 3.1).

**T8 gate stage** (writes the shadow file)
```
cat R/CLA-653_scripts/n653.jsonl R/CLA-645_scripts/e645.jsonl | jq -n -c 'reduce inputs as $r ({N:{}, L:[]}; if ($r|has("nws")) then .N[$r.l] = {nws:$r.nws, nw:$r.nw, age:$r.age_news_s} else .L += [$r] end) | .N as $N | .L[] | select(.y != null and .a0 != null and .b0 != null and .a1 != null and .b1 != null) | select(.a0 >= 0.90 and .a0 <= 0.99 and (.a0 - .b0) <= 0.0501 and .b0 >= 0.30) | ((.a0 + .b0)/2) as $m0 | ((.a1 + .b1)/2) as $m1 | (((.a1 - .b1) <= 0.0501) and .b1 >= 0.30) as $ok1 | ($N[.l]) as $nz | (if $nz == null then "NA" elif ($nz.age != null and 60 >= $nz.age) then "FRESH60" elif $nz.nws > 0 then "BETWEEN_SAME" elif $nz.nw > 0 then "BETWEEN_OPP" else "QUIET" end) as $news | (if .mp1 == null then null else (.mp1 - $m1) end) as $gap | ($m1 - .a0) as $clv | (.t1 >= .tip) as $live | (if $live then "BLOCK_INPLAY" elif ($ok1|not) then "DROP_BOOK" elif 0.90 > $m1 then "DROP_FLOOR_ON_MID" elif ($gap != null and ($gap >= 0.10 or (0 - 0.10) >= $gap)) then "PASS_ALERT_HOLD" elif $news == "FRESH60" then "PASS_REQUOTED_NEWS" elif (0 - 0.0299) >= $clv then "PASS_REPRICED" else "PASS" end) as $act | {schema:"cla668.linked_live_gate.v1", leg:.l, sport:.s, market:.mk, side:(.l|split(":")|last), game:.g, date:.d, tip_ts:.tip, t_screen:.t0, t_last:.t1, lead_last_min:(((.tip - .t1)/60)|round), screen_to_last_min:(((.t1 - .t0)/60)|round), n_quotes:.n, ask_screen:.a0, bid_screen:.b0, ask_last:.a1, bid_last:.b1, clean_last:$ok1, mid_screen:$m0, mid_last:$m1, clv_c:(($clv*1000|round)/10), drift_c:((($m1 - $m0)*1000|round)/10), model_p_last:.mp1, model_gap:(if $gap == null then null else (($gap*1000|round)/1000) end), model_alert:($gap != null and ($gap >= 0.10 or (0 - 0.10) >= $gap)), news_state:$news, in_play:$live, floor:0.90, p_leg:$m1, action:$act, y:.y}' > S/shadow_cla668_dec03_26.jsonl
```
Check: 5,620 rows; PASS 3,843; DROP_FLOOR_ON_MID 1,031; PASS_REPRICED 301; PASS_REQUOTED_NEWS 221; PASS_ALERT_HOLD 174; DROP_BOOK 44; BLOCK_INPLAY 6.

**T8/T9 summaries**: group the shadow file by `action`, by `[sport, action]`, and by half (`date <= "2026-12-13"`) x (`PASS*` vs other); cell = n, games, hit, mean screen ask, mean p_leg, residuals vs both, game-clustered SE, Brier of screen ask and p_leg.

## jq traps met here
- `n653` carries `c1` (production cal_p), which is ask-anchored for NBA: a cal_p "model alert" almost never fires. Use `mp1` (raw model) from `e645`, joined on `l`.
- Every game-line leg in `e645` is NCAAB: the tracker logs no NBA/NHL game lines, so booster results here are NCAAB-only and research-only.
