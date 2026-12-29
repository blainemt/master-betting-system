# CLA-682 scripts: walk-forward validation of the 2026-12-26 discovery "Findings"

Every number in the report came from single-line `jq` programs run inline (the runner refused `python3 -c`). No database was opened. Inputs are earlier briefs' saved extracts, all graded on or before Dec 26, 2026. `S` = `research/claude_architect/reports/CLA-682_scripts` (type it in full; shell variables are refused).

## Inputs

| File | Rows | What |
|---|---:|---|
| `CLA-186_scripts/base.jsonl` | 26,977 | Tracked Kalshi legs Dec 3–26: `d` date, `sp`, `fam`, `sd`, `a` last pregame ask, `m` mid, `c` production `cal_p`, `y` result, `g` game, `h` = 1 on Dec 26 |
| `CLA-175_scripts/tl.jsonl` | ticket-leg rows | Placed legs Oct–Dec 26 with `cls` (PROT_YES, YES_PROP, NO_CEIL, TAIL, ML), `a` ask, `y` |
| `CLA-055_scripts/legs_graded.jsonl` | 704 | Dabble slip legs with no-vig `p`, `hit`, `league`, `key` |

## Outputs

| File | Rows | What |
|---|---:|---|
| `wf.jsonl` | 40,084 | One row per test leg and input (`in` = `c` model or `m` mid): `x` raw input, `ps` prior shift, `pl` Platt, `iso` isotonic, `dl` fitted shift, `wa`/`wb` Platt, `ntr` training legs at 0.85+, `tb` in-sample training Brier of each method on 0.85+ rows |
| `wf_plc.jsonl` | 3,090 | Placed unique legs at ask 0.90+ on test dates: `ps` class×sport prior shift on the ask, `pss` shrunk shift, `pl` Platt |
| `sel.jsonl` | 40,084 | `wf.jsonl` plus `cf` (method chosen by in-sample fit), `cb` (method chosen by trailing walk-forward Brier), `pf`/`pb` their predictions |
| `score_mid90.jsonl`, `score_own90.jsonl` | | Scores on the mid 0.90+ set and on each input's own 0.90+ set |

## Shared jq definitions

```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def nshift($rows): ($rows|map(.y)|add) as $sy | reduce range(0;8) as $i (0; . as $d | ($rows | map((.lx + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001)));
def platt($rows): (Newton, 15 steps, ridge 0.001; identical to CLA-103 README P3)
def pav($rows): (pool-adjacent-violators on 0.5 pp bins; identical to CLA-103 README P3)
def isop($bl; $x): ([$bl[] | select(.x <= $x)] | if length == 0 then $bl[0] else last end) | (.s / .n);
def cd(f; g): paired Brier difference f minus g, date-clustered SE (D/(D-1) factor, guarded for D = 1)
```

## W1. Tracked walk-forward (`wf.jsonl`)

Cell = sport|family|side (15 cells). Test dates = 6th date onward. Training = every earlier date of the cell (expanding), at least 200 legs. Prior shift: intercept-only logistic on logit(input) fit on training legs with input >= 0.85 (needs 50). Platt and isotonic: fit on input >= 0.70. In-sample Brier `tb` is scored on training legs with input >= 0.85.

```
jq -s -c '<defs>; def bri($rows; f): ($rows | map((f - .y) * (f - .y)) | add) / ($rows|length); map(select(.a != null and .m != null and .c != null and .a > 0 and .a < 1 and .m > 0 and .m < 1 and .c > 0 and .c < 1)) | map(. + {k: (.sp + "|" + .fam + "|" + .sd), w: (((.a - .m) * 2000 | round) / 1000)}) as $R | ($R|map(.d)|unique) as $dates | ($R|map(.k)|unique) as $ks | $dates[5:][] as $d | $ks[] as $k | ($R|map(select(.k == $k))) as $C | ($C|map(select(.d == $d))) as $te | select(($te|length) > 0) | ($C|map(select(.d < $d))) as $tr | select(($tr|length) >= 200) | ("c","m") as $in | ($tr | map(. + {x: .[$in]}) | map(. + {lx: (.x|clip|lg), xr: (.x*200|round/200)})) as $T | ($T|map(select(.x >= 0.85))) as $T85 | ($T|map(select(.x >= 0.70))) as $T70 | (if ($T85|length) >= 50 then nshift($T85) else 0 end) as $dl | platt($T70) as $w | pav($T70) as $iso | (if ($T85|length) >= 50 then {raw: bri($T85; .x), ps: bri($T85; ((.lx + $dl)|sg)), pl: bri($T85; (($w.a + $w.b*.lx)|sg)), iso: bri($T85; (isop($iso; .xr)|clip))} else null end) as $tb | $te[] | .[$in] as $x | ($x|clip|lg) as $lx | {d, k, sp, fam, sd, g, a, m, c, y, w, h, in: $in, x: $x, ps: (($lx + $dl)|sg), pl: (($w.a + $w.b*$lx)|sg), iso: (if $x >= 0.70 then (isop($iso; ($x*200|round/200))|clip) else $x end), dl: $dl, wa: $w.a, wb: $w.b, ntr: ($T85|length), tb: $tb}' research/claude_architect/reports/CLA-186_scripts/base.jsonl > S/wf.jsonl
```

## W2. Placed-leg class walk-forward (`wf_plc.jsonl`)

Unique legs (`group_by(.m + "|" + .s) | map(.[0])`), cell = cls|sport, training = earlier dates at ask >= 0.85 (shift needs 50, Platt needs 100), test = ask >= 0.90. `pss` shrinks the shift by n/(n+200).

```
jq -s -c '<defs>; map(select(.a != null and .a > 0 and .a < 1 and .y != null)) | group_by(.m + "|" + .s) | map(.[0]) | map(. + {k: (.cls + "|" + .sp), x: .a, lx: (.a|clip|lg)}) as $R | ($R|map(.d)|unique) as $dates | ($R|map(.k)|unique) as $ks | $dates[5:][] as $d | $ks[] as $k | ($R|map(select(.k == $k))) as $C | ($C|map(select(.d == $d and .x >= 0.90))) as $te | select(($te|length) > 0) | ($C|map(select(.d < $d and .x >= 0.85))) as $tr | (if ($tr|length) >= 50 then nshift($tr) else 0 end) as $dl | (($tr|length) / (($tr|length) + 200)) as $sh | (if ($tr|length) >= 100 then platt($tr) else {a:0,b:1} end) as $w | $te[] | {d, k, cls, sp, g, a, y, ntr: ($tr|length), ps: ((.lx + $dl)|sg), pss: ((.lx + $dl*$sh)|sg), pl: (($w.a + $w.b*.lx)|sg), dl: $dl}' research/claude_architect/reports/CLA-175_scripts/tl.jsonl > S/wf_plc.jsonl
```

## W3. Fit-based vs benchmark-based selection (`sel.jsonl`)

Per input|cell, dates in order. Fit choice = argmin of that date's in-sample `tb` (raw if null). Benchmark choice = argmin of cumulative squared error on all earlier test dates' legs with input >= 0.85 (raw before the first test date).

```
jq -s -c 'def pick($o): ($o | to_entries | min_by(.value) | .key); group_by(.in + "|" + .k) | map(sort_by(.d) | group_by(.d)) | .[] | reduce .[] as $day ({acc: {raw: 0, ps: 0, pl: 0, iso: 0}, nacc: 0, out: []}; . as $s | ($day[0].tb) as $tb | (if $tb == null then "raw" else pick($tb) end) as $cf | (if $s.nacc == 0 then "raw" else pick($s.acc) end) as $cb | ($day | map(select(.x >= 0.85))) as $u | {acc: {raw: ($s.acc.raw + ($u|map((.x - .y)*(.x - .y))|add // 0)), ps: ($s.acc.ps + ($u|map((.ps - .y)*(.ps - .y))|add // 0)), pl: ($s.acc.pl + ($u|map((.pl - .y)*(.pl - .y))|add // 0)), iso: ($s.acc.iso + ($u|map((.iso - .y)*(.iso - .y))|add // 0))}, nacc: ($s.nacc + ($u|length)), out: ($s.out + ($day | map({d, k, in, x, m, y, h, raw: .x, ps, pl, iso, cf: $cf, cb: $cb, pf: (if $cf == "raw" then .x else .[$cf] end), pb: (if $cb == "raw" then .x else .[$cb] end)})))}) | .out[]' S/wf.jsonl > S/sel.jsonl
```

## W4. Murphy decomposition (0.02 bins on the predictor, `in == "c"` rows = every test leg once)

```
def dec(f): length as $n | (map(.y)|add/$n) as $yb | (group_by(f*50|floor) | map({n: length, p: (map(f)|add/length), o: (map(.y)|add/length)})) as $b | {brier: (map((f - .y)*(f - .y))|add/$n), rel: (($b|map(.n*(.p - .o)*(.p - .o))|add)/$n), res: (($b|map(.n*(.o - $yb)*(.o - $yb))|add)/$n), unc: ($yb*(1 - $yb))};
```

## W5. Width and liquidity weighting (base.jsonl)

Width `w = 2 (ask − mid)`, floored at 0.01. Liquidity weight = 0.01 / w (1 for a 1c quote, 0.2 for a 5c quote). Bands on the mid: 0.70–0.80, 0.80–0.90, 0.90–0.95, 0.95+. Width buckets: 1c, 2c, 3–4c, 5c+.

## W6. Dabble league prior shift

Unique legs by `key`, leagues restricted to the six core sports, test dates from the 4th date, per-league shift fit on earlier dates (needs 40 legs), top 16 per slate by raw `p` vs shifted.

## W7. Board rule backtest (report §6.1)

```
jq -s -c 'map(select(.m >= 0.85)) | group_by(.in + "|" + .k) | map(. as $C | ($C|map(.d)|unique) as $ds | ($C[0].in) as $in | ($ds[] as $D | ($C | map(select(.d < $D and .d >= (($D + "T00:00:00Z" | fromdateiso8601) - 14*86400 | todate | .[0:10])))) as $W | select(($W|map(.d)|unique|length) >= 1) | ((if $in == "c" then ["x","ps","pl","iso"] else ["ps","pl","iso"] end)[] as $s | ($W | group_by(.d) | map({n: length, s: (map(((.[$s] - .y)*(.[$s] - .y)) - ((.m - .y)*(.m - .y)))|add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $mu | ($c|length) as $K | (if $K > 1 then ((($K/($K-1)) * ($c|map((.s - $mu*.n)*(.s - $mu*.n))|add) | sqrt) / $N) else null end) as $se | {k: ($in + "|" + $C[0].k), D: $D, s: $s, K: $K, N: $N, t: (if $se != null and $se > 0 then ((0 - $mu)/$se) else 0 end)}))) | flatten | {windows: length, eligible: (map(select(.K >= 10 and .N >= 300))|length), pass: (map(select(.K >= 10 and .N >= 300 and .t >= 3))), max_t_eligible: (map(select(.K >= 10 and .N >= 300))|max_by(.t))}' S/wf.jsonl
```

Golden: 1,113 windows, 77 eligible, 0 pass, best eligible t 0.73 (iso on `m|ncaab|spread|no`, Dec 21).

## Golden values

| Check | Value |
|---|---|
| Tracked test legs (`in == "c"`) | 20,042 on 16 dates (Dec 8–26); mid 0.90+ 6,350 |
| NCAAB lines, `cal_p` 0.90+: Brier raw / prior shift / Platt / isotonic / mid | 0.07944 / 0.07876 / 0.07853 / 0.07846 / 0.07243 (n 3,296) |
| Same, tail ECE raw / prior shift / Platt / isotonic / mid | 0.0345 / 0.0181 / 0.0124 / 0.0062 / 0.0121 |
| Mid 0.90+ all classes: Brier mid / mid+shift / mid+Platt / mid+iso | 0.05681 / 0.05696 / 0.05699 / 0.05724 |
| NCAAB model Murphy: Brier, REL, RES (model vs mid) | 0.13242, 0.00080, 0.00636 vs 0.12154, 0.00102, 0.01743 |
| Fit-based selection picks isotonic | 6,475 of 6,527 model legs; 6,350 of 6,350 mid legs |
| Placed PROT_YES ask 0.90+: n, hit, ask, prior-shift Brier minus ask | 380, 0.8895, 0.9352, −0.00152 (SE 0.00080) |
| PROT_YES ask 0.96+ / 0.93–0.96 / 0.90–0.93 | 91 of 91 / 0.845 of 129 / 0.8625 of 160 |
| Dabble Brier raw / league shift | 0.22892 / 0.24176 (455 legs); top-16 hits 162 / 159 over 15 slates |
