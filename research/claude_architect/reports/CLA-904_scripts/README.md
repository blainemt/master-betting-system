# CLA-904 scripts and extracts

Walk-forward validation of rebound-chance conversion % (catalog NBA-01), pass 4. Research only.
Every number came from inline single-line `jq` programs (`python3` needs approval in this runner). The Python in the report (section 10.2) is unexecuted.
No SQLite database, parquet file or network source was opened. No outcome for a game on or after 2026-12-27 was opened; the newest outcome used is 2026-12-26.

`R = /workspace/master-betting/research/claude_architect/reports` (the real commands used absolute paths on both sides of `>`).

## Files

| File | Rows | Content |
|---|---:|---|
| `wf904.jsonl` | 24 + 2,840 | Weight rows (`wrow: 1`, `d` test date, `sd` side, `ntr`, `w1` = [a, b], `w2` = [a, b, c], `w3` = [a, b, c, d]) then out-of-fold leg rows: `g, dt, sd, id, pl, k, ml` (last pre-tip mid, leg side), `al` (ask), `hit`, `e` (mid-implied P(rebounds >= k)), `y` (event outcome), `x1`, `x2`, `pmn`, `mu0`, `c20s`, `pc`, `p1, p2, p3` (event-space probabilities of arms M1, M2, M3) |
| `fwd26_904.json` | 1 | Final weights fit through Dec 25 (`W`), Dec 26 scores by class, protected legs by mid band, list of Dec 26 misses |
| `prot904.json` | 1 | Placed `*PROT` rebounds YES legs Dec 21-26: match counts, Brier and slope, band x tercile cells |
| `multiple_testing_ledger.jsonl` | 7 | Six families, 92 cells, 0 promoted |

For a NO leg use `1 - p` to get the leg probability.

## Inputs (all read-only)

- `R/CLA-602_scripts/j1.jsonl` (3,632 graded standard-series rebounds legs, Dec 3-25, with last mid `ml`, ask `al`, width `wl`, projected minutes `pmn`, CLA-138 as-of `c20s` and `pc`)
- `R/CLA-228_scripts/fwd_dec26.jsonl` (118 Dec 26 legs; `cvp` = ln(c20s / position mean))
- `R/CLA-794_scripts/d26_classified.jsonl` (Dec 26 legs with mid `m`, width `w` in cents, outcome `y`)
- `R/CLA-794_scripts/u794.jsonl` (placed unique legs Dec 1-26; `KXNBAREBPROT` rows have ask `a`, mid estimate `est`, outcome `y`)

## Shared helpers

```
def lg: (. / (1 - .)) | log; def sig: 1 / (1 + ((0 - .) | exp)); def clip($a; $b): if . < $a then $a elif . > $b then $b else . end;
def dot($w; $x): reduce range(0; ($w|length)) as $j (0; . + $w[$j] * $x[$j]);
def solve($A; $b): ($b|length) as $n | reduce range(0; $n) as $i ({A: $A, b: $b}; (.A[$i][$i]) as $p | .A[$i] = (.A[$i] | map(. / $p)) | .b[$i] = (.b[$i] / $p) | reduce (range(0; $n) | select(. != $i)) as $r (.; (.A[$r][$i]) as $f | .A[$r] = ([range(0; $n) as $c | .A[$r][$c] - $f * .A[$i][$c]]) | .b[$r] = (.b[$r] - $f * .b[$i]))) | .b;
def fit($rows; $K; $lam): reduce range(0; 8) as $it ([range(0; $K) | if . == 1 then 1 else 0 end]; . as $w | (reduce $rows[] as $r ({g: [range(0; $K) | 0], H: [range(0; $K) | [range(0; $K) | 0]]}; (dot($w; $r.xv[0:$K]) | sig) as $p | ($p * (1 - $p)) as $v | reduce range(0; $K) as $a (.; .g[$a] += ($r.y - $p) * $r.xv[$a] | reduce range(0; $K) as $b (.; .H[$a][$b] += $v * $r.xv[$a] * $r.xv[$b])))) as $s | (reduce range(2; $K) as $a ($s; .g[$a] -= $lam * $w[$a] | .H[$a][$a] += $lam)) as $s2 | solve($s2.H; $s2.g) as $d | [range(0; $K) as $j | $w[$j] + $d[$j]]);
```

`fit` = 8 Newton steps of a logistic regression on `xv[0:K]`, starting at slope 1 on the second column, ridge `$lam` on columns 2 and up only (intercept and mid slope unpenalised).

## P1. Walk-forward (`wf904.jsonl`)

`jq -s -c '<helpers> BODY' R/CLA-602_scripts/j1.jsonl > R/CLA-904_scripts/wf904.jsonl`, with BODY:

```
map(select(.wl < 0.05)) | map(. as $r | (if .sd == "yes" then .ml else 1 - .ml end | clip(0.005; 0.995)) as $e | (.pmn * 65.3 / 36 * .c20s) as $lam | . + {e: $e, y: (if .sd == "yes" then .hit else 1 - .hit end), x1: ((.c20s / .pc) | log | clip(0 - 1.5; 1.5)), x2: ((($lam - (.k - 0.5)) / (($lam + 1) | sqrt)) | clip(0 - 4; 4))} | . + {xv: [1, (.e | lg), .x1, .x2]}) | . as $all | (map(.dt) | unique) as $D | ([range(5; ($D | length)) as $i | $D[$i] as $d | ("yes", "no") as $sd | ($all | map(select(.sd == $sd and .dt < $d))) as $tr | ($all | map(select(.sd == $sd and .dt == $d))) as $te | fit($tr; 2; 1) as $w1 | fit($tr; 3; 1) as $w2 | fit($tr; 4; 1) as $w3 | ({wrow: 1, d: $d, sd: $sd, ntr: ($tr | length), w1: $w1, w2: $w2, w3: $w3}), ($te[] | {g, dt, sd, id, pl, k, ml, al, hit, e, y, x1, x2, pmn, mu0, c20s, pc, p1: (dot($w1; .xv[0:2]) | sig), p2: (dot($w2; .xv[0:3]) | sig), p3: (dot($w3; .xv) | sig)})]) | .[]
```

Runs in a few seconds.

## P2. Scoring (report sections 5.1 to 5.6)

On `wf904.jsonl` rows with `p1`:

```
def tt(f): (group_by(.dt) | map(map(f) | add)) as $c | ($c | length) as $C | (($c | add) / $C) as $m | (($c | map((. - $m) * (. - $m)) | add) / ($C - 1) | sqrt) as $sd | $m / ($sd / ($C | sqrt));
def br(f): (map((f - .y) * (f - .y)) | add / length);
def sc(r; f): (map(f) | add / length) as $m | (map((f - $m) * (f - $m)) | add / length | sqrt) as $s | (map(r) | add / length) as $rm | (group_by(.dt) | map(map(((f - $m) / $s) * ((r) - $rm)) | add)) as $c | ($c | add) as $S | {pts: ($S / length * 100), z: ($S / ($c | map(. * .) | add | sqrt))};
def cse(f): (map(f) | add / length) as $m | ((group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length);
```

- Gain of arm B over arm A in a class: `br(.pA) - br(.pB)`; t = `tt(((.pA - .y) * (.pA - .y)) - ((.pB - .y) * (.pB - .y)))` (date clusters; swap `.dt` for `.g` for game clusters). Arm M0 is `.e`.
- Classes: `.sd` with `.ml >= 0.90`, `0.80 <= .ml < 0.90`, all.
- Slope: `sc(.y - .e; .x1)` and `sc(.y - .p1; .x1)`; halves split at `.dt <= "2026-12-16"`.
- Tercile cuts: sorted `x1` of tight `j1.jsonl` legs dated before 2026-12-08, by side, at indices `floor(n / 3)` and `floor(2n / 3)`: YES [-0.0819, 0.1008], NO [-0.1222, 0.0709]. Cells use `cse(.hit - .ml)`.
- Calibration buckets: leg-space `q = p` for YES, `1 - p` for NO; bands on `.ml`.

## P3. Slate selection (section 8.1)

```
def pick(f; $n): group_by(.dt) | map((sort_by(0 - f) | reduce .[] as $r ({ids: {}, out: []}; if (.out | length) < $n and (.ids[$r.id] == null) then .ids[$r.id] = 1 | .out += [$r] else . end) | .out));
```

Applied to `map(select(.sd == "yes" and .ml >= 0.90))` with `f` = `.ml`, `.p2`, `.x1`, `0 - .x1` (N = 16 and 8), and to `map(select(.ml >= 0.90))` with `f` = `.ml` and the leg-space model value. Log posted multiple per slate = sum of `0 - (.al | log)`.

## P4. Dec 26 (`fwd26_904.json`)

`cat j1.jsonl fwd_dec26.jsonl d26_classified.jsonl | jq -s -c`: fit `w1`, `w2` per side on all tight `j1` rows (rows with key `tl`); key Dec 26 features by `tkr + ":" + side` (rows with key `tkr`); take `d26_classified` rows whose `leg` matches `KXNBAREB` with a feature and `w < 5`; `e` from `m`, `x1` = clipped `cvp`; score with game clusters on `.g`.

## P5. Placed protected floors (`prot904.json`)

`grep -h KXNBAREBPROT u794.jsonl | cat j1.jsonl fwd_dec26.jsonl wf904.jsonl - | jq -s -c`:

- Player key from `j1` names: diacritics folded, suffix dropped, first initial + last token, upper case (the CLA-138 `pk` helper, with `\\z` in place of the end anchor).
- Ticker player segment: first run of capital letters in the third dash field; a leg matches a `j1` player of the same date when the segment ends with the key. Dec 26 legs take `cvp` from `fwd_dec26.jsonl` by ticker.
- Coefficient: `w2[2]` of the YES weight row for the leg date; -0.1269 for Dec 26.
- `p2 = sig(lg(est) + c * x1)`; Brier against `est`; game clusters on the Kalshi game token.

## Traps met

- `CLA-138_scripts/onfloor.jsonl`, `feat138.jsonl`, `oof138.jsonl`, `legs138*.jsonl`, `CLA-228_scripts/hist228.jsonl`, `CLA-067_scripts/pg.jsonl`, `CLA-082_scripts/pg82.jsonl`, all of `CLA-053_scripts/` and `CLA-102_scripts/prot_yes_joined.jsonl` are no longer on disk. `j1.jsonl` is the surviving carrier of the CLA-138 as-of conversion fields.
- `data/raw/nba_v2/summary/` holds two games of the Dec 27 slate (`401910205`, `401910206`, header date `2026-12-28T02:00Z`). Filter on the header date before reading any box or play data.
- `d26_classified.jsonl` and `u794.jsonl` key the ticker as `leg` with a `:side` suffix, not `tk` / `tkr`.
- A `|`-chained `head` plus `git -C` in one call needs approval; run `git log -- <path>` alone from the repo root.
- The in-sample NO-side conversion coefficient is positive in every fold yet earns nothing forward. Do not read fold weights as evidence.
