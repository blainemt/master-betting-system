# CLA-111 helper files

Every number labelled [M] or [C] in the CLA-111 report was computed with inline `jq` (Python and DuckDB were refused in the runner). No SQLite database was opened. `cla111_sharp_anchor_engine.py` has **not been executed**; run `python3 cla111_sharp_anchor_engine.py --selftest` first and expect `PASS`.

## Files

| File | Rows | Content |
|---|---:|---|
| `wf_legs.jsonl` | 962 | Graded unique Dabble legs (NBA 476, NHL 446, NFL 40) from `CLA-088_scripts/legs_u.jsonl`, each with walk-forward engine outputs fitted on earlier dates only |
| `wf_slips.jsonl` | 78 | Every slip with exactly 16 leg rows in `CLA-088_scripts/legs_all.jsonl`; 54 have all 16 legs graded (`nf == 16`) and carry the independent hit pmf `f` (engine) and `fl` (probability the builder claimed) |
| `wf_slips_tau.jsonl` | 54 | The 54 graded slips with the hit pmf under a single slip factor at tau = 0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8 (`fs`) |
| `slip_table.jsonl` | 54 | Final engine pmf `g` (tau 0.25 for anchored legs, 0.55 for model-only legs) beside `f` and `fl` |
| `cla111_sharp_anchor_engine.py` | | Prototype: de-vig, consensus, leg probability, refit, slip pmf, shadow scoring of a slip file |

## Fields of `wf_legs.jsonl`

`k` (date|player|stat|line|side), `date, lg, stat, side, ev, team, y` (1 hit), `s` (recorded book or Pinnacle no-vig), `q` (Dabble no-vig), `a` (`s` else `q`), `pm` (raw model), `pe` (builder `p_est`), `tier` (S book price, D Dabble no-vig, M model only, N neither), `la, lm` (log-odds), `d = lm - la`; fit state on the leg's date: `nA, nM, nAM` (earlier legs with anchor, model, both), `bA` / `sA` (anchor intercept and slope, raw / shrunk to identity by n/(n+300)), `bM` / `sM` (model intercept and slope, raw / shrunk to (0, 0.5) by n/(n+150)), `w` (fitted weight on `d`), `nc, pc` (earlier legs in the league-stat-side cell and the cell rate with 10 pseudo-legs at the overall rate); outputs `e1` (shrunk anchor refit), `e1u` (raw refit), `e2` (anchor plus model weight clipped to 0..0.15), `e2u` (unclipped), `em` (shrunk model), `emu` (raw model refit), **`p` (engine: `a` for S and D, `em` for M, `pc` for N)**.

## Ledger mapping (`research/dabble_tracking/results_ledger.csv`, 12 rows)

From `research/live_tracker/dabble_entries.json`: `01a2580b` A_1530, `01a25811` B_1530, `01a25814` C_1530, `01a25817` D_1530, `01a257bb-cf04` and `01a257b3` B_1350, `01a257bb-9bd4` and `01a257ae` A_1350, the two Dec 10 ids `entered_300x` / `entered_500x`, Dec 11 `1142_A` / `1142_B`. Ten distinct slips. Trap: the ledger's `misses` on a dead slip is the count when the tracker closed it (D_1530 shows 7; the box-score count is 9), so score dead slips as "7 or more".

## Programs (each must be pasted on one line; the runner rejects multi-line programs)

**P1, walk-forward legs** (`jq -s -c '<P1>' CLA-088_scripts/legs_u.jsonl > wf_legs.jsonl`). Definitions `cl`, `lg`, `sg`, `fit2`, `fit1` are those in `CLA-088_scripts/README.md`. Then:

```
map(select(.hit != null and (.lg == "nba" or .lg == "nhl" or .lg == "nfl")))
| map((.pinn // .book) as $s | ($s // .q) as $a | {k: (.date + "|" + .player + "|" + .stat + "|" + (.line|tostring) + "|" + .side), date, lg, stat, side, ev, team, y: .hit, s: $s, q, a: $a, pm, pe, tier: (if $s != null then "S" elif .q != null then "D" elif .pm != null then "M" else "N" end), la: (if $a != null then ($a|lg) else null end), lm: (if .pm != null then (.pm|lg) else null end)} | . + {d: (if .la != null and .lm != null then .lm - .la else null end)}) as $R
| ($R | map(.date) | unique) as $D
| [$D[] as $dt | ($R | map(select(.date < $dt))) as $tr
   | ($tr | map(select(.la != null))) as $TA | ($tr | map(select(.lm != null))) as $TM | ($tr | map(select(.d != null))) as $TAM
   | ($TA | length) as $nA | ($TM | length) as $nM | ($TAM | length) as $nAM
   | (if $nA >= 40 then fit2($TA; 0; .la) else [0, 1] end) as $bA | ($nA / ($nA + 300)) as $kA | [$bA[0] * $kA, 1 + ($bA[1] - 1) * $kA] as $sA
   | (if $nM >= 40 then fit2($TM; 0; .lm) else [0, 0.5] end) as $bM | ($nM / ($nM + 150)) as $kM | [$bM[0] * $kM, 0.5 + ($bM[1] - 0.5) * $kM] as $sM
   | (if $nAM >= 40 then fit1($TAM) else 0 end) as $w | (if $w < 0 then 0 elif $w > 0.15 then 0.15 else $w end) as $wc
   | (if ($tr | length) > 0 then (($tr | map(.y) | add) / ($tr | length)) else 0.6 end) as $r0
   | $R[] | select(.date == $dt) | . as $r
   | ($tr | map(select(.lg == $r.lg and .stat == $r.stat and .side == $r.side))) as $cell
   | (((($cell | map(.y) | add) // 0) + 10 * $r0) / (($cell | length) + 10)) as $pc
   | . + {nA: $nA, nM: $nM, nAM: $nAM, bA: $bA, sA: $sA, bM: $bM, sM: $sM, w: $w, nc: ($cell | length), pc: $pc, e1: (if .la != null then (($sA[0] + $sA[1] * .la) | sg) else null end), e1u: (if .la != null then (($bA[0] + $bA[1] * .la) | sg) else null end), e2: (if .d != null then ((.la + $wc * .d) | sg) else null end), e2u: (if .d != null then ((.la + $w * .d) | sg) else null end), em: (if .lm != null then (($sM[0] + $sM[1] * .lm) | sg) else null end), emu: (if .lm != null then (($bM[0] + $bM[1] * .lm) | sg) else null end)}
   | . + {p: (if .tier == "S" or .tier == "D" then .a elif .tier == "M" then .em else .pc end)}] | .[]
```

**P2, slip pmf with a shared factor** (reference for `slip_pmf` in the Python file):

```
def sg: 1 / (1 + ((0 - .) | exp));
def pb($ps): reduce $ps[] as $p ([1]; . as $f | [range(0; ($f | length) + 1) as $k | (if $k < ($f | length) then $f[$k] * (1 - $p) else 0 end) + (if $k > 0 then $f[$k - 1] * $p else 0 end)]);
[0, 1.1544053947, (0 - 1.1544053947), 2.3667594107, (0 - 2.3667594107), 3.7504397177, (0 - 3.7504397177)] as $X
| [0.4571428571, 0.2401231786, 0.2401231786, 0.030757124, 0.030757124, 0.0005482689, 0.0005482689] as $Wt
| def marg($th; $tau): reduce range(0; 7) as $k (0; . + $Wt[$k] * (($th + $tau * $X[$k]) | sg));
def solve($p; $tau): reduce range(0; 40) as $i ([(0 - 12), 12]; ((.[0] + .[1]) / 2) as $m | if marg($m; $tau) < $p then [$m, .[1]] else [.[0], $m] end) | ((.[0] + .[1]) / 2);
def mixl($L): ($L | map({th: solve(.p; .t), t: .t})) as $th | reduce range(0; 7) as $k (null; (pb($th | map((.th + .t * $X[$k]) | sg)) | map(. * $Wt[$k])) as $a | if . == null then $a else [range(0; length) as $i | .[$i] + $a[$i]] end);
```

`mixl` takes 16 objects `{p, t}` and returns the pmf over 0..16 hits. Seven-node Gauss-Hermite nodes for a standard normal; weights sum to 1 and give variance 1.0000.

**Scoring conventions.** Brier and log loss per leg (probabilities clipped to 0.01..0.99 for log loss). Date-clustered standard error of a mean `m` over `N` rows: `sqrt(sum over dates of (sum of row values on the date - n_date * m)^2) / N`. Slip log score: sum of `log pmf[actual hits]`. Variance ratio: `sum (hits - expected)^2 / sum predicted variance`. Residual pair correlation: mean of `z_i * z_j` over leg pairs on the same date, `z = (y - p) / sqrt(p (1 - p))`, clustered by date.

**Book measurements.** `data/odds_api_historical/_probes/probe_nba_event.json` (one NBA event, nine books, 10 minutes before tip). Prices are American. Two-sided rows are outcome pairs sharing `description` and `point`; proportional fair = `io / (io + iu)`; power fair solves `io^k + iu^k = 1` by bisection on `k`.

## Golden values in `selftest()` [C, from the jq run]

`-300 / +220`: decimals 1.333333 and 3.2, proportional 0.705882, power 0.726002, hold 0.0625. Sixteen legs at 0.70: independent P(16) 0.003323, P(15+) 0.026112, P(13+) 0.245856; tau 0.25: 0.005832, 0.037408, 0.269940; tau 0.55: 0.018757, 0.079130, 0.332044. Legs `0.60 + 0.02 i` with tau 0.25 for the first eight and 0.55 after: P(16) 0.017266, P(13+) 0.429873, expected hits 12.0. Model-only leg at raw 0.75: 0.667109. Implied pair correlation at p = 0.65: 0.0139 (tau 0.25), 0.0614 (tau 0.55).
