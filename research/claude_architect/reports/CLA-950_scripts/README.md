# CLA-950 scripts: walk-forward validation of "Current gaps", pass 4

Research only. Every number in the report came from the single-line `jq` programs below, run inline on Dec 30, 2026 (06:42–07:00 AM PT). The runner refused `python3 -c`; no Python was written. `jq -f` is refused here, so paste a program body inline to re-run it. Absolute paths, no `cd`.

Seal: graded data stop at Dec 26, 2026. `legs_all.jsonl` rows are kept only when `date < 2026-12-27` **and** the ticker carries no date token of Dec 27 or later. The two CLA-943 panels hold placement-time fields only.

## Inputs

| Short name | Path |
|---|---|
| G781 | `research/claude_architect/reports/CLA-781_scripts/g781.jsonl` (tracked legs; `s` sport, `cls`, `d`, `g`, `a1`/`b1` last ask/bid, `m` mid, `w` width in cents, `mp1` raw model, `cp1` production calibrated, `y`) |
| LEGS | `research/loss_autopsy/legs_all.jsonl` |
| TK943 | `research/claude_architect/reports/CLA-943_scripts/tk943.jsonl` (per fill: `day`, `A` ask product, `P` fill price, `n` legs, `ng` games, `maxk`, `sports`, `live`, `core`) |
| LG943 | `research/claude_architect/reports/CLA-943_scripts/lg943.jsonl` (per fill-leg slot: `t`, `s`, `a`, `b`, `sp`, `cls`, `day`, `tag`) |
| UL950 | `CLA-950_scripts/ul950.jsonl` (built by B0) |

## Files written

| File | What |
|---|---|
| `ul950.jsonl` | 5,032 unique placed legs per slate, Dec 1–26: `d, t, sd, sp, mk, pl, a, c, mp, y, l10, np, lh, ntk, prot, cls` |
| `a1_monitor_by_date.jsonl` | per sport and date: `n`, Brier sums `bm` (cp1), `br` (mp1), `bmid`, `bask`, `bpj`, and `is_90` sums `n90, c90, h90, a90, m90` |
| `a2_r2_by_class.jsonl` | sport × class × window × group (K kept, O ask 90c+ with pj under 0.89, D model 90%+ with ask under 90c, W wide) |
| `a3_groups_cse.jsonl` | sport × group (× window) with date-clustered gaps |
| `sealed_forecast_dec27_30.json` | registered forecast, report §7.6 |
| `multiple_testing_ledger.jsonl` | report §8 |

## Shared helper (date-clustered ratio estimator; paste at the front of a program)

```
def cse(f): (group_by(.d) | map({s: (map(f) | add), n: length})) as $G | ($G | map(.n) | add) as $N | (($G | map(.s) | add) / $N) as $m | ($G | length) as $D | {gap: ($m * 10000 | round / 100), se: (if $D > 1 then ((($G | map((.s - $m * .n) | . * .) | add) * $D / ($D - 1) | sqrt) / $N * 10000 | round / 100) else null end)};
```

## A. Tracked legs (G781)

**A1. Per-date monitor sums** (`jq -c -s '…' G781 > a1_monitor_by_date.jsonl`)

```
def sq(f): (map(f | . * .) | add); map(select(.m != null and .cp1 != null and .mp1 != null and .a1 != null and .y != null and .w != null)) | map(select(.w < 5.01)) | map(. + {pj: ([.cp1, .m] | min)}) | map(. + {i90: (.a1 > 0.895 and .pj > 0.8899)}) | group_by(.s + "|" + .d) | map({s: .[0].s, d: .[0].d, n: length, bm: sq(.cp1 - .y), br: sq(.mp1 - .y), bmid: sq(.m - .y), bask: sq(.a1 - .y), bpj: sq(.pj - .y), n90: (map(select(.i90)) | length), c90: ((map(select(.i90) | .pj) | add) // 0), h90: ((map(select(.i90) | .y) | add) // 0), a90: ((map(select(.i90) | .a1) | add) // 0), m90: ((map(select(.i90) | .m) | add) // 0)}) | .[]
```

**A1b. Rolling 15-slate windows** (`jq -c -s '…' a1_monitor_by_date.jsonl`): group by `.s`, sort by `.d`, for `i` in `range(0; max(len − 14, 1))` take `$D[i:i+15]` and report `(Σbpj − Σbm)/Σn`, `(Σbpj − Σbr)/Σn`, `(Σbpj − Σbmid)/Σn`, `(Σc90 − Σh90)/Σn90`, `(Σm90 − Σh90)/Σn90`.

**A2. R2 groups by class** (`> a2_r2_by_class.jsonl`): rows with `cp1 > 0.8999 or a1 > 0.895`; `grp` = `W_wide_ask90` (w > 5 and ask 90c+), `K_kept_is90` (tight, ask 90c+, pj ≥ 0.89), `D_model90_dropped` (tight, model 90%+, not kept), `O_ask90_pj_lt89` (the rest: tight, ask 90c+, pj under 0.89); key `s|cls|win|grp`; means of `a1, m, cp1, pj, y`. Caution: D is assigned before O, so D is "tight, model 90%+, not kept". That is almost entirely legs asked under 90c (mean ask 81–88c), plus a handful asked exactly 90c whose mid is under 89c. A3 uses the cleaner K/O/W split on ask 90c+ only and is the source for the report's group table; A2's D rows are the source for the "model 90%+, market under 90c" numbers.

**A3. K / O / W with clustered errors** (`> a3_groups_cse.jsonl`)

```
<cse> def cell: {n: length, D: (map(.d) | unique | length), ask: ((map(.a1) | add) / length * 10000 | round / 100), mid: ((map(.m) | add) / length * 10000 | round / 100), pj: ((map(.pj) | add) / length * 10000 | round / 100), hit: ((map(.y) | add) / length * 10000 | round / 100), vs_mid: cse(.y - .m), vs_ask: cse(.y - .a1), vs_pj: cse(.y - .pj)}; map(select(.m != null and .cp1 != null and .a1 != null and .y != null and .w != null)) | map(. + {pj: ([.cp1, .m] | min), win: (if .d < "2026-12-17" then "A" else "B" end), wide: (.w > 5.01)}) | map(select(.a1 > 0.895)) | map(. + {grp: (if .wide then "W" elif .pj > 0.8899 then "K" else "O" end)}) | . as $R | {byw: ($R | group_by(.s + "|" + .grp + "|" + .win) | map({lab: (.[0].s + "|" + .[0].grp + "|" + .[0].win)} + cell)), all: ($R | group_by(.s + "|" + .grp) | map({lab: (.[0].s + "|" + .[0].grp)} + cell))} | (.byw[], .all[])
```

**A4. Ask-band table**: tight, ask 90c+; `band` = `a1 < 0.925`, `< 0.945`, `< 0.965`, else; per `s|band`: means, `cse(.y - .m)`, `cse(.y - .pj)`, Brier of mid, pj, cp1, ask.

**A5. Clustered Brier differences**: per leg `dm = (pj − y)² − (m − y)²`, `dc = (cp1 − y)² − (m − y)²`; `cse(.dm)`, `cse(.dc)` by sport on all tight legs, on ask 90c+, and on ask 90c+ with `d > "2026-12-16"` (the printed `gap` is the Brier difference × 100). Same call: NCAAB O legs by `cls` with `cse(.y - .m)`.

**A6. Width bands**: ask 90c+, all widths; `wb` = `w < 2.01`, `< 5.01`, `< 10.01`, `< 20.01`, else; per `s|wb`: `cse(.y - .a1)`, `cse(.y - .m)`.

## B. Placed legs

**B0. Build UL950** (`jq -c -s '…' LEGS > ul950.jsonl`)

```
map(select(.result == "hit" or .result == "miss")) | map(select(.ask != null and .ticker != null)) | map(select(.ticker | test("-26DEC2[7-9]|-26DEC3|-27JAN") | not)) | map(select(.date < "2026-12-27" and .date > "2026-11-30")) | map(select(.sport == "cbb" or .sport == "nba" or .sport == "ncaaf" or .sport == "nfl" or .sport == "nhl" or .sport == "mlb" or .sport == "ncaab")) | group_by(.date + "|" + .ticker + "|" + .side) | map(sort_by(.placed) | . as $G | $G[0] | {d: .date, t: .ticker, sd: .side, sp: (if .sport == "cbb" then "ncaab" else .sport end), mk: .market, pl: (.player != null), a: .ask, c: .cal_p, mp: .model_p, y: (if .result == "hit" then 1 else 0 end), l10: .l10_reach, np: .n_prior, lh: .lead_h, ntk: ($G | length), prot: ((.market // "") | endswith("PROT"))}) | map(. + {cls: (if .prot and .sd == "yes" then (if .a > 0.955 then "P96" else "PLO" end) elif .pl and .sd == "no" then "NO_CEIL" elif .pl then "YES_PROP" elif .sd == "no" then "LINE_NO" else "LINE_YES" end)}) | .[]
```

**B1. Slate table**: `map(select(.a > 0.01)) | group_by(.d)` → `n`, `ea = Σ(1 − a)`, `k = Σ(1 − y)`, `r = k/ea`, `z = (k − ea)/sqrt(ea)` (Poisson form in the first pass; the report's class z values use `sqrt(Σ a(1 − a))` from B2), plus the PLO sub-cell.

**B2. Class, reuse, class × slate**: `def cell: {n, ea, v: Σ a(1 − a), miss}` then `r = miss/ea`, `z = (miss − ea)/sqrt(v)`; groupings: `ntk` buckets (1, 2–3, 4–7, 8+), `cls`, `cls × (ntk ≥ 4)`, `cls|d` with `n > 39`, window × reuse. **Trap:** a label key named `k` is overwritten by a miss count also named `k`; name labels `lab`.

**B3. Unique against slot-weighted**: `u_ea = Σ(1 − a)`, `u_miss = Σ(1 − y)`, `w_ea = Σ ntk(1 − a)`, `w_miss = Σ ntk(1 − y)` for all, by `cls`, by `sp`, and for `ntk > 3` by `cls`.

**B4. Reuse contrast and zero-reach**: per slate with more than 9 legs in each of `ntk > 3` and `ntk < 4`: `c = mean(y − a | reused) − mean(y − a | other)`; mean, SE over slates, count negative, mean weighted by reused legs. Zero-reach: `sp == "nba" and cls == "NO_CEIL" and np > 9 and l10 != null and a > 0.795`, split `l10 == 0` against the rest and by window, `cse(.y - .a)`. `l10` is null on every Dec 26 leg.

**B5. Placed model 90%+ by sport**: `c > 0.8999`; hit, mean `c`, mean `a`, kept (`a > 0.895`) against dropped.

## C. Fills (TK943, prices only)

**C1. Frozen control forward**

```
map(select(.core and .live == 0 and .day > "2026-12-26" and .P != null and .A != null and .P > 0)) | map(. + {x: (1 / .A), lk: ((.A / .P) | log), ns: (.sports | length), lpg: (.n / .ng)}) | map(. + {ctl: (if .x < 25 then 0.971 elif .x < 100 then 0.691 elif .x < 300 then 0.716 elif .x < 1000 then 0.616 elif .x < 3000 then 0.447 else 0.084 end)}) | map(. + {res: (.lk - (.ctl | log)), sadj: (if .ns == 1 then 0.120 elif .ns == 2 then 0.087 else (0 - 0.193) end), gadj: (if .maxk < 4 then 0.139 elif .maxk < 7 then 0.071 else (0 - 0.223) end), ladj: (if .n < 26 then 0.031 elif .n < 51 then (0 - 0.010) else (0 - 0.033) end)})
```

then RMS of `lk`, `res`, `res − sadj`, `res − ladj`, `res − gadj`, and mean residual with per-fill SE by day, posted bucket, sport count, `maxk` group, leg-count group.

**C2. Posted × legs-per-game cross-table**: `pb` = `x < 100`, `< 1000`, else; `gb` = `lpg < 1.5`, `< 3`, else; median keep, median posted, days, sports mix.

**C3. Walk-forward legs-per-game term**: same row prep on all fills with `day > "2026-12-01"`; `L = ln(lpg)`, `U = max(ln x − ln 20, 0)`, `LU = L·U`; for each test day in Dec 27..30, OLS of `res` on `L` and on `LU` over fills with `day < D`; errors `e0 = res`, `e1 = res − mean(train res)`, `e2 = res − a − b·L`, `e3 = res − a − b·LU`; RMS by fold, pooled, and split at `lpg < 1.5`. Same call: single-sport forward fills by sport (flag F4).

## D. Dec 27–30 placements (LG943, prices only)

**D1. Class counts**: `day > "2026-12-26"`, six core sports, `a != null`; unique by `day|t|s` (mean ask over copies, `ntk` = copies); `c2` = P96 / PLO for `prot_yes`, else `cls`; per cell `n`, `ea = Σ(1 − a)`, `v = Σ a(1 − a)`, `z3_at = ceil(ea + 3·sqrt(v))`, `z15_at = ceil(ea + 1.5·sqrt(v))`; cells: PLO by day, by sport and day, `ntk > 3` against `ntk < 4`, all by day.

**D2. Quote status**: unique legs; `q` = `nobid` (`b == null`), `wide` (`a − b > 0.0501`), `tight`; count, count at `a > 0.895`, mean width, by sport.

## Golden values

| Check | Value |
|---|---|
| Tight tracked legs | NBA 14,553; NCAAB 13,132; NHL 2,346 |
| Whole-panel Brier ×1e5 (cp1 / mp1 / mid / ask / pj) | NBA 13328 / 13675 / 13338 / 13339 / 13334; NCAAB 12762 / 12780 / 11779 / 11783 / 12056; NHL 13101 / 13338 / 13085 / 13069 / 13088 |
| NCAAB ask 90c+ `pj − mid` Brier | +0.0039 (SE 0.0003) on 6,225; +0.0041 (0.0009) on 1,936 forward |
| NCAAB O group | 1,943 legs, 20 dates: ask 93.21, mid 91.87, pj 83.27, hit 92.59; vs mid +0.72 (0.49); vs pj +9.32 (0.45) |
| NCAAB K group | 4,282 legs: mid 94.52, hit 94.49 |
| Wide 21c+ | NBA 73 legs hit 43.8 (ask 95.8); NHL 31 hit 45.2 (ask 97.5); NCAAB 151 hit 88.7 (ask 97.3) |
| UL950 | 5,032 unique legs, 9,790 slots; 660.1 expected, 695 realized (1.05); slot-weighted 1,224.1 and 1,396 (1.14) |
| PLO | 641 unique, 79.5 expected, 116 realized (1.46); slot-weighted 1.58 |
| Reuse | `ntk ≥ 4`: 600 legs; ratio 1.27 (Dec 1–16), 1.26 (Dec 17–26); contrast −3.9 pp (SE 1.9), 10 slates, 8 negative |
| Slate alert | 13 eligible slates, 0 fires |
| Fill control forward | 84 fills; RMS 1.224 / 0.615 / 0.627 / 0.619 / 0.583; mean residual +0.127 (0.066) |
| Walk-forward legs-per-game | slopes −0.170, −0.129, −0.148, −0.252; pooled 0.615 / 0.613 / 0.570 / 0.587 |
| Dec 27–30 placements | 1,566 unique legs; 1,142 asked 90c+; 77 wide and 75 no-bid among those |
