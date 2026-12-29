# CLA-780 scripts: walk-forward validation of the 2026-12-24 discovery "Findings" (pass 3)

All numbers in the report came from inline single-line `jq` programs run on saved extracts. No database was opened. Every result is graded on or before Dec 26, 2026; the Dec 27+ holdout was not read. `cla780_noise_gate_shadow.py` is a prototype and was **not executed**: the runner refuses `python3 script.py`. Run `--selftest` before any use.

## Inputs (all earlier briefs' extracts)

| File | Rows used | What |
|---|---:|---|
| `CLA-186_scripts/base.jsonl` | 26,977 | Tracked Kalshi legs Dec 3–26 (NBA, NCAAB, NHL): `d`, `sp`, `fam`, `sd`, `a` last pregame ask, `m` mid, `c` production `cal_p`, `y`, `g` |
| `CLA-175_scripts/tl.jsonl` | 18,202 rows → 3,090 unique placed legs at ask 0.90+ on test dates | Placed ticket legs Sep 23–Dec 26 with `cls` (PROT_YES, YES_PROP, NO_CEIL, TAIL, ML). `cwbb` rows dropped (not a core sport) |
| `CLA-055_scripts/legs_graded.jsonl` | 537 unique legs → 455 test legs | Graded Dabble slip legs Oct 21–Dec 11, no-vig `p`, `hit`, `league` |
| `CLA-558_scripts/t5_markup_by_sport.jsonl` | 344 tickets | Checked for coverage only (already runs to Dec 26, so the markup test was not redone) |

## Outputs

| File | What |
|---|---|
| `t1_split_half.jsonl` | Le noise-share test on per-cell intercept gaps at mid 0.90+ (levels: cell, cell × band) with per-cell odd/even-date gaps |
| `t2_eb_wf.jsonl` | 20,632 rows: per test leg × input (`m`, `a`, `c`): `raw`, `pool` (global offset), `cell` (raw cell offset), `eb` (James–Stein shrunk offset), `w` shrink weight, `t2` tau² |
| `t3_clip_wf.jsonl` | Walk-forward clip-cap choice per input, chosen caps, fixed-cap Brier table |
| `t4_placed_wf.jsonl` | 3,090 placed unique legs at ask 0.90+: `clip` (class cap chosen on trailing dates), `cell`, `eb` (class × sport) |
| `t5_slope_split.json` | Per-cell Platt slope on mid 0.70–0.995, all / odd / even dates, noise share |
| `t6_slope_wf.jsonl` | 6,465 test legs at mid 0.90+: walk-forward per-cell Platt `pl` and EB-shrunk Platt `eb` |

## Program skeletons

Shared helpers (paste inline):

```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp));
def cl: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def mn($a;$b): if $a < $b then $a else $b end;
def cd($R; f; g): date-clustered paired Brier difference f − g (D/(D−1) factor)
```

- **T1 noise share.** Rows with `x` in [0.90, 1). Half = index of date in the sorted date list mod 2. Per cell: gap = mean(y − x), v = mean(x(1 − x))/n. Keep cells with ≥ 40 legs in each half. noise_share = mean(v) / var_across_cells(gap); tau² = max(var − mean(v), 0); split_half_r = Pearson(gap_half0, gap_half1) across cells.
- **T2 EB offsets.** Test dates = 6th date onward (Dec 8–26). Training = all earlier dates at x ≥ 0.90; cells need 30 legs; tau² by method of moments across cells; `eb = x + g·tau²/(tau² + v)`.
- **T3 clip.** Caps {0.94, …, 0.99, 1.0}; cap = argmin training Brier of min(x, cap) on x ≥ 0.90; scored on the test date.
- **T4 placed.** Unique legs `group_by(.m + "|" + .s) | map(.[0])`, ask ≥ 0.90; cap per class; EB cells = class|sport with ≥ 20 training legs.
- **T5/T6 slope.** Two-parameter logistic `y ~ sg(a + b·logit(m))`, Newton (20 steps split-half; 12 steps walk-forward), ridge 0.001, on mid 0.70–0.995. Var(b) from the inverse Hessian. Walk-forward cells need 300 training legs; tau² across cells of b; EB: `a* = w·a`, `b* = 1 + w(b − 1)`, `w = tau²/(tau² + var b)`. Scored only on test legs with mid ≥ 0.90.
- **Design effect.** Gap y − m at mid 0.90+; naive SE vs game-clustered and date-clustered SE (G/(G−1) factor).

## Golden values

| Check | Value |
|---|---|
| T1 mid, cell level: cells, legs, sd_obs, sd_noise, noise_share, split-half r | 14, 8,548, 1.27 pp, 1.47 pp, 1.333, −0.338 |
| T1 model `c`: noise_share, split-half r | 0.861, +0.318 |
| T2 mid: Brier raw / cell / EB | 0.05638 / 0.05657 / 0.05639 (n 6,465, 16 dates) |
| T3 model clip: Brier raw / clipped / mid; cap picked | 0.07156 / 0.07125 / 0.06800; 0.95 on 15 of 16 dates |
| T4 PROT_YES: Brier ask / EB, z | 0.0984 / 0.0975, z −2.19 (6 test dates, 46 games) |
| T5 slope: mean b, noise share, split-half r | 1.004, 0.70, 0.379 (13 cells, 23,695 legs) |
| T6 EB slope − mid, all 0.90+ | +0.83 ×10⁻⁴ (SE 0.37), z 2.25 (worse) |
| Dabble clip: Brier raw / clipped | 0.22892 / 0.23027 (455 legs; cap 0.70 on all 16 dates) |
