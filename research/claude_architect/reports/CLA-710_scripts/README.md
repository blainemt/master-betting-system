# CLA-710 scripts: MLB umpire block v2 (BUM pass 2)

Written 2026-12-28 by Claude Architect Worker 5 (session start 07:57 PT). Research only. No database, no network, no secrets, no production edits.

**What ran:** every `out_*.json`, `fixture_out.json`, `test_result.json` and both replay outputs came from inline `jq` (1.7 behaviour) with absolute paths.
**What did not run:** `cla710_ump_block.py` and `test_cla710_ump_block.py`. `python3` needed approval in this runner. Run them with the command below before using the port.

```
python3 -m unittest research/claude_architect/reports/CLA-710_scripts/test_cla710_ump_block.py
```

## Files

| File | What |
|---|---|
| `stage_u2_ump_block.jq` | **Executed reference prototype.** One line. Input: a bundle `{cfg, prior[], assign[], legs[]}`. Output: `{legs:[cla710.mlb_ump_block.leg.v2], tickets:[cla710.mlb_ump_block.ticket.v2]}` |
| `fixture_bundle.json` | 13 leg cases and 2 tickets (C01–C13, T1, T2) |
| `golden_expect.jsonl` | Hand-derived expectations (102 field checks), written before comparing with the output |
| `fixture_out.json` | jq stage output on the fixtures |
| `test_result.json` | jq golden test: `{"cases":15,"checks":102,"failed":[],"all_legs_action_none":true,"result":"PASS"}` |
| `replay_20260925_src.json` | Real 2026-09-25 slate from `CLA-663_scripts/l663.jsonl` (200 legs) + `CLA-289_scripts/prior_ump_f3.jsonl` (102 umpires); synthetic ticket R1 = the 6 highest 85–97c YES floors, one per pitcher |
| `replay_20260925_bundle_{backfill,simclock}.json` | The same slate with honest backfilled assignments, or with a **simulated** posting clock (first seen 17:30Z) |
| `replay_20260925_out_{backfill,simclock}.json` | Stage output on each |
| `cla710_ump_block.py`, `test_cla710_ump_block.py` | Python port and unittest (golden, invariants, jq parity on all three bundles). Never executed |
| `out_t1_season_realization.json` | T1: residual (y − mu_base) on BUM shift (mu_bum − mu_base) per season, K and game runs; MSE gain |
| `out_t1b_tercile_contrast.json` | T1b: friendly-minus-unfriendly third K gap per season, date-clustered |
| `out_t2_same_game_counts.json` | T2: opposing-starter K residual correlation per game, 2024–2026, with a same-date placebo |
| `out_t2k_same_game_kalshi.json` | T2k: the same on real 2026 Kalshi legs (mid-band residuals; joint 85c+ pairs) |
| `out_t3_tiebreak.json` | T3: BUM, CSAE and random tie-break inside 1c buckets at 85c+ |
| `out_t4_sbr_totals.json` | T4: SBR de-vigged totals 2024–2025 against the BUM run shift |

## Running the stage

Paste the body of `stage_u2_ump_block.jq` inline (this runner refuses `jq -f`):

```
jq -c '<body of stage_u2_ump_block.jq>' /abs/path/bundle.json > /abs/path/out.json
```

Golden test (as run):

```
cat .../fixture_out.json .../golden_expect.jsonl | jq -s -c '.[0] as $o | .[1:] | map(. as $g | (if $g.case_id != null then ($o.legs | map(select(.case_id == $g.case_id)) | .[0]) else ($o.tickets | map(select(.ticket_id == $g.ticket_id)) | .[0]) end) as $row | ($g.expect | to_entries | map(select(($row[.key] | tojson) != (.value | tojson)) | {field:.key, want:.value, got:$row[.key]})) as $bad | {id:($g.case_id // $g.ticket_id), checks:($g.expect|length), fails:$bad}) | {cases:length, checks:(map(.checks)|add), failed:(map(select(.fails|length > 0))), all_legs_action_none:($o.legs | all(.action == "NONE" and .bum_weight == 0 and .dabble_action == "NONE" and .parlay_action == "NONE")), result:(if (map(select(.fails|length > 0))|length) == 0 then "PASS" else "FAIL" end)}'
```

## Analysis programs (verbatim, as run)

Source CSV for T1, T1b, T2 and T4: `research/freebuff_runs/fbq822_work/audit_inputs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv`. Columns: 0 fold, 1 prop, 2 pred_kind, 3 gid, 4 slate_date, 5 pitcher_id, 6 outcome, 7 mu_base, 8 mu_model, 9 mu_bum, 12 p_model, 14 p_market, 17 k_line. Folds are season-ahead and expanding: F1 trains on 2023 and scores 2024 (games_n 2,388), F2 scores 2025, F3 trains on 2023–2025 and scores 2026 (games_n 7,174). On `total_over_SBR` rows, `mu_model` holds the BUM run mean, which equals `game_total_runs.mu_bum`. BB rows have no `mu_bum`.

T1:
```
jq -R -s -c 'def ols($rows): ($rows|length) as $n | ($rows|map(.x)|add/$n) as $mx | ($rows|map(.e)|add/$n) as $me | ($rows|map((.x-$mx)*(.x-$mx))|add) as $sxx | ($rows|map((.x-$mx)*(.e-$me))|add/$sxx) as $b | ($me - $b*$mx) as $a | ($rows|group_by(.d)|map(map((.x-$mx)*(.e-$a-$b*.x))|add|.*.)|add) as $meat | {n:$n, sd_x:(($sxx/$n)|sqrt), b:$b, se:(($meat|sqrt)/$sxx)} | .t = (.b/.se); def mdiff($rows): ($rows|length) as $n | ($rows|map(.dm)|add/$n) as $m | ($rows|group_by(.d)|map(map(.dm-$m)|add|.*.)|add|sqrt/$n) as $se | {dmse:$m, se:$se, t:($m/$se)}; split("\n") | .[1:] | map(select(length>0) | split(",") | select(.[2]=="count_mean" and .[6]!="" and .[7]!="" and .[9]!="") | {p:.[1], s:.[4][0:4], d:.[4], y:(.[6]|tonumber), mb:(.[7]|tonumber), mm:(.[8]|tonumber), mu:(.[9]|tonumber)} | .x = (.mu-.mb) | .e = (.y-.mb) | .dm = ((.y-.mb)*(.y-.mb) - (.y-.mu)*(.y-.mu))) | group_by([.p,.s]) | map({prop:.[0].p, season:.[0].s, mean_y:(map(.y)|add/length), mean_abs_shift:(map(.x|fabs)|add/length), slope_resid_on_bum_shift:ols(.), mse_gain_bum_vs_base:mdiff(.)})' <csv>
```

T1b (thirds of the BUM shift within season; contrast = mean of +e in the friendly third and −e in the unfriendly third, i.e. half the gap):
```
jq -R -s -c 'def mcl($rows): ($rows|length) as $n | ($rows|map(.v)|add/$n) as $m | ($rows|group_by(.d)|map(map(.v-$m)|add|.*.)|add|sqrt/$n) as $se | {n:$n, mean:$m, se:$se, t:($m/$se)}; split("\n") | .[1:] | map(select(length>0) | split(",") | select(.[1]=="K_start" and .[6]!="" and .[9]!="") | {s:.[4][0:4], d:.[4], y:(.[6]|tonumber), mb:(.[7]|tonumber), mu:(.[9]|tonumber)} | .x = (.mu-.mb) | .e = (.y-.mb)) | group_by(.s) | map(. as $S | ($S|map(.x)|sort) as $sx | ($sx[(($sx|length)/3|floor)]) as $c1 | ($sx[((($sx|length)*2)/3|floor)]) as $c2 | {season:$S[0].s, cuts:[$c1,$c2], friendly_minus_unfriendly_K:(($S|map(select(.x>=$c2))|map(.e)|add/length) - ($S|map(select(.x<=$c1))|map(.e)|add/length)), predicted_gap:(($S|map(select(.x>=$c2))|map(.x)|add/length) - ($S|map(select(.x<=$c1))|map(.x)|add/length)), contrast_clustered:mcl($S|map(select(.x>=$c2 or .x<=$c1))|map({d:.d, v:(if .x>=$c2 then .e else (0 - .e) end)}))})' <csv>
```

T2 (standardised residual e = (y − mu_base)/sqrt(mu_base); placebo pairs game i with game i+1 on the same date):
```
jq -R -s -c 'def corr($p): ($p|length) as $n | ($p|map(.[0])|add/$n) as $ma | ($p|map(.[1])|add/$n) as $mb | ($p|map((.[0]-$ma)*(.[1]-$mb))|add) as $sab | ($p|map((.[0]-$ma)*(.[0]-$ma))|add) as $saa | ($p|map((.[1]-$mb)*(.[1]-$mb))|add) as $sbb | {n:$n, r:($sab/(($saa*$sbb)|sqrt)), se:(1/($n|sqrt))}; split("\n") | .[1:] | map(select(length>0) | split(",") | select(.[1]=="K_start" and .[6]!="" and .[9]!="") | {s:.[4][0:4], d:.[4], g:.[3], y:(.[6]|tonumber), mb:(.[7]|tonumber), mu:(.[9]|tonumber)} | .e = ((.y-.mb)/(.mb|sqrt)) | .x = (.mu-.mb)) | group_by(.g) | map(select(length==2)) | map({s:.[0].s, d:.[0].d, g:.[0].g, a:.[0].e, b:.[1].e, xs:((.[0].x+.[1].x)/2)}) as $games | ($games|group_by(.s)|map({season:.[0].s, same_game:corr(map([.a,.b])), placebo_same_date_other_game:(group_by(.d)|map(select(length>=2)|. as $dg|[range(0;length)]|map([$dg[.].a, $dg[(.+1)%($dg|length)].b]))|add|corr(.))})) as $bys | ($games|map(.xs)|sort) as $sx | ($sx[(($sx|length)/3|floor)]) as $c1 | ($sx[((($sx|length)*2)/3|floor)]) as $c2 | {by_season:$bys, pooled_same_game:corr($games|map([.a,.b])), by_game_bum_shift_tercile:($games|map(.t = (if .xs <= $c1 then "pitcher_unfriendly" elif .xs >= $c2 then "pitcher_friendly" else "mid" end))|group_by(.t)|map({t:.[0].t, r:corr(map([.a,.b])), mean_sum_resid:(map(.a+.b)|add/length)})), cuts:[$c1,$c2]}' <csv>
```

T2k (real Kalshi, `CLA-663_scripts/l663.jsonl`, tight width ≤ 5c; per starter: rung nearest 50c, cheapest YES rung in 85–97c, richest NO rung with YES mid 3–15c):
```
jq -s -c 'def mcl($rows): ($rows|length) as $n | if $n==0 then {n:0} else ($rows|map(.v)|add/$n) as $m | ($rows|group_by(.d)|map(map(.v-$m)|add|.*.)|add|sqrt/$n) as $se | {n:$n, mean:$m, se:$se, t:(if $se>0 then $m/$se else null end)} end; def corr($p): ($p|length) as $n | ($p|map(.[0])|add/$n) as $ma | ($p|map(.[1])|add/$n) as $mb | ($p|map((.[0]-$ma)*(.[1]-$mb))|add) as $sab | ($p|map((.[0]-$ma)*(.[0]-$ma))|add) as $saa | ($p|map((.[1]-$mb)*(.[1]-$mb))|add) as $sbb | {n:$n, r:($sab/(($saa*$sbb)|sqrt)), se:(1/($n|sqrt))}; map(select(.wp != null and .wp <= 0.05 and .mp != null)) | group_by([.gp,.pid]) | map({d:.[0].d, gp:.[0].gp, pid:.[0].pid, ter:.[0].ter, bz:.[0].bz, mid50:(min_by((.mp-0.5)|fabs)), yes85:(map(select(.mp>=0.85 and .mp<=0.97))|min_by(.mp)), no85:(map(select(.mp<=0.15 and .mp>=0.03))|max_by(.mp))}) | group_by(.gp) | map(select(length==2)) as $g | {games_two_starters:($g|length), mid_band_resid_corr:corr($g|map(select((.[0].mid50.mp-0.5|fabs)<=0.25 and (.[1].mid50.mp-0.5|fabs)<=0.25))|map([.[0].mid50.y-.[0].mid50.mp, .[1].mid50.y-.[1].mid50.mp])), yes85_pair_joint_minus_product:mcl($g|map(select(.[0].yes85!=null and .[1].yes85!=null))|map({d:.[0].d, v:(.[0].yes85.y*.[1].yes85.y - .[0].yes85.mp*.[1].yes85.mp)})), yes85_pair_joint_hit:($g|map(select(.[0].yes85!=null and .[1].yes85!=null))|{n:length, hit:(map(.[0].yes85.y*.[1].yes85.y)|add/length), prod:(map(.[0].yes85.mp*.[1].yes85.mp)|add/length)}), no85_pair_joint_minus_product:mcl($g|map(select(.[0].no85!=null and .[1].no85!=null))|map({d:.[0].d, v:((1-.[0].no85.y)*(1-.[1].no85.y) - (1-.[0].no85.mp)*(1-.[1].no85.mp))})), no85_pair_joint_hit:($g|map(select(.[0].no85!=null and .[1].no85!=null))|{n:length, hit:(map((1-.[0].no85.y)*(1-.[1].no85.y))|add/length), prod:(map((1-.[0].no85.mp)*(1-.[1].no85.mp))|add/length)}), mixed_yes85_no85_joint_minus_product:mcl($g|map(select(.[0].yes85!=null and .[1].no85!=null))|map({d:.[0].d, v:(.[0].yes85.y*(1-.[1].no85.y) - .[0].yes85.mp*(1-.[1].no85.mp))}))}' .../l663.jsonl
```

T3 (one 85–97c leg per pitcher per class; bucket = date × class × whole cent; v = (hit_top − mean hit_others) − (p_top − mean p_others); random arm = (pid·7919 + gp·104729) mod 1000):
```
jq -s -c 'def mcl($rows): ($rows|length) as $n | if $n==0 then {n:0} else ($rows|map(.v)|add/$n) as $m | ($rows|group_by(.d)|map(map(.v-$m)|add|.*.)|add|sqrt/$n) as $se | {n:$n, mean:$m, se:$se, t:(if $se>0 then $m/$se else null end)} end; def legs: map(select(.wp != null and .wp <= 0.05 and .mp != null and .q == true and .bz != null)) | map(. as $r | ([{cls:"YES85", p:$r.mp, h:$r.y, lean:(0 - $r.bz), cz:$r.z}, {cls:"NO85", p:(1-$r.mp), h:(1-$r.y), lean:$r.bz, cz:(0 - $r.z)}] | map(select(.p>=0.85 and .p<=0.97)) | map(. + {d:$r.d, gp:$r.gp, pid:$r.pid, rnd:((($r.pid*7919 + $r.gp*104729) % 1000)/1000)}))) | add; def tb($key): group_by([.d,.cls,((.p*100)|floor)]) | map(select(length>=2)) | map((max_by(.[$key])) as $top | (map(select(. != $top))) as $oth | {d:$top.d, cls:$top.cls, v:(($top.h - ($oth|map(.h)|add/length)) - ($top.p - ($oth|map(.p)|add/length))), dl:($top[$key] - ($oth|map(.[$key])|add/length))}); legs as $L | ($L|map(select(.cls=="YES85"))|group_by([.gp,.pid])|map(min_by(.p))) as $Y | ($L|map(select(.cls=="NO85"))|group_by([.gp,.pid])|map(max_by(.p))) as $N | ($Y+$N) as $one | {n_yes_legs:($Y|length), n_no_legs:($N|length), bum_tiebreak:{all:mcl($one|tb("lean")), yes85:mcl($Y|tb("lean")), no85:mcl($N|tb("lean"))}, csae_tiebreak:{all:mcl($one|tb("cz")), yes85:mcl($Y|tb("cz")), no85:mcl($N|tb("cz"))}, random_tiebreak:{all:mcl($one|tb("rnd")), yes85:mcl($Y|tb("rnd")), no85:mcl($N|tb("rnd"))}, mean_lean_gap_bum:($one|tb("lean")|map(.dl)|add/length)}' .../l663.jsonl
```

T4 (SBR, `total_over_SBR` rows; y = over hit with pushes scored 0, so mean y sits below mean p_market on integer lines):
```
jq -R -s -c 'def mcl($rows): ($rows|length) as $n | ($rows|map(.v)|add/$n) as $m | ($rows|group_by(.d)|map(map(.v-$m)|add|.*.)|add|sqrt/$n) as $se | {n:$n, mean:$m, se:$se, t:($m/$se)}; def ols($rows): ($rows|length) as $n | ($rows|map(.x)|add/$n) as $mx | ($rows|map(.e)|add/$n) as $me | ($rows|map((.x-$mx)*(.x-$mx))|add) as $sxx | ($rows|map((.x-$mx)*(.e-$me))|add/$sxx) as $b | ($me - $b*$mx) as $a | ($rows|group_by(.d)|map(map((.x-$mx)*(.e-$a-$b*.x))|add|.*.)|add) as $meat | {n:$n, sd_x:(($sxx/$n)|sqrt), b:$b, se:(($meat|sqrt)/$sxx)} | .t = (.b/.se); split("\n") | .[1:] | map(select(length>0) | split(",")) as $R | ($R | map(select(.[1]=="total_over_SBR" and .[14]!="" and .[12]!="")) | map({s:.[4][0:4], d:.[4], y:(.[6]|tonumber), mb:(.[7]|tonumber), mu:(.[8]|tonumber), pm:(.[12]|tonumber), pk:(.[14]|tonumber), line:(.[17]|tonumber)}) | map(.x = (.mu-.mb) | .e = (.y-.pk))) as $T | {sbr_totals:{n:($T|length), mean_y:($T|map(.y)|add/length), mean_pk:($T|map(.pk)|add/length), brier_market:($T|map((.y-.pk)*(.y-.pk))|add/length), brier_bum_model:($T|map((.y-.pm)*(.y-.pm))|add/length), brier_gain_bum_model_vs_market:mcl($T|map({d:.d, v:((.y-.pk)*(.y-.pk) - (.y-.pm)*(.y-.pm))})), over_resid_on_bum_shift_by_season:($T|group_by(.s)|map({season:.[0].s, fit:ols(.)})), over_resid_on_bum_shift_pooled:ols($T), line_dist:($T|group_by(.line)|map({line:.[0].line, n:length})|sort_by(-.n)|.[0:6])}}' <csv>
```

Pooled T1 K slope and heterogeneity (inverse-variance, Cochran Q):
```
jq -c '[.[] | select(.prop == "K_start") | .slope_resid_on_bum_shift] as $s | ($s | map(1/(.se*.se))) as $w | ([range(0; $s|length)] | map($s[.].b * $w[.]) | add / ($w|add)) as $bb | {pooled_b:$bb, pooled_se:(1/(($w|add)|sqrt)), pooled_t:($bb*(($w|add)|sqrt)), Q:([range(0; $s|length)] | map($w[.] * ($s[.].b - $bb) * ($s[.].b - $bb)) | add), df:(($s|length) - 1), b_2025_2026:(([1,2] | map($s[.].b * $w[.]) | add) / ([1,2] | map($w[.]) | add)), se_2025_2026:(1/(([1,2] | map($w[.]) | add)|sqrt)), per_sd_K_2026:(($s[2].b) * ($s[2].sd_x))}' .../out_t1_season_realization.json
```

## Known quirks

- The audit line prints `bum100_shrunk` unrounded (for example `bum=2.2016496329679165`). This is cosmetic. The Python port copies it so that parity holds.
- Tie-break ties are broken by `leg_key` ascending, so the order is deterministic.
- The `csae_z` in the replay bundles comes from l663 `.z`, which is constant per umpire (84 umpires, one distinct value each; checked).
