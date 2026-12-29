# FBQ-312: Conformal-Abstain + Residual-Logit Port to NBA (<45m) & NHL (<30m) Late Windows

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- **Timestamp:** 2026-12-23T15:09:07.694512+00:00
- **Bootstrap:** B=1000, date- and gid-clustered; multiplicity family size = 72 (full-family BH + Holm)
- **Data:** `odds_hist.db?mode=ro` (read-only), `fs_parlay_legs.parquet`, `fs_parlay_forward_legs.parquet`; folds F1/F2, zero gid overlap asserted, Nov 28-29 excluded.

## Gate verdict

- **EDGE cells:** 0
- **DEPLOYABLE FIX cells (paired full-universe improvement over all-window baseline):** 0

## Fold results by sport and window

| Cell | n_opp | n_traded | Taker ROI | Date CI95 | Gid CI95 | BH q date/gid | Hit | gap_crit c | Maker ROI |
|---|---:|---:|---:|---|---|---|---:|---:|---:|
| NBA/F1/baseline_all | 102092 | 17174 | -1.33% | [-0.0310, +0.0032] | [-0.0307, +0.0032] | 1/1 | 0.660 | 18.30 | +0.68% |
| NBA/F1/lt45m | 37476 | 4502 | +0.73% | [-0.0218, +0.0350] | [-0.0193, +0.0343] | 0.6279/0.6083 | 0.594 | 29.40 | +1.25% |
| NBA/F1/mid_45m_4h | 188 | 20 | -0.56% | [-0.0733, +0.1077] | [-0.0733, +0.1077] | 0.8952/0.8952 | 0.600 | 8.90 | -7.09% |
| NBA/F1/gt4h | 1308 | 333 | +9.32% | [-0.0348, +0.2207] | [-0.0238, +0.2248] | 0.1875/0.1798 | 0.607 | 15.30 | +9.21% |
| NBA/F2/baseline_all | 99295 | 9746 | +1.35% | [-0.0134, +0.0399] | [-0.0084, +0.0377] | 0.3686/0.304 | 0.686 | 20.90 | +2.49% |
| NBA/F2/lt45m | 42594 | 6486 | +1.49% | [-0.0054, +0.0369] | [-0.0041, +0.0360] | 0.2278/0.1875 | 0.648 | 17.70 | +2.50% |
| NBA/F2/mid_45m_4h | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |
| NBA/F2/gt4h | 2678 | 834 | +11.38% | [+0.0569, +0.1764] | [+0.0599, +0.1670] | 0.02398/0.01798 | 0.670 | 12.90 | +10.91% |
| NHL/F1/baseline_all | 3379 | 149 | -4.17% | [-0.1403, +0.0499] | [-0.1430, +0.0598] | 0.8952/0.8952 | 0.691 | 25.60 | -3.77% |
| NHL/F1/lt45m | 3342 | 149 | -4.13% | [-0.1412, +0.0584] | [-0.1405, +0.0471] | 0.8952/0.9002 | 0.691 | 25.90 | -3.11% |
| NHL/F1/nhl_lt30m | 3342 | 149 | -4.13% | [-0.1398, +0.0478] | [-0.1417, +0.0612] | 0.8952/0.8952 | 0.691 | 25.90 | -3.11% |
| NHL/F1/mid_45m_4h | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |
| NHL/F1/gt4h | 392 | 0 | NA | NA | NA | NA/NA | NA | 2.10 | NA |
| NHL/F2/baseline_all | 3479 | 298 | +0.02% | [-0.0708, +0.0849] | [-0.0790, +0.0705] | 0.7574/0.7574 | 0.611 | 3.90 | +2.10% |
| NHL/F2/lt45m | 3427 | 292 | -0.22% | [-0.0752, +0.0715] | [-0.0827, +0.0690] | 0.7574/0.7739 | 0.610 | 10.30 | +3.80% |
| NHL/F2/nhl_lt30m | 3427 | 292 | -0.22% | [-0.0780, +0.0788] | [-0.0790, +0.0748] | 0.7574/0.7574 | 0.610 | 10.30 | +3.80% |
| NHL/F2/mid_45m_4h | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |
| NHL/F2/gt4h | 673 | 65 | +3.91% | [-0.1576, +0.2109] | [-0.1672, +0.2367] | 0.6474/0.6474 | 0.600 | 7.50 | +1.34% |

## Paired comparisons vs all-window baseline (full test universe)

| Cell | dROI F1 | Date CI95 | Gid CI95 | BH q date/gid | dROI F2 | Date CI95 | Gid CI95 | BH q date/gid |
|---|---:|---|---|---|---:|---|---|---|
| NBA/lt45m | +2.05% | [-0.0010, +0.0420] | [-0.0031, +0.0434] | 0.1798/0.1798 | +0.14% | [-0.0200, +0.0221] | [-0.0198, +0.0224] | 0.7574/0.7574 |
| NHL/nhl_lt30m | +0.05% | [-0.0001, +0.0011] | [-0.0001, +0.0010] | 0.1798/0.1798 | -0.25% | [-0.0200, +0.0164] | [-0.0202, +0.0162] | 0.8007/0.8007 |

## F3 Dec-2026 zero-refit real-ask sanity (all-window common features)

- **NBA:** n=7230, traded=5032, ROI=-3.10%, CI_date=[-0.0483, -0.0094], CI_gid=[-0.0430, -0.0190], Brier=0.15124689221025617, hit=0.8618839427662957, gap_crit=18.1c
- **NHL:** n=441, traded=394, ROI=-1.77%, CI_date=[-0.0572, +0.0206], CI_gid=[-0.0718, +0.0357], Brier=0.1490491057529834, hit=0.8604060913705583, gap_crit=Nonec

## Model diagnostics

- **NBA|F1:** fit=55472 cal=19942 conf=20576 lgbm={'lam': 200.0, 'rounds': 123, 'val_loss': 0.6301182959369812} cat={'lam': 200.0, 'rounds': 67, 'val_loss': 0.6300960877691171} pooled_se=0.00500
- **NBA|F2:** fit=60000 cal=20000 conf=25000 lgbm={'lam': 10.0, 'rounds': 162, 'val_loss': 0.632419396672146} cat={'lam': 200.0, 'rounds': 166, 'val_loss': 0.632348424704269} pooled_se=0.00500
- **NHL|F1:** fit=2163 cal=742 conf=826 lgbm={'lam': 10.0, 'rounds': 37, 'val_loss': 0.6715958275944387} cat={'lam': 200.0, 'rounds': 30, 'val_loss': 0.6720417223198364} pooled_se=0.01732
- **NHL|F2:** fit=4296 cal=1341 conf=1473 lgbm={'lam': 10.0, 'rounds': 238, 'val_loss': 0.68330739803656} cat={'lam': 50.0, 'rounds': 147, 'val_loss': 0.6830389201133413} pooled_se=0.01295

## Frozen evaluator / blind recompute

```json
{
  "ran": true,
  "headline_cell": "NBA|F2",
  "frozen_eval": {
    "n": 6486,
    "hit_rate": 0.6478569226025285,
    "brier": 0.22274331124506955,
    "roi_post_fee": 0.012543901343207315,
    "logged_to": "/workspace/master-betting/research/freebuff_runs/experiment_log.jsonl"
  },
  "blind_recompute": {
    "result": "PROMOTE_OK",
    "n_recomputed": 6486,
    "split_status": "CLEAN",
    "comparisons": [
      {
        "metric": "n",
        "claimed": 6486.0,
        "recomputed": 6486,
        "status": "MATCH",
        "diff": 0.0
      },
      {
        "metric": "hit_rate",
        "claimed": 0.6478569226025285,
        "recomputed": 0.6478569226025285,
        "status": "MATCH",
        "diff": 0.0
      },
      {
        "metric": "brier",
        "claimed": 0.22274331124506955,
        "recomputed": 0.22274331124506955,
        "status": "MATCH",
        "diff": 0.0
      },
      {
        "metric": "roi_post_fee",
        "claimed": 0.014928038225150939,
        "recomputed": 0.012543901343207315,
        "status": "MATCH",
        "diff": -0.0023841368819436243
      },
      {
        "metric": "n",
        "claimed": 6486.0,
        "recomputed": 6486,
        "status": "MATCH",
        "diff": 0.0
      }
    ]
  }
}
```

## Limitations

- Historical entry asks are consensus no-vig snapshot probabilities plus recorded Kalshi ask-over-fair markup, not executable Kalshi order-book asks.
- NBA 2023-24 has no >4h odds_hist snapshots and 2025-26 has no 45m-4h snapshots; NHL has no 45m-4h snapshots at all. Cell coverage is reported explicitly.
- Costs use exact Kalshi taker fee and maker stress; no liquidity/depth haircut is applied.
- Forward F3 has no call for time-to-tip snapshots, so F3 is an all-window zero-refit common-feature sanity check only.
- BH and Holm are applied across the full family of all tested p-values, not subset-only.
