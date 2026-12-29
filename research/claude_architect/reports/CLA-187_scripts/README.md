# CLA-187 scripts: horizon calibration, leg-count markup, NCAAB ask-shrink

Built 2026-12-27 with `jq` only (Python and DuckDB are refused in the parallel runner).
`S` below is this directory; `R` is `research/claude_architect/reports`. Every program is one line and has no apostrophes, so it can be pasted inside single quotes.

## Files

| File | Rows | Fields |
|---|---|---|
| `hz_raw.jsonl` (intermediate, deleted to save 23 MB; rebuild with P1) | 105,522 | `l` leg (`ticker:side`), `t` ticker, `sp`, `mk` market, `sd` side, `g` ESPN game id, `d` slate date (PT), `th` threshold, `a` ask, `b` bid, `c` cal_p, `h` seconds to start, `hb` fine bucket 0–7 (10m, 30m, 60m, 3h, 6h, 12h, 24h, more) |
| `hz.jsonl` | 100,740 | the same plus `y` (1 = leg hit); void and scalar results dropped |
| `hz1.jsonl` | 100,736 | the same plus `hk` (0 under 1h, 1 = 1–3h, 2 = 3–6h, 3 = 6–12h, 4 = 12–24h, 5 = 24h+), one row per leg per `hk` |
| `wf.jsonl` | 69,583 | test rows Dec 9–25 (first six tracker dates, Dec 3–8, are training only): `m` mid, `w` width, `p2` pooled Platt, `p3` horizon Platt, `p4` horizon offset, coefficients `pa,pb,ha,hbb,ho`, training rows `hn` |
| `asof.jsonl` | 134,472 | as-of view: for each leg, the last logged quote at or before 10 min, 1h, 3h, 6h, 12h, 24h before start (`hk` 0–5), `age` = seconds between that quote and the checkpoint |
| `wf_asof.jsonl` | 94,020 | the P3 walk-forward run on `asof.jsonl`; same fields as `wf.jsonl` plus `age` |
| `tk.jsonl` | 339 | one row per real ticket: `tk`, `d`, `n` legs, `ng` games, `c` all-in dollars per contract, `A` ask product, `P` price ex-fee, `yv` = ln(P/A), `u` = −ln A, `wins`, `prot` |
| `mk_wf.jsonl` | 283 | walk-forward errors per test ticket: `e0` product, `e1` flat, `e2` linear in n, `e3` monotone step in n, `e4` hinge in u, `e5` fixed three-knot curve, `e7` curve + ln n |
| `plc_hz.jsonl` | 7,363 | placed ticket legs (from `R/CLA-175_scripts/tl.jsonl`) with `hrs` from placement to start (negative = in play) |
| `cla187_horizon_shadow.py` | | prototype, never executed |

## P1. One quote per leg per fine lead bucket

```
jq -c 'select(.ask != null and .tip != null and .logged_at != null) | ((.tip[0:19]+"Z"|fromdateiso8601) - (.logged_at[0:19]+"Z"|fromdateiso8601)) as $h | select($h > 0) | {l:.leg, t:.ticker, sp:.sport, mk:.market, sd:.side, g:.game_id, d:.tip[0:10], th:.threshold, a:.ask, b:.bid, c:.cal_p, h:$h, hb:(if $h < 600 then 0 elif $h < 1800 then 1 elif $h < 3600 then 2 elif $h < 10800 then 3 elif $h < 21600 then 4 elif $h < 43200 then 5 elif $h < 86400 then 6 else 7 end)}' research/forward_tracker/log.jsonl | jq -s -c 'group_by([.l,.hb]) | map(min_by(.h)) | .[]' > S/hz_raw.jsonl
```

All 220,855 `tip` and `logged_at` stamps carry `-08:00`, so the offset can be dropped before differencing.

## P2. Join outcomes

```
cat research/forward_tracker/results.jsonl S/hz_raw.jsonl | jq -c -n 'foreach inputs as $r ({}; if ($r|has("result")) then .[$r.ticker] = $r.result else . end; if ($r|has("hb")) then (.[$r.t]) as $res | select($res == "yes" or $res == "no") | $r + {y: (if $res == $r.sd then 1 else 0 end)} else empty end)' > S/hz.jsonl
```

Then `hz1.jsonl`: add `hk` and keep `min_by(.h)` per `[.l, .hk]`.

## P3. Walk-forward fits (pooled Platt, horizon Platt, horizon offset)

```
jq -s -c 'def lg: (if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def fit($cells; $free): reduce range(0; 30) as $i ({a: 0, b: 1}; . as $p | (reduce $cells[] as $c ({g0: 0, g1: 0, h00: 0, h01: 0, h11: 0}; (($p.a + $p.b * $c.x) | sg) as $q | ($c.n * $q * (1 - $q)) as $w | ($c.k - $c.n * $q) as $e | .g0 += $e | .g1 += $e * $c.x | .h00 += $w | .h01 += $w * $c.x | .h11 += $w * $c.x * $c.x)) as $s | ($s.g0 - 2 * $p.a) as $g0 | ($s.g1 - 2 * ($p.b - 1)) as $g1 | ($s.h00 + 2) as $h00 | ($s.h11 + 2) as $h11 | if $free then ($h00 * $h11 - $s.h01 * $s.h01) as $det | {a: ($p.a + ($h11 * $g0 - $s.h01 * $g1) / $det), b: ($p.b + ($h00 * $g1 - $s.h01 * $g0) / $det)} else {a: ($p.a + $g0 / $h00), b: 1} end); map(. + {m: ((.a + .b) / 2)} | . + {x: (.m | lg)}) as $R | ($R | map(.d) | unique) as $D | [ $D[6:][] as $t | ($R | map(select(.d < $t))) as $tr | ($tr | group_by([.sp, .hk, .m]) | map({sp: .[0].sp, hk: .[0].hk, x: .[0].x, n: length, k: (map(.y) | add)})) as $cells | ($cells | group_by(.sp) | map({key: .[0].sp, value: fit(.; true)}) | from_entries) as $P | ($cells | group_by([.sp, .hk]) | map({key: (.[0].sp + "|" + (.[0].hk | tostring)), value: {pl: fit(.; true), of: fit(.; false), n: (map(.n) | add)}}) | from_entries) as $H | $R[] | select(.d == $t) | ($P[.sp]) as $pp | ($H[.sp + "|" + (.hk | tostring)]) as $hh | {d, sp, mk, sd, g, l, hk, a, m, y, w: (.a - .b), pa: $pp.a, pb: $pp.b, ha: $hh.pl.a, hbb: $hh.pl.b, ho: $hh.of.a, hn: $hh.n, p2: (($pp.a + $pp.b * .x) | sg), p3: (if $hh == null then (($pp.a + $pp.b * .x) | sg) else (($hh.pl.a + $hh.pl.b * .x) | sg) end), p4: (if $hh == null then .m else (($hh.of.a + .x) | sg) end)} ] | .[]' S/hz1.jsonl > S/wf.jsonl
```

Training rows are first collapsed to cells of (sport, bucket, mid) with counts, so each Newton fit runs over at most 199 cells. Ridge penalty 2 toward `a = 0, b = 1`. Runs in about a minute.

Scoring: paired Brier difference with a date-clustered error,

```
def br(f): (.y - f) | . * .;
def dif(f; g): ((map(br(f) - br(g)) | add) / $N) as $mu | (group_by(.d) | map((map(br(f) - br(g)) | add) - length * $mu) | map(. * .) | add) as $ss | [$mu, ((($D / ($D - 1) * $ss) | sqrt) / $N)];
```

with `$N` rows and `$D` distinct dates, on `select(.a >= 0.90 and .w <= 0.0501)`.

## P3b. As-of checkpoints

The tracker writes a row only when a leg's ask, bid, model_p or cal_p changed (`research/forward_tracker/ft_common.py:63-64`), so the quote in force at a checkpoint is the last row at or before it. Bucket edges in `hz.jsonl` equal the checkpoints, so the as-of row is the smallest `h` at or above the checkpoint:

```
jq -s -c '[600, 3600, 10800, 21600, 43200, 86400] as $C | group_by(.l) | map(. as $rows | range(0; 6) as $i | ($rows | map(select(.h >= $C[$i])) | min_by(.h)) | select(. != null) | . + {hk: $i, age: (.h - $C[$i])}) | .[]' S/hz.jsonl > S/asof.jsonl
```

Then run P3 unchanged on `asof.jsonl` (it only needs `hk`) to get `wf_asof.jsonl`.

## P4. Ticket table

```
jq -s -c 'group_by(.tk) | map(select(.[0].stake != null and .[0].contracts != null and .[0].ts != null) | {tk: .[0].tk, d: .[0].ts[0:10], n: .[0].n, ng: .[0].ng, rows: length, nulla: (map(select(.a == null)) | length), c: (.[0].stake / .[0].contracts), A: (reduce (.[] | .a // 1) as $a (1; . * $a)), wins: (map(.y) | add), prot: (map(select(.cls == "PROT_YES")) | length), core: (map(select(.sp == "nba" or .sp == "nfl" or .sp == "nhl" or .sp == "cbb" or .sp == "cfb" or .sp == "mlb" or .sp == "ncaab" or .sp == "ncaaf")) | length)} | select(.rows == .n and .nulla == 0 and .core == .n) | . + {P: ((1.07 - ((1.1449 - 0.28 * .c) | sqrt)) / 0.14)} | . + {yv: ((.P / .A) | log), u: (0 - (.A | log))}) | .[]' R/CLA-175_scripts/tl.jsonl > S/tk.jsonl
```

## P5. Walk-forward markup models

For each test day `$t` (from the 11th distinct day on), from tickets with `.d < $t`: `m1` = median `yv`; OLS of `yv` on `n`; seven leg-count buckets (≤5, ≤10, ≤15, ≤20, ≤30, ≤45, more) with earlier medians, empty buckets filled from the bucket below, then a running maximum; `c4 = Σ h·yv / Σ h²` with `h = max(u − ln 20, 0)`; residual of the fixed curve regressed on `ln n`. Errors `e0`–`e7` are `yv` minus each prediction. The fixed curve is `0.149·(u − ln 20)⁺ + 0.284·(u − ln 300)⁺ + 0.407·(u − ln 3000)⁺`.

## P6. Placed legs with placement lead

```
cat R/CLA-090_scripts/legs_fl.jsonl R/CLA-175_scripts/tl.jsonl | jq -c -n 'foreach inputs as $r ({}; if ($r|has("tip")) then .[($r.e|split("-")|.[1])] = $r.tip else . end; if ($r|has("cls")) then (.[$r.g]) as $tip | select($tip != null and $r.ts != null and $r.a != null and ($r.ts|test("^[0-9]{4}-[0-9]{2}-[0-9]{2}T"))) | {tk: $r.tk, m: $r.m, s: $r.s, a: $r.a, y: $r.y, cls: $r.cls, sp: $r.sp, d: $r.d, k: $r.k, n: $r.n, hrs: ((($tip[0:19] + "Z" | fromdateiso8601) - ($r.ts[0:19] + "Z" | fromdateiso8601)) / 3600)} else empty end)' > S/plc_hz.jsonl
```

The join key is the game code inside the ticker (`26DEC03CLECHI`), so `*PROT`, total and spread legs in tracked games get a start time too.

## Golden values

| Check | Value |
|---|---|
| Tight 90c+ leg-quotes under 1h, all dates | 6,703 rows, mid 92.8, hit 92.9 |
| Tight 90c+ leg-quotes at 12–24h | 2,951 rows, mid 92.9, hit 92.0 |
| Walk-forward tight 90c+ rows / legs / games | 21,410 / 8,542 / 608 |
| Brier at mid, walk-forward tight 90c+ | 0.065897 |
| Horizon Platt minus pooled Platt | +0.000007 (SE 0.000013), 7 of 15 days |
| Horizon Platt minus mid | +0.000056 (SE 0.000021) |
| NBA pooled fit used on Dec 25 | a 0.109, b 0.942 |
| Test tickets / days | 283 / 32 |
| Mean abs error: product, flat, step in n, hinge in u, curve | 0.655, 0.535, 0.509, 0.409, 0.332 |
| Hinge in u minus step in n | −0.100 (SE 0.035), 23 of 32 days |
| NCAAB shrink: fitted w minus ask | −0.000062 (SE 0.000088), 7 of 15 days |
| NCAAB 0.945 cap minus ask | +0.000429 (SE 0.000154) |
| Placed 90c+ legs under 1h vs 1h+ | −0.2 vs −1.4 pp against ask; difference 1.2 (SE 0.7) |
| As-of tight 90c+ at 10 min / 6h / 12h checkpoints | 11,021 legs gap +0.2; 6,922 legs gap −0.1; 3,005 legs gap −0.8 pp vs mid |
| As-of walk-forward tight 90c+ rows; Brier at mid | 28,552; 0.062172 |
| As-of horizon Platt minus pooled Platt | −0.000003 (SE 0.000007), 6 of 15 days |
| As-of horizon offset minus mid | +0.000027 (SE 0.000019) |
| Legs selected on the 6h as-of quote, kept by the 10 min re-check | 6,409 of 6,922; hit 93.3% vs 93.0% (NBA + NHL 2,829 of 3,083; 92.6% vs 92.4%) |
| Same legs, drift 6h to 10 min: rose 1c+ | 1,203 legs, late mid 93.5, hit 91.4 |

## Traps

- The tracker runs about hourly and skips unchanged legs, so `hz1.jsonl` buckets mean "a changed quote was logged in this window", not "the leg was quoted in this window". Use `asof.jsonl` for decision-time questions. Only 26 tight 90c+ rows fall inside the last 10 minutes, so a last-minutes test is not possible either way.
- The as-of build does not read `runs.jsonl`; a logger outage would leave a stale carried quote.
- `CLA-174_scripts/panel_dec26.jsonl` has `lt` and `tip` without offsets and no `lead` field (the `lead` field exists only in `panel_ft.jsonl`).
- A leg sits in up to six lead buckets; cluster errors by date and report rows and distinct legs separately.
- Placed legs carry no bid. Compare them with the ask and remember the ask sits about 1.1 pp above the mid at 90c+.
