# Edge R10 results — 2026-10-31

ROI FDR survivors: R10-05. GO: none. No live promotion; all R10 flags OFF.

Six scheduled Eastern clock/weekday residual models, preregistered in c94a12c before features/fits/tests. No menu or cross-stat inputs. Each adds four fixed cyclic features to market-logit offset + intercept/strike calibration. Fit only season-start2023/2024, completed2025 chronological OOS (July boundary), no holdout updates. Previously exposed history is not blind confirmation. This is one context mechanism across six markets, not six independent discoveries. Clock is not venue-local body clock; no causal fatigue/broadcast claim.

Certified regular games, unambiguous played joins, original pre-outcome modal half-strikes, >=2 actual sportsbook quotes >=5min prestart, agreement on scheduled start. Price is lower observed median actual decimal independently per side; p0 median paired multiplicative no-vig. Fixed ridge20 and train-only scaling; maximum candidate EV side, EV>=3% and gap>=3pp. Missing/conflicting inputs abstain.

Exactly24 endpoints, ONE BH q=.10;9999 PCG64 whole-game draws retain all within-game contracts, ratio sampled sums/counts. Fixed preregistered seeds, centered one-sided p and marginal95% percentile CIs. Empty/<30games/constant p=1. Fixed-fit inference omits training uncertainty.

| ID | Market | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | C p/q | Incremental LL / q |
|---|---|---|---|---|---|---|---|---|
| R10-01 | basketball_nba player_points | 12584/852 | 6251/426 | 179/86 | 90–89 | -0.053644 [-0.183367, +0.082284] | 0.7891/1.0000 | -0.000429 / 1.0000 |
| R10-02 | basketball_nba player_rebounds | 12547/850 | 5993/425 | 46/11 | 25–21 | +0.062938 [-0.203796, +0.429409] | 1.0000/1.0000 | -0.000114 / 1.0000 |
| R10-03 | basketball_nba player_assists | 10185/850 | 4913/424 | 32/7 | 17–15 | +0.063835 [-0.329387, +0.544861] | 1.0000/1.0000 | -0.000245 / 1.0000 |
| R10-04 | basketball_nba player_threes | 11354/851 | 5175/425 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | -0.000412 / 1.0000 |
| R10-05 | icehockey_nhl player_points | 3075/200 | 1483/92 | 66/47 | 52–14 | +0.205462 [+0.047788, +0.356335] | 0.0032/0.0768 | -0.000482 / 1.0000 |
| R10-06 | icehockey_nhl player_shots_on_goal | 2823/201 | 1343/92 | 52/17 | 25–27 | -0.025208 [-0.272422, +0.254563] | 1.0000/1.0000 | +0.000517 / 0.9737 |

A=LL(p0)−LL(candidate); B=LL(base)−LL(candidate); C=selected ROI; D=Brier(base)−Brier(candidate). Positive favors candidate.

| ID | Endpoint | N/g | Effect [95% CI] | p/q | State |
|---|---|---|---|---|---|
| R10-01 | A | 6251/426 | -0.000684 [-0.001816, +0.000461] | 0.8855/1.0000 | measured |
| R10-01 | B | 6251/426 | -0.000429 [-0.001023, +0.000152] | 0.9206/1.0000 | measured |
| R10-01 | C | 179/86 | -0.053644 [-0.183367, +0.082284] | 0.7891/1.0000 | measured |
| R10-01 | D | 6251/426 | -0.000212 [-0.000518, +0.000082] | 0.9155/1.0000 | measured |
| R10-02 | A | 5993/425 | +0.000350 [-0.000808, +0.001551] | 0.2840/0.9737 | measured |
| R10-02 | B | 5993/425 | -0.000114 [-0.000591, +0.000357] | 0.6781/1.0000 | measured |
| R10-02 | C | 46/11 | +0.062938 [-0.203796, +0.429409] | 1.0000/1.0000 | underpowered |
| R10-02 | D | 5993/425 | -0.000056 [-0.000294, +0.000178] | 0.6810/1.0000 | measured |
| R10-03 | A | 4913/424 | +0.000184 [-0.000787, +0.001198] | 0.3632/1.0000 | measured |
| R10-03 | B | 4913/424 | -0.000245 [-0.000872, +0.000357] | 0.7812/1.0000 | measured |
| R10-03 | C | 32/7 | +0.063835 [-0.329387, +0.544861] | 1.0000/1.0000 | underpowered |
| R10-03 | D | 4913/424 | -0.000117 [-0.000419, +0.000177] | 0.7860/1.0000 | measured |
| R10-04 | A | 5175/425 | +0.000728 [-0.000390, +0.001834] | 0.0986/0.7230 | measured |
| R10-04 | B | 5175/425 | -0.000412 [-0.000893, +0.000074] | 0.9515/1.0000 | measured |
| R10-04 | C | 0/0 | NA [NA, NA] | 1.0000/1.0000 | empty |
| R10-04 | D | 5175/425 | -0.000200 [-0.000434, +0.000027] | 0.9530/1.0000 | measured |
| R10-05 | A | 1483/92 | +0.003115 [+0.000464, +0.005683] | 0.0090/0.1080 | measured |
| R10-05 | B | 1483/92 | -0.000482 [-0.001147, +0.000192] | 0.9233/1.0000 | measured |
| R10-05 | C | 66/47 | +0.205462 [+0.047788, +0.356335] | 0.0032/0.0768 | measured |
| R10-05 | D | 1483/92 | -0.000222 [-0.000539, +0.000097] | 0.9166/1.0000 | measured |
| R10-06 | A | 1343/92 | +0.001720 [-0.001108, +0.004620] | 0.1205/0.7230 | measured |
| R10-06 | B | 1343/92 | +0.000517 [-0.001206, +0.002256] | 0.2734/0.9737 | measured |
| R10-06 | C | 52/17 | -0.025208 [-0.272422, +0.254563] | 1.0000/1.0000 | underpowered |
| R10-06 | D | 1343/92 | +0.000247 [-0.000619, +0.001121] | 0.2805/0.9737 | measured |

NHL selected overlap with R7: {"r10_selected": 66, "r7_selected": 66, "intersection": 66, "r10_only": 0, "r7_only": 0}. This is exposed historical evidence, not forward replication. Incremental forecast loss fails; clock context has not established an improvement over calibration.

GO requires >=200 selected bets/100 selected games plus all four endpoints q<=.10 and lower95%CIs>0. No candidate passes. Current-live paired archived forecasts are unavailable on this historical cohort; fitted strike calibration is not the live incumbent. No measured entry-to-close CLV exists from this single archived closing proxy. No promotion.

Frozen R5/R7/R8 forward family: unmodified r5_paper.py grade returns WAITING_FUTURE_CAPTURES, 0 ledger entries, 0 settled bets/0 selected games, 0 new grades, 0 units profit, ROI undefined. Three completed NHL games dated Oct30 are cached (2026020214–216); no Oct31 completed boxes were present at review. These outcomes cannot backfill an empty pregame ledger. Frozen coefficients/policy unchanged; first formal review needs200 settled bets/100games. No scheduler invokes capture; future pregame operator capture is required. No interim inferential review.

Review: current pick scorecard ROI CI spans zero; current live cal_blend refit is distinct from these historical calibration models. Outside models sam/sasser have0 forward captures and NO_GO. news_lag has no qualifying frozen picks; early-spread paper lacks real payout/independent-close receipts. Matchup FINAL_REPORT promotes nothing; gap register identifies source/incumbent provenance and calibration/selector certification gaps. No other paper GO certified.

Engineering audit: initial receipt exporter used a separate modal lookup rather than the scoring quotes; independent validation caught this. Export now retains exact original modal scoring quotes; same frozen hypotheses, fit settings, split, seeds and policy rerun without tuning. Initial unvalidated output was superseded. validation.json independently checks all saved cyclic features, timestamp eligibility, observed median payouts, frozen forecasts, selections, profits, all24 bootstrap endpoints and BH. Source hashes, exclusions, train/test bounds, fit coefficients/scales and scores are in results_r10.json; compressed quote/prediction receipts under the run directory.

Zero network/Odds API calls/spend; no balance check necessary without a call. Shared SQLite read-only; no frozen pick lists, real bets, Kalshi placement, live flags or scheduled outputs modified. Raw cache vintage is uncertified, outcomes only. Reproduce r10_run.py, r10_validate.py, r10_report.py with OPENBLAS_NUM_THREADS=1. Requested results_r9.json is saved in the R10 run subdirectory to preserve original R9 evidence. See requested run STATUS.md for full pytest and local commit outcome.
