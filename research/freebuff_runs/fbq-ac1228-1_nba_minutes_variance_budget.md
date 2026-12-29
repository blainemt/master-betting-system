# FBQ-AC1228-1 — NBA Minutes-Variance Budget

**Verdict: NO EDGE certified; exact ticket-level variance-budget effect remains unestimated.** Existing walk-forward and real-ask evidence does not justify a per-ticket minutes-variance cap. The available studies test related minutes-fragility and mixture ideas, but none replays identical real-ask tickets with and without a frozen summed-variance budget. Reporting a hit-rate lift or fee-adjusted ROI for that counterfactual would therefore be unsupported.

## Decision summary

- **No variance-budget promotion.** No new ticket hit-rate, ROI, or `EDGE=True` claim is made.
- The strongest relevant evidence is not directionally stable: high-vs-low minutes fragility changed sign across full-season folds, and neither the fragility family nor the explicit minutes-mixture family cleared its registered walk-forward/multiplicity gates.
- Real-ask F3 results show one promising but narrow 80–89¢ minutes-floor slice; the broader band loses after fees, while adding a stricter recent-minutes floor sharply reduces sample size. This does not isolate summed minutes variance or establish that a ticket budget helps.
- The exact requested replay could not be completed from the eligible local inputs: `fs_nba_base.parquet` and `fs_parlay_forward_legs.parquet` are absent from their expected `research/freebuff_runs/` locations, and the `research/model_continuous/quote_time_log/log/` parquet files are not present. Existing reports summarize prior runs, but do not expose the per-leg, pre-quote feature panel needed for a new matched-ticket counterfactual.

## Evidence reused (not a fresh rerun)

### Full-season causal fragility evidence — FBQ-321

FBQ-321 used three historical seasons (2023–24 through 2025–26), with F1 training on 2023–24 and testing on 2024–25, and F2 training on 2023–24/2024–25 and testing on 2025–26. Its per-player rolling minutes mean and SD were shifted by one game; the fragility index used train-fold standardization of minutes mean, minutes SD, and prior blowout-minute drop. It evaluated 1,222 underdog bundle games. This is the closest existing full-season ticket-like fragility test, but its historical ATS and ML leg prices were proxies, not executable Kalshi asks.

The high-minus-low fragility result was unstable by fold and bundle:

| Bundle / spread stratum | F1 high-frag taker ROI | F1 low-frag | F2 high-frag | F2 low-frag | High-minus-low pattern |
|---|---:|---:|---:|---:|---|
| K2 ATS, moderate | −19.5% | +15.2% | −9.6% | −24.1% | Sign reverses by fold |
| K2 ML, moderate | −34.8% | +0.6% | −21.7% | −3.3% | Both folds favor lower fragility; no corrected significance |
| K3, moderate | −7.8% | +55.5% | +34.1% | −29.8% | Direction reverses by fold |

Across the registered fragility family, **240 tests produced zero BH q≤0.05 and zero Holm p≤0.05**. The report's verdict was NO EDGE. These bundle prices used a historical sportsbook proxy and an observed RFQ haircut; they cannot be treated as real Kalshi taker ROI. FBQ-321's separate F3 prop-pair proxy covered 52 games on 13 dates, below the required 15-date coverage threshold, and is excluded from real-ask conclusions.

### Real-ask minutes-floor localization — FBQ-493

FBQ-493 reports 26,842 NBA real-Kalshi legs over 16 ET slate dates (Dec. 3–23, 2026); the reported global quote/results panel had 30,434 settled binary tickers across 21 dates. It used real Kalshi asks for F3, exact taker fees, and ET slate dates. Historical F1/F2 used real-vig `consensus_main` against B1 market-close; no `translated_main_fair` rows were used. Its complete family contained 871 tests; no Holm test passed. The reported coverage is reused as a coverage audit only, not as a fresh join for this study.

| F3 NBA price cell | n | ET dates | Hit rate | Mean ask | Fee-adjusted taker ROI | Interpretation |
|---|---:|---:|---:|---:|---:|---|
| 80–89¢, all sides | 4,810 | 16 | 83.85% | 84.84¢ | −2.62% | Broad band loses after fees |
| 80–89¢, YES all | 1,820 | 16 | 84.40% | 84.69¢ | −1.82% | No aggregate YES edge |
| 80–89¢, YES F_no_bust20 | 101 | 16 | 95.05% | 86.44¢ | +8.62% | Narrow promising slice; not a variance-budget test |
| 80–89¢, YES F_no_bust20 and min last-10 minutes ≥28 | 13 | 8 | 92.31% | 87.38¢ | +4.44% | Sparse; both clustered CIs span zero |
| 90–99¢, all sides | 3,514 | 16 | 92.77% | 94.17¢ | −2.52% | High hit rate does not offset price and fees |

The 80–89¢ YES F_no_bust20 arm's reported ROI passed the study's BH screen, but the strict historical promotion gate failed: no qualifying historical 80–89¢ YES rows existed in F1/F2 `consensus_main`, the feature model did not beat B1 in both folds, and the tested candidate was not a summed minutes-variance cap. Adding the strict minutes-floor condition reduced the arm from 101 to 13 legs and from 16 to 8 dates; it did not provide a stable estimate. These numbers must not be reinterpreted as evidence that a ticket-level budget improves hit rate.

### Count / mixture model evidence — FBQ-291 and FBQ-770

- FBQ-291 tested empirical-Bayes NB2/ZINB and a lagged minutes-shock mixture over full historical folds. For NBA, the shock AUC was approximately 0.69 in each of F1/F2, but the shock-hurdle model did not improve on the count baselines; its apparent high-tail ROI was attributed to the market-price proxy rather than to the shock term. This is mechanistic evidence only, not real-ask ROI.
- FBQ-770 tested a two-component minutes mixture with historical F1/F2 and a real-ask F3 check. The NBA mixture failed to beat the market and parent smooth baselines in all six primary cells; its registered family had 352 tests with zero BH or Holm passes. The F3 taker real-ask ROI gate also failed. This provides no support for converting projected minutes uncertainty into a deployable ticket cap.
- A task-specific LightGBM/XGBoost/CatBoost comparison was **not run**: the exact eligible feature/quote panel was unavailable. The related studies above do not substitute for that required comparison.

## Guardrails and coverage status

- **Prices:** No ROI claim uses `translated_main_fair` or another synthetic zero-vig ask. Historical evidence is identified as real-vig consensus or as a non-executable proxy; F3 figures above are the previously reported real Kalshi asks.
- **F3 dates:** Existing reports cite multi-date quote-time/results coverage above 15 dates and 23k legs. The full source quote-time parquet set is not available at the expected location for a fresh ET-date join and variance-feature replay. The 13-date FBQ-321 prop-pair proxy is not used to satisfy the gate.
- **Holdout:** No Dec. 27, 2026 or later results were opened. The quoted F3 cell summaries stop at Dec. 23.
- **Dual baseline:** Prior F1/F2 minute-risk evidence does not provide a fresh comparison of this cap against both B1 and a matched Kalshi-mid baseline. The dual-baseline requirement is therefore not met for this hypothesis.
- **Maker:** No maker-priced ROI/EDGE claim is made. The maker adverse-selection simulator is not used to support any conclusion.
- **Methods/uncertainty:** No new model fit, bootstrap, ticket replay, or BH family was run; therefore this report gives no new clustered CI or significance claim. It relies on the cited prior registered tests and labels their scope.

## Exact reason it did not clear the bar

There is **no demonstrated incremental, season-stable lift from lagged minutes fragility or a minutes-shock mixture over market/count baselines**, and the existing full-season fragility contrasts reverse direction across folds. The one positive real-ask signal belongs to a narrow F3 F_no_bust20 leg slice, not to summed minutes variance; the stricter minutes-floor intersection has only 13 legs on 8 dates, and the broader 80–89¢ and 90–99¢ bands lose after fees. Without a per-ticket replay on the same quoted leg sets, the change in ticket hit rate under a variance cap is unknown. That missing counterfactual—not a positive ticket-level result—is the precise blocker to claiming the budget raises hit rate.

## Next branch most likely to resolve it

Build an ET-keyed, timestamped player-game panel that joins each real Kalshi quote to strictly pre-quote minutes features: prior-10 minutes mean/SD and floor, prior blowout pull rate, foul-rate history, role/rotation tightness, and only injury/availability snapshots published before the quote. Train a calibrated count/Bayesian minutes distribution and a gradient-boosted minutes-shock classifier in full-season F1/F2 folds; compare incremental score against both real-vig B1 and Kalshi mid. Then freeze candidate thresholds on training seasons and replay **the identical eligible real-ask tickets** under (a) no cap and (b) several predeclared summed-exposure caps, replacing removed legs only with same-date, same-rung, price-matched eligible legs. Report hit rate and exact fee-adjusted ROI by ticket rung and price band, date/game-clustered 95% intervals, and BH-adjusted tests. Require the complete multi-date Dec-2026 quote/results panel before any F3 claim. The first targeted interaction should be `minutes SD × pregame blowout probability × player role`, with foul-trouble risk separated rather than folded into a single opaque score.

**Bottom line:** Do not adopt a per-ticket minutes-variance budget from current evidence. It is an untested ticket-level counterfactual, while the related leg-level risk screens and minutes-mixture families have not shown a replicated, dual-baseline edge.
