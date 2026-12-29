# CLA-662 scripts (inline jq; python3 refused in this runner)

Report: `../cla-662_live_and_sharp_market_integration_queued_for_freebuff_pro.md`. Research only: no SQLite, no RFQ, no order, no Dec 27+ outcome read. The only input is `../CLA-645_scripts/e645.jsonl` (32,356 tracker legs, Dec 3–26, first and last pre-tip quote, cal_p, model_p, outcome). Its clock is local PT stored as epoch (`(t % 86400)/3600` = PT hour).

Common definitions in every program: `m0 = (a0+b0)/2`, `m1 = (a1+b1)/2`; clean book = width ≤ 0.0501 and bid ≥ 0.30 (at the quote named); SE = game-clustered.

| File | What | Check value |
|---|---|---|
| `lad662.jsonl` | 4,356 tail legs (m1 ≥ 0.80, clean at both quotes) with an anchor rung on the same ladder (YES prob 0.25–0.75 at screen). Fields: `dz` anchor probit move, `pred` location-shifted side prob, `lag = pred − m1`, `dta0/dta1` anchor-vs-leg quote time gap (min) | n 4,356; r_m1 +0.006 (SE 0.005) |
| `q1_ladder_lag_buckets.json` | residual y − m1 by lag bucket (all / time-synced ≤30 min / m1 ≥ 0.90) | ≥ +1c bucket: n 429, r_m1 +0.027 (SE 0.018) |
| `q2_ladder_lag_wf.json` | expanding walk-forward offset `p = m1 + β·lag` (test dates ≥ Dec 10) | all: Brier mid 0.08937, offset 0.08945, Δ +0.00007 (SE 0.00007) |
| `q3_side_band.json` | 85c+ clean legs by sport × side × band | NO n 5,701 r_m1 +0.004 (0.004); YES n 2,094 +0.005 (0.007) |
| `q4_model_news.json` | unabsorbed model news `u = (mp1−mp0) − (m1−m0)` | model moved ≥1c on 13 of 5,568 NBA legs |
| `q5_nhl_goalie_window.json` | NHL 85c+ by first/last quote vs 14:30 PT | spans 14:30: n 307, r_m1 −0.007 (0.021) |
| `q6_down_move_split.json` | mid move bucket × period (tr ≤ Dec 14, te after) | down3 tr −0.015 (0.053, n 58), te −0.075 (0.063, n 55) |
| `q7_sixteen.json`, `q7b_sixteen_full.json` | 16-leg proxy (NBA+NHL, 85–97c, ≤2 legs/game, top 16 by mid) | 12 full dates: 181/192 hits vs Σmid 184.25; 4 all-16 vs 6.29 expected |
| `cla662_ext_live_gate_proto.py` | shadow gate prototype, schema `cla662.ext_live_gate.v1` | never executed |

## Programs

**Q0 ladder-lag extract** (writes `lad662.jsonl`, ~1 min)
```
jq -s -c 'def Phi: 0.5*(1+((./(2|sqrt))|erf)); def iPhi: (if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) as $p | reduce range(0;40) as $i ([-8,8]; ((.[0]+.[1])/2) as $mid | if ($mid|Phi) < $p then [$mid,.[1]] else [.[0],$mid] end) | add/2; map(select(.mk != "moneyline") | (.l|split(":")) as $p | ($p[0]|split("-")) as $q | ($q[-1]|capture("^(?<pre>[A-Z]*)(?<k>[0-9.]+)")) as $r | . + {grp:(($q[0:-1]|join("-"))+"-"+$r.pre), k:($r.k|tonumber), sd:$p[1], m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), ok0:((.a0-.b0)<=0.0501 and .b0>=0.30), ok1:((.a1-.b1)<=0.0501 and .b1>=0.30)} | . + {py0:(if .sd=="yes" then .m0 else 1-.m0 end), py1:(if .sd=="yes" then .m1 else 1-.m1 end)}) | group_by(.grp)[] | . as $G | ($G|map(select(.ok0 and .ok1 and .py0>=0.25 and .py0<=0.75 and .py1>=0.2 and .py1<=0.8))|sort_by((.py0-0.5)|fabs)|first) as $A | select($A != null) | (($A.py1|iPhi) - ($A.py0|iPhi)) as $dz | $G[] | select(.k != $A.k and .ok0 and .ok1 and .m1 >= 0.80) | (((.py0|iPhi) + $dz) | Phi) as $pp | (if .sd=="yes" then $pp else 1-$pp end) as $ps | {l, s, mk, g, d, y, sd, k, ka:$A.k, m0, m1, a1, b1, c1, mp0, mp1, n, dz:$dz, ma0:$A.py0, ma1:$A.py1, dta0:((.t0-$A.t0)/60), dta1:((.t1-$A.t1)/60), pred:$ps, lag:($ps-.m1), dr:(.m1-.m0), hz:((.tip-.t1)/3600)}' /workspace/master-betting/research/claude_architect/reports/CLA-645_scripts/e645.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-662_scripts/lad662.jsonl
```

**Q2 walk-forward** (core of the program; Q1, Q3–Q7 are group_by tables over the same definitions and are reproduced in the report's appendix)
```
def wf: . as $S | ($S|map(.d)|unique|map(select(. >= "2026-12-10"))) as $D | [ $D[] as $d | ($S|map(select(.d < $d))) as $tr | ($S|map(select(.d == $d))) as $te | (($tr|map(.lag*(.y-.m1))|add)/($tr|map(.lag*.lag)|add)) as $b | {b:$b, n:($te|length), bm:..., bb:..., dd:...} ] | ...
```
Paired Brier differences per test leg; SE = sd(dd)/sqrt(N).

Trap: the anchor rung and the tail leg are often quoted at different times (only 47% within 30 min at both quotes: 2,044 of 4,356); the `sync` table in Q1 is the clean subset and agrees with the full set.
