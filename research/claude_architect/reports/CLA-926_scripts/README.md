# CLA-926 scripts and outputs

Report: `../cla-926_walk_forward_validation_bench_depth_and_continuity.md`. Research only.

Everything here was built on Dec 30, 2026 with inline `jq` (the runner refused `python3 -c`). No SQLite database, parquet file or network source was opened. Newest game used: Dec 26, 2026 (placed legs already graded by CLA-250 and CLA-794). Nothing dated Dec 27 or later was read.

`R` below stands for `/workspace/master-betting/research/claude_architect/reports`.

## Inputs (read-only)

| Input | Supplies |
|---|---|
| `R/CLA-624_scripts/j624.jsonl` | 12,818 NBA tracker legs, Dec 3–25: `sd`, `g`, `id`, `nm`, `tm`, `stat`, `side`, `k`, `ask`, `y`, `ml` (last mid), `wl` (width), `bshc` (as-of competitive bench share), `mm10`, `fa` (flag A), `tc` (DraftKings closing total) |
| `R/CLA-624_scripts/ls624.jsonl` | 344 NBA finals with quarter scores |
| `R/CLA-794_scripts/u794.jsonl` | 5,029 placed legs; 657 graded `KXNBA*PROT` YES legs used |

## Files

| File | Rows | Notes |
|---|---:|---|
| `wf926.jsonl` | 1,213 | 11 `{"coef":true,...}` rows (fold date `d`, training rows `ntr`, `[a, b]` for arms `cR`, `cB`, `cS`, `cF`) plus 1,202 out-of-fold YES points/rebounds legs with mid ≥ 0.80 and `pR`, `pB`, `pS`, `pF` |
| `placed926.jsonl` | 657 | Placed Protected YES legs with team code `tm`, bench share `b`, the slate it was computed for `bd`, player minutes `mm` (null if unmatched), stat `st`, ask `a`, mid estimate `est`, result `y` |
| `multiple_testing_ledger.jsonl` | | Cells read in this pass |
| `cla926_bench_shadow.py` | | Shadow tag prototype. **Not executed.** Run `python3 cla926_bench_shadow.py --selftest` first |

## Programs

Shared helpers:

```
def lgt: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end) | (. / (1 - .)) | log;
def sig: 1 / (1 + ((-.) | exp));
def fit($lam): . as $R | reduce range(0; 12) as $i ([0, 0]; . as [$a, $b]
  | (reduce $R[] as $r ([0,0,0,0,0]; (($r.o + $a + $b * $r.x) | sig) as $p | ($p * (1 - $p)) as $w
      | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as [$g0, $g1, $h00, $h01, $h11]
  | ($g1 - $lam * $b) as $g1r | ($h11 + $lam) as $h11r | ($h00 * $h11r - $h01 * $h01) as $det
  | if $det == 0 then [$a, $b] else [$a + ($h11r * $g0 - $h01 * $g1r) / $det, $b + ($h00 * $g1r - $h01 * $g0) / $det] end);
def bx: (.bshc - 0.35) / 0.04;
def xS: if .mm10 >= 30 then bx else 0 end;
def xF: if (.mm10 >= 30 and .bshc >= 0.38) then 1 else 0 end;
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;
```

- **P1 bucket tables** (`jq -s` on `j624`): rows with `wl <= 0.05`, `ml` and `bshc` present; bench class by `bshc` (0.38, 0.32); cells for YES points/rebounds at `ml >= 0.90` (all, `mm10 >= 30`, `mm10 < 30`), YES assists/threes stars, YES `ml >= 0.96` and 0.90–0.96, NO `ml >= 0.90`, and flag A (`fa`, `ask >= 0.90`) by date. Residual `y - ml` with `cse`.
- **P2 totals** (`cat ls624 j624 | jq -n`): team bench share per game from `j624`; games with both teams and a `tc`; `d = final total - tc`; thirds of the summed bench share; counts of `d` beyond ±15, ±20, ±25 and of margins 20+.
- **P3 walk-forward** (`jq -s` on `j624`): rows with `ml >= 0.80`; offset `o = ml | lgt`; slates sorted; folds `range(6; n)`; train on `sd < d`, test on `sd == d`; `fit(1)` per arm; score `(y - ml)^2 - (y - p)^2` pooled and per slate; t = mean of slate means over its standard error. Populations: YES points/rebounds, YES all stats, NO all stats. The YES points/rebounds rows are saved as `wf926.jsonl`.
- **P4 sensitivity** (`jq -s` on `wf926.jsonl`, `ml >= 0.90`): per-slate differences, leave-one-slate-out t, moved legs (`pS - ml` beyond ±0.01), and a pooled z clustered on `g + tm`.
- **P5 slate replay** (inside P3, YES all stats, arm S): per slate, sort by probability, `unique_by(.id)`, take 16.
- **P6 placed legs** (`cat j624 u794 | jq -n`, saved as `placed926.jsonl`): Kalshi team code = first three letters of the player token, mapped `GSW→GS, NYK→NY, NOP→NO, SAS→SA, UTA→UTAH, WAS→WSH`; bench share = latest `j624` value for the team with slate ≤ leg date; player key = first initial + surname (letters only), matched to `j624` names for `mm10`.

## Golden values

- Flag A full panel: 92 legs, 43 games, 79.3% against 91.4% mid.
- Arm S, YES points/rebounds, `ml >= 0.90`: 345 legs, +4.8e-4 pooled, slate-paired t 2.22, team-game z 1.5.
- Arm B, same class: +7.1e-4, t 1.79. Arm F: +7.5e-4, t 1.41. Arm R: −0.2e-4, t −0.24.
- Last-fold coefficients (train Dec 3–23, 1,382 legs): `cB = [0.00883, -0.11709]`, `cS = [-0.02517, -0.13084]`, `cF = [0.03083, -0.40250]`.
- Placed Protected YES at ask ≥ 0.96: 38/38 deep, 29/29 middle, 11/11 shallow.
- Slate replay: 161 of 171 by mid, 162 of 171 by arm S.

## Frozen constants for shadow arm S926-1

`x = (bshc - 0.35) / 0.04 if mm10 >= 30 else 0`; `p = sigmoid(logit(mid) - 0.02517 - 0.13084 * x)`. Do not refit on anything dated Dec 27, 2026 or later before the pre-registered forward test (report section 9.4) is read.
