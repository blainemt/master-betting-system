# CLA-969 scripts: programs, check values and desk-check

Written 2026-12-30 by the packaging fork of the CLA-969 session (worker 6). Every number in the report came from the inline single-line `jq` programs below. `python3 -c "print(1)"` returned "This command requires approval" at the start of the session, so nothing here ran in Python: `cla969_repo_feature_audit.py` and its test file are an **unexecuted** port. No database was opened, no network call was made, and no graded outcome from Dec 27, 2026 onward was read (the Dec 27–29 period file has `result` null on all 2,583 rows).

Path shorthand used in the commands (expand both to absolute paths when re-running; `cd` plus a redirect is refused in this runner):

- `S` = `/workspace/master-betting/research/claude_architect/reports/CLA-969_scripts`
- `R` = `/workspace/master-betting/research/claude_architect/reports`

## Inputs

| File | Rows | What it is |
|---|---:|---|
| `S/in_p934_legs.jsonl` | 26,098 | Copy of `R/CLA-934_scripts/p934_legs.jsonl`: 2026 Kalshi MLB strikeout-rung legs, one row per start × rung, with pre-game `bid`/`ask`/mid `m`, outcome `y`, realized strikeouts `kk`, batters faced `pa`, as-of strikeout rate `ks`, expected batters `bfe`. 4,075 starts, 184 dates (Mar 25–Sep 27), 252 pitchers |
| `R/CLA-962_scripts/m3_wf.jsonl` | 22,313 | May–Sep test legs with the Poisson model `pm` and walk-forward isotonic `ic` (pass A5) |
| `R/CLA-952_scripts/u_all.jsonl` | 64,282 | Four graded panels on the favoured side at mid 80c+: tracker `trk` 19,888 (Dec 3–26), period markets `per` 27,919 (Nov 6–Dec 26), MLB strikeouts `mlb` 12,543, placed legs `plc` 3,932 (Dec 1–26, score = ask). Fields `src, d, g, cls, cat, m, a, w, y` |
| `R/CLA-957_scripts/shadow_fwd_dec27_29.jsonl` | 2,583 | Outcome-free Dec 27–29 period-market quotes (count only) |

## Outputs

| File | Rows | Pass | What it holds |
|---|---:|---|---|
| `st969.jsonl` | 4,075 | S1 | One row per start with as-of features (`zk`, `drc`, `h2`, `drm`, `disp`, `elo`, `rmean`, `rt`, `np`, `cK`, `cPA`, `plg`) |
| `l969.jsonl` | 26,098 | S2 | Legs folded onto the favoured side (`sd` F = YES floor, C = NO ceiling; `p`, `hit`, `q`, `band`) with features and tercile labels `tz`, `te`, `td`, `tm` |
| `res_a1_buckets.json` | 1 | A1 | Class, band and feature-tercile tables, test months |
| `res_a1b_slopes.json` | 1 | A1b | Residual slope per feature and class, date-clustered z |
| `wf969.jsonl` | 9,714 | A2 | 85c+ legs with five walk-forward haircuts `hc` |
| `res_a2_wf_haircut.jsonl` | 5 | A2 | Brier change of each haircut arm against the mid |
| `wfc969.jsonl` | 9,714 | A2c | 85c+ legs with continuous-slope predictions `pc`, `ps` |
| `res_a2c_wf_slope.jsonl` | 6 | A2c | Brier change of each slope arm against the mid |
| `res_a4_slates16.json` | 1 | A4 | 16-leg slate replay |
| `res_a5_consensus.json` | 1 | A5 | Mid / Poisson / isotonic agreement cells |
| `res_g_selector_audit.jsonl` | 5 | G | Hindsight against walk-forward bin selector, five panels |
| `wfg969.jsonl` | 64,282 | G2a | Per-leg selector flags on the four-panel extract |
| `res_g2_cat90.jsonl` | 12 | G2b | 90c+ tables by panel and leg category |
| `res_g3_final_cells.jsonl` | 12 | G3 | Cells the selector holds at the end of the graded window |
| `res_g3b_mlbf_cells.json` | 1 | G3b | MLB feature cells the hindsight selector picks |
| `fixture_starts.jsonl`, `fixture_expected_chk.jsonl` | 12, 12 | fork | Fixture and jq-derived expected features for the Python test |
| `*_bandfix_chk.*`, `st969_dedupe_chk.jsonl` | | fork | Desk-check re-runs (defects D1, D2); the originals are untouched |
| `cla969_repo_feature_audit.py`, `test_cla969_repo_feature_audit.py` | | fork | Unexecuted port and tests |

## Programs

### S1. Per-start table and as-of features → `st969.jsonl`

```
jq -s -c 'def l2c($n;$k): (((($n+1)|lgamma) - (($k+1)|lgamma) - (($n - $k + 1)|lgamma)) / (2|log)); def h2($p): if (0 >= $p) or ($p >= 1) then 0 else ((0 - ($p*($p|log) + (1 - $p)*((1 - $p)|log))) / (2|log)) end; group_by([.date, .gp, .pid]) | map({d:.[0].date, gp:.[0].gp, pid:.[0].pid, kk:.[0].kk, pa:.[0].pa, ks:.[0].ks, bfe:.[0].bfe, rest:.[0].rest, nr:length, ek:(map(.m)|add), hits:(map(.y)|add)}) | group_by(.d) | reduce .[] as $G ({P:{}, LK:0, LPA:0, out:[]}; . as $S | .out += [ $G[] | . as $s | ($S.P[($s.pid|tostring)] // []) as $h | ($h|length) as $n | (($h|map(.k)|add) // 0) as $K | (($h|map(.pa)|add) // 0) as $PA | (if $S.LPA > 0 then ($S.LK / $S.LPA) else null end) as $plg | $s + {np:$n, cK:$K, cPA:$PA, plg:$plg} + (if ($n > 2) and ($PA > 39) and ($plg != null) and ($K > 0) then (($K / $PA) as $rt | {rt:$rt, zk:(($K - $PA*$plg) / (($PA*$plg*(1 - $plg))|sqrt)), drc:(l2c($PA;$K) / $PA), h2:h2($rt), drm:(($h|map(select(.pa > 0)|(l2c(.pa;.k) / .pa))|add) / ($h|map(select(.pa > 0))|length)), disp:((($h|map((.k - .pa*$rt)|(. * .))|add)) / ($PA*$rt*(1 - $rt))), elo:(($h|reduce .[] as $x ({e:0,w:0}; {e:(.e*0.7 + $x.R), w:(.w*0.7 + 1)}))|(.e / .w)), rmean:(($h|map(.R)|add) / $n)}) else {rt:null, zk:null, drc:null, h2:null, drm:null, disp:null, elo:null, rmean:null} end) ] | reduce $G[] as $s (.; .P[($s.pid|tostring)] += [{k:$s.kk, pa:$s.pa, R:($s.hits - $s.ek)}] | .LK += $s.kk | .LPA += $s.pa)) | .out[]' S/in_p934_legs.jsonl > S/st969.jsonl
```

Feature definitions (all from starts on strictly earlier dates; a pitcher needs 3 prior starts and 40 prior batters):

- `zk`: Bernoulli suppression on strikeouts, as a z-score: `(K − PA·p_lg) / sqrt(PA·p_lg·(1 − p_lg))`, `p_lg` = league strikeouts per batter on earlier dates.
- `drc`: the repo's Drama share on the cumulative line, `log2 C(PA, K) / PA`; `h2` is the binary entropy of `K/PA`.
- `drm`: mean over prior starts of `log2 C(pa_i, k_i) / pa_i`.
- `disp`: `Σ (k_i − pa_i·rate)² / (PA·rate·(1 − rate))`, 1 = binomial.
- `elo`: market-residual rating, `R_i = ladder hits − Σ mids` per start, exponentially weighted with decay 0.7 per start (latest start weight 1); `rmean` is the plain mean.

### S1 check (coverage, correlations, cuts)

```
jq -s -c 'def corr($a;$b): ($a|length) as $n | (($a|add)/$n) as $ma | (($b|add)/$n) as $mb | ([range(0;$n)|(($a[.] - $ma)*($b[.] - $mb))]|add) as $c | ([range(0;$n)|(($a[.] - $ma)|(. * .))]|add) as $va | ([range(0;$n)|(($b[.] - $mb)|(. * .))]|add) as $vb | ($c / (($va*$vb)|sqrt)); def q($p): sort | .[((length - 1) * $p | floor)]; . as $A | map(select(.zk != null)) as $F | ($F|map(select(.d < "2026-05-01"))) as $T | {starts:($A|length), dates:($A|map(.d)|unique|length), d0:($A|map(.d)|min), d1:($A|map(.d)|max), pitchers:($A|map(.pid)|unique|length), feat:($F|length), feat_pre_may:($T|length), feat_may_on:($F|map(select(.d > "2026-04-30"))|length), sum_kk:($A|map(.kk)|add), sum_pa:($A|map(.pa)|add), mean_ek:(($A|map(.ek)|add)/($A|length)), mean_hits:(($A|map(.hits)|add)/($A|length)), c_drc_h2:corr($F|map(.drc); $F|map(.h2)), c_drc_rt:corr($F|map(.drc); $F|map(.rt)), c_drm_rt:corr($F|map(.drm); $F|map(.rt)), c_zk_rt:corr($F|map(.zk); $F|map(.rt)), c_zk_ks:corr($F|map(.zk); $F|map(.ks)), c_elo_zk:corr($F|map(.elo); $F|map(.zk)), c_disp_rt:corr($F|map(.disp); $F|map(.rt)), c_elo_rmean:corr($F|map(.elo); $F|map(.rmean)), cuts_pre_may:{zk:[($T|map(.zk)|q(0.3333)), ($T|map(.zk)|q(0.6667))], elo:[($T|map(.elo)|q(0.3333)), ($T|map(.elo)|q(0.6667))], disp:[($T|map(.disp)|q(0.3333)), ($T|map(.disp)|q(0.6667))], drm:[($T|map(.drm)|q(0.3333)), ($T|map(.drm)|q(0.6667))]}, all_q:{zk:[($F|map(.zk)|q(0.1)), ($F|map(.zk)|q(0.5)), ($F|map(.zk)|q(0.9))], elo:[($F|map(.elo)|q(0.1)), ($F|map(.elo)|q(0.5)), ($F|map(.elo)|q(0.9))], disp:[($F|map(.disp)|q(0.1)), ($F|map(.disp)|q(0.5)), ($F|map(.disp)|q(0.9))], drc:[($F|map(.drc)|q(0.1)), ($F|map(.drc)|q(0.5)), ($F|map(.drc)|q(0.9))]}, mean_R:(($A|map(.hits - .ek)|add)/($A|length)), plg_last:($A|last|.plg)}' S/st969.jsonl
```

Printed: 4,075 starts, 184 dates (2026-03-25 to 2026-09-27), 252 pitchers; 3,356 starts with features (315 before May, 3,041 from May); 20,206 strikeouts in 91,833 batters; mean ladder sum 2.7255 against mean ladder hits 2.7480 (mean residual +0.0224); league rate on the last date 0.2201.
Correlations: Drama share with binary entropy 0.9927, with the strikeout rate 0.9731; mean per-start Drama with the rate 0.9613; `zk` with the rate 0.9445 and with the stored as-of rate `ks` 0.9449; `elo` with `zk` 0.3304; `disp` with the rate 0.1450; `elo` with `rmean` 0.7333.
Pre-May tercile cuts: `zk` −0.5397931058398433 / 0.6211249843083362; `elo` −0.49853881278538836 / 0.3769719699960522; `disp` 0.4580627705627707 / 0.84058795637743; `drm` 0.5990007915512094 / 0.6789699075227911.

### S2. Join and fold → `l969.jsonl`

```
cat S/st969.jsonl S/in_p934_legs.jsonl | jq -n -c 'def ter($x;$a;$b): if $x == null then null elif $a > $x then "L" elif $x > $b then "H" else "M" end; reduce inputs as $r ({F:{}, L:[]}; if ($r|has("cPA")) then .F[($r.d + "|" + ($r.gp|tostring) + "|" + ($r.pid|tostring))] = $r else .L += [$r] end) | .F as $F | .L[] | . as $l | $F[($l.date + "|" + ($l.gp|tostring) + "|" + ($l.pid|tostring))] as $f | (if $l.m >= 0.5 then "F" else "C" end) as $sd | (if $sd == "F" then $l.m else (1 - $l.m) end) as $p | {d:$l.date, mo:$l.date[0:7], gp:$l.gp, pid:$l.pid, r:$l.r, y:$l.y, m:$l.m, bid:$l.bid, ask:$l.ask, sd:$sd, p:$p, hit:(if $sd == "F" then $l.y else (1 - $l.y) end), q:(if $sd == "F" then $l.ask else (1 - $l.bid) end), band:(if $p >= 0.96 then "96+" elif $p >= 0.93 then "93-96" elif $p >= 0.90 then "90-93" elif $p >= 0.85 then "85-90" else "lt85" end), np:$f.np, zk:$f.zk, elo:$f.elo, disp:$f.disp, drm:$f.drm, rt:$f.rt, ks:$l.ks, bfe:$l.bfe, tz:ter($f.zk; -0.5397931058398433; 0.6211249843083362), te:ter($f.elo; -0.49853881278538836; 0.3769719699960522), td:ter($f.disp; 0.4580627705627707; 0.84058795637743), tm:ter($f.drm; 0.5990007915512094; 0.6789699075227911)}' > S/l969.jsonl
```

### A1. Bucket tables → `res_a1_buckets.json`

```
jq -s -c 'def cl: . as $R | ($R|length) as $n | (($R|map(.hit)|add)/$n) as $h | (($R|map(.p)|add)/$n) as $p | (($R|map(.q)|add)/$n) as $q | ($R|group_by(.d)|map((map(.hit - .p)|add)|(. * .))|add|sqrt) as $s | {n:$n, starts:($R|map([.d,.gp,.pid]|tostring)|unique|length), dates:($R|map(.d)|unique|length), hit:(($h*1000|round)/10), mid:(($p*1000|round)/10), ask:(($q*1000|round)/10), ex:((($h - $p)*1000|round)/10), z:(if $s > 0 then (((($h - $p)*$n/$s)*100|round)/100) else null end)}; (map(select(.d > "2026-04-30"))|length) as $ntest | map(select((.d > "2026-04-30") and (.band != "lt85"))) | map(. + {cls:(.sd + (if .p >= 0.90 then "90" else "85" end))}) as $T | {rows_all:length, ntest:$ntest, base:($T|group_by(.cls)|map({k:.[0].cls} + cl)), bands:($T|group_by([.sd,.band])|map({k:(.[0].sd + .[0].band)} + cl)), nofeat:($T|map(select(.tz == null))|group_by(.cls)|map({k:.[0].cls} + cl)), tz:($T|map(select(.tz != null))|group_by([.cls,.tz])|map({k:(.[0].cls + "|" + .[0].tz)} + cl)), te:($T|map(select(.te != null))|group_by([.cls,.te])|map({k:(.[0].cls + "|" + .[0].te)} + cl)), td:($T|map(select(.td != null))|group_by([.cls,.td])|map({k:(.[0].cls + "|" + .[0].td)} + cl)), tm:($T|map(select(.tm != null))|group_by([.cls,.tm])|map({k:(.[0].cls + "|" + .[0].tm)} + cl))}' S/l969.jsonl > S/res_a1_buckets.json
```

Printed (`rows_all` is the number of test legs at 85c+, 8,407; `ntest` 22,335 is every May–Sep leg): C85 1,831 legs 87.1 vs 87.5 (z −0.53); C90 3,855 legs 92.5 vs 93.5 (−1.0, z −2.12); F85 1,321 legs 86.7 vs 87.5 (z −0.77); F90 1,400 legs 92.9 vs 92.1 (+0.8, z 1.21). Largest feature cell: `td` C90|H 2,105 legs −2.0 (z −2.78), with C90|M +0.8 and C90|L −2.1 beside it. Full output is in the file.

### A1b. Slopes → `res_a1b_slopes.json`

```
jq -s -c 'def sl(f): . as $R | ($R|length) as $n | (($R|map(f)|add)/$n) as $mx | ($R|map((f - $mx)|(. * .))|add) as $sxx | ($R|map((f - $mx)*(.y - .m))|add) as $sxu | ($R|group_by(.d)|map((map((f - $mx)*(.y - .m))|add)|(. * .))|add|sqrt) as $s | {n:$n, sd:((($sxx/$n)|sqrt)*1000|round|(. / 1000)), b_sd_pp:(((($sxu/$sxx)*(($sxx/$n)|sqrt))*10000|round)/100), z:((($sxu/$s)*100|round)/100)}; map(select((.d > "2026-04-30") and (.zk != null))) | map(. + {cls:(if .band == "lt85" then "MID" else (.sd + (if .p >= 0.90 then "90" else "85" end)) end)}) | group_by(.cls) | map({cls:.[0].cls, zk:sl(.zk), elo:sl(.elo), disp:sl(.disp), drm:sl(.drm), ks:sl(.ks)})' S/l969.jsonl > S/res_a1b_slopes.json
```

Printed: 25 slopes on the YES residual, largest |z| 1.79 (`elo` on F85, −1.69 pp per SD); `elo` on F90 −1.04 pp (z −1.43).

### A2. Walk-forward cell haircut → `wf969.jsonl`, `res_a2_wf_haircut.jsonl`

Build:

```
jq -s -c 'def ks: [.cls, (.cls + "|z" + (.tz // "N")), (.cls + "|e" + (.te // "N")), (.cls + "|d" + (.td // "N")), (.cls + "|m" + (.tm // "N"))]; map(select(.band != "lt85")) | map(. + {cls:(.sd + (if .p >= 0.90 then "90" else "85" end)), e:(.hit - .p)}) | group_by(.d) | reduce .[] as $G ({S:{}, out:[]}; . as $St | .out += [$G[] | . as $l | ($l|ks) as $K | {d:$l.d, cls:$l.cls, band:$l.band, p:$l.p, hit:$l.hit, q:$l.q, gp:$l.gp, pid:$l.pid, r:$l.r, tz:$l.tz, te:$l.te, td:$l.td, tm:$l.tm, hc:[$K[] | ($St.S[.] // [0,0]) | (.[0] / (.[1] + 200))], nn:[$K[] | ($St.S[.] // [0,0]) | .[1]]}] | reduce $G[] as $l (.; reduce ($l|ks)[] as $k (.; .S[$k] = [((.S[$k][0] // 0) + $l.e), ((.S[$k][1] // 0) + 1)]))) | .out[]' S/l969.jsonl > S/wf969.jsonl
```

Summary:

```
jq -s -c 'def clip: if . > 0.995 then 0.995 elif 0.005 > . then 0.005 else . end; def dz(f): . as $R | ($R|length) as $n | ($R|map(f)|add) as $s | ($R|group_by(.d)|map((map(f)|add)|(. * .))|add|sqrt) as $se | {d4:(($s/$n*1000000|round)/100), z:(if $se > 0 then (($s/$se*100|round)/100) else null end)}; map(select(.d > "2026-04-30")) | map(. as $l | . + {b:(($l.hit - $l.p)|(. * .)), ba:[$l.hc[] | (($l.p + .)|clip) | (($l.hit - .)|(. * .))]}) | (group_by(.cls) + [.]) | map({k:(if (map(.cls)|unique|length) == 1 then .[0].cls else "ALL" end), n:length, brier_mid:(((map(.b)|add)/length*100000|round)/100000), cls_only:dz(.ba[0] - .b), zk:dz(.ba[1] - .b), elo:dz(.ba[2] - .b), disp:dz(.ba[3] - .b), drm:dz(.ba[4] - .b), zk_vs_cls:dz(.ba[1] - .ba[0]), elo_vs_cls:dz(.ba[2] - .ba[0]), disp_vs_cls:dz(.ba[3] - .ba[0]), drm_vs_cls:dz(.ba[4] - .ba[0])}) | .[]' S/wf969.jsonl > S/res_a2_wf_haircut.jsonl
```

Printed, ALL row (8,407 legs, mid Brier 0.08525; `d4` = Brier change × 10⁴, positive = worse than the mid): class only +0.37 (z 0.61), `zk` +0.67 (0.98), `elo` +0.91 (1.28), `disp` +0.44 (0.52), `drm` +0.47 (0.70); against class only +0.30, +0.54, +0.07, +0.10.

### A2c. Walk-forward continuous slope → `wfc969.jsonl`, `res_a2c_wf_slope.jsonl`

```
jq -s -c 'def clip: if . > 0.995 then 0.995 elif 0.005 > . then 0.005 else . end; def ft: [.zk, .elo, .disp, .drm]; def prd($s; $x; $m): if ($x == null) or ($s == null) or (30 > $s[0]) then $m else ($s[0]) as $n | ($s[1]/$n) as $mx | ($s[4] - $s[1]*$s[2]/$n) as $sxu | ($s[3] - $s[1]*$s[1]/$n) as $sxx | if $sxx > 0 then (($m + ($sxu/($sxx*(1 + 200/$n)))*($x - $mx))|clip) else $m end end; map(select(.p >= 0.85)) | map(. + {cls:(.sd + (if .p >= 0.90 then "90" else "85" end))}) | group_by(.d) | reduce .[] as $G ({S:{}, out:[]}; . as $St | .out += [$G[] | . as $l | ($l|ft) as $X | {d:$l.d, cls:$l.cls, sd:$l.sd, y:$l.y, m:$l.m, pc:[range(0;4) as $i | prd($St.S[($l.cls + "|" + ($i|tostring))]; $X[$i]; $l.m)], ps:[range(0;4) as $i | prd($St.S[($l.sd + "|" + ($i|tostring))]; $X[$i]; $l.m)]}] | reduce $G[] as $l (.; ($l|ft) as $X | reduce range(0;4) as $i (.; if $X[$i] == null then . else reduce (($l.cls + "|" + ($i|tostring)), ($l.sd + "|" + ($i|tostring))) as $k (.; (.S[$k] // [0,0,0,0,0]) as $s | .S[$k] = [($s[0] + 1), ($s[1] + $X[$i]), ($s[2] + ($l.y - $l.m)), ($s[3] + $X[$i]*$X[$i]), ($s[4] + $X[$i]*($l.y - $l.m))]) end))) | .out[]' S/l969.jsonl > S/wfc969.jsonl
```

```
jq -s -c 'def dz(f): . as $R | ($R|length) as $n | ($R|map(f)|add) as $s | ($R|group_by(.d)|map((map(f)|add)|(. * .))|add|sqrt) as $se | {d4:(($s/$n*1000000|round)/100), z:(if $se > 0 then (($s/$se*100|round)/100) else null end)}; def sq: (. * .); map(select(.d > "2026-04-30")) | ((group_by(.cls) | map({k:.[0].cls, n:length, zk:dz(((.y - .pc[0])|sq) - ((.y - .m)|sq)), elo:dz(((.y - .pc[1])|sq) - ((.y - .m)|sq)), disp:dz(((.y - .pc[2])|sq) - ((.y - .m)|sq)), drm:dz(((.y - .pc[3])|sq) - ((.y - .m)|sq))})) + (group_by(.sd) | map({k:("side_" + .[0].sd), n:length, zk:dz(((.y - .ps[0])|sq) - ((.y - .m)|sq)), elo:dz(((.y - .ps[1])|sq) - ((.y - .m)|sq)), disp:dz(((.y - .ps[2])|sq) - ((.y - .m)|sq)), drm:dz(((.y - .ps[3])|sq) - ((.y - .m)|sq))}))) | .[]' S/wfc969.jsonl > S/res_a2c_wf_slope.jsonl
```

Printed: 24 arms, 21 worse than the mid. The three that improve are not significant: `elo` on F85 −1.18 (z −0.39), `elo` on side F −0.76 (z −0.56), `drm` on C85 −0.02. `zk` on side F is +1.10 worse (z 2.14); `disp` on C90 +0.28 worse (z 2.10).

### A4. 16-leg slate replay → `res_a4_slates16.json`

```
jq -s -c 'def top($k): group_by([.gp,.pid]) | map(max_by(.p + (if $k > 4 then 0 else .hc[$k] end))) | sort_by(0 - (.p + (if $k > 4 then 0 else .hc[$k] end))) | .[0:16]; def pt(f): . as $R | ($R|length) as $n | (($R|map(f)|add)/$n) as $m | (($R|map((f - $m)|(. * .))|add)/($n - 1)|sqrt) as $s | {mean:(($m*1000|round)/1000), t:(if $s > 0 then (($m/($s/($n|sqrt))*100|round)/100) else null end)}; map(select(.d > "2026-04-30")) | group_by(.d) | map(. as $D | select(($D|group_by([.gp,.pid])|length) >= 16) | {d:$D[0].d, ns:($D|group_by([.gp,.pid])|length), base:($D|top(9)|map(.hit)|add), pm:($D|top(9)|map(.p)|add), ask:($D|top(9)|map(.q)|add), a0:($D|top(0)|map(.hit)|add), a1:($D|top(1)|map(.hit)|add), a2:($D|top(2)|map(.hit)|add), a3:($D|top(3)|map(.hit)|add), a4:($D|top(4)|map(.hit)|add), minp:($D|top(9)|map(.p)|min)}) | {slates:length, legs:(length*16), mean_starts:((map(.ns)|add)/length), base_hits:(map(.base)|add), exp_mid:((map(.pm)|add)*10|round|(. / 10)), exp_ask:((map(.ask)|add)*10|round|(. / 10)), hits_cls:(map(.a0)|add), hits_zk:(map(.a1)|add), hits_elo:(map(.a2)|add), hits_disp:(map(.a3)|add), hits_drm:(map(.a4)|add), perfect:{base:(map(select(.base == 16))|length), cls:(map(select(.a0 == 16))|length), zk:(map(select(.a1 == 16))|length), elo:(map(select(.a2 == 16))|length), disp:(map(select(.a3 == 16))|length), drm:(map(select(.a4 == 16))|length)}, d_zk:pt(.a1 - .base), d_elo:pt(.a2 - .base), d_disp:pt(.a3 - .base), d_drm:pt(.a4 - .base), d_cls:pt(.a0 - .base), mean_min_p:((map(.minp)|add)/length), dist_base:(group_by(.base)|map([.[0].base, length]))}' S/wf969.jsonl > S/res_a4_slates16.json
```

Printed: 123 slates, 1,968 legs, 24.1 eligible starts per slate; mid ranking 1,847 hits (expected 1,866.7 at the mid, 1,885.8 at the ask), 40 perfect slips; class only 1,841 (39), `zk` 1,852 (39; paired t 0.93), `elo` 1,842 (35; t −0.76), `disp` 1,841 (37; t −0.90), `drm` 1,844 (37; t −0.58). Hits per slate under the mid ranking: 12 ×1, 13 ×7, 14 ×21, 15 ×54, 16 ×40. See defect D3 for the tie-break range.

### A5. Consensus → `res_a5_consensus.json`

```
cat R/CLA-962_scripts/m3_wf.jsonl S/l969.jsonl | jq -n -c 'def cl: . as $R | ($R|length) as $n | if $n == 0 then {n:0} else (($R|map(.hit)|add)/$n) as $h | (($R|map(.p)|add)/$n) as $p | ($R|group_by(.d)|map((map(.hit - .p)|add)|(. * .))|add|sqrt) as $s | {n:$n, dates:($R|map(.d)|unique|length), hit:(($h*1000|round)/10), mid:(($p*1000|round)/10), ex:((($h - $p)*1000|round)/10), z:(if $s > 0 then (((($h - $p)*$n/$s)*100|round)/100) else null end)} end; reduce inputs as $r ({M:{}, L:[]}; if ($r|has("lam")) then .M[($r.d + "|" + ($r.g|tostring) + "|" + ($r.pid|tostring) + "|" + ($r.r|tostring))] = [$r.pm, $r.ic] else .L += [$r] end) | .M as $M | [.L[] | select(.p >= 0.85) | . as $l | $M[($l.d + "|" + ($l.gp|tostring) + "|" + ($l.pid|tostring) + "|" + ($l.r|tostring))] as $x | select($x != null) | . + {pmf:(if .sd == "F" then $x[0] else (1 - $x[0]) end), icf:(if .sd == "F" then $x[1] else (1 - $x[1]) end)}] | . as $J | {joined:($J|length), F:($J|map(select(.sd == "F"))|{mid90:(map(select(.p >= 0.90))|cl), agree2:(map(select((.p >= 0.90) and (.pmf >= 0.90)))|cl), agree3:(map(select((.p >= 0.90) and (.pmf >= 0.90) and (.icf >= 0.90)))|cl), mid_only:(map(select((.p >= 0.90) and (0.90 > .pmf)))|cl), model_only:(map(select((0.90 > .p) and (.pmf >= 0.90)))|cl), neither_85_90:(map(select((0.90 > .p) and (0.90 > .pmf)))|cl)}), C:($J|map(select(.sd == "C"))|{mid90:(map(select(.p >= 0.90))|cl), agree2:(map(select((.p >= 0.90) and (.pmf >= 0.90)))|cl), agree3:(map(select((.p >= 0.90) and (.pmf >= 0.90) and (.icf >= 0.90)))|cl), mid_only:(map(select((.p >= 0.90) and (0.90 > .pmf)))|cl), model_only:(map(select((0.90 > .p) and (.pmf >= 0.90)))|cl), neither_85_90:(map(select((0.90 > .p) and (0.90 > .pmf)))|cl)})}' > S/res_a5_consensus.json
```

Printed (8,401 joined legs). Floors: mid 90c+ 1,400 legs 92.9 vs 92.1; two agree 1,056 legs 92.7 vs 92.3 (+0.4); three agree 918 legs 92.3 vs 92.4 (−0.1); mid only 344 legs 93.6 vs 91.6 (+2.0, z 1.57); model only (mid 85–90c) 456 legs 85.7 vs 88.0 (−2.2, z −1.38). Ceilings: mid 90c+ 3,851 legs 92.5 vs 93.5; two agree 2,664 legs 93.2 vs 94.0 (−0.7); three agree 2,357 legs 93.3 vs 94.0 (−0.8); mid only 1,187 legs 90.8 vs 92.5 (−1.7, z −1.87); model only 429 legs 86.2 vs 87.9 (−1.6).

### G. Hindsight against walk-forward bin selector, five panels → `res_g_selector_audit.jsonl`

```
cat R/CLA-952_scripts/u_all.jsonl S/l969.jsonl | jq -s -c 'def zz: if (.[2] >= 30) and (.[1] > 0) then (.[0] / (.[1]|sqrt)) else 0 end; def bnd($p): if $p >= 0.96 then "96+" elif $p >= 0.93 then "93-96" elif $p >= 0.90 then "90-93" elif $p >= 0.85 then "85-90" else "80-85" end; def st: . as $A | ($A|length) as $n | if $n == 0 then {n:0} else ($A|map(.e)|add) as $se | ($A|group_by(.d)|map((map(.e)|add)|(. * .))|add|sqrt) as $s | {n:$n, dates:($A|group_by(.d)|length), ex_pp:(($se/$n*10000|round)/100), z:(if $s > 0 then (($se/$s*100|round)/100) else null end)} end; map(if has("src") then {src, d, p:.m, e:(.y - .m), cells:[(.cls + "|" + bnd(.m))]} elif (.p >= 0.85) then (. as $l | {src:"mlbF", d, p, e:(.hit - .p), cells:[(["z", $l.tz], ["e", $l.te], ["d", $l.td], ["m", $l.tm]) | select(.[1] != null) | (.[0] + .[1] + "|" + $l.sd + "|" + $l.band)]}) else empty end) | group_by(.src) | map(. as $R | ($R|group_by(.d)) as $G | (reduce $G[] as $g ({S:{}, out:[]}; . as $St | .out += [$g[] | . as $l | ([$l.cells[] | ($St.S[.] // [0,0,0]) | zz]) as $Z | {d:$l.d, e:$l.e, b:((($Z|length) > 0) and (($Z|max) >= 2)), v:((($Z|length) > 0) and ((0 - 2) >= ($Z|min)))}] | reduce $g[] as $l (.; reduce $l.cells[] as $k (.; .S[$k] = [((.S[$k][0] // 0) + $l.e), ((.S[$k][1] // 0) + ($l.p*(1 - $l.p))), ((.S[$k][2] // 0) + 1)])))) as $W | ($W.S | to_entries | map(select(.value[2] >= 30) | {k:.key, n:.value[2], z:(.value|zz)})) as $C | (reduce ($C[]|select(.z >= 2)|.k) as $k ({}; .[$k] = true)) as $HB | (reduce ($C[]|select((0 - 2) >= .z)|.k) as $k ({}; .[$k] = true)) as $HV | {src:$R[0].src, legs:($R|length), dates:($G|length), d0:$G[0][0].d, cells30:($C|length), hind_boost_cells:($HB|length), hind_veto_cells:($HV|length), all:($R|st), hind_boost:($R|map(select(.cells|any($HB[.] == true)))|st), hind_veto:($R|map(select(.cells|any($HV[.] == true)))|st), wf_boost:($W.out|map(select(.b))|st), wf_veto:($W.out|map(select(.v))|st), wf_neither:($W.out|map(select((.b|not) and (.v|not)))|st), top_cells:($C|sort_by(.z)|[first, last])}) | .[]' > S/res_g_selector_audit.jsonl
```

Printed (excess against the mid in points, date-clustered z):

| Panel | Legs | Cells n ≥ 30 | Hindsight boost | Hindsight veto | Walk-forward boost | Walk-forward veto | Neither |
|---|---:|---:|---|---|---|---|---|
| mlb (class × band) | 12,543 | 9 | 0 cells | 1 cell, 1,922 legs −1.27 (z −1.79) | 233 legs +1.11 (0.45) | 18 legs +8.28 (1.37) | −0.50 |
| mlbF (feature × tercile × side × band) | 9,714 | 84 | 0 cells | 5 cells, 2,523 legs −2.01 (−3.11) | 133 legs −3.47 (−1.06) | 1,611 legs −0.71 (−0.91) | −0.27 |
| per | 27,919 | 30 | 1 cell, 378 legs +3.85 (2.51) | 4 cells, 3,839 legs −1.52 (−2.44) | 922 legs −1.15 (−1.13) | 3,318 legs −0.26 (−0.34) | +0.06 |
| plc | 3,932 | 18 | 0 cells | 3 cells, 413 legs −5.88 (−2.14) | 77 legs −0.12 (−0.42) | 132 legs −1.83 (−0.62) | −0.39 |
| trk | 19,888 | 37 | 2 cells, 1,813 legs +2.11 (2.32) | 1 cell, 209 legs −3.32 (−1.44) | 1,434 legs +0.54 (0.53) | 738 legs +0.35 (0.34) | +0.18 |

### Pooled G (four independent panels; `mlb` left out because `mlbF` holds the same legs)

```
jq -s -c 'map(select(.src != "mlb")) as $P | def pool(f): ($P|map(f|select(.n > 0)|select(.z != null and .z != 0)|{S:(.n*.ex_pp), n:.n, se:((.n*.ex_pp)/.z)})) as $X | {n:($X|map(.n)|add), ex_pp:((($X|map(.S)|add)/($X|map(.n)|add)*100|round)/100), z:((($X|map(.S)|add)/(($X|map(.se*.se)|add)|sqrt)*100|round)/100)}; {panels:($P|map(.src)), cells30:($P|map(.cells30)|add), hind_boost_cells:($P|map(.hind_boost_cells)|add), hind_veto_cells:($P|map(.hind_veto_cells)|add), hind_boost:pool(.hind_boost), wf_boost:pool(.wf_boost), hind_veto:pool(.hind_veto), wf_veto:pool(.wf_veto), wf_neither:pool(.wf_neither)}' S/res_g_selector_audit.jsonl
```

Printed: 169 cells, 3 hindsight boost cells and 13 hindsight veto cells. Hindsight boost 2,191 legs +2.41 (z 3.02); walk-forward boost 2,566 legs −0.29 (z −0.42). Hindsight veto 6,984 legs −2.01 (z −4.46); walk-forward veto 5,799 legs −0.34 (z −0.67). Neither 53,088 legs +0.02 (z 0.09).

### G2a. Per-leg selector flags on the four-panel extract → `wfg969.jsonl`

```
jq -s -c 'def zz: if (.[2] >= 30) and (.[1] > 0) then (.[0] / (.[1]|sqrt)) else 0 end; def bnd($p): if $p >= 0.96 then "96+" elif $p >= 0.93 then "93-96" elif $p >= 0.90 then "90-93" elif $p >= 0.85 then "85-90" else "80-85" end; map({src:.src, d:.d, ct:.cat, p:.m, e:(.y - .m), cell:(.cls + "|" + bnd(.m))}) | group_by(.src) | map(group_by(.d) | reduce .[] as $g ({S:{}, out:[]}; . as $St | .out += [$g[] | . as $l | (($St.S[$l.cell] // [0,0,0])|zz) as $z | {src:$l.src, d:$l.d, ct:$l.ct, p:$l.p, e:$l.e, cell:$l.cell, b:($z >= 2), v:((0 - 2) >= $z)}] | reduce $g[] as $l (.; ($l.cell) as $k | .S[$k] = [((.S[$k][0] // 0) + $l.e), ((.S[$k][1] // 0) + ($l.p*(1 - $l.p))), ((.S[$k][2] // 0) + 1)])) | .out[]) | .[]' R/CLA-952_scripts/u_all.jsonl > S/wfg969.jsonl
```

### G2b. 90c+ tables by panel and category → `res_g2_cat90.jsonl`

```
jq -s -c 'def st: . as $A | ($A|length) as $n | if $n == 0 then {n:0} else ($A|map(.e)|add) as $se | ($A|group_by(.d)|map((map(.e)|add)|(. * .))|add|sqrt) as $s | {n:$n, dates:($A|group_by(.d)|length), mid:((($A|map(.p)|add)/$n*1000|round)/10), hit:(((($A|map(.p)|add) + $se)/$n*1000|round)/10), ex_pp:(($se/$n*10000|round)/100), z:(if $s > 0 then (($se/$s*100|round)/100) else null end)} end; map(select(.p >= 0.90)) | group_by([.src, .ct]) | map({src:.[0].src, ct:.[0].ct, base:st, wf_boost:(map(select(.b))|st), wf_veto:(map(select(.v))|st)}) | .[]' S/wfg969.jsonl > S/res_g2_cat90.jsonl
```

Printed base rows (legs, mid, hit, excess, z): mlb CEIL 4,502, 93.5, 92.6, −0.89, −2.03; mlb FLOOR 1,543, 92.1, 93.0, +0.89, 1.45; per ML 1,596, 95.6, 95.1, −0.47, −0.81; per TAIL 10,949, 92.6, 92.1, −0.42, −1.12; plc CEIL 1,068, 92.3, 93.4, +1.08, 1.41; plc FLOOR 405, 92.1, 89.4, −2.70, −1.34; plc PFLOOR 346, 93.5, 89.3, −4.23, −1.67; plc TAIL 216, 95.0, 94.0, −0.99 (1 date); trk CEIL 3,247, 93.2, 93.7, +0.53, 1.17; trk FLOOR 914, 92.5, 92.2, −0.23, −0.35; trk ML 147, 96.1, 97.3, +1.18, 1.00; trk TAIL 5,375, 94.3, 94.5, +0.20, 0.48. The flagged columns are in the file; they change under defect D1 (see below).

### G3. End-state cells → `res_g3_final_cells.jsonl`

```
jq -s -c 'group_by([.src, .cell]) | map(select(length >= 30) | (map(.e)|add) as $se | (map(.p*(1 - .p))|add) as $v | {src:.[0].src, cell:.[0].cell, n:length, dates:(group_by(.d)|length), ex_pp:(($se/length*10000|round)/100), z:(($se/($v|sqrt)*100|round)/100), zc:((group_by(.d)|map((map(.e)|add)|(. * .))|add|sqrt) as $s | (($se/$s*100|round)/100))}) | map(select((.z >= 2) or ((0 - 2) >= .z))) | .[]' S/wfg969.jsonl > S/res_g3_final_cells.jsonl
```

Printed: 12 cells (mlb 1, per 5, plc 3, trk 3); three of them keep |z| ≥ 2 when clustered by date.

### G3b. MLB feature cells → `res_g3b_mlbf_cells.json`

```
jq -s -c 'map(select(.p >= 0.85) | . as $l | (["z", $l.tz], ["e", $l.te], ["d", $l.td], ["m", $l.tm]) | select(.[1] != null) | {cell:(.[0] + .[1] + "|" + $l.sd + "|" + $l.band), d:$l.d, e:($l.hit - $l.p), p:$l.p}) | group_by(.cell) | map(select(length >= 30) | (map(.e)|add) as $se | (map(.p*(1 - .p))|add) as $v | {cell:.[0].cell, n:length, dates:(group_by(.d)|length), ex_pp:(($se/length*10000|round)/100), z:(($se/($v|sqrt)*100|round)/100), zc:((group_by(.d)|map((map(.e)|add)|(. * .))|add|sqrt) as $s | (($se/$s*100|round)/100))}) | {cells30:length, zc_ge2:(map(select(.zc >= 2))|length), zc_le2:(map(select((0 - 2) >= .zc))|length), z_ge2:(map(select(.z >= 2))|length), z_le2:(map(select((0 - 2) >= .z))|length), list:map(select((.z >= 2) or ((0 - 2) >= .z)))}' S/l969.jsonl > S/res_g3b_mlbf_cells.json
```

Printed: 84 cells; leg-level z ≥ 2 in 0 and ≤ −2 in 5; clustered z ≥ 2 in 2 and ≤ −2 in 4.

### Dec 27–29 period cell count (outcome-free)

```
jq -s -c 'def bnd($p): if $p >= 0.96 then "96+" elif $p >= 0.93 then "93-96" elif $p >= 0.90 then "90-93" elif $p >= 0.85 then "85-90" else "80-85" end; {rows:length, slates:(map(.slate)|unique), has_result:(map(select(.result != null))|length), qc:(group_by(.quote_class)|map([.[0].quote_class, length])), cells:(map(select((.p_leg >= 0.8) and (.quote_class == "tight")) | {c:((.sport|ascii_downcase) + "/" + .market + "/" + (if .side == "yes" then "Y" else "N" end) + "|" + bnd(.p_leg)), p:.p_leg}) | group_by(.c) | map({c:.[0].c, n:length, exp_hit:(((map(.p)|add)*10|round)/10)}))}' R/CLA-957_scripts/shadow_fwd_dec27_29.jsonl
```

Printed: 2,583 rows on three slates, 0 with a result, 2,537 tight quotes. Cells used by the report: nba/SPREAD/N 90–93 254 legs (231.9 expected hits), 93–96 245 (230.3), 96+ 25 (24.1); nba/TEAMTOTAL/Y 85–90 50 (43.8); nba/TOTAL/N 93–96 63 (59.1); nba/TOTAL/Y 96+ 4 (3.8); nhl/SPREAD/N 90–93 40 (36.5).

## jq traps hit in this session

- `python3 -c "print(1)"`: "This command requires approval". No Python ran.
- The first G2 program failed to compile ("syntax error, unexpected ':'" and "May need parentheses around object key expression"). It compiled once `.S[$l.cell][0]` was replaced by binding `($l.cell) as $k` and writing `.S[$k][0]`, and the `$l + {b: …, v: …}` merge was replaced by an explicit object. Three one-line probes of the other new constructs all compiled, so one of those two was the cause.
- A float written as `-0.5397931058398433` is accepted as a function argument (`ter($f.zk; -0.53…; 0.62…)`).
- `(0 - 2) >= ([] | min)` is `true` (null sorts below numbers), so a veto test on an empty z list needs the `length > 0` guard that pass G carries.

## Desk-check (fork, 07:54–08:03 PT)

Each item was checked on the real files. "As run" numbers are the ones in the `res_*` files; "fixed" numbers are in the `_chk` files.

**Passed**

- (a) No same-date or future information. No pitcher has two starts on one date (0 of 4,075 start rows; 0 repeated start keys). No start on the first date has a feature; the league rate is null on the 2 first-date starts. Features appear only with 3+ prior starts and 40+ prior batters (0 violations either way). Every walk-forward state (A2, A2c, G, G2a) is updated after the whole date group is emitted.
- (b) Tercile labels match the pre-May cuts on every test row (0 mismatches for `tz` and `te`).
- (d) Mid exactly 0.5: 32 legs, all folded to side F in band `lt85`, so outside every 85c+ table. Edges 85c, 90c and 96c are exact in both files and land in the upper band.
- (e) The empty-cell guard works (probe above); no leg without a feature cell is flagged.
- (g) A4 picks 16 distinct starts on all 123 slates.

**Defects**

- **D1. A 93c mid lands in the 90–93 band.** `1 − 0.07` and `(0.92 + 0.94)/2` are stored as 0.9299999999999999, and the band test is `$p >= 0.93`. Affected legs: `l969.jsonl` 342 (246 ceilings, 96 floors; 293 in the test months: 205 and 88); `u_all.jsonl` mlb 342, per 905, trk 471. The 319 placed legs at 93c are stored exactly and are unaffected, and the Dec 27–29 file stores 93c as ≥ 0.93 (102 rows), so its 90–93 and 93–96 counts did **not** match the graded cells as run. Class tables (anything defined as 90c+ or 85–90c) do not move. What moves:
  - A1 band rows (as run → fixed): C90–93 1,655 legs −1.2 (z −1.58) → 1,450 legs −1.5 (z −1.82); C93–96 1,710 legs −0.8 (z −1.48) → 1,915 legs −0.6 (z −1.27); F90–93 1,068 legs +1.3 (z 1.66) → 980 legs +1.7 (z 2.07); F93–96 324 legs −0.9 (z −0.65) → 412 legs −1.4 (z −1.09).
  - Pooled G (as run → fixed, `res_g_selector_audit_bandfix_chk.jsonl`): hindsight boost cells 3 → 6, veto cells 13 → 13; hindsight boost 2,191 legs +2.41 (z 3.02) → 3,408 legs +2.29 (z 4.07); walk-forward boost 2,566 legs −0.29 (z −0.42) → 2,952 legs −0.21 (z −0.35); hindsight veto 6,984 legs −2.01 (z −4.46) → 4,115 legs −2.65 (z −4.74); walk-forward veto 5,799 legs −0.34 (z −0.67) → 6,341 legs −0.45 (z −0.92); neither +0.02 → +0.03 (52,160 legs, z 0.15). The reading is unchanged.
  - G by panel, fixed: mlb hindsight veto 1,676 legs −1.59 (z −2.08), walk-forward boost 358 legs +0.67 (z 0.37), veto 118 legs +1.03 (z 0.43; as run 18 legs +8.28); mlbF 2 boost and 6 veto cells, hindsight boost 378 legs +2.85 (z 2.37), hindsight veto 2,484 legs −2.02 (z −3.08), walk-forward boost 309 legs −1.01 (z −0.58), veto 1,690 legs −0.80 (z −1.03); per 2 boost and 3 veto cells, hindsight boost 1,217 legs +2.39 (z 3.34), hindsight veto 1,009 legs −2.76 (z −2.62), walk-forward boost 1,087 legs −0.68 (z −0.72), veto 3,790 legs −0.38 (z −0.54); plc unchanged; trk walk-forward boost 1,479 legs +0.29 (z 0.31), veto 729 legs +0.27 (z 0.26).
  - G3 end-state cells, fixed (`res_g3_final_cells_bandfix_chk.jsonl`): `nba/SPREAD/N|90-93` (as run 2,782 legs −1.07, z −2.03) drops out; `nba/TOTAL/N|93-96` enters as a boost (839 legs +1.74, z 2.10, clustered 2.24); `nhl/SPREAD/N|90-93` becomes 552 legs −2.80 (z −2.33, clustered −1.85); `mlb/K/ceil|90-93` becomes 1,676 legs −1.59 (z −2.32, clustered −2.08). Fixed period cells and their Dec 27–29 counts: veto `nba/SPREAD/N|96+` 25 legs (24.1 expected), `nba/TOTAL/Y|96+` 4 (3.8), `nhl/SPREAD/N|90-93` 40 (36.5); boost `nba/TEAMTOTAL/Y|85-90` 50 (43.8), `nba/TOTAL/N|93-96` 63 (59.1).
  - G2b flagged columns, fixed (`res_g2_cat90_bandfix_chk.jsonl`; base rows identical): per TAIL boost 364 legs +0.42 (z 0.38; as run 199 legs −0.84), veto 3,490 legs −0.48 (z −0.63; as run 3,133 legs −0.25); per ML veto 163 legs +2.46 (z 1.54; as run 48 legs +0.79); trk TAIL boost 489 legs −0.97 (z −0.82; as run 444 legs −0.29), veto 267 legs −0.07 (as run 276 legs +0.16); mlb CEIL veto 107 legs +0.27 (as run 7 legs); mlb FLOOR boost 125 legs −0.16 (as run 0). plc rows unchanged (PFLOOR veto 81 legs −4.53, z −1.52).
  - G3b, fixed (`res_g3b_mlbf_cells_bandfix_chk.json`): 2 boost and 6 veto cells at leg level (as run 0 and 5); clustered 3 and 5 (as run 2 and 4). `mH|C|90-93` becomes 421 legs −4.99 (z −3.67, clustered −2.70; as run 473 legs −3.67, z −2.89).
- **D2. One game is in the panel twice.** Game 824816 on 2026-07-09 has two quote rows per rung (22 rows, 11 leg keys; `l931` and `m3_wf` dropped them). S1 therefore doubles that game's ladder: residual −4.43 instead of −2.18 for pitcher 656849 and −1.26 instead of −0.56 for 669432. Measured in `st969_dedupe_chk.jsonl`: `elo` differs on 22 later starts (largest gap 0.72) and one tercile label flips (656849 on 2026-08-12, M → H; that start has three 85c+ legs, all hits). `zk`, `disp` and `drm` do not change (0 differences). The class tables carry 3 extra rows of 8,407 (C90 +2, C85 +1, all hits), under 0.01 points on any rate. These 22 rows are the 22 the A5 join cannot match, which answers (f): the 6 dropped 85c+ legs are this game.
- **D3. A4 ties at the cut.** 104 of 123 slates have a tie in mid at the 16th pick, broken by game and pitcher id order. Mid-ranking hits are 1,847 as run, 1,855 with the tie-break reversed (41 perfect slips) and 1,845 breaking ties toward the higher ask (39 perfect). The tie-break range (10 hits) is larger than the best arm gain (+5 for `zk`), so quote the baseline as 1,845–1,855.
- **D4. A2 gives legs without a feature their own cell.** In the feature arms the 618 test legs with no tercile get an "N" cell haircut instead of the class haircut, so the `*_vs_cls` rows are not a pure feature contrast. On the 7,789 legs that carry a feature: class only +0.25 (z 0.41), `zk` +0.65 (0.93), `elo` +0.91 (1.24), `disp` +0.41 (0.47), `drm` +0.44 (0.62); against class only +0.41 (0.54), +0.67 (1.03), +0.17 (0.22), +0.19 (0.30). Every arm is still worse than the mid.
- **D5. G on mlbF includes March–April legs**, whose tercile cuts were taken from those same starts. Test months only (band fixed): walk-forward boost 298 legs −1.18 (z −0.67), veto 1,684 legs −0.77 (z −0.99). No change in reading.
- **D6. Label.** `rows_all` in `res_a1_buckets.json` is the count of test legs at 85c+ (8,407), not all rows.

Not measured: the A1b clustered standard error uses the raw residual `y − m` rather than the fitted residual. With every |z| under 1.8 this cannot create a finding, but the z values are approximate.

## Python port (unexecuted)

`cla969_repo_feature_audit.py` holds the as-of features, the cell haircut, the selector audit (walk-forward and hindsight, date-clustered z) and the shadow writer (`cla969.repo_feature_shadow.v1`, `action` fixed to `shadow_only`, `result` null). It differs from the jq run in two documented ways: it applies the D1 band fix and drops the D2 repeated rows by default. `test_cla969_repo_feature_audit.py` checks the features against `fixture_expected_chk.jsonl`, which the S1 feature stage produced from `fixture_starts.jsonl` (12 starts, 2 pitchers, 6 dates; 6 rows carry features). Neither file has been run.

Fixture programs:

```
jq -n -c '["2026-04-01","2026-04-06","2026-04-11","2026-04-16","2026-04-21","2026-04-26"] as $D | range(0;6) as $i | (1001, 1002) as $pid | (3 + (($i*3 + $pid) % 6)) as $kk | {d:$D[$i], gp:(900000 + $i*10 + ($pid - 1000)), pid:$pid, kk:$kk, pa:(20 + (($i*7 + $pid) % 8)), ks:0.22, bfe:23.5, rest:5, nr:7, ek:(2.4 + 0.1*$i + (if $pid == 1002 then 0.35 else 0 end)), hits:(if $kk > 8 then 7 elif $kk > 1 then ($kk - 1) else 0 end)}' > S/fixture_starts.jsonl
```

The expected file is the S1 program from `group_by(.d) | reduce …` onward (the per-start collapse is skipped because the fixture is already one row per start), run with `jq -s -c` on `S/fixture_starts.jsonl`.
