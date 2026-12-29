# CLA-375 scripts: Verdict as leg-selection rules

The report is `../cla-375_leg_selection_rules_verdict.md`. Every pass below ran as inline `jq` on Dec 27, 2026, 8:37–8:55 PM PT. Python was refused in this runner, so `cla375_verdict_lint.py` was **not executed**; it mirrors Pass G.

Inputs, all read only:

| Short name | Path |
|---|---|
| `S` | `research/claude_architect/reports/CLA-187_scripts` |
| `P` | `data/prewarm_pool/latest_pool.json`, written 8:29 PM PT Dec 27 (pre-bet prices; no Dec 27 results opened) |
| `O` | This folder |

In the commands below, `S/`, `P` and `O/` stand for those paths. Write them out as absolute paths when you run the commands; relative redirects were refused in this runner.

## Pass A: calibration by band, checkpoint and fold (gives `pA_band_horizon.jsonl`)

```
jq -s -c 'map(select(.a != null and .b != null and .b > 0) | . + {m: ((.a + .b) / 2), w: (.a - .b)} | select(.w <= 0.0501 and .m >= 0.85 and .d <= "2026-12-25")) | map(. + {bd: (if .m < 0.90 then "85-90" elif .m < 0.95 then "90-95" elif .m < 0.98 then "95-98" else "98+" end), f: (if .d < "2026-12-15" then "F1" else "F2" end)}) | group_by([.bd, .hk, .f]) | map({bd: .[0].bd, hk: .[0].hk, f: .[0].f, n: length, ng: (map(.g) | unique | length), hit: ((map(.y) | add) / length * 1000 | round / 10), mid: ((map(.m) | add) / length * 1000 | round / 10), gap: (((map(.y - .m) | add) / length) * 1000 | round / 10), se: (((group_by(.g) | map((map(.y - .m) | add) | . * .) | add) | sqrt) / length * 1000 | round / 10), brier: ((map((.y - .m) * (.y - .m)) | add) / length * 10000 | round / 10000)}) | .[]' S/asof.jsonl > O/pA_band_horizon.jsonl
```

`hk` is the checkpoint: 0 = 10 min, 1 = 1h, 2 = 3h, 3 = 6h, 4 = 12h, 5 = 24h before start. Each row is the quote in force at that checkpoint.

## Pass B: pick at 6h, re-quote at 10 min (gives `pB_recheck.jsonl`)

```
jq -s -c 'map(select(.a != null and .b != null and .b > 0 and .d <= "2026-12-25" and (.hk == 0 or .hk == 3)) | . + {m: ((.a + .b) / 2), w: (.a - .b)}) | group_by(.l) | map(select(length == 2) | (map(select(.hk == 3))[0]) as $e | (map(select(.hk == 0))[0]) as $z | select($e.w <= 0.0501 and $e.m >= 0.85 and $e.m < 0.98) | {sp: $e.sp, d: $e.d, g: $e.g, y: $e.y, m6: $e.m, m0: $z.m, w0: $z.w, dl: ($z.m - $e.m)}) | map(. + {cl: (if .dl <= -0.0199 then "a_fell2+" elif .dl <= -0.0099 then "b_fell1" elif .dl < 0.0099 then "c_flat" elif .dl < 0.0199 then "d_rose1" else "e_rose2+" end), f: (if .d < "2026-12-15" then "F1" else "F2" end)}) | (group_by([.cl, .f]) + group_by(.cl)) | map({cl: .[0].cl, f: (if (map(.f) | unique | length) == 1 then .[0].f else "ALL" end), n: length, nhl: (map(select(.sp == "nhl")) | length), hit: ((map(.y) | add) / length * 1000 | round / 10), m6: ((map(.m6) | add) / length * 1000 | round / 10), m0: ((map(.m0) | add) / length * 1000 | round / 10), g6: (((map(.y - .m6) | add) / length) * 1000 | round / 10), g0: (((map(.y - .m0) | add) / length) * 1000 | round / 10), se: (((group_by(.g) | map((map(.y - .m0) | add) | . * .) | add) | sqrt) / length * 1000 | round / 10), b6: ((map((.y - .m6) * (.y - .m6)) | add) / length * 10000 | round / 10000), b0: ((map((.y - .m0) * (.y - .m0)) | add) / length * 10000 | round / 10000)}) | .[]' S/asof.jsonl > O/pB_recheck.jsonl
```

Note: in the `ALL` rows, the `f` label is decided by whether the group spans both folds, so it reads correctly only because every move class appears in both folds.

## Pass H: min rule Brier (gives `pH_min_rule_brier.jsonl`)

This is the same join as Pass B. Then, per fold:
- `dd = (y − min(m6, m0))² − (y − m0)²`
- `d6 = (y − m0)² − (y − m6)²`
- Game-clustered SE of each mean, scaled by 10⁴.
- Counts and hit rates for legs whose 10-minute mid is under 0.85.

```
jq -s -c 'map(select(.a != null and .b != null and .b > 0 and .d <= "2026-12-25" and (.hk == 0 or .hk == 3)) | . + {m: ((.a + .b) / 2), w: (.a - .b)}) | group_by(.l) | map(select(length == 2) | (map(select(.hk == 3))[0]) as $e | (map(select(.hk == 0))[0]) as $z | select($e.w <= 0.0501 and $e.m >= 0.85 and $e.m < 0.98) | {d: $e.d, g: $e.g, y: $e.y, m6: $e.m, m0: $z.m, mn: ([$e.m, $z.m] | min)}) | map(. + {f: (if .d < "2026-12-15" then "F1" else "F2" end), dd: (((.y - .mn) * (.y - .mn)) - ((.y - .m0) * (.y - .m0))), d6: (((.y - .m0) * (.y - .m0)) - ((.y - .m6) * (.y - .m6)))}) | group_by(.f) | map({f: .[0].f, n: length, ng: (map(.g) | unique | length), dBrier_min_vs_late_x1e4: ((map(.dd) | add) / length * 1e4 * 100 | round / 100), se_min: (((group_by(.g) | map((map(.dd) | add) | . * .) | add) | sqrt) / length * 1e4 * 100 | round / 100), dBrier_late_vs_sel_x1e4: ((map(.d6) | add) / length * 1e4 * 100 | round / 100), se_late: (((group_by(.g) | map((map(.d6) | add) | . * .) | add) | sqrt) / length * 1e4 * 100 | round / 100), dropped_if_late_lt85: (map(select(.m0 < 0.85)) | length), hit_dropped: ((map(select(.m0 < 0.85)) | if length > 0 then (map(.y) | add) / length * 1000 | round / 10 else null end)), hit_kept: ((map(select(.m0 >= 0.85)) | (map(.y) | add) / length * 1000 | round / 10))}) | .[]' S/asof.jsonl > O/pH_min_rule_brier.jsonl
```

## Pass C and C2: placed-leg timing (give `pC_placement_lead.jsonl` and `pC2_placement_prot.jsonl`)

```
jq -s -c 'map(select(.a != null and .a >= 0.85 and .a <= 0.995 and .d <= "2026-12-26" and (.sp != "cbb" and .sp != "ncaab")) | . + {gm: (.m | split("-") | .[1]), hb: (if .hrs < 0 then "0_inplay" elif .hrs < 1 then "1_lt1h" elif .hrs < 3 then "2_1-3h" elif .hrs < 6 then "3_3-6h" elif .hrs < 12 then "4_6-12h" else "5_12h+" end), f: (if .d < "2026-12-15" then "F1" else "F2" end)}) | unique_by([.m, .s, .hb]) | (group_by([.hb, .f]) + group_by(.hb)) | map({hb: .[0].hb, f: (if (map(.f) | unique | length) == 1 then .[0].f else "ALL" end), n: length, prot: (map(select(.cls == "PROT_YES")) | length), hit: ((map(.y) | add) / length * 1000 | round / 10), ask: ((map(.a) | add) / length * 1000 | round / 10), gap: (((map(.y - .a) | add) / length) * 1000 | round / 10), se: (((group_by(.gm) | map((map(.y - .a) | add) | . * .) | add) | sqrt) / length * 1000 | round / 10)}) | .[]' S/plc_hz.jsonl > O/pC_placement_lead.jsonl
```

Traps in Pass C:
- The `12h+` bucket has F2 rows only, so its `ALL` row is labelled F2. Treat it as both.
- In F1, the `ALL` rows equal the fold rows only where a bucket spans one fold.

C2 is the same filter with buckets in play / 0–3h / 3h+ and groups `[pr, ab, hb]`, where pr is `PROT_YES` against other, and ab is ask under 0.96 against 0.96 and above.

## Pass D and the OLS: markup by multiple and legs (gives `pD_markup_rung_legs.jsonl`)

```
jq -s -c 'map(select(.d <= "2026-12-26") | . + {ub: (if .u < 3.219 then "1_lt25x" elif .u < 4.605 then "2_25-100x" elif .u < 5.521 then "3_100-250x" elif .u < 6.215 then "4_250-500x" elif .u < 6.908 then "5_500-1000x" else "6_1000x+" end), nb: (if .n <= 15 then "a_le15" elif .n <= 30 then "b_16-30" else "c_31+" end)}) | group_by([.ub, .nb]) | map((map(.yv) | sort) as $s | {ub: .[0].ub, nb: .[0].nb, tickets: length, med_yv: ($s[(length / 2 | floor)] * 1000 | round / 1000), credit: (($s[(length / 2 | floor)] * (0 - 1)) | exp * 100 | round / 100), legs_med: ((map(.n) | sort)[(length / 2 | floor)]), clean: (map(select(.wins == .n)) | length), staked: null}) | .[]' S/tk.jsonl > O/pD_markup_rung_legs.jsonl
```

The OLS of `yv` on [1, u, ln n] uses a 3 × 3 closed-form inverse and a date-cluster sandwich. Output:

`{"N":339,"dates":42,"b_const":-0.781,"b_u":0.244,"se_u":0.042,"b_lnn":0.026,"se_lnn":0.077}`

```
jq -s -c 'map(select(.d <= "2026-12-26") | {d, y: .yv, x: [1, .u, (.n | log)]}) as $R | ($R | length) as $N | (reduce $R[] as $r ([[0,0,0],[0,0,0],[0,0,0]]; reduce range(0;3) as $i (.; reduce range(0;3) as $j (.; .[$i][$j] += $r.x[$i] * $r.x[$j])))) as $X | (reduce $R[] as $r ([0,0,0]; reduce range(0;3) as $i (.; .[$i] += $r.x[$i] * $r.y))) as $Y | def det3(m): m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1]) - m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0]) + m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]); def inv3(m): det3(m) as $dt | [[(m[1][1]*m[2][2]-m[1][2]*m[2][1]), (m[0][2]*m[2][1]-m[0][1]*m[2][2]), (m[0][1]*m[1][2]-m[0][2]*m[1][1])], [(m[1][2]*m[2][0]-m[1][0]*m[2][2]), (m[0][0]*m[2][2]-m[0][2]*m[2][0]), (m[0][2]*m[1][0]-m[0][0]*m[1][2])], [(m[1][0]*m[2][1]-m[1][1]*m[2][0]), (m[0][1]*m[2][0]-m[0][0]*m[2][1]), (m[0][0]*m[1][1]-m[0][1]*m[1][0])]] | map(map(. / $dt)); inv3($X) as $I | [range(0;3) as $i | reduce range(0;3) as $j (0; . + $I[$i][$j] * $Y[$j])] as $b | ($R | group_by(.d) | map((reduce .[] as $r ([0,0,0]; ($r.y - ($b[0]*$r.x[0] + $b[1]*$r.x[1] + $b[2]*$r.x[2])) as $e | [.[0] + $r.x[0]*$e, .[1] + $r.x[1]*$e, .[2] + $r.x[2]*$e])))) as $S | (reduce $S[] as $s ([[0,0,0],[0,0,0],[0,0,0]]; reduce range(0;3) as $i (.; reduce range(0;3) as $j (.; .[$i][$j] += $s[$i]*$s[$j])))) as $M | [range(0;3) as $i | reduce range(0;3) as $k (0; . + (reduce range(0;3) as $j (0; . + $I[$i][$j] * $M[$j][$k])) * $I[$k][$i])] as $V | {N: $N, dates: ($S | length), b_const: ($b[0]*1000|round/1000), b_u: ($b[1]*1000|round/1000), se_u: (($V[1]|sqrt)*1000|round/1000), b_lnn: ($b[2]*1000|round/1000), se_lnn: (($V[2]|sqrt)*1000|round/1000)}' S/tk.jsonl
```

Break-even surplus by rung, which assumes 90c legs and evaluates credit at that leg count:

```
jq -c '[100, 250, 500, 1000][] as $M | (($M | log) / (0 - (0.9 | log)) | round) as $n | (-0.781 + 0.244 * ($M | log) + 0.026 * ($n | log)) as $yv | {M: $M, n: $n, credit: ((0 - $yv) | exp * 1000 | round / 1000), s: ($yv / $n * 100000 | round / 100000), req: (($yv / $n) | exp * 10000 | round / 10000), pp_at_90: ((($yv / $n) | exp) * 0.9 - 0.9 | . * 1000 | round / 10)}' <<< '{}'
```

## Pass E: model against mid against clipping (gives `pE_clip_anchor.jsonl`)

```
jq -s -c 'map(select(.hk == 1 and .a != null and .b != null and .b > 0 and .c != null and .d <= "2026-12-25") | . + {m: ((.a + .b) / 2), w: (.a - .b)} | select(.w <= 0.0501 and .c >= 0.85)) | map(. + {cb: (if .c < 0.90 then "85-90" elif .c < 0.95 then "90-95" elif .c < 0.98 then "95-98" else "98+" end), f: (if .d < "2026-12-15" then "F1" else "F2" end), pmin: ([.c, ((.a + .b) / 2)] | min)}) | group_by([.cb, .f]) | map({cb: .[0].cb, f: .[0].f, n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), calp: ((map(.c) | add) / length * 1000 | round / 10), mid: ((map(.m) | add) / length * 1000 | round / 10), br_calp: ((map((.y - .c) * (.y - .c)) | add) / length * 10000 | round / 10000), br_mid: ((map((.y - .m) * (.y - .m)) | add) / length * 10000 | round / 10000), br_min: ((map((.y - .pmin) * (.y - .pmin)) | add) / length * 10000 | round / 10000), br_clip97: ((map(([.c, 0.97] | min) as $q | (.y - $q) * (.y - $q)) | add) / length * 10000 | round / 10000)}) | .[]' S/asof.jsonl > O/pE_clip_anchor.jsonl
```

## Pass F: by sport and lead (gives `pF_sport_horizon.jsonl`)

This uses the Pass A filter with mid between 0.85 and 0.98, buckets `hk` ≤ 1, 2–3 and 4+, and groups by `[sp, hz]`. The SE is game-clustered.

## Pass G: pool lint and worked ticket (gives `pG_worked_example.jsonl`)

```
jq -c '(if type == "array" then . else (.legs // .) end) | map(. + {mid: (((.side_ask // 0) + (.side_bid // 0)) / 2), w: ((.side_ask // 1) - (.side_bid // 0))}) | map(select(.sport != "NCAAB" and (.protected != true or .side_ask >= 0.96) and .w <= 0.0501 and .mid >= 0.85 and .phase == "pregame")) | map(. + {ent: (.game_key + "|" + ((.ticker | split("-") | .[2] // "") | gsub("[0-9.]+$"; ""))), hrs: ((((.start_utc[0:19] + "Z") | fromdateiso8601) - ("2026-12-28T04:42:00Z" | fromdateiso8601)) / 3600)}) | map(. + {pr: (if .protected == true then 0 elif .mid < 0.95 then 1 else 2 end), padj: (if (.hrs >= 12 and .mid < 0.95) then .mid - 0.015 else .mid end)}) | group_by(.ent) | map(sort_by(.pr, (0 - .mid)) | .[0]) | sort_by(.pr, (0 - .mid)) | . as $L | [foreach $L[] as $x ({lnA: 0, lnP: 0, lnQ: 0, k: 0}; .k += 1 | .lnA += (0 - ($x.side_ask | log)) | .lnP += ($x.mid | log) | .lnQ += ($x.padj | log); {k, t: $x.ticker, s: $x.side, a: $x.side_ask, mid: $x.mid, padj: ($x.padj * 1000 | round / 1000), hrs: ($x.hrs * 10 | round / 10), mult: (.lnA | exp * 10 | round / 10), p_mid: (.lnP | exp * 10000 | round / 10000), p_adj: (.lnQ | exp * 10000 | round / 10000), drag: (((.lnP + .lnA) | exp) * 1000 | round / 1000)})] | .[]' P > O/pG_worked_example.jsonl
```

Two things to know about Pass G:
- The haircut in this program applies to every leg under 95c that is 12 or more hours out, so it also catches 85–90c legs. The report's L4 rule limits the haircut to 90–95c. This makes the worked example's haircut figures slightly conservative.
- The W1 (unverified start) veto is **not** applied in Pass G. The report's W1-clean numbers come from this follow-up over its output (dropping the 26DEC27 legs, all three of which carry the unreliable start source):

```
jq -s -c 'map(select(.t | test("26DEC27") | not)) | . as $L | {n: length, mult: (reduce $L[] as $x (0; . - ($x.a | log)) | exp * 100 | round / 100), p_mid: (reduce $L[] as $x (1; . * $x.mid) * 10000 | round / 10000), p_adj: (reduce $L[] as $x (1; . * $x.padj) * 10000 | round / 10000), drag: (reduce $L[] as $x (1; . * $x.mid / $x.a) * 1000 | round / 1000), d16: (sort_by(0 - .mid) | .[0:16] | {p_mid: (reduce .[] as $x (1; . * $x.mid) * 10000 | round / 10000), p_adj: (reduce .[] as $x (1; . * $x.padj) * 10000 | round / 10000), min_mid: (map(.mid) | min), exp_miss: (map(1 - .mid) | add * 100 | round / 100), games: (map(.t | split("-") | .[1]) | unique | length), maxpg: (map(.t | split("-") | .[1]) | group_by(.) | map(length) | max), nhl: (map(select(.t | test("^KXNHL"))) | length)})}' O/pG_worked_example.jsonl
```

Output: `{"n":19,"mult":3.02,"p_mid":0.2505,"p_adj":0.2084,"drag":0.756,"d16":{"p_mid":0.3872,"p_adj":0.3395,"min_mid":0.885,"exp_miss":0.92,"games":10,"maxpg":3,"nhl":5}}`

## Golden values for checking the Python port

| Check | Value |
|---|---|
| Pool legs | 46 |
| Legs passing V vetoes | 29 |
| One per entity | 22 |
| W1-clean | 19 |
| Multiple at the ask, 22 legs | 3.1 |
| Multiple at the ask, 19 legs | 3.02 |
| ∏ mid, 22 / 19 legs | 0.2275 / 0.2505 |
| Drag, 22 / 19 legs | 0.707 / 0.756 |
