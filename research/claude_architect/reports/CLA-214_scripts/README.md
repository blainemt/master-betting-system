# CLA-214 scripts and extracts

Support files for `../cla-214_walk_forward_validation_follow_through_on_report_cla_172_wal.md` (follow-through on CLA-172, booster-leg counts, GB-145 section 2).

Everything was computed on 2026-12-27 with single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). No database, network call, RFQ or order. Paths are relative to the repo root unless they start with `CLA-`, which are under `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---:|---|
| `d26_trk.jsonl` | 1,265 | Dec 26 tracker legs graded by Round 549 (`research/model_continuous/round_549/legs_dec26.csv`): `src:"trk"`, `tk`, `sd`, `sp`, `mk`, `pl`, `g` (ESPN id), `th`, `a` ask, `b` bid, `y` |
| `d26_res.jsonl` | 1,757 | Dec 26 quote-log contracts the tracker did not log, graded by Round 550 (`round_550/legs_dec26_qtl_residual.csv`, 887 YES contracts). One YES row and one derived NO row (`a = 1 − YES bid`, `b = 1 − YES ask`, `y = 1 − y`; NO row dropped when the YES bid is 0) |
| `d26.jsonl` | 3,022 | Union with `m` mid, `w` width, `band`, `cls` (`PROP_NO`, `PROP_YES_STD`, `LINE_<market>_<side>`). 21 games: 8 NBA, 11 NHL, 2 NFL |
| `panel2.jsonl` | 32,773 | `CLA-172_scripts/panel.jsonl` with Dec 26 `y` filled from `d26_trk.jsonl` (1,265 of 1,281). Same fields as the CLA-172 panel |
| `tb.jsonl` | 413 | One row per real ticket with every leg priced and graded (from `CLA-206_scripts/tl2.jsonl`): `tk`, `tag`, `ld` slate, `n` legs, `nu` units, `nlad`, `ng` games, `nband`, `n95`, `miss`, `umiss` (units with a miss), `f0`/`f1`/`f2` = `{c: P(clean), w1: P(at most one miss)}` at ask / ask − 1c / walk-forward class shift, `f3c` unit-collapsed clean, `em0`, `em1` expected misses at ask and ask − 1c, `stake` |

## Builds

`d26_trk.jsonl`:

```
jq -R -c 'select(startswith("ticker")|not) | split(",") | select(length==20) | {src:"trk", tk:.[0], sd:.[1], sp:.[2], mk:.[3], pl:.[4], g:.[6], th:(.[8]|tonumber? // null), a:(.[9]|tonumber), b:(.[10]|tonumber? // null), y:(.[18]|tonumber? // null)} | select(.y != null)' research/model_continuous/round_549/legs_dec26.csv
```

`d26_res.jsonl` (the outcome is read as the second-to-last field because NFL `model_source` strings contain a comma):

```
jq -R -c 'select(startswith("ticker")|not) | split(",") | select(length>=20) | {src:"res", tk:.[0], sp:.[2], mk:.[3], pl:.[4], g:.[6], th:(.[8]|tonumber? // null), ya:(.[10]|tonumber), yb:(.[11]|tonumber? // null), yy:(.[-2]|tonumber? // null)} | select(.yy != null) | ({src,tk,sp,mk,pl,g,th, sd:"yes", a:.ya, b:.yb, y:.yy}), (select(.yb != null and .yb > 0) | {src,tk,sp,mk,pl,g,th, sd:"no", a:(((1 - .yb)*100|round)/100), b:(((1 - .ya)*100|round)/100), y:(1 - .yy)})' research/model_continuous/round_550/legs_dec26_qtl_residual.csv
```

`d26.jsonl`: `cat d26_trk.jsonl d26_res.jsonl | jq -c 'select(.b != null) | (.pl |= (if . == "nan" then "" else . end)) | . + {m: ((.a + .b)/2), w: (((.a - .b)*100|round)/100), band: …, cls: …}'`.

`panel2.jsonl`: `cat d26_trk.jsonl CLA-172_scripts/panel.jsonl | jq -c -n 'reduce inputs as $r ({m: {}, out: []}; if ($r|has("src")) then .m[($r.tk + ":" + $r.sd)] = $r.y else .out += [$r] end) | .m as $m | .out[] | if .d == "2026-12-26" then . + {y: ($m[.l] // null)} else . end'`.

`tb.jsonl`:

```
jq -s -c 'def clamp: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; def pb($p): ($p | reduce .[] as $x (1; . * $x)) as $P0 | {c: $P0, w1: ($P0 * (1 + ($p | map((1 - .)/.) | add)))}; def unit: (.m|split("-")) as $s | if (.c7 == "prot_yes" or .c7 == "prop_yes" or .c7 == "prop_no") then (.g + "|" + ($s[2] // "")) else (.g + "|" + .c7) end; . as $R | ($R | map(select(.a != null and .sp != "cwbb")) | group_by([.m,.s]) | map(min_by(.ts))) as $U | ($R | group_by(.tk) | map(select(all(.[]; .a != null and .sp != "cwbb")))) as $T | ($T | map(.[0].ld) | unique) as $D | (reduce $D[] as $d ({}; . + {($d): ($U | map(select(.d < $d)) | group_by(.c7) | map({key: .[0].c7, value: ((map(.y - .a)|add)/(length + 200))}) | from_entries)})) as $O | $T[] | (.[0].ld) as $ld | ($O[$ld] // {}) as $o | (map(.a|clamp)) as $p0 | (map((.a - 0.01)|clamp)) as $p1 | (map((.a + ($o[.c7] // 0))|clamp)) as $p2 | (group_by(unit) | map(map((.a - 0.01)|clamp) | min)) as $p3 | {tk: .[0].tk, tag: .[0].tag, ld: $ld, n: length, nu: (group_by(unit)|length), nlad: (map([unit, .ser, .s])|unique|length), ng: (map(.g)|unique|length), nband: (map(select(.a >= 0.80 and .a <= 0.98))|length), n95: (map(select(.a >= 0.95))|length), miss: (map(1 - .y)|add), umiss: (group_by(unit)|map(select(any(.[]; .y == 0)))|length), f0: pb($p0), f1: pb($p1), f2: pb($p2), f3c: ($p3 | reduce .[] as $x (1; . * $x)), em0: ($p0|map(1 - .)|add), em1: ($p1|map(1 - .)|add), stake: .[0].stake, contracts: .[0].contracts, price: .[0].price}' CLA-206_scripts/tl2.jsonl
```

## Programs

**Pair residual correlation by pair type, date-clustered (report 5.2).** Pair sums come from group sums: within a group, the sum over pairs of `z_i z_j` is `(S² − Q)/2`. Pair types are differences of nested groupings.

```
jq -s -c 'def r4: (.*10000|round)/10000; def within(f): {s: (map(f)|add), q: (map(f*f)|add), n: length} | {s: ((.s*.s - .q)/2), n: (.n*(.n - 1)/2)}; def sm: {s: ((map(.s)|add) // 0), n: ((map(.n)|add) // 0)}; def dif($a; $b): {s: ($a.s - $b.s), n: ($a.n - $b.n)}; def agg: (map(.n)|add) as $N | (map(.s)|add) as $S | (if $N > 0 then $S/$N else 0 end) as $r | length as $D | {pairs: $N, v: ($r|r4), se: (if ($N > 0 and $D > 1) then (((map((.s - $r*.n)*(.s - $r*.n))|add)*$D/($D - 1)|sqrt)/$N|r4) else null end)}; def tp(f): . as $R | ($R|group_by([.g,.pl,.mk,.sd])|map(within(f))|sm) as $lad | ($R|group_by([.g,.pl,.mk])|map(within(f))|sm) as $stat | ($R|group_by([.g,.pl,.sd])|map(within(f))|sm) as $side | ($R|group_by([.g,.pl])|map(within(f))|sm) as $unit | {range_same_stat: dif($stat; $lad), same_side_other_stat: dif($side; $lad), opp_side_other_stat: dif(dif($unit; $side); dif($stat; $lad))}; map(select(.sp == "nba" and .y != null and .b != null and .a >= 0.80 and .a <= 0.98 and (.a - .b) <= 0.0501) | . + {m: ((.a + .b)/2)} | . + {z: ((.y - .m)/((.m*(1 - .m))|sqrt)), e: (.y - .m)}) | group_by(.d) | map({z: tp(.z), e: tp(.e)}) | . as $P | (["range_same_stat","same_side_other_stat","opp_side_other_stat"] | map(. as $k | {key: $k, value: {corr: ($P|map(.z[$k])|agg), cov: ($P|map(.e[$k])|agg)}}) | from_entries)' CLA-214_scripts/panel2.jsonl
```

Same ladder, same game other player and other game come from the same `within` sums: ladder = group by `[.g,.pl,.mk,.sd]`; same game other player = group by `.g` minus group by `[.g,.pl]`; other game = whole slate minus group by `.g`.

**Both-miss ratio with delete-one-date jackknife (report 5.1).** Per date and grouping: pairs `n(n−1)/2`, both-miss `s(s−1)/2` with `s` = misses, expected `((Σq)² − Σq²)/2` with `q = 1 − mid`. Ratio = Σ both-miss ÷ Σ expected; SE = `sqrt((D−1)/D × Σ (ratio without date d − mean)²)`.

**Placed-leg pairs (report 5.3).** `CLA-206_scripts/tl2.jsonl`, unique `[m, s]` (earliest ticket), `c7` in `prot_yes`, `prop_yes`, `prop_no`, ask 80–98c, `p = a − 0.01`, unit = game code + third ticker segment, base stat = series with `PROT` removed (`gsub`). Cross-type pairs (`*PROT` YES with NO ceiling) use `S_A × S_B` per unit and `n_A × n_B` pairs.

**Frozen-coefficient count-feature test (report 4).** Newton logistic (12 steps, Gauss-Jordan solve) on `d < "2026-12-26"`, features `[1, logit(mid)]` and `[1, logit(mid), log(count)]`, scored on Dec 26 with game-clustered error. Counts via `reduce` lookups keyed by date + game (+ player, + market + side).

**Unit-level inventory (report 7.1).** Eligible = width ≤ 0.04, ask 80–98c, NO side for props (all sides for NCAAB lines); best side per `[date, unit]` by `max_by(.m)`; z = `(misses − Σ(1 − m)) / sqrt(Σ m(1 − m))`; dispersion = `Σ_d (x_d − e_d)² / Σ_d v_d`.

## Check values

| Quantity | Value |
|---|---|
| Dec 26 tight sides at 80–98c | 1,043 on 21 games; hit 89.5%, ask 90.0%, mid 89.1%; 110 misses (103.8 at ask, 113.5 at mid) |
| NBA training sets, Dec 3–25 | 9,096 legs (80–98c), 4,052 (90–98c): same as CLA-172 |
| Same-player both-miss, NBA 90–98c, Dec 3–25 | 4,973 pairs, 46 against 30.2, ratio 1.52, jackknife SE 0.28 |
| Same, Dec 26 (tracker + remainder) | 615 pairs, 2 against 3.1 |
| Pair correlations, NBA 80–98c, Dec 3–26 | same side other stat +0.1207 (0.0163), 13,645 pairs; range −0.1464 (0.0129), 3,763 pairs, 0 double misses; opposite side other stat −0.0660 (0.0121), 10,652 pairs; same game other player +0.0015 (0.0016); ladder +0.6235 (0.0695) |
| Placed legs 80–98c | 5,296 unique prop legs, 38 dates; NO with NO +0.1115 (0.0282); YES with YES +0.2664 (0.0425); `*PROT` YES with NO: same stat −0.1385 (169 pairs, 5 dates), other stat −0.0929 (572 pairs, 6 dates) |
| Tickets | 413 priced, 44 dates, 14,598 legs, $744.67 staked; 2,189 misses (2,003.5 at ask, 2,149.4 at ask − 1c); 7 clean; 43 with at most one miss |
| Ticket Brier, clean | F0 0.01630; F1 − F0 −0.00058 (0.00047); F2 − F0 +0.00110 (0.00080); F3 − F0 −0.00027 (0.00051) |
| Tickets by expected misses (ask − 1c) | ≤ 1.68: 24 tickets, 7 clean, 19 with at most one miss; > 3: 350 tickets, 0 clean, 13 with at most one miss |
| Unit inventory, Dec 3–26 | NBA NO 1,524 units, 102 against 101.7, dispersion 0.67; NHL NO 1,556, 168 against 194.6, 1.62; NCAAB lines 1,353, 78 against 70.8, 1.31 |
| `*PROT` YES placed, 80–98c | 723 legs, 8 dates, 84.0% at 89.1% ask; Dec 26: 192 legs, 84.9% at 90.0%; prior-date shift −4.4 points; Dec 26 Brier 0.12416 → 0.12162 |
| NHL totals Dec 26 | 3, 4, 4, 5, 5, 5, 6, 7, 7, 10, 10 |

## Traps

- Defining a helper named `sub` shadows jq's regex `sub/2`; the error is "Cannot index string with string". Use another name (`dif`) and `gsub`.
- The Round 550 CSV has NFL rows with a comma inside `model_source`, so those rows split into 21 fields. Read the outcome from the end (`.[-2]`). Its `player` column is the string `nan` for game lines.
- Round 550 is YES-only. The NO side must be derived from the YES book; drop it when the YES bid is 0.
- A clustered error over a single date divides by zero; guard `D > 1`.
- A both-miss ratio pools same-side pairs (positive dependence) with opposite-side pairs (negative). Split by side before reading it.
- `*PROT` pairs exist on 5 to 6 dates only (Dec 21–26); a date-clustered error on that few clusters is too small.
- `tb.jsonl` keeps only tickets with every leg priced: 413 of 561. The Dec 26 ten-leg ticket that cashed is not among the 34 Dec 26 rows.
- "Clean" in `tb.jsonl` is zero missed legs, not profit.
