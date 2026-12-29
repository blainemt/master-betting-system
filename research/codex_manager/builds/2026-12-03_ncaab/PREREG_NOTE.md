# Frozen NCAAB paper forecast and one-look plan

Registered December 3, 2026 PT, before the Dec 4 games tip. Paper only. This is the only candidate built here, not a demonstrated best or market-beating variant. Forecasts were generated before this note, but before all Dec 4 tips and without using prices or Dec 4 outcomes. Historical comparisons informed the choice and are not this test.

## Candidate and fixed inputs

The candidate is the existing `research/cbb/model.py` opponent-adjusted offense/defense/tempo ridge engine, copied into `ratings_engine.py`, with its price-free calibration trained on 2023-24 through 2025-26. It includes 3.2 home points except at neutral sites, eight-game shrinkage toward a regressed previous-season prior, estimated pace and early/regular residual SDs. We deliberately supply no roster participation or snapshots: continuity defaults to the unknown prior. We add no unfitted travel or rest coefficient. This input custody differs from earlier v1/v2/travel evaluations and has not been independently validated.

The historical results snapshot is strictly before Nov 26 ET. No later result enters any forecast in this cohort. It is intentionally stale and does not learn from the forward window. Schedules may refresh; forecasts are timestamped when saved. Estimates contain no prices or current injury or confirmed lineup feed. Compare only in a later independent grading step. Normal score distributions use the engine's continuity correction, and integer-margin draws of zero are conditioned away. Means and SDs permit correct probability at an actual half-point line. Do not evaluate pushes as losses.

Fixed SHA-256:

- ratings_engine.py: `1e0ab8c9d9f053223ececd9aa051f10f83c4baa8e1fd6c4ce10fa2a17302e6fa`
- calibration.json: `9dbf9f88622313675dba2cab92a897291efeba7bf5185bd59d690f6db892729f`
- history_pre_2026-11-26.parquet: `e3bfb128edff43d4c1aa1862b1346cc1c2544b3816496d2f515b843bf1575c66`
- predict.py: `f0b177040fc0b6d943acfe4d6485c373d3002c975bf6e2028ac24f592e8630c3`
- predict_initial.py: `e16bd958866752ed0e89d14542c976d16732b6bb54782a0f94e524b0ed49b31b`

The first 21 Dec 4 forecasts were produced by `predict_initial.py`'s exact source, reading the same pre-Nov-26 filter from the historical table; the separate frozen snapshot reproduces their numbers. `predict.py` uses that snapshot thereafter. Its update adds source hashes without changing the ratings or probabilities. The first per-game forecast is immutable; skip duplicate `(model_id, game_id)` pairs. The script does not schedule itself or collect market quotes.

## Cohort and seal priority

Start Dec 4 PT, every forecast recorded strictly before its scheduled start. Continue daily for at least 14 distinct PT game dates and at least 200 distinct eligible settled games; one look only. Wait until **all** applicable seals, including r223, round 450 and Exp 166, have been lifted, and exclusion of any overlapping sealed or CLOSED cohort can be verified without opening still-sealed material. Never grade a shared sealed observation just because this prereg exists. If overlap cannot be proven absent, exclude it; if fewer than 200 eligible games remain, report insufficient data, no pass/fail, no extra look. The CLOSED Dec 1 shadow sample is excluded entirely. Do not inspect interim outcomes or performance. As-of feature capture preregs and other existing seals remain in force.

Use an independently maintained archived quote with an actual observation time strictly earlier than tip, a pre-tip forecast timestamp, valid bid/ask `0 < bid <= ask < 1`, documented settlement semantics, matching event and actual half-point strike, and terminal yes/no settlement. Exclude and count voids, pushes, bad mappings, unknown quote times and post-tip prices. For NO use actual NO ask or `1 - YES bid`; midpoint is the corresponding side's bid/ask midpoint. Use last eligible pre-tip quote and first forecast per game; retain quote timestamp/source, ticker, event, side and mapping evidence. If independent captures do not exist, the priced sample is zero. No assumption that a displayed quote had enough size for a fill.

Use one predeclared contract side per game per family: among eligible sides, take the side with largest model-minus-ask; resolve exact ties by ticker then YES before NO. Include this row regardless of edge in probability scores. Families are winner, full-game spread and full-game total. Blend is exactly 50% model and 50% side midpoint, without fitted weights. Report each family and pooled: rows, games, date range, model / ask / midpoint / blend log loss and Brier, and model calibration in [0.70,0.80) and [0.80,0.90), with n, mean p, hits and observed rate. This is a price-selected evaluation.

For paper-only entry require model probability at least 0.05 above side ask. One dollar contract payout if successful; cost is ask plus fee, where fee is `ceil(100 * 0.07 * ask * (1-ask)) / 100` dollars per contract. ROI is total net profit divided by total cost. Hypothetical fill ignores queue, size and slippage. Separately for the three families, test one-sided mean net profit > 0 using a centered Pacific-date cluster bootstrap, 10,000 replicates, seed 20261204, and p=(1 + number of null-centered replicates at least the observed mean)/10001. Apply Holm across all three family p-values, using p=1 for the adjustment for any unavailable test; no entries, fewer than 14 distinct entry dates, or a degenerate bootstrap means p unavailable in reporting. The bootstrap assumes exchangeability across dates. Report unadjusted and Holm-adjusted p, counts and ROI; no adaptive thresholds or tuning on this cohort.

A market-beating claim requires, in the same family, model log loss and Brier both lower than ask, positive fee-adjusted paper ROI, and Holm-adjusted one-sided p < 0.05, with sample gates and seal exclusions satisfied. Results remain exploratory and paper-only. Mixed, thin or unavailable results are inconclusive. The one look ends the cohort regardless of outcome.
