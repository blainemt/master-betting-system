# CLA-666 scripts (inline jq; python3 needs approval in this runner, so nothing in Python was executed)

Report: `../cla-666_live_and_sharp_market_integration_top_120_scored_threads.md`.

Research only. No SQLite database was opened. No RFQ, order or daemon action was taken. No result from Dec 27, 2026 onward was read: every outcome comes from `../CLA-645_scripts/e645.jsonl` (built from `research/forward_tracker/log.jsonl` + `CLA-637_scripts/legs637.jsonl`, Dec 3–26 only).

`E` = `/workspace/master-betting/research/claude_architect/reports/CLA-645_scripts/e645.jsonl`. Type it out in full when pasting, because the runner refuses shell variables. Every program is a single line. Window split: `tr` = Dec 3–15, `te` = Dec 16–26.

Fields used from e645: `s` sport, `g` game id, `d` local date, `tip`, first pre-tip quote `t0 a0 b0 c0 mp0`, last pre-tip quote `t1 a1 b1 c1 mp1`, outcome `y`. Clean book = width ≤ 5c and bid ≥ 0.30. Mid = (ask + bid)/2. Game-clustered SE = sqrt(Σ_g (Σ_i r_i − r̄)^2) / n.

## T1 — agreement gate at the placement quote (thread #1)

```
jq -s -c 'map(select((.a1-.b1)<=0.0501 and .b1>=0.30 and .mp1 != null) | . + {m1:((.a1+.b1)/2)} | select(.m1>=0.90 and .m1<=0.99) | . + {w:(if .d <= "2026-12-15" then "tr" else "te" end), ag:(if .mp1>=0.90 then "agree" else "dissent" end)}) | group_by([.s,.w,.ag]) | map((map(.y-.m1)|add/length) as $r | {s:.[0].s, w:.[0].w, ag:.[0].ag, n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length*1000|round/1000), m1:(map(.m1)|add/length*1000|round/1000), mp1:(map(.mp1)|add/length*1000|round/1000), c1:(map(.c1)|add/length*1000|round/1000), r_m1:($r*1000|round/1000), se:((group_by(.g)|map(map(.y-.m1-$r)|add|.*.)|add|sqrt)/length*1000|round/1000), b_m1:(map((.m1-.y)*(.m1-.y))|add/length*10000|round/10000), b_mp:(map((.mp1-.y)*(.mp1-.y))|add/length*10000|round/10000)}) | .[]' E
```
Check: nba/te/dissent n 859, hit 0.939, m1 0.921, r_m1 +0.019, se 0.008.

## T2 — closing-line value buckets vs record (threads #14, #76, #103, #111, #117)

CLV = last pre-tip mid − first ask. Selection: first ask 0.90–0.99 and clean book at both quotes.
```
jq -s -c 'map(select((.a0-.b0)<=0.0501 and .b0>=0.30 and .a0>=0.90 and .a0<=0.99 and (.a1-.b1)<=0.0501 and .b1>=0.30) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | . + {clv:(.m1-.a0), w:(if .d <= "2026-12-15" then "tr" else "te" end)} | . + {cb:(if .clv <= -0.03 then "1:<=-3" elif .clv < -0.01 then "2:-3..-1" elif .clv <= 0.01 then "3:flat" elif .clv < 0.03 then "4:+1..+3" else "5:>=+3" end)}) | (group_by([.s,.cb]) + group_by(.cb)) | map((map(.y-.m1)|add/length) as $r | {s:(if (map(.s)|unique|length)==1 then .[0].s else "all" end), cb:.[0].cb, n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length*1000|round/1000), a0:(map(.a0)|add/length*1000|round/1000), m1:(map(.m1)|add/length*1000|round/1000), clv:(map(.clv)|add/length*1000|round/1000), r_a0:(map(.y-.a0)|add/length*1000|round/1000), r_m1:($r*1000|round/1000), se_m1:((group_by(.g)|map(map(.y-.m1-$r)|add|.*.)|add|sqrt)/length*1000|round/1000)}) | .[]' E
```
Check: all/1:<=-3 n 640, hit 0.894, a0 0.940, r_m1 −0.004, se 0.013.

T2b Brier (same selection; all legs and the CLV ≤ −3c subset, by window):
```
jq -s -c 'map(select((.a0-.b0)<=0.0501 and .b0>=0.30 and .a0>=0.90 and .a0<=0.99 and (.a1-.b1)<=0.0501 and .b1>=0.30) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | . + {clv:(.m1-.a0), w:(if .d <= "2026-12-15" then "tr" else "te" end)}) | [ (group_by(.w)[]), (map(select(.clv <= -0.03))|group_by(.w)[]) ] | map({w:.[0].w, n:length, b_a0:(map((.a0-.y)*(.a0-.y))|add/length*100000|round/100000), b_m0:(map((.m0-.y)*(.m0-.y))|add/length*100000|round/100000), b_m1:(map((.m1-.y)*(.m1-.y))|add/length*100000|round/100000), b_a1:(map((.a1-.y)*(.a1-.y))|add/length*100000|round/100000), hit:(map(.y)|add/length*1000|round/1000), m1:(map(.m1)|add/length*1000|round/1000)})' E
```
Check: te all n 3,533, b_a0 0.06333, b_m1 0.06313.

## T3 — screen lead time vs placement (thread #27/#24 screen-staleness; standing "place early" order)

```
jq -s -c 'map(select((.a0-.b0)<=0.0501 and .b0>=0.30 and (.a1-.b1)<=0.0501 and .b1>=0.30) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), h0:((.tip-.t0)/3600), h1:((.tip-.t1)/3600)} | select(.m0>=0.90 and .m0<=0.99) | . + {lb:(if .h0 < 2 then "1:<2h" elif .h0 < 6 then "2:2-6h" elif .h0 < 12 then "3:6-12h" else "4:12h+" end)}) | (group_by([.s,.lb]) + group_by(.lb)) | map({s:(if (map(.s)|unique|length)==1 then .[0].s else "all" end), lb:.[0].lb, n:length, g:(map(.g)|unique|length), h1med:(map(.h1)|sort|.[length/2|floor]*10|round/10), hit:(map(.y)|add/length*1000|round/1000), a0:(map(.a0)|add/length*1000|round/1000), a1:(map(.a1)|add/length*1000|round/1000), r_a0:(map(.y-.a0)|add/length*1000|round/1000), r_a1:(map(.y-.a1)|add/length*1000|round/1000), r_m0:(map(.y-.m0)|add/length*1000|round/1000), r_m1:(map(.y-.m1)|add/length*1000|round/1000), drift:(map(.m1-.m0)|add/length*1000|round/1000), p_drop2:(map(select(.m1-.m0 <= -0.02))|length)}) | .[]' E
```
Check: all/4:12h+ n 1,210, hit 0.927, r_a0 −0.028, p_drop2 121.

## T4 — does anything at the screen predict drift? (thread #97)

Model gap x = model_p − mid at the first quote; width bands. NOTE: the `k` label concatenates both band names; in the first set of groups only the gap band is meaningful, in the second only the width band.
```
jq -s -c 'map(select((.a0-.b0)<=0.0501 and .b0>=0.30 and (.a1-.b1)<=0.0501 and .b1>=0.30 and .mp0 != null) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | select(.m0>=0.90 and .m0<=0.99) | . + {x:(.mp0-.m0), w0:(.a0-.b0)} | . + {xb:(if .x <= -0.05 then "1:<=-5" elif .x <= -0.02 then "2:-5..-2" elif .x < 0.02 then "3:agree" else "4:>=+2" end), wb:(if .w0 <= 0.0201 then "w<=2" else "w3-5" end)}) | (group_by([.s,.xb]) + group_by([.s,.wb])) | map((map(.y-.m1)|add/length) as $r | (map(.y-.m0)|add/length) as $r0 | {s:.[0].s, k:(.[0].xb + "|" + .[0].wb), n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length*1000|round/1000), m0:(map(.m0)|add/length*1000|round/1000), drift:(map(.m1-.m0)|add/length*1000|round/1000), drop2:(map(select(.m1-.m0 <= -0.02))|length/(1)), r_m0:($r0*1000|round/1000), se_m0:((group_by(.g)|map(map(.y-.m0-$r0)|add|.*.)|add|sqrt)/length*1000|round/1000), r_m1:($r*1000|round/1000), se_m1:((group_by(.g)|map(map(.y-.m1-$r)|add|.*.)|add|sqrt)/length*1000|round/1000)}) | .[]' E
```
Check: nba gap ≤ −5 n 612, drop2 47; nba width 3–5c n 1,294, drop2 124.

## T5 — NCAAB screen-time dissent, chronological split

```
jq -s -c 'map(select(.s=="ncaab" and (.a0-.b0)<=0.0501 and .b0>=0.30 and (.a1-.b1)<=0.0501 and .b1>=0.30 and .mp0 != null) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | select(.m0>=0.90 and .m0<=0.99) | . + {x:(.mp0-.m0), w:(if .d <= "2026-12-15" then "tr" else "te" end)} | . + {xb:(if .x <= -0.02 then "dissent" elif .x < 0.02 then "agree" else "model_high" end)}) | group_by([.w,.xb]) | map((map(.y-.m1)|add/length) as $r | {w:.[0].w, xb:.[0].xb, n:length, g:(map(.g)|unique|length), d:(map(.d)|unique|length), hit:(map(.y)|add/length*1000|round/1000), m1:(map(.m1)|add/length*1000|round/1000), r_m1:($r*1000|round/1000), se:((group_by(.g)|map(map(.y-.m1-$r)|add|.*.)|add|sqrt)/length*1000|round/1000), b_m1:(map((.m1-.y)*(.m1-.y))|add/length*100000|round/100000)}) | .[]' E
```
Check: te/dissent n 279, hit 0.903, r_m1 −0.042, se 0.028; tr/dissent n 103, r_m1 +0.004.

## Prototype

`cla666_thread_live_gate.py` — stage that turns the thread-derived gates into a shadow row per leg (schema `cla666.thread_live_gate.v1`). **Never executed** (python3 needs approval in this runner). It reads only JSON/JSONL inputs passed on the command line, and writes only to `--out`.
