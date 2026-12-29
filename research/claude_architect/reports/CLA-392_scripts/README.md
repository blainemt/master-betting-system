# CLA-392 scripts: leg-selection rules from "Linked blogs / Substack / papers / datasets"

Every number in the report came from the inline `jq` programs below, run on 2026-12-27 between 9:01 and about 9:15 PM PT. Python was refused in this runner (`python3 -c "print(1)"` returned "requires approval"), so `cla392_leg_rules.py` is a reference port that has **not been executed**. No database was opened, and no result for games dated 2026-12-27 or later was read.

Inputs (all read-only, all extracts from earlier briefs):

| Input | Source brief | Used for |
|---|---|---|
| `../CLA-294_scripts/b_ranked_bt.jsonl` | CLA-294 (tracked legs Dec 8–26, with ask `a`, bid `b`, model `c`, result `y`, `mid`, `width_c`, game `g`, date `d`, class `cls`) | P2–P6 |
| `../CLA-073_scripts/nfl.jsonl` | CLA-073 (nflverse games 1999–2026; `sp` is the closing spread, positive means home favoured) | P1 |
| `../CLA-294_scripts/slip16_2026-12-27.json`, `shadow_legs_2026-12-27.jsonl` | CLA-294 (Dec 27 pre-game quotes; no results) | Worked examples only |

Outputs in this folder:

| File | Rows | Contents |
|---|---|---|
| `nfl_ats_asof.jsonl` | 15,008 | One row per NFL team-game: spread for the team `spt`, margin `m`, residual `r = m − spt`, cover `cov` (null on a push), and as-of fields from earlier games of the same season only: `pn` (prior graded games), `pc` (prior covers), `pr` (mean prior residual), `stk` (current cover streak; negative = non-cover streak) |
| `ladder_replay.jsonl` | 224 | 14 dates × 4 rules × 4 targets (100x/250x/500x/1000x). No target was reached on any date |
| `ladder_replay_small.jsonl` | 168 | 14 dates × 4 rules × 3 targets (5x/10x/20x) |

## P1 — NFL as-of ATS record (statmuse claim)

```
jq -s -c '[.[] | select(.hs != null and .as != null and .sp != null and .d < "2026-12-27")] | [.[] | ({g, s, w, d, gt, t: .h, o: .a, home: 1, spt: .sp, m: (.hs - .as), tl}, {g, s, w, d, gt, t: .a, o: .h, home: 0, spt: (0 - .sp), m: (.as - .hs), tl})] | map(. + {r: (.m - .spt)} | . + {cov: (if .r > 0 then 1 elif .r < 0 then 0 else null end)}) | group_by([.s, .t]) | map(sort_by(.d) | . as $a | [range(0; length) as $i | $a[$i] + ([$a[0:$i][] | select(.cov != null) | .cov] as $p | {pn: ($p|length), pc: ($p|add // 0), pr: (if $i > 0 then ([$a[0:$i][] | .r] | add / length) else null end), stk: (reduce ($a[0:$i] | reverse | .[] | .cov) as $c ({s: 0, v: null, done: false}; if .done then . elif $c == null then . elif .v == null then {s: 1, v: $c, done: false} elif $c == .v then .s += 1 else .done = true end) | if .v == null then 0 elif .v == 1 then .s else (0 - .s) end)})]) | flatten | .[]' ../CLA-073_scripts/nfl.jsonl > nfl_ats_asof.jsonl
```

Buckets (hot: prior ATS ≥ 66.67% with 6+ prior games; cold: ≤ 33.33%), by era:

```
jq -s -c 'def bk: if .pn < 6 then null elif (.pc / .pn) >= 0.6667 then "hot" elif (.pc / .pn) <= 0.3333 then "cold" else "mid" end; def era: if .s <= 2012 then "A_1999_2012" else "B_2013_2026" end; [.[] | select(.cov != null) | . + {b: bk, e: era} | select(.b != null)] | group_by([.e, .b]) | map({era: .[0].e, b: .[0].b, n: length, cov: ((map(.cov) | add / length) * 1000 | round / 10), se: ((map(.cov) | add / length) as $p | ($p * (1 - $p) / length | sqrt) * 1000 | round / 10), mr: ((map(.r) | add / length) * 100 | round / 100), up14: ((map(select(.r >= 14)) | length) / length * 1000 | round / 10), dn14: ((map(select(.r <= -14)) | length) / length * 1000 | round / 10)})' nfl_ats_asof.jsonl
```

Golden values: A cold 467 / 53.7%, A hot 553 / 48.1%, B cold 481 / 51.4%, B hot 482 / 47.9%. Pooled (the same program without `era`, with 17-point tails): cold 948 / 52.5% (beat by 17+ 9.1%, miss by 17+ 10.5%), hot 1,035 / 48.0% (10.0%, 10.2%), mid 7,263 / 49.8% (10.8%, 10.7%).

Streaks (4+ straight covers or non-covers, 3+ prior games):

```
jq -s -c 'def era: if .s <= 2012 then "A" else "B" end; [.[] | select(.cov != null and .pn >= 3)] | map(. + {k: (if .stk >= 4 then "cov4plus" elif .stk <= -4 then "miss4plus" else "other" end), e: era}) | group_by([.e, .k]) | map({e: .[0].e, k: .[0].k, n: length, cov: ((map(.cov) | add / length) * 1000 | round / 10), se: ((map(.cov) | add / length) as $p | ($p * (1 - $p) / length | sqrt) * 1000 | round / 10), mr: ((map(.r) | add / length) * 100 | round / 100)})' nfl_ats_asof.jsonl
```

## P2 — Ladder replay by ranking rule (tracked NBA + NHL legs)

Admission: NBA or NHL, tight quote, width ≤ 3c, 0.85 ≤ mid < 0.98, ask and result present. Rules: `mid` (mid descending), `edge` (model − ask descending, model present), `waste` (w ascending, where w = ln(ask/mid)/ln(1/ask)), `model` (model descending). At most 3 legs per game. Greedy add in rank order until Σ ln(1/ask) ≥ ln M.

```
jq -s -c '[.[] | select((.sp == "nba" or .sp == "nhl") and .tight and .width_c <= 3 and .mid >= 0.85 and .mid < 0.98 and .a != null and .y != null)] | map(. + {e: ((.c // 0) - .a), w: ((.a / .mid | log) / (1 / .a | log))}) | group_by(.d) | .[] | . as $L | .[0].d as $d | ([["mid", ($L | sort_by((0 - .mid), .seq))], ["edge", ($L | map(select(.c != null)) | sort_by((0 - .e), (0 - .mid)))], ["waste", ($L | sort_by(.w, (0 - .mid)))], ["model", ($L | map(select(.c != null)) | sort_by((0 - .c), (0 - .mid)))]] | .[]) as [$r, $ord] | (5, 10, 20) as $M | (reduce $ord[] as $l ({legs: [], gc: {}, lm: 0}; if .lm >= ($M | log) then . elif ((.gc[$l.g] // 0) >= 3) then . else (.legs += [$l] | .gc[$l.g] = ((.gc[$l.g] // 0) + 1) | .lm += (1 / $l.a | log)) end)) as $t | {d: $d, rule: $r, M: $M, built: ($t.lm >= ($M | log)), n: ($t.legs | length), lnM: $t.lm, lpc: ($t.legs | map(.mid | log) | add), em: ($t.legs | map(1 - .mid) | add), ema: ($t.legs | map(1 - .a) | add), miss: ($t.legs | map(1 - .y) | add), wbar: ($t.legs | map(.w) | add / length), mmid: ($t.legs | map(.mid) | add / length)}' ../CLA-294_scripts/b_ranked_bt.jsonl > ladder_replay_small.jsonl
```

`ladder_replay.jsonl` is the same program with `(100, 250, 500, 1000) as $M` and an extra `pool: ($L | length)` field. Highest log-multiple reached on any date: 3.35 (about 28x, Dec 12).

Aggregate:

```
jq -s -c 'map(select(.built)) | group_by([.M, .rule]) | map({M: .[0].M, rule: .[0].rule, tickets: length, legs: (map(.n) | add), clean: (map(select(.miss == 0)) | length), pclean_mid: (map(.lpc | exp) | add * 100 | round / 100), em: (map(.em) | add * 100 | round / 100), miss: (map(.miss) | add), wbar: ((map(.wbar) | add / length) * 1000 | round / 1000), mmid: ((map(.mmid) | add / length) * 1000 | round / 1000), val5: (map(5 * (.lnM | exp) * (if .miss == 0 then 1 else 0 end)) | add * 100 | round / 100), expval5: (map(5 * ((.lnM + .lpc) | exp)) | add * 100 | round / 100)})' ladder_replay_small.jsonl
```

Paired by date (dates where both `waste` and `mid` built):

```
jq -s -c 'map(select(.built)) | group_by([.M, .d]) | map(select((map(.rule) | index("waste")) and (map(.rule) | index("mid")))) | map((map(select(.rule == "waste"))[0]) as $w | (map(select(.rule == "mid"))[0]) as $m | (map(select(.rule == "edge"))[0]) as $e | {M: $w.M, d: $w.d, wv: (($w.lnM + $w.lpc) | exp), mv: (($m.lnM + $m.lpc) | exp), ev: (if $e then (($e.lnM + $e.lpc) | exp) else null end), wx: ($w.miss - $w.em), mx: ($m.miss - $m.em), wn: $w.n, mn: $m.n}) | group_by(.M) | map({M: .[0].M, dates: length, waste_val: (map(.wv) | add / length * 1000 | round / 1000), mid_val: (map(.mv) | add / length * 1000 | round / 1000), diff: (map(.wv - .mv) | add / length * 1000 | round / 1000), sd: ((map(.wv - .mv) | add / length) as $mu | (map(pow(.wv - .mv - $mu; 2)) | add / (length - 1) | sqrt) * 1000 | round / 1000), waste_legs: (map(.wn) | add), mid_legs: (map(.mn) | add), waste_excess_miss: (map(.wx) | add * 100 | round / 100), mid_excess_miss: (map(.mx) | add * 100 | round / 100)})' ladder_replay_small.jsonl
```

## P3 — Calibration of the mid by waste bucket, two folds (A ≤ Dec 16, B ≥ Dec 17)

```
jq -s -c '[.[] | select((.sp == "nba" or .sp == "nhl") and .tight and .width_c <= 3 and .mid >= 0.85 and .mid < 0.98 and .a != null and .y != null)] | map(. + {w: ((.a / .mid | log) / (1 / .a | log)), f: (if .d <= "2026-12-16" then "A" else "B" end)} | . + {wb: (if .w <= 0.10 then "w1_le010" elif .w <= 0.20 then "w2_010_020" elif .w <= 0.35 then "w3_020_035" else "w4_gt035" end)}) | group_by([.wb, .f]) | map({wb: .[0].wb, f: .[0].f, n: length, dates: (map(.d) | unique | length), hit: ((map(.y) | add / length) * 1000 | round / 10), mid: ((map(.mid) | add / length) * 1000 | round / 10), ask: ((map(.a) | add / length) * 1000 | round / 10), d_pp: ((map(.y - .mid) | add / length) * 1000 | round / 10), se_pp: ((group_by(.d) | map(map(.y - .mid) | add)) as $s | (length) as $N | ($s | map(. * .) | add | sqrt) / $N * 1000 | round / 10), brier: ((map(pow(.mid - .y; 2)) | add / length) * 10000 | round / 10000)})' ../CLA-294_scripts/b_ranked_bt.jsonl
```

The SE is the date-cluster sandwich √(Σ_d S_d²)/N, where S_d is the date's summed residual.

## P4 — "Price too good to be true" (model − ask) buckets

```
jq -s -c '[.[] | select(.tight and .c != null and .y != null and .mid >= 0.80)] | map(. + {eb: (if (.c - .a) >= 0.10 then "e10plus" elif (.c - .a) >= 0.05 then "e05_10" elif (.c - .a) >= 0 then "e00_05" else "neg" end)}) | group_by([.sp, .eb]) | map({sp: .[0].sp, eb: .[0].eb, n: length, dates: (map(.d) | unique | length), hit: ((map(.y) | add / length) * 1000 | round / 10), mid: ((map(.mid) | add / length) * 1000 | round / 10), model: ((map(.c) | add / length) * 1000 | round / 10), brier_mid: ((map(pow(.mid - .y; 2)) | add / length) * 10000 | round / 10000), brier_model: ((map(pow(.c - .y; 2)) | add / length) * 10000 | round / 10000)})' ../CLA-294_scripts/b_ranked_bt.jsonl
```

The fold split for NCAAB is the same program restricted to `.sp == "ncaab"`, with `f` as in P3.

## P5 — Compliant capacity in the tracked panel

```
jq -s -c '[.[] | select((.sp == "nba" or .sp == "nhl") and .tight and .width_c <= 3 and .mid >= 0.85 and .mid < 0.98 and .a != null and .y != null and .cls != "NO_PROP") | select(((.cls | test("YES_PROP|STD_YES|PROT_YES")) | not) or (.mid >= 0.96))] | group_by(.d) | map(. as $L | ($L | map(. + {w: ((.a / .mid | log) / (1 / .a | log))}) | sort_by(.w, (0 - .mid))) as $o | (reduce $o[] as $l ({gc: {}, lm: 0, n: 0}; if ((.gc[$l.g] // 0) >= 3) then . else (.gc[$l.g] = ((.gc[$l.g] // 0) + 1) | .lm += (1 / $l.a | log) | .n += 1) end)) as $t | {d: .[0].d, pool: length, cls: (group_by(.cls) | map({(.[0].cls): length}) | add), n_used: $t.n, maxM: (($t.lm | exp) * 10 | round / 10)})' ../CLA-294_scripts/b_ranked_bt.jsonl
```

Result: 1 to 8 eligible legs per date, all YES props at 96c+, with a best multiple of 1.0x to 1.3x. The tracked panel holds no NBA or NHL game lines, so it cannot measure line or booster capacity. The report takes that from CLA-377.

## P6 — False-promotion rate and power of a CLV close-beat bar (manometer claim)

```
jq -n -c 'def lf($m): if $m > 0 then ([range(1; $m + 1)] | map(log) | add) else 0 end; def tail($n; $k0; $p): [range($k0; $n + 1)] | map(. as $k | (lf($n) - lf($k) - lf($n - $k) + $k * ($p | log) + ($n - $k) * ((1 - $p) | log)) | exp) | add; [60, 100, 300] | map(. as $n | (($n * 0.55) | ceil) as $k | (($n * 0.5 + 3 * (($n * 0.25) | sqrt)) | ceil) as $k3 | {n: $n, k55: $k, false_promote_55: (tail($n; $k; 0.5) * 10000 | round / 10000), power_55_if_true53: (tail($n; $k; 0.53) * 10000 | round / 10000), power_55_if_true55: (tail($n; $k; 0.55) * 10000 | round / 10000), k_t3: $k3, false_promote_t3: (tail($n; $k3; 0.5) * 100000 | round / 100000), power_t3_if_true55: (tail($n; $k3; 0.55) * 10000 | round / 10000)})'
```

Golden values: n = 60 → 55% bar false-promotes 0.2595, t ≥ 3 bar 0.00134; n = 300 → 0.0470 and 0.00158.
