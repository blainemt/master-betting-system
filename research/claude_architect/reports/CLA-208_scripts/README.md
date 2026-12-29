# CLA-208 scripts

Produced on 2026-12-27 with read-only, single-line inline `jq`. The runner refuses `python3`, `duckdb` and `jq -f`, so every number in the CLA-208 report came from the programs below, pasted inline as the single-quoted `jq` argument. No SQLite database, parquet file, RFQ, order or network endpoint was touched. No new extracts were written; every program reads an earlier brief's saved extract. `R` stands for `research/claude_architect/reports`.

## Inputs

| File | Used for |
|---|---|
| `R/CLA-181_scripts/wf90.jsonl` | NCAAB `cal_p` >= 0.90 legs at the last quote (sections 4.1, 4.4, 4.10) |
| `R/CLA-185_scripts/panel.jsonl` | Quotes and `cal_p` at first / 12 h / 6 h / 3 h / 1 h / last (4.2, 4.3, 4.5, 4.6, 4.7) |
| `R/CLA-181_scripts/fills_sp.jsonl` | Priced combo fills (4.8) |
| `R/CLA-185_scripts/placed.jsonl` | Hours to tip at placement (4.2, 4.8) |
| `R/CLA-175_scripts/tl.jsonl` | Placed legs: ask, result, class (4.5, 4.9) |
| `R/CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs (`pm` model, `q` no-vig, `hit`) (4.7) |

## Shared functions

Date-clustered mean and standard error, returns `[mean, se]` (rows need `.d`; for fills swap `.d` for `.date`):

```
def cs(f): (group_by(.d) | map({s: (map(f)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | [$e, (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N) else null end)]; def sq: . * .;
```

## Programs

**P1. Cap at each checkpoint (4.2).** `jq -s -c` on `panel.jsonl`, with `cs` and `sq` in front:

```
map(select(.y != null and (.s == "ncaab" or .s == "cbb"))) as $R | ["F","c12","c6","c3","c1","L"][] as $k | ($R | map(select(.[$k] != null and .[$k].b != null and .[$k].cp != null and .[$k].cp >= 0.9 and .[$k].a < 0.995) | {d, y, g, c: .[$k].cp, a: .[$k].a, b: .[$k].b, hz: ((.tip - .[$k].t)/3600)} | . + {ca: ([.c, .a]|min), m: ((.a + .b)/2)})) | group_by(.d <= "2026-12-16")[] | {k: $k, win: (if .[0].d <= "2026-12-16" then "claim" else "fwd" end), n: length, dates: (map(.d)|unique|length), hz_med: (map(.hz)|sort|.[(length/2|floor)]), hit: cs(.y), gap_raw: cs(.y - .c), gap_ca: cs(.y - .ca), d_ca: cs(((.y - .ca)|sq) - ((.y - .c)|sq)), keep: (map(select(.ca >= 0.9))|length), keep_hit: (map(select(.ca >= 0.9))|cs(.y)), drop_hit: (map(select(.ca < 0.9))|cs(.y))}
```

**P2. Anchor variants (4.3).** Same row filter as P1 for `["c12","c6","c3","L"]`, then add:

```
. + {w: (.a - .b), m: ((.a + .b)/2)} | . + {p: {ask: ([.c,.a]|min), mid: ([.c,.m]|min), h8: ([.c, (if .w >= 0.0799 then .m else .a end)]|min), h3: ([.c, (if .w > 0.0201 then .m else .a end)]|min), q75: ([.c, (.a - 0.25 * .w)]|min)}}
```

and for each key `$r` report `cs(.y - .p[$r])` and `cs(((.y - .p[$r])|sq) - ((.y - .c)|sq))` per window.

**P3. Model-minus-ask buckets and market split (4.4).** `jq -s -c` on `wf90.jsonl`, `sp == "ncaab"`; bucket `dg = .c - .a` at `<= 0`, `<= 0.02`, `<= 0.05`, `<= 0.10`, else; market key is `.se` with the `KXNCAAMB` prefix removed plus `.sd`. Report `cs(.y - .c)`, `cs(.y - .a)`, and for markets the P1 screen fields.

**P4. Five-leg test under four tie orders (4.5).** `jq -s -c` on `panel.jsonl`; rows as P2 with `l` kept and `pa`, `pm`, `pq` = the ask, mid and quarter-width caps; inside each window, for `$mode` in `hiA, loA, nmA, nmD`:

```
def ord: if $mode == "hiA" then sort_by([(0 - .c), (0 - .a), .l]) elif $mode == "loA" then sort_by([(0 - .c), .a, .l]) elif $mode == "nmA" then sort_by([(0 - .c), .l]) else (sort_by([.c, .l]) | reverse) end; ($X | group_by(.d) | map((group_by(.g) | map(ord | .[0]) | ord) as $U | [range(0; (($U|length)/5|floor))] | map(. as $j | $U[($j*5):($j*5+5)] | {win: (if (map(.y)|all(. == 1)) then 1 else 0 end), hits: (map(.y)|add), raw: (reduce .[] as $x (1; . * $x.c)), ask: (reduce .[] as $x (1; . * $x.pa)), mid: (reduce .[] as $x (1; . * $x.pm)), q: (reduce .[] as $x (1; . * $x.pq))})) | add)
```

**P5. Placed NCAAB legs joined to tracker `cal_p` (4.5).** `cat R/CLA-185_scripts/panel.jsonl R/CLA-175_scripts/tl.jsonl | jq -c -n`:

```
(reduce inputs as $r ({cp: {}, out: []}; if ($r|has("nq")) then (if ($r.s == "ncaab" or $r.s == "cbb") then .cp[$r.l] = {cp6: ($r.c6.cp // $r.F.cp), lcp: $r.L.cp} else . end) elif ($r.sp == "cbb" and $r.a != null and $r.y != null and $r.d >= "2026-12-03") then (.cp[$r.m + ":" + $r.s]) as $q | if $q then .out += [{tk: $r.tk, d: $r.d, l: ($r.m + ":" + $r.s), a: $r.a, y: $r.y, cls: $r.cls, cp: $q.lcp, cp6: $q.cp6}] else . end else . end)) as $S | ($S.out | group_by(.l) | map(.[0])) as $U | ...
```

Sets: `(.cp - .a) > 0.05`; `.cp >= 0.9`; `.cp >= 0.9 and .a >= 0.9`; windows split at `.d <= "2026-12-16"`.

**P6. Width buckets at checkpoints (4.6).** `jq -s -c` on `panel.jsonl`, `y != null and d <= "2026-12-25"`, for `["c12","c6","L"]`: rows with checkpoint ask in [0.90, 0.995) and a bid; `w = a - b`; buckets `w <= 0.0201`, `<= 0.0501`, `< 0.0799`, else; report `cs(.y - .a)` and `cs(.y - .m)`.

**P7. Walk-forward wide-quote fraction (4.6).** Same rows restricted to `w >= 0.0799`:

```
($W|map(.d)|unique) as $DS | [ $DS[] as $D | ($W|map(select(.d < $D))) as $T | select(($T|length) >= 100) | (($T|map(.a - .y)|add) / ($T|map(.w)|add)) as $x | ($W|map(select(.d == $D)))[] | . + {x: $x, q: (.a - $x * .w)} ]
```

**P8. RFQ expanding refit (4.8).** `jq -s -c` on `fills_sp.jsonl` (use `cs` on `.date`):

```
def med: sort | if length == 0 then null elif (length % 2) == 1 then .[(length/2|floor)] else ((.[(length/2) - 1] + .[(length/2)]) / 2) end; def bk: if .F < 25 then 0 elif .F < 100 then 1 elif .F < 400 then 2 else 3 end; (map(select(.date >= "2026-12-01")) | sort_by(.date) | map(. + {b: bk})) as $F | ($F | map(.date) | unique) as $DS | [ $DS[] as $D | ($F | map(select(.date < $D))) as $T | select(($T|length) >= 30) | ($F | map(select(.date == $D)))[] | . as $x | ([0,1,2,3] | map(. as $b | ($T | map(select(.b == $b) | .dd)) | if length >= 5 then med else null end)) as $K | ($T | map(select(.F >= 100) | .dd) | med) as $k100 | (if $x.b == 0 then 0 else ($K[$x.b] // $k100) end) as $kb | $x + {e0: ($x.lm|fabs), e6: ((($x.P / ($x.A + (if $x.F >= 100 then 0.0006 else 0 end)))|log)|fabs), ex: ((($x.P / ([($x.A + $kb), ($x.A * 0.5)]|max))|log)|fabs), e1: ((($x.P / ($x.A + (if $x.F >= 25 then $k100 else 0 end)))|log)|fabs), k100: $k100} ]
```

`e0` product, `e6` the $0.0006 rule, `ex` expanding buckets, `e1` one expanding constant. The in-play split joins `placed.jsonl` first: `cat placed.jsonl fills_sp.jsonl | jq -c -n`, building `hz[tk] = min(hz)` from rows that have `cls`, and reading it with `(.mve|split("-")|.[0])`.

**P9. Rolling six-date promotion checks (4.10).** `jq -s -c` on `wf90.jsonl`:

```
(map(select(.sp == "ncaab") | . + {ca: ([.c, .a]|min)})) as $R | ($R|map(.d)|unique) as $DS | range(0; ($DS|length) - 5) as $i | $DS[$i:($i + 6)] as $W | ($R|map(select(.d as $d | any($W[]; . == $d)))) as $X | ($X | group_by(.d) | map((map(.y)|add/length) as $h | (map(select(.ca >= 0.9))|map(.y)|add/length) as $k | if ($k - $h) >= 0.01 then 1 else 0 end) | add) as $nd | ... {from: $W[0], to: $W[5], n: ($X|length), d_ca: ($X|cs(((.y - .ca)|sq) - ((.y - .c)|sq))), gap: ($X|cs(.y - .ca)), nd: $nd, ...}
```

The five-leg part is CLA-181's block program with `pr = product of .ca` (file row order).

**P10. Dabble analogue (4.7).** `jq -s -c` on `legs_u.jsonl`: `select(.hit != null and .pm != null and .q != null)`, `mn = min(pm, q)`; windows `<= 2026-11-30`, `<= 2026-12-16`, later; Brier of `pm`, `q`, `mn`; flag `pm > q + 0.05`.

**P11. Leg classes by ask band (4.9).** `jq -s -c` on `tl.jsonl`: `a != null and y != null and a >= 0.85 and a < 0.995 and d >= "2026-12-17"`, first row per `[m, s, d]`, bands `< 0.90`, `< 0.93`, `< 0.96`, else; split `d == "2026-12-26"`.

## Golden values (re-run to check)

- P1, last quote, forward: 2,068 legs, hit 0.9154, `d_ca` −0.0038 (SE 0.0008), keep 1,696 at 0.9363, dropped 0.8199. 6 h, forward: 1,553 legs, `d_ca` −0.0043 (0.0008), keep 1,284 at 0.9354. 12 h, claim: 3,339 legs, `d_ca` −0.0038 (0.0012).
- P2, 6 h, claim: gaps ask −0.0081, mid +0.0118, h8 +0.0031, h3 +0.0109, q75 0.0000; Brier change −0.0043, −0.0040, −0.0039, −0.0039, −0.0046.
- P3, forward: model at or below ask 1,052 legs, hit 0.948, `cal_p` 0.944, ask 0.971; over 10 pp above 179 legs, hit 0.782, ask 0.773. Spread NO forward 1,050 legs, `d_ca` −0.0060 (0.0023).
- P4, last quote, forward, 46 tickets: won 37 / 31 / 39 / 33 for hiA / loA / nmA / nmD; ask-cap sums 37.7 / 32.5 / 34.9 / 35.2; raw 42.0.
- P5: 956 joined rows, 481 unique legs, 62 tickets; model more than 5 pp above placed ask 116 legs, hit 0.716, ask 0.798, `cal_p` 0.890.
- P6, 6 h, claim: 2,358 / 2,565 / 921 / 1,305 legs; hit − ask −0.003 / −0.022 / −0.017 / −0.072.
- P7, 12 h, forward: 597 legs, fitted x 0.37 to 0.35, gaps ask −0.0365, mid +0.0391, x-rule +0.0194.
- P8: 169 scored fills on 14 dates; mean abs. error 0.634 / 0.311 / 0.287 / 0.287 for e0 / e6 / ex / e1; `ex − e6` −0.024 (SE 0.036); forward 93 fills 0.731 / 0.290 / 0.237 / 0.236; Dec 26 `ex` 0.169 against `e6` 0.077.
- P9: 12 windows; Brier check passes 12; all four checks plus 1,500 legs pass 6 (Dec 8–13, 9–14, 11–16, 12–17, 16–22, 17–23).
- P10: 105 / 226 / 78 legs; Brier change of the min −0.0039 / −0.0043 / +0.0052.
- P11: protected YES floors 96c+ 49 of 49 (Dec 21–25) and 40 of 40 (Dec 26); 90–95c 182 of 215 and 66 of 76.

## Traps met in this run

- `panel.jsonl` tags NCAAB as `ncaab` in `.s`; `tl.jsonl` uses `cbb` in `.sp`. The join key is `tl.m + ":" + tl.s` against `panel.l`.
- Many NCAAB legs share one `cal_p`, so `max_by(.c)` per game depends on input row order. `wf90.jsonl` and `panel.jsonl` order rows differently and give 36 and 32 forward five-leg wins from the same legs. Always sort with an explicit tie key.
- Checkpoint mids at the first quote are badly low (many quotes are 10c+ wide): `min(cal_p, mid)` at the first quote has a worse Brier score than raw `cal_p` in the claim window. Do not use the mid as a general anchor far from tip.
- `cs` on a two-date cell returns a number that looks like a standard error and is not usable; the report prints such cells without one.
- A grep with backticks in the pattern, chained after another command with `&&`, was refused as "multiple operations"; run it alone.
- Elapsed time again ran about three times slower than it felt: the whole brief took roughly 25 minutes of wall clock.
