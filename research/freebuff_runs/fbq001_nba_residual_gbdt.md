# FBQ-001: NBA residual-vs-market GBDT ensemble

**Verdict: NO EDGE. Confidence: moderate that these tested residual/offset models do not provide a repeatable, fee-positive OOS edge; this is not proof that no future feature set can.** No cell beat both the closing market and the always-under reference after fees and multiplicity correction.

## Strongest counterarguments first

1. **The always-under lean did beat the no-vig close in both held-out seasons:** +1.53 percentage points in 2024-25 and +1.62pp in 2025-26. However, at the derived consensus under price and the requested fee formula, ROI was **-6.52%** (2024-25, game-clustered 95% CI [-7.64%, -5.38%]) and **-6.35%** (2025-26, [-7.60%, -5.05%]). The observed hit-rate lean was not enough to pay the price and fee.
2. The largest raw model-selected ROI was a 2025-26 **3PT-over / XGBoost logit-offset** cell at tau=0.02: n=110, ROI **+14.35%**, date-clustered 95% CI **[-0.65%, +31.69%]**. Its ROI BH q was 1.00 (Holm p=1.00). The model beat always-under on these same props by +0.258 fee-adjusted dollars per contract (date CI [+0.095, +0.444]), but this contrast had BH q=0.637 / Holm p=0.870; its full-cell delta Brier was -0.000661 (game CI [-0.001321, +0.000013], BH q=0.248). This is an interesting, small, non-replicated slice, not corrected evidence.

## Data and leakage controls

- Matched `fs_nba_base.parquet` to `sharp_legs.parquet` one-to-one on `(event_id, player, market, line)`: **73,943 rows**, no unmatched historical rows or duplicate keys; 2023-24: 24,712, 2024-25: 25,256, 2025-26: 23,975.
- Markets: PTS, REB, AST, and 3PT. The binary target is the main-line over result; under outcomes/probabilities are exact complements. Models are fit separately by market.
- The no-vig closing consensus (`nv_over`) is used as the residual anchor or fixed logit offset, never as an ordinary tree feature. Cross-book price dispersion (`nv_std`), cross-book book count, and line dispersion are included as pregame features.
- The 62-feature table includes the current line, distance to player rolling mean/median, 5/10/20-game means and medians, prior outcomes over the current line, prior minutes mean/minimum/standard deviation, prior minutes-stability fields, rest/B2B, home/away, opponent pace and defensive proxies, and team context. Rolling player outcomes and minutes are constructed from strictly earlier player-games; current-game outcomes are excluded. Missing values are imputed from each training partition only.
- No SQLite file was opened. Nov 28-29, 2026 outcomes were excluded; neither historical fitting fold includes 2026 dates.
- `po`/`pu` from the matched derived table are used as consensus implied-price ask proxies. Per-contract net is exactly `hit - ask - 0.07*ask*(1-ask)`; reported ROI divides summed net by summed ask-plus-fee. This is a derived consensus-price evaluation, not a reconstruction of an executable Kalshi fill.

## Walk-forward design

| Fold | Train | Held-out test |
|---|---|---|
| 1 | 2023-24 | 2024-25 |
| 2 | 2023-24 + 2024-25 | 2025-26 |

Hyperparameters were selected using only chronological inner validation: the last 20% of dates in 2023-24 for Fold 1, and 2023-24 fit / 2024-25 validation for Fold 2. Selected settings were refit on the full prior-season training set. Models: XGBoost residual regression (`y - p_market`), XGBoost binary with `base_margin=logit(p_market)`, LightGBM residual regression, LightGBM binary with fixed `init_score=logit(p_market)`, and regularized logistic with the same fixed offset. XGBoost and LightGBM used two small, predeclared candidate grids, selected by inner-validation Brier score. **CatBoost was not run because it is not installed; no package installation was attempted.**

The requested probability bands (0.50-0.70, 0.70-0.85, 0.85-0.98) are defined on the side-specific market probability. Bet-selection thresholds were fixed at tau ∈ {0.02, 0.03, 0.05}; a leg is selected only when `p_model_side - p_market_side >= tau`. No threshold was chosen from test results.

## Probability results

The table gives row-weighted all-market summaries of `model loss - market loss` on over outcomes; negative is better. The full-band under loss is identical because both probability and outcome are complemented. These are descriptive pooled summaries across the four markets; confidence and multiplicity tests are computed for each market × side × probability-band × fold cell.

| Test season | Model | Δ Brier vs close | Δ log-loss vs close |
|---|---|---:|---:|
| 2024-25 | XGBoost residual | +0.000514 | +0.001095 |
| 2024-25 | XGBoost offset | +0.000207 | +0.000414 |
| 2024-25 | LightGBM residual | +0.000757 | +0.001603 |
| 2024-25 | LightGBM offset | +0.000631 | +0.001310 |
| 2024-25 | Logistic offset | +0.001249 | +0.002588 |
| 2025-26 | XGBoost residual | -0.000225 | -0.000464 |
| 2025-26 | XGBoost offset | -0.000198 | -0.000408 |
| 2025-26 | LightGBM residual | -0.000067 | -0.000141 |
| 2025-26 | LightGBM offset | +0.000021 | +0.000032 |
| 2025-26 | Logistic offset | +0.000736 | +0.001522 |

None of the negative deltas survived BH or Holm correction. Six market/side/band loss cells had game-clustered Brier intervals below zero and five had log-loss intervals below zero before correction, but all corrected improvement q-values were ≥0.05. Corrected significant cells were instead logistic-offset **worsenings**: PTS over in the 2024-25 0.50-0.70 band, and PTS over/under in the 2025-26 full band. (The over/under full-band losses are duplicate information because predictions are complementary.)

## Fee-adjusted selection results and always-under reference

| Test season | Always-under hit | Under market probability | Edge vs close (game 95% CI) | Mean under ask | Fee-adjusted ROI (game 95% CI) |
|---|---:|---:|---:|---:|---:|
| 2024-25 | 52.26% | 50.74% | +1.53pp [+0.89, +2.15] | 54.21% | -6.52% [-7.64, -5.38] |
| 2025-26 | 52.29% | 50.67% | +1.62pp [+0.96, +2.26] | 54.13% | -6.35% [-7.60, -5.05] |

Across all model × threshold × market × side × probability-band selection cells with at least 50 legs:

- **Zero** had a positive game- or date-clustered 95% lower confidence bound for fee-adjusted ROI.
- **Zero** had positive ROI surviving BH or Holm correction.
- **Zero** model-vs-always-under fee-adjusted profit contrasts survived BH or Holm correction.

The always-under edge is directionally repeatable versus the vig-free close, consistent with the parent `sharp_line_signals.md` baseline. It is still a losing selection at the consensus implied quote plus the requested fee. The parent report's best-price ROI (-0.66% on 2025-26) uses a different, best-price, no-fee presentation and should not be conflated with this consensus-price fee calculation.

## Forward check, multiplicity, and limitations

- `threep_real_dec.parquet` is an alternate-threes ticket-leg file, and `fs_nba_forward.csv` is aggregated rather than row-level; neither provides a matched main-line closing no-vig market probability / training feature schema needed to score these models. No December 2026 forward prediction is claimed.
- 500-replicate cluster bootstrap CIs are reported by game and date. BH q-values and Holm adjusted p-values are computed separately for the predeclared loss-improvement, ROI-positive, and model-vs-under hypothesis families over the tested cells. The date-cluster p-values drive corrections; game-cluster intervals are reported alongside them.
- The historical period contains two test seasons, not a long sequence of independent seasons. Cross-book coverage changes across seasons; consensus quote prices are proxies and not actual exchange fills. CatBoost remains untested. The one attractive raw 3PT selection does not survive its confidence interval or multiplicity correction.

## Reproducibility and artifacts

- Script: `fbq001_nba_residual_gbdt.py`
- Full metrics and tuning metadata: `fbq001_nba_residual_gbdt.json`
- Cell-level CSV: `fbq001_nba_residual_gbdt_cells.csv`
- This study does not modify inputs, access live services, or make trades.
