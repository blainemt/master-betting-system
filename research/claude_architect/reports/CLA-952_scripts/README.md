# CLA-952 scripts: walk-forward validation "Not found" (pass 4)

Claude Architect worker 7, 2026-12-30, 6:47 to 7:12 AM PT. Research and shadow prototype only.

- Every number came from inline single-line `jq` programs (`python3 -c` needs approval in this runner). `cla952_cert_audit_shadow.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** Inputs are four sibling extracts whose builders filtered on the ticker date token before joining results. P9 confirms the latest date in each source is 2026-12-26 (MLB: 2026-09-27). No game dated 2026-12-27 or later was read.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-952_scripts`. Type paths in full (a path holding `..` is refused, and so is a redirect target built from a shell variable).

## Files

| File | Rows | What |
|---|---:|---|
| `u_trk.jsonl` | 19,888 | Tracker-universe legs (from `R/CLA-781_scripts/g781.jsonl`), mid 0.80+, quote width 5c or less, quote at tip minus 30 min, Dec 3-26 |
| `u_per.jsonl` | 27,919 | Period-market legs (from `R/CLA-939_scripts/per939_raw.jsonl`), favoured side, mid 0.80+, width 5c or less, quote 2 h or more before the game, Nov 6-Dec 26 |
| `u_mlb.jsonl` | 12,543 | MLB strikeout-ladder legs (from `R/CLA-934_scripts/p934_legs.jsonl`), favoured side, mid 0.80+, last pre-game quote, Mar 25-Sep 27 2026 |
| `u_plc.jsonl` | 3,932 | Unique placed pre-game legs (from `R/CLA-758_scripts/legs758.jsonl`), ask 0.80+, score = ask (no mid on file), Dec 1-26 |
| `u_all.jsonl` | 64,282 | The four files concatenated. Fields `src, d, g, cls, cat, m, a, w, y` |
| `wf_shift.jsonl` | 30,308 | Every leg at mid 0.90+ with walk-forward shifts from strictly earlier dates of its source: `i` date index, `dx` expanding, `de` decayed (0.7 per date), `d3` last three dates, `d1` last date, `dcx`/`dce` per class, `dkx`/`dke` per category. All shrunk by 200 pseudo-legs |
| `wf_cert.jsonl` | 56,909 | Test legs (date index 5+) with `ct` mid in whole cents, `lb` leg-level bin-certificate floor, `ls` set-level gate floor, `lk` per-category bin floor, `kev` evidenced bins for the category |
| `wf_va.jsonl` | 26,910 | Test legs at mid 0.90+ with walk-forward Venn-Abers bounds `p0`, `p1` |
| `multiple_testing_ledger.jsonl` | 10 | Families and cell counts |
| `cla952_cert_audit_shadow.py` | | Shadow layer `cla952.cert_audit.v1` (unexecuted, standard library only) |

`cat`: FLOOR = YES player prop, CEIL = NO player prop, TAIL = spread/total/team total, ML = winner; placed legs add PFLOOR = `*PROT` YES. For MLB, FLOOR = YES on a low strikeout rung and CEIL = NO on a high rung.

## Programs

### P1 builders (four calls, then `cat` into `u_all.jsonl`)
```
jq -c 'select(.m != null and .m >= 0.8 and .w != null and 6 > .w) | {src: "trk", d, g, cls: (.s + "/" + .cls), cat: (if .cls == "yes_floor" then "FLOOR" elif .cls == "no_ceiling" then "CEIL" elif .cls == "ml" then "ML" else "TAIL" end), m, a: .a1, w, y}' R/CLA-781_scripts/g781.jsonl > S/u_trk.jsonl
jq -c '((.a + .b) / 2) as $m | select(.b > 0.001 and .a < 0.999 and (.a - .b) < 0.0501) | (if $m >= 0.5 then {sd: "Y", m: $m, a: .a, y: .r} else {sd: "N", m: (1 - $m), a: (1 - .b), y: (1 - .r)} end) as $L | select($L.m >= 0.8) | {src: "per", d: ("2026-" + .d), g: .ev, cls: ((.sp | ascii_downcase) + "/" + .mt + "/" + $L.sd), cat: (if .mt == "WIN" then "ML" else "TAIL" end), m: $L.m, a: $L.a, w: (((.a - .b) * 100) | round), y: $L.y, per}' R/CLA-939_scripts/per939_raw.jsonl > S/u_per.jsonl
jq -c 'select(.bid > 0.001 and .ask < 0.999) | (if .m >= 0.5 then {sd: "floor", m: .m, a: .ask, y: .y} else {sd: "ceil", m: (1 - .m), a: (1 - .bid), y: (1 - .y)} end) as $L | select($L.m >= 0.8) | {src: "mlb", d: .date, g: ((.gp | tostring) + "_" + (.pid | tostring)), cls: ("mlb/K/" + $L.sd), cat: (if $L.sd == "floor" then "FLOOR" else "CEIL" end), m: $L.m, a: $L.a, w: (((.ask - .bid) * 100) | round), y: $L.y, r}' R/CLA-934_scripts/p934_legs.jsonl > S/u_mlb.jsonl
jq -s -c 'map(select((.live | not) and .a >= 0.8 and .a < 1)) | group_by(.leg) | map(min_by(.d)) | .[] | {src: "plc", d, g, cls: (if .prot then "plc/PROT_YES" elif (.prop and .side == "yes") then "plc/STD_YES" elif .prop then "plc/NO_PROP" else ("plc/LINE_" + .side) end), cat: (if .prot then "PFLOOR" elif (.prop and .side == "yes") then "FLOOR" elif .prop then "CEIL" else "TAIL" end), m: .a, a: .a, w: null, y, sp: .s}' R/CLA-758_scripts/legs758.jsonl > S/u_plc.jsonl
```

### Shared definitions
```
def r4: (. * 10000 | round) / 10000;
def cs(f): (map(f) | add / length) as $mu | (group_by(.d) | map((map(f) | add) - $mu * length)) as $r | {mu: $mu, se: (if ($r | length) > 1 then (((($r | length) / (($r | length) - 1)) * ($r | map(. * .) | add)) | sqrt) / length else null end)};
def binb: group_by(.d) | map({key: .[0].d, value: (. as $r | reduce range(80; 99) as $c ({}; .[($c | tostring)] = {n: ([$r[] | select(.ct >= $c and .ct < $c + 2)] | length), k: (([$r[] | select(.ct >= $c and .ct < $c + 2) | .y] | add) // 0)}))}) | from_entries;
def cumb: (same as binb with select(.ct >= $c));
def cert($cb; $ds; $tau; $minn): reduce range(97; 79; -1) as $c ({ok: true, lam: null, ev: 0}; if .ok then ([$ds[] | ($cb[.][($c | tostring)] // {n: 0, k: 0}) | select(.n > 0)] as $v | (($v | map(.n) | add) // 0) as $N | if ($N < $minn) or (($v | length) < 3) then . else (($v | map(.k) | add) / $N) as $p | ($v | length) as $D | ($p - 1.2816 * ((($D / ($D - 1)) * ($v | map((.k - $p * .n) | . * .) | add)) | sqrt) / $N) as $lb | if $lb >= $tau then (.lam = $c | .ev += 1) else (.ok = false | .ev += 1) end end) else . end);
def topn($N): (sort_by(0 - .m)) as $s | if $N == 0 then 0 else $s[$N - 1].m as $v | ([$s[] | select(.m > $v)]) as $ab | ([$s[] | select(.m == $v)]) as $ti | ((($ab | map(.y) | add) // 0) + ($N - ($ab | length)) * (($ti | map(.y) | add) / ($ti | length))) end;
```
- `cs` is a mean with a date-clustered standard error. `binb` counts legs and hits per date in the 2c price window `[c, c+2)`; `cumb` is the cumulative version (price `>= c`).
- `cert` walks the price down from 97c in 1c steps. A window with under `$minn` earlier legs or under three earlier dates is skipped. The walk stops at the first evidenced window whose one-sided 90% lower bound (date-clustered ratio estimator, z = 1.2816) is below the target. `lam` is the lowest window that passed, `ev` the number of evidenced windows. With `binb` it is the leg-level certificate; with `cumb` it is CLA-186's set-level gate.
- `topn` is the expected hits of the top N legs by mid with ties shared (equal-count comparator).

### P2 baseline tables (`jq -s -c` on `u_all.jsonl`)
`group_by(.src)`, then `group_by` price band (80-85, 85-90, 90-93, 93-95, 95-97, 97+; bands cut on `(.m * 1000 | round)`), category and class at mid 0.90+. Row: n, dates, hit, mean mid, mean ask, `cs(.y - .m)` gap, z, Brier of mid and of ask.

### P3 walk-forward shifts -> `wf_shift.jsonl`
```
def z4: {Sx: 0, Nx: 0, Se: 0, Ne: 0}; map(select((.m * 1000 | round) >= 900)) | group_by(.src)[] | group_by(.d) as $G | reduce range(0; ($G | length)) as $i ({Se: 0, Ne: 0, Sx: 0, Nx: 0, H: [], C: {}, K: {}, out: []}; . as $st | $G[$i] as $g | ($st.Sx / ($st.Nx + 200)) as $dx | ($st.Se / ($st.Ne + 200)) as $de | ((($st.H | map(.s) | add) // 0) / ((($st.H | map(.n) | add) // 0) + 200)) as $d3 | ((($st.H | last | .s) // 0) / ((($st.H | last | .n) // 0) + 200)) as $d1 | ($g | map(. as $l | ($st.C[$l.cls] // z4) as $c | ($st.K[$l.cat] // z4) as $k | $l + {i: $i, dx: $dx, de: $de, d3: $d3, d1: $d1, dcx: ($c.Sx / ($c.Nx + 200)), dce: ($c.Se / ($c.Ne + 200)), dkx: ($k.Sx / ($k.Nx + 200)), dke: ($k.Se / ($k.Ne + 200))})) as $o | ($g | map(.y - .m) | add) as $s | ($g | length) as $n | .out += $o | .Sx += $s | .Nx += $n | .Se = (0.7 * $st.Se + $s) | .Ne = (0.7 * $st.Ne + $n) | .H = (($st.H + [{s: $s, n: $n}]) | if length > 3 then .[1:] else . end) | .C = (reduce ($g | group_by(.cls))[] as $cg ($st.C; ($cg[0].cls) as $kk | (.[$kk] // z4) as $c | ($cg | map(.y - .m) | add) as $cs | .[$kk] = {Sx: ($c.Sx + $cs), Nx: ($c.Nx + ($cg | length)), Se: (0.7 * $c.Se + $cs), Ne: (0.7 * $c.Ne + ($cg | length))})) | .K = (same reduce over group_by(.cat) from $st.K)) | .out[]
```
The state is updated only after a date's legs have been emitted, so every shift uses strictly earlier dates.

### P4 shift arms and persistence (`jq -s -c` on `wf_shift.jsonl`)
```
def clip: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; def bd(f): ((.m + f) | clip) as $p | (((.y - $p) * (.y - $p)) - ((.y - .m) * (.y - .m))); def arm(f): (length) as $N | (group_by(.d) | map(map(bd(f)) | add)) as $s | (($s | add) / $N) as $mu | ((($s | map(. * .) | add) | sqrt) / $N) as $se | [($mu * 1000000 | round / 10), (if $se > 0 then ($mu / $se * 100 | round / 100) else null end)]; def ac1: . as $r | (add / length) as $mu | (([range(1; length) as $i | ($r[$i] - $mu) * ($r[$i - 1] - $mu)] | add) / (map((. - $mu) * (. - $mu)) | add));
```
Test legs are `.i >= 5`. Each arm prints `[Brier difference x 1e5, z]`; positive means worse than the raw mid. `ac1` is the lag-1 autocorrelation of the date-level mean of `y - m` over dates with 20 or more legs. Groups: each source, and each source x category with 300 or more legs.

### P5 certificates -> `wf_cert.jsonl`, then summary
```
group_by(.src)[] | map(. + {ct: ((.m * 100 + 0.000001) | floor)}) as $R | ($R | map(.d) | unique) as $D | ($R | binb) as $CB | ($R | cumb) as $CU | ($R | group_by(.cat) | map({key: .[0].cat, value: binb}) | from_entries) as $KB | range(5; ($D | length)) as $i | $D[$i] as $td | $D[0:$i] as $ds | cert($CB; $ds; 0.9; 50) as $b | cert($CU; $ds; 0.9; 50) as $s | ($KB | map_values(cert(.; $ds; 0.9; 30))) as $kc | $R[] | select(.d == $td) | . + {lb: $b.lam, ls: $s.lam, lk: $kc[.cat].lam, kev: $kc[.cat].ev}
```
Rules in the summary: naive `ct >= 90`; bin certificate `lb != null and ct >= lb`; set gate `ls != null and ct >= ls`; per-category `if kev == 0 then (pooled bin rule) elif lk == null then false else ct >= lk end`; marginal window `ct >= lb and ct < lb + 2`; added below 90c `ct >= ls and ct < 90`. Each rule: n, hit, mean mid, dates with hit 0.90+, and `eq` = sum over dates of `topn(count selected that date)` divided by n.

P5b repeats the pooled bin certificate at target 0.95. P5c runs `cert` once per source on all dates (the frozen floor for the next slate) and prints the window table `[c, N, hit, lower bound]` for c = 97..86.

### P6 Venn-Abers -> `wf_va.jsonl`
The `pav`, `at`, `hist` and `va` definitions are copied unchanged from `R/CLA-186_scripts/README.md`; `hb` = mid in half cents; burn-in five dates; test legs `hb >= 180`. Summary: paired Brier of `p1 / (1 - p0 + p1)` against the mid, date-clustered; selection `p0 >= 0.9` against `topn`.

### P7 online floor (`jq -s -c` on `u_all.jsonl`)
```
group_by(.src)[] | group_by(.d) as $G | (reduce range(0; ($G | length)) as $i ({lam: 90, rows: []}; .lam as $L | $G[$i] as $g | ($g | map(select(.m * 100 >= $L - 0.000001))) as $sel | ($sel | map(select(.m * 100 < $L + 3))) as $mg | .rows += [{i: $i, lam: $L, n: ($sel | length), k: (($sel | map(.y) | add) // 0), sm: (($sel | map(.m) | add) // 0)}] | .lam = (if ($mg | length) >= 10 then ([([($L + 20 * ((1 - (($mg | map(.y) | add) / ($mg | length))) - 0.10)), 85] | max), 97] | min) else $L end)) | .rows | map(select(.i >= 5)))
```
Compared with fixed floors 86..95 on the same test dates, interpolated to the same leg count.

### P8 selection, Kelly, Dabble
- Top 16 / top 8: `def pick($K; f): group_by(.d) | map(select(.[0].i >= 5) | (group_by(.g) | map(sort_by([(0 - f), .cls, (0 - .m)]) | first)) | sort_by([(0 - f), .g]) | .[0:$K])`, with `f` = `.m`, `.m + .dce`, `.m + .dcx`, `.m + .dke`. Ties break on game id, which is blind to the outcome.
- Kelly on `R/CLA-938_scripts/tk938.jsonl` (tickets from the 6th date of each universe on): `post = 1 / pa0`; `keep` = 0.89 under 25x, 0.65 at 25-300x, 0.42 at 300-2,000x, 0.11 above (CLA-941 unseen fills); Kelly is positive when `pm0 * keep / pa0 > 1`; break-even leg edge in cents at a 93c leg = `93 * ((pa0 / (pm0 * keep)) ^ (1 / K) - 1)`.
- Dabble on `R/CLA-921_scripts/dab921.jsonl` (rows with `mp`): burn-in eight dates; from earlier legs, base rate `b`, shift `sum(y - mp) / (n + 50)`, slope `sum((y - b)(mp - b)) / sum((mp - b)^2)` clipped to [0, 1.5], cap = argmin of earlier Brier over {0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 1}.

### P9 seal check
`group_by(.src) | map({s, n, dmin, dmax, nd})` on `u_all.jsonl`.

## Golden values

| Check | Value |
|---|---|
| `u_all.jsonl` rows; latest dates | 64,282; trk, per, plc 2026-12-26; mlb 2026-09-27 |
| Legs at mid 0.90+ (trk, per, mlb, plc) | 9,683; 12,545; 6,045; 2,035 |
| Test legs at 0.90+ and test dates | 7,449 / 17; 11,768 / 44; 6,020 / 179; 1,673 / 12 |
| Naive hit at 0.90+ on test dates | 94.23; 92.50; 92.71; 92.05 |
| Bin-certificate floor, median | 92; 92; 91; 93 |
| Set-gate floor, median, and hit | 83, 90.57; 87, 91.13; 84, 90.12; 89, 91.71 |
| Decayed-shift arm, Brier x 1e5 and z | -0.3, -0.28; -4.2, -0.67; +10.0, 2.28; +5.0, 0.96 |
| Venn-Abers Brier difference x 1e5 and z | +4.0, 0.69; +9.7, 1.41; +16.9, 1.67; +17.8, 0.97 |
| Top 16 by mid, hits of legs | 237/243; 526/571; 2,508/2,662; 117/124 |
| Synthetic tickets scored; Kelly-positive | 3,268; 0 |
| Dabble test legs; top-16 hits; raw and capped expectation | 307; 69 of 112; 78.0; 70.4 |

## Traps met

- A path holding `..` is refused even when it resolves inside the repo; the whole call is dropped.
- For MLB and placed legs the class and the category are the same partition, so the per-category arms duplicate the per-class arms (112 shift cells, 98 distinct).
- The top-down certificate walk fails a category whose highest evidenced window is thin or unlucky (placed NO props: 35 legs at 96c+ hit 94.3%, so no certificate although the 90-93c window hit 92.8%). Report "first window failed" separately from "no evidence".
- `tk938.jsonl` universes overlap ("all" contains the others), so its 3,268 scored tickets are not independent.
- Placed legs carry no mid; every placed-leg number here is against the ask.
