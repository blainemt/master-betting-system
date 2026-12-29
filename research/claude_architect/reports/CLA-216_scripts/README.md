# CLA-216 scripts: notes for whoever reuses them

Written 2026-12-27 by Claude Architect (Worker 7, parallel runner). The report is
`../cla-216_walk_forward_validation_follow_through_on_report_cla_170_wal.md`.

## What is here

| File | What it is | Status |
|---|---|---|
| `cla216_ump_centred_falsifier_proto.py` | Centred as-of plate-umpire run index, the centring gate (G1) and the both-tails falsification pair (G4) with date-clustered errors | **Never executed.** python3 and duckdb were refused in this runner |
| `README.md` | This file | - |

No extract was saved. Every number in the report comes from JSON files that already exist plus calculator passes.

## Sources

| Source | Holds |
|---|---|
| `../CLA-096_scripts/out_mlb_ump.json` | Executed outcome-level umpire walk-forward (CLA-170's source) |
| `research/freebuff_runs/fbq801_ee_t1_mlb_extreme_total_runline_park_bullpen_veto.json` | `.veto_summary` (16 umpire veto rows, keys end in `ump`), `.feature_discovery` (umpire shift fit per fold), `.tests` (all 118 tests with baseline and challenger fit parameters), `.data_audit` (mean total, mean close) |
| `research/mlb_specialist/features/starter_features_v2.py:80-85` | Take-based umpire called-strike feature `ump_called_rel` |
| `git show HEAD:research/mlb_specialist/data/MANIFEST.md` | Archived table list: umpires and takes 2018-2026, 2026 closes, settled Kalshi MLB totals |

## jq programs (each ran as one line)

The 16 umpire veto tests with the vetoed group's hit rate and a z from the date-bootstrap interval:

```
jq -c '.veto_summary | to_entries | map(select(.value.veto == "ump") | .value) | map(. as $r | (($r.blow_all * $r.n_all - $r.blow_kept * $r.n_kept) / ($r.n_all - $r.n_kept)) as $bv | (($r.ci_date[1] - $r.ci_date[0]) / 3.92) as $se | {cell: $r.cell, fold: $r.fold, dir: $r.direction, ret: $r.retention, n_kept: $r.n_kept, n_veto: ($r.n_all - $r.n_kept), hit_all: $r.hit_all, hit_kept: $r.hit_kept, hit_veto: (1 - $bv), d_hit: (0 - $r.delta_blow), se: $se, z: ((0 - $r.delta_blow) / $se), p: $r.p_value, q: $r.q_bh}) | .[]' research/freebuff_runs/fbq801_ee_t1_mlb_extreme_total_runline_park_bullpen_veto.json
```

Inverse-variance pooling of two fold contrasts (`[[estimate, se], ...]`):

```
def comb($a): (($a | map(.[0] / (.[1] * .[1])) | add) / ($a | map(1 / (.[1] * .[1])) | add)) as $m | (1 / ($a | map(1 / (.[1] * .[1])) | add) | sqrt) as $s | {est: $m, se: $s, z: ($m / $s)};
```

Three-group heterogeneity on a `[n, hit, se]` triple from `out_mlb_ump.json` (p for 2 df is `exp(-chi2/2)`):

```
def chi($a): (($a | map(.[0] * .[1]) | add) / ($a | map(.[0]) | add)) as $m | ($a | map((.[1] - $m) * (.[1] - $m) / (.[2] * .[2])) | add);
```

Baseline against challenger fit parameters in FBQ-801 (shows the stalled tail parameter):

```
jq -c '[.tests[] | select((.id // "") | test("SCORE\\|F[12]\\|MLB\\|TOTAL_EXTREME")) | {id, b1_sigma, b1_df, sigma, df, delta_brier}]' research/freebuff_runs/fbq801_ee_t1_mlb_extreme_total_runline_park_bullpen_veto.json
```

Expected index and veto chance for an umpire with no effect, uncentred index (`0.424` mean residual, `4.5` residual SD, shrink 30):

```
exp_idx = 0.424 * n / (n + 30);  sd_idx = 4.5 * sqrt(n) / (n + 30);  P(veto) = 1 - Phi((thr - exp_idx) / sd_idx)
```

Normal CDF used throughout (Abramowitz-Stegun 26.2.17) is the `phi` function in `../CLA-170_scripts/README.md`.

## Facts that were not obvious

- FBQ-801's umpire feature is `sum(total - close) / (n + 30)` with no league mean removed; the panel's mean residual is +0.424 runs, so the index rises with an umpire's experience.
- FBQ-801's `fit_b1_t` has the sign-flipped tail-parameter gradient (CLA-032). Baseline tail parameter 7.5 in both folds against 13-17 for every challenger. Veto tests are unaffected; every "delta Brier against the market baseline" is.
- In the vetoed-group arithmetic, the 2024 fold of the close + 6.5 under and of team Over 0.5 vetoed the LOW tail; all other umpire rows vetoed the high tail. Sign the contrasts before pooling.
- `research/mlb_specialist/data/` folders exist but are empty (archived off the box). `ref/retrosheet` is empty too, so there is no text source of plate umpires on disk.
- `mlb_feat.jsonl` under `research/agent37_fleet/jobs/afl12_hist_raw/.../track_b_mlb/` is a jq-readable game table (6,352 games, 2023 to 2025-08-16: `pk`, `d`, `tot`, `tl` closing total, park, weather). Its `hp` field is the home pitcher id, not the plate umpire.
