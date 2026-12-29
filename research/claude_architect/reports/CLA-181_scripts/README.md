# CLA-181 scripts and extracts

Produced on 2026-12-27 with read-only, single-line inline `jq`. The runner refuses `python3`, `duckdb` and `jq -f`, so every number in the CLA-181 report came from the programs below, pasted inline. No SQLite database, parquet file, RFQ, order or network endpoint was touched. Run from `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---:|---|
| `wf90.jsonl` | 9,241 | Tracked Kalshi legs with production `cal_p` >= 0.90 and ask < 0.995, from the fourth slate date of each sport onward (NBA Dec 6-26, NCAAB Dec 6-23, NHL Dec 6-26). Source fields from `CLA-174_scripts/panel_ft.jsonl` and `panel_dec26.jsonl` (`l`, `se` series, `sd` side, `sp`, `d`, `g`, `a` ask, `b` bid, `c` cal_p, `y`), plus `m` mid, `dn` day number, and values fit only on strictly earlier dates of the same sport: `base` trailing hit rate, `dl` expanding logit shift, `dl7` shift fit on the previous 7 calendar days, `sh` and `sh7` shifted probabilities, `ntr`, `ntr7` training counts |
| `fills_sp.jsonl` | 227 | Priced real combo fills from `CLA-080_scripts/fills.jsonl` joined to `CLA-175_scripts/tl.jsonl` for the sport list. `P` fill price per contract before fee, `A` product of leg asks, `F` = 1/A fair multiple, `r` = A/P, `lm` = ln(P/A), `dd` = P - A, `n` legs, `ng` games, `nsp` sports, `won`, `w` = `T` (dated through Dec 16) or `V` (Dec 17-26). Four rows are dated before Dec 1; the report filters `date >= "2026-12-01"` (130 T, 93 V) |
| `tix.jsonl` | 158 | First attempt at a ticket table from `tl.jsonl` alone. Only 27 December rows carry a price, so it was not used. Kept for reference |

## Programs

Build `wf90.jsonl`:

```
jq -s -c 'def lt: ([., 0.999]|min) as $p | ($p/(1 - $p))|log; def sg: 1/(1 + ((0 - .)|exp)); def fit($T): reduce range(0;6) as $i (0; . as $dl | ($T|map((.c|lt) + $dl|sg)) as $P | $dl + ((($T|map(.y)|add) - ($P|add)) / ($P|map(. * (1 - .))|add))); map(select(.c >= 0.9 and .a < 0.995)) | map(. + {m: ((.a + .b)/2), dn: ((.d + "T00:00:00Z"|fromdateiso8601)/86400)}) | group_by(.sp) | map(. as $R | ($R|map(.d)|unique) as $DS | $DS[] as $D | ($R|map(select(.d < $D))) as $T | ($R|map(select(.d == $D))) as $E | select(($T|map(.d)|unique|length) >= 3) | ($E[0].dn) as $n | ($T|map(select(.dn >= $n - 7))) as $T7 | (($T|map(.y)|add)/($T|length)) as $base | fit($T) as $dl | (if ($T7|length) >= 50 then fit($T7) else $dl end) as $dl7 | $E[] | . + {base: $base, dl: $dl, dl7: $dl7, sh: ((.c|lt) + $dl|sg), sh7: ((.c|lt) + $dl7|sg), ntr: ($T|length), ntr7: ($T7|length)}) | .[]' CLA-174_scripts/panel_ft.jsonl CLA-174_scripts/panel_dec26.jsonl > CLA-181_scripts/wf90.jsonl
```

Date-clustered mean and standard error (used in every table; returns `[mean, se]`):

```
def cs(f): (group_by(.d) | map({s: (map(f)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | [$e, (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N) else null end)];
```

Replacement-probability rules (report 4.2). Add `r: rules` to each `wf90.jsonl` row, group by sport and window (`d <= "2026-12-16"` is the claim window), then for each rule key report mean, `cs(.y - .r[$k])`, Brier, and the paired Brier difference `cs(sq(rule) - sq(raw))`:

```
def rules: {raw: .c, ask: .a, mid: .m, flat94: 0.94, flat95: 0.95, cap94: ([.c, 0.94]|min), cap95: ([.c, 0.95]|min), cap_ask: ([.c, .a]|min), cap_mid: ([.c, .m]|min), wf_base: .base, wf_shift: .sh, wf_shift7: .sh7};
```

Five-leg joint test (report 4.2): per sport and date keep the highest-`cal_p` leg of each game, sort by `cal_p` descending, cut into consecutive blocks of five (drop the remainder), and compare the summed product of each rule with the count of blocks whose five legs all hit:

```
group_by([.sp, .d]) | map((group_by(.g) | map(max_by(.c)) | sort_by(0 - .c)) as $U | [range(0; (($U|length)/5|floor))] | map(. as $i | $U[($i*5):($i*5+5)] | {win: (if (map(.y)|all(. == 1)) then 1 else 0 end), pr: (. as $T | ["raw","ask","mid","flat945","cap945","cap_ask","cap_mid","wf_base","wf_shift"] | map({key: ., value: (. as $k | reduce $T[] as $x (1; . * $x.r[$k]))}) | from_entries)}))
```

Build `fills_sp.jsonl`:

```
cat CLA-080_scripts/fills.jsonl CLA-175_scripts/tl.jsonl | jq -s -c '(map(select(has("cls"))) | group_by(.tk) | map({key: .[0].tk, value: {sps: (map(if .sp == "cbb" then "ncaab" elif .sp == "cfb" then "ncaaf" else .sp end)|unique), won: (map(.y)|all(. == 1))}}) | from_entries) as $L | map(select(has("mve"))) | map(. + {j: ($L[(.mve|split("-")|.[0])] // null)}) | map(select(.j != null and .date != "" and .A != null and .A > 0) | {mve, tag, date, P, A, n, ng, stake, F: (1/.A), r: (.A/.P), lm: ((.P/.A)|log), dd: (.P - .A), nsp: (.j.sps|length), won: .j.won, w: (if .date <= "2026-12-16" then "T" else "V" end)}) | .[]' > CLA-181_scripts/fills_sp.jsonl
```

Least squares by Gauss-Jordan on the normal equations (report 4.7; fit on `T`, score `lm - prediction` on `V`):

```
def gj($M): ($M|length) as $n | reduce range(0; $n) as $i ($M; (.[$i][$i]) as $p | .[$i] |= map(. / $p) | . as $cur | reduce range(0; $n) as $j (.; if $j != $i then ($cur[$j][$i]) as $f | .[$j] = ([range(0; $n + 1)] | map(. as $k | $cur[$j][$k] - $f * $cur[$i][$k])) else . end)) | map(.[$n]); def ols(xf): (map(xf)) as $X | (map(.lm)) as $y | ($X[0]|length) as $k | ($X|length) as $N | [range(0;$k)] | map(. as $i | ([range(0;$k)] | map(. as $j | ([range(0; $N)] | map($X[.][$i] * $X[.][$j]) | add))) + [([range(0; $N)] | map($X[.][$i] * $y[.]) | add)]) | gj(.);
```

## Golden values (re-run to check)

- `wf90.jsonl`: NBA 3,766 rows, NCAAB 4,939, NHL 536.
- NCAAB, Dec 17-23, `cal_p` >= 0.90: 2,068 legs, hit 91.5%, mean `cal_p` 95.0%, Brier raw 0.07769, ask 0.07405, `cap_ask` 0.07389, paired difference `cap_ask` minus raw -0.00380 (SE 0.00079).
- Five-leg test, NCAAB Dec 17-23: 46 blocks, 36 all-hit; summed products raw 42.0, ask 36.0, `cap_ask` 35.3.
- Fills, Dec 17-26: 93 rows, mean `lm` 0.726; model `[1, ln F]` fit on Dec 1-16 has coefficients -0.541 and 0.203 and mean absolute error 0.354 on Dec 17-26; `A + 0.0006` at F >= 100 has 0.290; bucketed additive fit on Dec 1-16 has 0.231.

## Traps met in this run

- In jq `exp` takes its input from the pipe: write `(0 - .)|exp`, not `exp(0 - .)`.
- `CLA-080_scripts/fills.jsonl` keys tickets as `S2026...-SUFFIX`; `CLA-175_scripts/tl.jsonl` uses the part before the hyphen. Join on `split("-")|.[0]`.
- `tl.jsonl` carries `price` for only 27 December tickets; use `fills.jsonl` for prices.
- Several placed-leg cells have a date-clustered standard error smaller than the binomial one (few dates, similar gaps). The report quotes the larger of the two for those cells.
