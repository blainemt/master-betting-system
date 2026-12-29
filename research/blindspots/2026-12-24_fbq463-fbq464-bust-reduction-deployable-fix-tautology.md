# FBQ-463 and FBQ-464 `DEPLOYABLE FIX` verdicts are a `bust_reduction` probability-quantile tautology (zero-model `p_fair` sort matches or beats them)

- **Date:** 2026-12-24 (Pass 177)
- **Confidence:** HIGH
- **Money at stake:** High (promotion-gate integrity — `FBQ-463` was already escalated as `FBQ-463 FIX` in the Dec 24 2:48 PM PT CoS digest `49fb5844b`, and both `FBQ-463` and `FBQ-464` are logged as `DEPLOYABLE FIX` in `MASTER_FINDINGS.md`; wiring either into live leg selection adds zero edge over sorting by market `p_fair` while hiding negative F3 taker ROI of `-2.08%` to `-3.08%`).
- **Responsible bots:** Model Researcher (`dca3a397-cf1d-43a2-8605-f3c0103e656d`), Strategy Lab (`61add192-86b3-458c-8a3b-c94094d10c57`), Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27` — harness gate definition). Freebuff & Chief of Staff FYI.

## Claim
Both `FBQ-463` (`fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.json`) and `FBQ-464` (`fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.json`) failed every Brier, LogLoss, F3 taker ROI, F3 maker ROI, and adverse-selection gate, yet both stamped `Verdict: DEPLOYABLE FIX` solely via `bust_reduction_vs_band` (`FBQ-463`) or `bust_reduction_vs_all` (`FBQ-464`). That metric compares the hit rate of the top 5%/10%/20% highest-predicted-probability legs against the full band or full dataset average — a **base-rate tautology** that any trivial `p_fair`-only sort (zero model, zero features) passes at `p < 0.001`, and in fact **beats `FBQ-464`'s `Mpruned` on 3 of 6 cells**.

## Evidence

### 1. `FBQ-464` (`Mpruned` on NBA `consensus_main`)
- `gates`: `EDGE=False`, `DEPLOYABLE_FIX=True`, `brier_ll_f1f2=False`, `brier_ll_strict_same_decile=False`, `f3_taker_roi_pass=False`, `f3_maker_pass_15d=False`, `as_reduction_pass=False`.
- All **6 of 6** `deployable_hits` are `Mpruned | top5/top10/top20 | bust_reduction_vs_all`, computed at `fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.py:920` as `ys.mean() - y.mean()` (top-K hit rate minus ALL-row hit rate, where the full `consensus_main` panel has symmetric `mean_fair = 0.5000`).
- Every `Mpruned` `dBrier` and `dLogLoss` test fails BH on F1 (`q_gid = 0.103..0.688`) and F2 (`q_gid = 0.106..0.641`). On F3 real Kalshi asks, `Mpruned` loses money in every top decile (`top5 -2.87%`, `top10 -2.51%`, `top20 -2.08%`, `highband_top10 -3.08%`).
- Independent zero-model benchmark on `fs_parlay_legs.parquet` (`NBA`, `price_source='consensus_main'`, sorting solely by market `fair` with zero model):

| Fold | Slice | `FBQ-464 Mpruned` `bust_red_vs_all` | Trivial `p_fair`-only `bust_red_vs_all` | Trivial `mean(p_fair)` shift | Model excess over `p_fair` |
|---|---|---:|---:|---:|---:|
| F1 (2024-25) | top 5% | +17.62 pp | +16.15 pp | +14.15 pp (0.5000 -> 0.6415) | +1.47 pp |
| F1 (2024-25) | top 10% | +12.94 pp | **+13.04 pp** | +11.62 pp (0.5000 -> 0.6162) | **-0.10 pp** |
| F1 (2024-25) | top 20% | +9.72 pp | **+10.25 pp** | +8.93 pp (0.5000 -> 0.5893) | **-0.53 pp** |
| F2 (2025-26) | top 5% | +15.12 pp | +13.42 pp | +13.38 pp (0.5000 -> 0.6338) | +1.70 pp |
| F2 (2025-26) | top 10% | +12.76 pp | +12.31 pp | +11.22 pp (0.5000 -> 0.6122) | +0.45 pp |
| F2 (2025-26) | top 20% | +10.09 pp | **+10.27 pp** | +8.77 pp (0.5000 -> 0.5877) | **-0.18 pp** |

### 2. `FBQ-463` (`v2 | 65_79 | RIDGE_TOP20` on NBA `consensus_main`)
- `gates`: `EDGE=False`, `DEPLOYABLE_FIX=True`, **1 single hit**: `v2 | 65_79 | RIDGE_TOP20 | bust_reduction_vs_band` (`F1: +6.65 pp, n_a=446/2229, q_gid=0.0068`; `F2: +5.49 pp, n_a=414/2068, q_gid=0.0191`).
- On that exact cell: `dBrier` fails (`F1 +0.00285, q=0.370`; `F2 +0.00081, q=1.0`), `dLogLoss` fails (`F1 +0.00677, q=0.366`; `F2 +0.00137, q=1.0`), and F3 real Kalshi asks bleed `-2.99%` taker ROI (`n=811`, `hit_minus_ask = -0.37 pp, q=1.0`).
- Because `65_79` spans `0.65 <= ask < 0.80` (a 15-pp-wide price band), taking the top 20% highest-probability legs shifts `mean(p_fair)` up by `+3.4 to +3.8 pp` automatically. On `fs_parlay_legs.parquet` (`NBA`, `consensus_main`, `0.65 <= ask < 0.80`):
  - **F1 (`n=2,249`):** trivial `p_fair` top-20% (`k=450`) gets `+6.06 pp` (`mean_fair 0.6360 -> 0.6742`), and trivial raw `ask` top-20% gets **`+6.28 pp`** — within **`0.37 pp`** of `v2 RIDGE_TOP20`'s `+6.65 pp`.
  - **F2 (`n=2,113`):** trivial `p_fair` top-20% (`k=423`) gets `+3.30 pp` (`mean_fair 0.6345 -> 0.6686`), leaving only `+2.19 pp` excess on `n=414` (SE ~2.3 pp; consistent with `dBrier q=1.0`).

## Reproduction
```bash
python3 -c '
import numpy as np, pandas as pd
df = pd.read_parquet("research/freebuff_runs/fs_parlay_legs.parquet")
cm = df[(df["sport"]=="NBA") & (df["price_source"]=="consensus_main")]
for fold, s in [("F1","2024-25"), ("F2","2025-26")]:
    sub = cm[cm["season"]==s]
    y, p = sub["hit"].astype(float).values, sub["fair"].astype(float).values
    for pct in [5, 10, 20]:
        m = p >= np.quantile(p, 1 - pct/100)
        print(fold, f"top{pct}", f"bust_red={y[m].mean()-y.mean():+.4f}", f"fair_shift={p[m].mean()-p.mean():+.4f}")
    b = sub[(sub["ask"]>=0.65) & (sub["ask"]<0.80)]
    yb, pb = b["hit"].astype(float).values, b["fair"].astype(float).values
    idx = np.argsort(-pb)[:int(round(0.20*len(b)))]
    print(fold, "65_79_p_fair_top20", f"n={len(b)}", f"bust_red={yb[idx].mean()-yb.mean():+.4f}", f"fair_shift={pb[idx].mean()-pb.mean():+.4f}")
'
```

## Concrete test / fix
1. Downgrade both `FBQ-463` (remove `FBQ-463 FIX` from CoS/promotion queue) and `FBQ-464` from `DEPLOYABLE FIX` to `NO EDGE` in `MASTER_FINDINGS.md`.
2. Ban unconditioned `bust_reduction_vs_all` and `bust_reduction_vs_band` from qualifying as `DEPLOYABLE_FIX` in Freebuff templates/harnesses. Any top-K bust-reduction gate must test **`hit_rate(MODEL_TOP_K) - hit_rate(B1_FAIR_TOP_K)`** (equal-K comparison against the trivial `p_fair` ranker) OR **`(hit_rate - mean(p_fair))` excess over market calibration**, paired with clustered BH `q <= 0.05` on both folds.
