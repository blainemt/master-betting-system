# FBQ-720: Residual-over-market model families with rho-deweighted blending

**Verdict: NO EDGE**. The pre-registered promotion bar is not met.

## Design and guardrails

- Historical panel: `fs_parlay_legs.parquet`, YES-side only, real-vig `consensus_main`, `book_contract`, and `book_game_contract`; `translated_main_fair` was never loaded. F1 trains 2023-24 and tests 2024-25; F2 trains 2023-24..2024-25 and tests 2025-26. Nov 28-29 are excluded; zero gid overlap is asserted.
- Three residual-over-market-logit families: dropout/weight-decayed tabular ResNet MLP; shallow L2 HistGradientBoosting residual model with a monotonic market-logit constraint; L2 spline-logit correction. MLP epochs and GBDT boosting rounds use a chronological tail validation split; spline shrinkage is fixed L2.
- Blend weights are computed solely from temporal-validation pairwise error correlations: inverse (1 + sum absolute pairwise rho), normalized to sum to one. No test outcomes enter weights.
- Global multiplicity correction applies BH and Holm across registered family, candidate-variable, fold, and Brier/log-loss tests.
- F3 is zero-refit on Dec-2026 NCAAB team markets only, avoiding player DNP ambiguity. Quotes are real paired Kalshi yes/no bids/asks, both side spreads <= 5c, and ET slate date is derived from `game_start_utc` in America/New_York. Taker fees are exact ceil fees.
- Maker ROI was not claimed; no maker-priced outcome is presented.

## Coverage and historical limitation

- Historical eligible rows: 157,644; source counts: `{'book_contract': 50832, 'book_game_contract': 33666, 'consensus_main': 73146}`; seasons: `{'2023-24': 41192, '2024-25': 58542, '2025-26': 57910}`.
- Full F3 quote log: 68,645 tickers over 25 ET dates; 30,952 joined finalized tickers over 20 ET dates; results: 31,141 finalized binary rows; coverage gate (15+ joined ET dates, 23k+ joined tickers): **1**.
- Scored F3 team panel: 12,416 paired real-ask contracts over 17 ET dates.
- Historical Kalshi-mid series is unavailable locally; thus F1/F2 comparisons are vs B1_market_close only and cannot certify the requested historical dual baseline.

## Primary walk-forward results

Negative dBrier/dLogLoss favors the residual rho blend against the baseline. CIs are 2,000-replicate cluster bootstrap intervals shown separately for game and date.

| Fold | n | dBrier | gid 95% CI | date 95% CI | dLogLoss | baseline |
|---|---:|---:|---:|---:|---:|---|
| F1 | 58,542 | -0.000012 | [-0.00016545920624603378, 0.00014236261873730287] | [-0.00021199395431372098, 0.0001735150254020074] | 0.000007 | real-vig B1_market_close |
| F2 | 57,910 | -0.000231 | [-0.0003503267839370909, -0.00011241292502223793] | [-0.00034205371510607775, -0.00012090182332434269] | -0.000499 | real-vig B1_market_close |
| F3 | 12,416 | 0.000010 | [-9.518756636861743e-05, 0.00011653063091290425] | [-5.074885319533111e-05, 0.00010701584097192245] | 0.000040 | Kalshi mid |

Detailed individual-family/candidate metrics, rho matrices, and multiplicity-adjusted p-values are in the JSON artifact.

## F3 executable ask check

- Real-ask 1c-edge taker selection: n=0, 0 ET dates, post-fee ROI=n/a, game-cluster CI=None, date-cluster CI=None.
- ROI uses the selected yes or no ask and `ceil(0.07*p*(1-p)*100)/100`; no synthetic fair-as-ask rows enter.

## Creative candidate variables

Three pregame candidates were tested under each fixed WF fold: (real-vig ask-minus-fair) × absolute market logit, log game market breadth, and signed cubic market logit. Each was fitted as a one-variable, L2-regularized residual correction on the temporal training slice; all fold/metric p-values enter global BH and Holm. No candidate is promoted absent multiplicity-adjusted OOS improvement.

## Counterargument and decision

Strongest counterargument: models may merely relearn market calibration or exploit season-specific structure, while apparent model gains do not translate to executable edge. The fixed chronological folds, temporal-only rho estimation, both game/date clustered intervals, global multiplicity correction, real-vig close baseline, and real Kalshi ask/fee evaluation directly test this. The requested F1/F2 dual baseline cannot be verified because historical Kalshi mid data is absent.
**Decision: NO EDGE**. Promotion fails closed: historical dual-baseline availability=0; full F3 coverage=1; F3 ensemble BH q<=0.05=0; positive date-clustered post-fee ROI lower CI=0.

## Artifacts

- Reproducible script: `fbq720_fbq696_c1_residual_tabular_resnet_mlp_vs_monotonic_gbdt_corr_deweighted_ensemble.py`
- Metrics and audit: `fbq720_fbq696_c1_residual_tabular_resnet_mlp_vs_monotonic_gbdt_corr_deweighted_ensemble.json`
- Per-row OOS predictions: `fbq720_fbq696_c1_residual_tabular_resnet_mlp_vs_monotonic_gbdt_corr_deweighted_ensemble_preds.csv` (columns: p_model, p_market, outcome, date, gid)
- Verified five-line finding: `fbq720_fbq696_c1_residual_tabular_resnet_mlp_vs_monotonic_gbdt_corr_deweighted_ensemble_findings.md`
- `MASTER_FINDINGS.md` is git-tracked and was preserved under the no-modification guard.
