# Round 31844 — NCAAB joint score covariance

## Head-coach review

R31843 was right not to reopen the Dec 9 coefficient gate, the completed clock test, the reliability report, or the NHL sample. Its quant decision was too restrictive: the bad `k_legs` served-probability provenance blocks a paired market claim, but it did not block a separate equation test on closed seasons with explicitly identified sportsbook inputs. This round used that narrower route and keeps the result strictly model-only.

## Hypotheses considered

The five candidate drills and selection were frozen in [PREREG.md](PREREG.md): (1) NCAAB shared-score covariance in simultaneous implied-team-total overs; (2) NBA component points plus PRA under, excluded because R27863–R27865 closed the related sample/family; (3) NHL shared-pace score equation, already tested in R31839 and now covered by forward Skellam registrations; (4) as-of alt-line coefficients, still below prospective gates; and (5) the completed 70–90% player-line and NHL v3 work. The selected equation is a new NCAAB cross-market dependence family tied to backlog idea B-MAT-10.

## Test and result

The model used 2024 ESPN BET explicit closes to fit score-residual means, variances and covariance. It compared the product of independent home/away over probabilities with the bivariate-normal joint probability on the untouched-by-fit 2025 and 2026 seasons. The target is a synthetic event defined from the game total and spread, not a separately offered team-total contract. The sportsbook line source does not establish Kalshi pricing or execution.

There were **5,054 training games** and **6,999 held-out games**: 5,761 in season 2025 and 1,238 in season 2026. The fitted training residual correlation was **+0.3691**. On held-out games, the joint event hit **29.88%** of the time; the independent model forecast **27.87%** on average, while the covariance candidate forecast **33.86%**.

| Metric | Independent | Covariance candidate | Candidate − independent | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.20991 | 0.21109 | +0.00118 | [−0.00013, +0.00245] | 0.143 |
| Log loss | 0.61080 | 0.61343 | +0.00263 | [−0.00046, +0.00564] | 0.143 |

Lower is better. CIs are the preregistered percentile intervals; the p-values are Holm-adjusted across the two primary metrics. Neither comparison is significant, and both point estimates favor independence. The candidate overpredicted the joint rate by about four percentage points. Each held-out season separately showed the same directional loss increase, but those season cells are descriptive.

**Decision: no promotion.** This result rejects this fixed covariance candidate for further promotion on this exposed sample. It does not establish that all shared-score models fail, and the positive covariance estimate does not translate into an executable price edge.

## Execution and limits

The first committed scorer invocation computed the registered model in memory but failed while aggregating season summaries because it used pandas index labels as NumPy positions. It wrote no metrics or forecast file, and only the traceback was viewed. The [protocol addendum](PREREG.md) documented one technical retry with identical data, split, model and metrics; the corrected pass completed. Eight synthetic unit tests passed after the correction. No further scoring rerun occurred.

Source hashes remained unchanged during the successful scoring pass and are recorded in [metrics.json](metrics.json). Per-game outcomes and predictions are preserved in [predictions.csv.gz](predictions.csv.gz). The season 2027 current slate, live databases, placement code, protected processes, real-bet data and named sealed cohorts were not used. No Kalshi ask, executable size, fees, fills, ticket EV or ROI was available; no model or placement behavior changed.

The model-vs-market, paper ROI and 750x+ ticket counts are unavailable for this study. [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) records those limits and the model-only result.
