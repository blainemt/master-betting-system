# CLA-942 scripts: marginal effect of adding one leg (best quote), walk-forward pass 4

Report: `../cla-942_walk_forward_validation_marginal_effect_of_adding_one_leg_be.md`

Claude Architect Worker 5, 2026-12-30, 06:11–06:36 PT. Research only. Every number came from single-line inline `jq` run with absolute paths (the runner refuses `python3`, `jq -f` and `duckdb`). `cla942_marginal_add_shadow.py` was **not executed**. No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened; no network call, order, RFQ, production edit, daemon action or git change was made.

Holdout: no game result dated 2026-12-27 or later was read. Dec 27–30 rows contribute fill prices and RFQ quote records only. Outcomes in `fx.jsonl` are attached only to ticker tokens `26DEC26` or earlier (CLA-884), and the Dabble ledger is filtered on `event_date < 2026-12-27` and slip `date < 2026-12-27` before anything is grouped or printed.

Below, `R` = `/workspace/master-betting/research/claude_architect/reports`; type it out in full when re-running.

## Files

| File | Rows | What |
|---|---:|---|
| `tb942.jsonl` | 175 | One row per fill with a fill multiple and stake ≥ $0.20: `ua` = −Σ ln ask, `um` = −Σ ln mid (null unless every leg has a bid), `lq` = ln(payout ÷ stake), `n`, `npr` (legs with an ask), `nbid`, `live` (in-play legs), `sw` (Σ width) |
| `np942.jsonl` | 32 | Nested pairs (legs of `ta` ⊂ legs of `tb`, same slate date): `dq` = ln(fb ÷ fa), `da_add` (added legs, B's asks), `drift` (shared-leg ask change), `dm_add`, `nadd`, `ng`/`hits` (graded added legs, pre-holdout only) |
| `rq942.jsonl` | 44 | RFQ rounds from the 18 fills that carry `requote_attempts`: `qc` quote count, `best` best fill multiple before fee, `fair` posted multiple, `fof`, `n`, `nsw` swaps, `el` seconds |
| `multiple_testing_ledger.jsonl` | 14 | Every look taken |
| `cla942_marginal_add_shadow.py` | — | Prototype of report section 7, unexecuted |

## Build programs

P1 `tb942.jsonl`:
```
cat R/CLA-884_scripts/tk.jsonl R/CLA-884_scripts/fl.jsonl | jq -c -n 'reduce inputs as $r ({T: {}, F: []}; if ($r|has("legs")) then .F += [$r] else .T[$r.sd + "|" + $r.tag + "|" + ($r.tse|tostring)] = $r end) | . as $S | $S.F[] | . as $f | ($S.T[$f.sd + "|" + $f.tag + "|" + ($f.tse|tostring)]) as $t | select($t != null and $t.fm != null and $f.stake >= 0.2) | ($f.legs|map(select(.a != null and .a > 0))) as $L | ($L|map(select(.b != null and .b > 0))) as $LB | {sd: $f.sd, tag: $f.tag, tse: $f.tse, stake: $f.stake, placer: $f.placer, n: ($f.legs|length), npr: ($L|length), nbid: ($LB|length), live: $t.live, fm: $t.fm, lq: ($t.fm|log), ua: ($L|map(0 - (.a|log))|add), um: (if ($LB|length) == ($L|length) then ($L|map(0 - (((.a + .b)/2)|log))|add) else null end), ub: (if ($LB|length) == ($L|length) then ($L|map(0 - (.b|log))|add) else null end), sw: ($LB|map(.a - .b)|add), n98: ($L|map(select(.a >= 0.98))|length), nprot: ($L|map(select((.t|test("PROT-")) and .s == "yes"))|length), amin: ($L|map(.a)|min)}' > R/CLA-942_scripts/tb942.jsonl
```

P2 `np942.jsonl`:
```
cat R/CLA-884_scripts/tk.jsonl R/CLA-884_scripts/fl.jsonl R/CLA-884_scripts/fx.jsonl | jq -c -n 'reduce inputs as $r ({T: {}, F: [], Y: {}}; if ($r|has("legs")) then .F += [$r] elif ($r|has("tok")) then (if $r.y != null then .Y[$r.t + "|" + $r.s] = $r.y else . end) else .T[$r.sd + "|" + $r.tag + "|" + ($r.tse|tostring)] = $r end) | . as $S | [$S.F[] | . as $f | ($S.T[$f.sd + "|" + $f.tag + "|" + ($f.tse|tostring)]) as $t | select($t != null and $t.fm != null and $f.stake >= 0.2) | {sd: $f.sd, tag: $f.tag, tse: $f.tse, fm: $t.fm, live: $t.live, km: (reduce $f.legs[] as $l ({}; .[$l.t + "|" + $l.s] = {a: ($l.a // 1), b: $l.b, na: ($l.a == null)}))}] | group_by(.sd) | map(. as $G | [range(0; $G|length) as $i | range(0; $G|length) as $j | select($i != $j) | $G[$i] as $A | $G[$j] as $B | select(($A.km|length) < ($B.km|length)) | select([$A.km|keys[] | $B.km[.] != null] | all) | ([$B.km|keys[] | select($A.km[.] == null)]) as $add | ([$A.km|keys[]]) as $sh | {sd: $A.sd, ta: $A.tag, tb: $B.tag, tsa: $A.tse, tsb: $B.tse, na: ($A.km|length), nb: ($B.km|length), la: $A.live, lb: $B.live, fa: $A.fm, fb: $B.fm, dq: (($B.fm / $A.fm)|log), nadd: ($add|length), da_add: ($add | map(0 - ($B.km[.].a|log)) | add), drift: ($sh | map(($A.km[.].a|log) - ($B.km[.].a|log)) | add), nbid: ($add | map(select($B.km[.].b != null and $B.km[.].b > 0)) | length), dm_add: ($add | map(select($B.km[.].b != null and $B.km[.].b > 0)) | map(0 - ((($B.km[.].a + $B.km[.].b)/2)|log)) | add), nnull: ($add | map(select($B.km[.].na)) | length), ng: ($add | map(select($S.Y[.] != null)) | length), hits: ($add | map(select($S.Y[.] != null) | $S.Y[.]) | add), nga: ($sh | map(select($S.Y[.] != null)) | length), hitsa: ($sh | map(select($S.Y[.] != null) | $S.Y[.]) | add)}]) | flatten | .[]' > R/CLA-942_scripts/np942.jsonl
```

P3 `rq942.jsonl` (price fields only are selected; legs and grades are never printed):
```
grep '"combo_fill"' data/real_kalshi_combos.jsonl | jq -c 'select(.requote_attempts != null) | . as $f | .requote_attempts[] | {tag: $f.tag, sd: $f.slate_date, tgt: $f.target_multiple, rounds: $f.requote_rounds, stop: $f.requote_stop_reason, imp: $f.requote_improved, round, qc: .quote_count, best: .best_fill_mult, fair: .fair_mult, fof: .fill_over_fair, n: .n_legs, nsw: (.swaps|length), el: .elapsed_s, sw: (.swaps|tostring|.[0:160])}' > R/CLA-942_scripts/rq942.jsonl
```

## Shared definitions

```
def lr: if . < 1.19 then 0.0227 elif . < 2.61 then 0.0227 + (. - 1.19) * 0.0981 elif . < 4.20 then 0.162 + (. - 2.61) * 0.10126 elif . < 5.09 then 0.323 + (. - 4.20) * 0.12584 elif . < 6.93 then 0.435 + (. - 5.09) * 0.20543 else 0.813 + (. - 6.93) * 0.206 end;
def l176: if . < 2.9957 then 0.031 + 0.968 * . elif . < 5.7038 then 0.946 * . - 0.070 elif . < 8.0064 then 1.952 + 0.579 * . else 4.995 + 0.187 * . end;
def c176: if . < 2.9957 then 1 elif . < 5.7038 then 0.946 elif . < 8.0064 then 0.579 else 0.187 end;
def gj: . as $M | ($M|length) as $n | reduce range(0; $n) as $i ($M; (.[$i][$i]) as $p | .[$i] |= map(. / $p) | . as $X | reduce range(0; $n) as $r ($X; if $r == $i then . else ($X[$r][$i]) as $f | .[$r] = [range(0; ($X[$r]|length)) as $c | $X[$r][$c] - $f * $X[$i][$c]] end)) | map(.[$n]);
def fit($R; f): ($R|map(f)) as $X | ($R|map(.lq)) as $y | ($X[0]|length) as $k | ($X|length) as $N | [range(0; $k) as $i | ([range(0; $k) as $j | ([range(0; $N) as $q | $X[$q][$i] * $X[$q][$j]] | add)] + [([range(0; $N) as $q | $X[$q][$i] * $y[$q]] | add)])] | gj;
def dot($b; $x): [range(0; $b|length) as $i | $b[$i] * $x[$i]] | add;
def cg: if .s == "ncaab" and (.cls == "total_no" or .cls == "spread_no") then "ncaab_tail_no" elif .s == "ncaab" then "ncaab_yes_side" elif .cls == "no_ceiling" then (.s + "_no_ceiling") else (.s + "_yes_floor") end;
```

- `lr` is the CLA-670 curve: ln(price ÷ ask product) as a function of `u`; ticket forecast `lq = u − lr(u)`.
- `l176` is the CLA-176 last-fold line per region; `c176` its marginal credit.
- `gj` solves the normal equations (Gauss-Jordan, no pivoting); `fit` is OLS of `lq` on the feature list `f`.

## Analysis programs and golden values

A1 forward score (report 3.1). Run `jq -s -c` on `tb942.jsonl` with `lr`, `l176` and:
```
def tbl: {n: length, days: (map(.sd)|unique|length), mae_full: (map((.lq - .ua)|ab)|add/length|r3), mae_176: (map((.lq - (.ua|l176))|ab)|add/length|r3), mae_670: (map((.lq - (.ua - (.ua|lr)))|ab)|add/length|r3), bias_full: ..., med_keep: (map((.lq - .ua)|exp)|sort|.[(length/2|floor)]|r3)}; map(select(.live == 0 and .ua != null and .npr == .n and .sd >= "2026-12-26")) | {all_dec26_29: tbl, fresh_dec27_29: (map(select(.sd >= "2026-12-27"))|tbl), by_band: ..., by_day: ...}
```
Golden: n 109; MAE 0.740 / 0.415 / 0.442; bias −0.718 / +0.199 / −0.050; Dec 27–29 n 74, 0.871 / 0.472 / 0.511.

A2 walk-forward fits (3.1). `jq -s -c` on `tb942.jsonl`, sample `live == 0 and um != null`, test days Dec 26–29, train `sd < D`:
```
fit($TR; [1, .ua, .ua * .ua]) as $b1 | fit($TR; [1, .um, .um * .um]) as $b2 | fit($TR; [1, .ua, .ua * .ua, (.um - .ua)]) as $b3 | ($TE | map(. as $r | {e0: (.lq - .ua), e1: (.lq - dot($b1; [1, .ua, .ua * .ua])), e2: (.lq - dot($b2; [1, .um, .um * .um])), e3: (.lq - dot($b3; [1, .ua, .ua * .ua, (.um - .ua)])), e4: (.lq - (.ua - (.ua|lr))), e5: (($TE|map(select(.tse < $r.tse))) as $E | (.lq - (.ua - (.ua|lr))) - ((($E|map(.lq - (.ua - (.ua|lr)))|add) // 0) / (($E|length) + 1)))}))
```
Golden (Dec 26 / 27 / 28 / 29): full 0.327 / 1.033 / 0.700 / 0.460; ask fit 0.319 / 0.503 / 0.355 / 0.502; mid fit 0.464 / 0.655 / 0.446 / 0.527; ask + spread 0.423 / 0.545 / 0.324 / 0.502; curve 0.300 / 0.632 / 0.324 / 0.434; anchor 0.227 / 0.734 / 0.330 / 0.404. Spread coefficient 0.486, 0.175, 0.088, 0.049.

A3 per-leg charge (3.5). Same frame, sample `live == 0 and ua != null and npr == n`; features `[1, .ua, .ua * .ua]` against `[1, .ua, .ua * .ua, .n]`. Golden: 0.306 / 0.478 / 0.358 / 0.674 against 0.328 / 0.486 / 0.335 / 0.710; leg-count coefficient 0.0077, 0.0038, 0.0042, 0.0029; full sample −0.0003.

A4 nested pairs (3.2). `cat tb942.jsonl np942.jsonl | jq -c -n`, join `ua` of each side by `sd|tag|tse`, de-duplicate with `unique_by([.sd, .na, .nb, (.dq * 100 | round)])`, `da = uB − uA`, `cr = dq / da`.
- All 27: MAE full 0.773, CLA-176 table 0.546, CLA-670 0.488; 2 negative pairs.
- Clean (`dq > 0`, `cr < 1.5`, `uA ≥ 2.9957`): 22 pairs, 5 days; MAE 0.708 / 0.440 / 0.375; leave-one-day-out constant `c = Σ da·dq ÷ Σ da²` on the other days gives 0.256 with `c` 0.522–0.595; bias −0.708 / −0.382 / −0.373; median `cr` 0.651; median `exp(dq − da)` 0.602.
- Two-term fit `dq = c·da − k·nadd` (closed-form 2×2): all 27 c 0.543, k −0.001; clean 24 c 0.610, k +0.002; clean above 20x c 0.550, k −0.002.
- Graded blocks (`ng ≥ nadd − 1`): 7; Σ exp(−dq) 3.29; Σ exp(−da_add) 1.666; all graded legs hit in 3 (1 fully graded); slots 91 of 102.

A5 leg swaps (3.3). `jq -s -c 'map(select(.qc > 0)) | group_by(.tag) | map(select(length > 1) | sort_by(.round) | ...consecutive rounds: credit = ln(best ratio) / ln(fair ratio))'` on `rq942.jsonl`. Golden: 8 transitions; credits 0.676, 0.454, 0.812, 0.562, 0.634, 0.540, 0.000, 0.724.

A6 class by period (4.1). `jq -c -n '[inputs | select(.a1 >= 0.9 and .a1 < 0.995 and .b1 != null and .b1 > 0 and .y != null) | ...]'` on `R/CLA-781_scripts/g781.jsonl`, `m = (a1 + b1)/2`, periods cut at 2026-12-15 and 2026-12-26, date-clustered SE on `y − m`. Golden: NBA NO ceilings 1,373 / 1,686 / 215 legs, hit 0.9097 / 0.9365 / 0.9442.

A7 add-cost label (4.3). Same file, `p = min(m, a1 − 0.01)`, `cost = 1 − p / pow(a1; 0.85)`, labels at 0.02 and 0.05, the 12 NHL YES rows dropped. Golden: NBA NO ceilings ADD 1,302 legs, hit 0.9531, predicted 1.70%, realized 1.24%.

A8 walk-forward offsets (4.4):
```
... as $U | ($U|map(.d)|unique) as $DS | [$DS[3:][] as $D | ($U|map(select(.d < $D))|group_by(.k)|map({key: .[0].k, value: ((map(.y - .p)|add) / (length + 200))})|from_entries) as $off | $U[] | select(.d == $D) | . + {q: ([[(.p + ($off[.k] // 0)), 0.999]|min, 0.5]|max)}] | group_by(.c) | ...
```
`k` is class + label. z is the date-clustered t of `Σ[(y − q)² − (y − p)²]`. Golden: Brier 0.0634 / 0.0635 (z +1.08), 0.0844 / 0.0846 (+2.37), 0.0718 / 0.0717 (−0.73), 0.0562 / 0.0562 (−0.58), 0.0603 / 0.0599 (−1.74).

A9 tight bucket table (4.2). As A7 with `(a1 − b1) < 0.0505` and bands at 0.93 and 0.96; costs `1 − y / pow(a; c)` at c = 1, 0.85, 0.60. Golden: 11,280 legs in 15 cells; NBA NO ceilings 90–93¢ n 1,182, hit 0.9162, cost at 0.60 3.05%.

A10 placed legs (4.5). `jq -s -c` on `R/CLA-884_scripts/fx.jsonl`: `y != null`, `0.9 ≤ a < 0.995`, sport not NCAAB, `lead == null or lead > 0`, one row per `[t, s]` (mean ask), `p = a − 0.01`, both `PROT_YES_*` classes merged, SE clustered by game `g`. Golden: 585 legs; protected floors 94 / 54 / 76 with hit 0.8511 / 0.8704 / 1.000.

A11 Dabble (5). `jq -R -s -c` on `data/iteration/dabble_2026-12-29/dabble_ledger.csv`: split on newline then comma, keep rows of 27 fields with `.[11] < "2026-12-27" and .[1] < "2026-12-27"`; slips of exactly 16 rows, every result win or loss, every `model_p` (field 19) present; rank by `model_p` descending then leg number. Golden: 56 slips, 24 dates; hit by rank group 0.6161 / 0.6027 / 0.5759 / 0.5982; model 0.7171 / 0.6767 / 0.6441 / 0.6092.

## Traps met

- `fl.jsonl` holds top-up fills with the same legs and a small stake; `stake ≥ 0.2` drops the five smallest on Dec 29, but three top-up copies (`D29_RINSER_*_TOPUP*`) remain and create duplicate nested pairs. De-duplicate on `(sd, na, nb, round(dq, 2))`.
- `tb942.ua` is null on one Dec 23 fill with an unpriced leg; filter `npr == n` before any fit.
- The CLA-176 lines predict pre-fee quotes; `lq` here is fee-included. The gap is at most 0.067 log units.
- RFQ rounds without swaps log `quote_count` 0 after about 1.3 s. Treat them as "no new RFQ", not as zero makers.
- The Dabble ledger has 99 rows whose player or reason field contains a comma. A plain `split(",")` gives them more than 27 fields; they are dropped, not repaired.
- A raw `grep` on a ticket tag in `data/real_kalshi_combos.jsonl` prints settlement rows that include sealed results. Always pass through `jq` and select named price fields.
- jq: `map(...) as $U | body` hands `body` the pre-map input; bind with `(map(...)) as $U`. Avoid the identifier `logit` and any token containing `git` or `env`.
