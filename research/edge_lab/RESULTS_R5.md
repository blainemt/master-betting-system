# Edge R5 results — 2026-10-29

**No candidate clears the preregistered go rule.** NHL points has one median-price ROI endpoint surviving nine-test BH (q=0.0936), but only 67 bets/47 games and worse log loss than the simple market calibration. It is a small paper lead, not an approved model or betting policy. No live changes.

Preregistration committed **383a68f** before feature construction/fitting/outcome comparisons. Three hypotheses, exactly nine inferential endpoints; one global Benjamini–Hochberg family q=0.10, 9,999 whole-game bootstrap draws per endpoint, fixed PCG64 seeds. Positive gains mean better. All nine tests are measured; no unavailable p=1 placeholders in the final analysis. CIs are marginal 95% percentile intervals, not simultaneous.

Train: seasons starting 2023 and 2024 only. Test: completed 2025–26 season only. No October 2026 fitting, testing, threshold choice, or live-incumbent comparison. These historical seasons have been examined in prior studies: chronological OOS, not fresh blind confirmation.

| ID | New feature / target | Train n / games | Test n / games | Train dates | Test dates |
|---|---|---:|---:|---|---|
| R5-01 | Player identity residual / NBA points | 12,584 / 852 | 6,255 / 426 | 2023-10-24 → 2025-04-13 | 2025-10-21 → 2026-04-12 |
| R5-02 | Points/assist pricing / NBA assists | 9,462 / 849 | 4,535 / 422 | 2023-10-24 → 2025-04-13 | 2025-10-21 → 2026-04-10 |
| R5-03 | Shots/points pricing / NHL points | 2,564 / 200 | 1,247 / 92 | 2023-10-10 → 2025-04-17 | 2025-10-07 → 2026-04-16 |

A = candidate logloss gain over median-book no-vig; B = gain over the identical-cohort earlier-season nuisance calibration; C = frozen median-price betting-policy ROI. A/B include every eligible test contract; C includes only selected bets. Bet policy and all model penalties/features are unchanged from preregistration.

| ID | Endpoint | n | Games | Effect | 95% game-cluster CI | p | BH q |
|---|---|---:|---:|---:|---|---:|---:|
| R5-01 | A: logloss gain | 6,255 | 426 | -0.0016010 | [-0.0030793, -0.0000892] | 0.9839 | 0.9975 |
| R5-01 | B: logloss gain | 6,255 | 426 | -0.0013339 | [-0.0024248, -0.0002272] | 0.9922 | 0.9975 |
| R5-01 | C: ROI | 562 | 320 | -11.48% | [-19.59%, -3.48%] | 0.9975 | 0.9975 |
| R5-02 | A: logloss gain | 4,535 | 422 | +0.0003005 | [-0.0009584, +0.0015457] | 0.3207 | 0.7216 |
| R5-02 | B: logloss gain | 4,535 | 422 | -0.0000350 | [-0.0009494, +0.0008898] | 0.5257 | 0.9463 |
| R5-02 | C: ROI | 98 | 92 | +5.27% | [-13.86%, +25.03%] | 0.3048 | 0.7216 |
| R5-03 | A: logloss gain | 1,247 | 92 | +0.0027805 | [-0.0006548, +0.0060652] | 0.0499 | 0.2245 |
| R5-03 | B: logloss gain | 1,247 | 92 | -0.0016323 | [-0.0033514, +0.0000885] | 0.9696 | 0.9975 |
| R5-03 | C: ROI | 67 | 47 | +18.70% | [+1.70%, +34.62%] | 0.0104 | 0.0936 |

| ID | Median NV Brier / LL | Base Brier / LL | Candidate Brier / LL | Brier gain vs NV / base | Selected W–L |
|---|---:|---:|---:|---:|---|
| R5-01 | 0.2493772 / 0.6919009 | 0.2495109 / 0.6921681 | 0.2501722 / 0.6935019 | -0.0007950 / -0.0006613 | 266–296 |
| R5-02 | 0.2449827 / 0.6830799 | 0.2448163 / 0.6827444 | 0.2448303 / 0.6827794 | +0.0001523 / -0.0000140 | 53–45 |
| R5-03 | 0.2438409 / 0.6806866 | 0.2418364 / 0.6762739 | 0.2426024 / 0.6779061 | +0.0012386 / -0.0007659 | 52–15 |

R5-01 loses both forecast comparisons and 11.48% at selected median prices. R5-02 has no incremental forecast benefit over the nuisance base; its ROI interval spans large losses and gains. R5-03 improves raw-book point estimates but **loses to the nuisance base** (LL gain −0.0016323); the apparent raw-book benefit does not establish new information beyond known market/strike calibration. Its ROI endpoint alone clears FDR: +18.70% [1.70%, 34.62%], q=.0936. It fails ≥200 bets/≥100 games, and its forecast-base point gain is negative. Do not call this a go-qualified survivor. See R5_SURVIVOR.md for the statistical discovery and exact restrictions.

Prices and coverage:

- Original latest per-book target modal strikes were chosen before outcomes using odds_hist.eval.contracts. Target half-integer strikes avoid push-dependent entry. Price is the lower **observed** median decimal quote for the selected side, never an arithmetic payout or best book. Benchmark is median independently paired-book multiplicative no-vig. At least two books are required.
- R5-02/03 use at least two common books at exactly the same snapshot timestamp for both target and auxiliary. Auxiliary modal selection uses source quotes without auxiliary outcomes. Missing/ambiguous pairs abstain. No realized points, SOG, minutes, TOI, or injury features enter these price models.
- A first availability run found legacy boxes omitted season type. Existing cached ESPN scoreboard event metadata certifies NBA regular games; NHL uses official regular-game IDs (02) through the repository nhl_regular helper. Explicit nonregular/Cup-final games remain excluded. This repaired metadata coverage before any populated R5 outcome test; no model/threshold/protocol change.
- The shared NHL outcome reader crashes on cached envelopes lacking game id. A research-local adapter skips 25 such files and retains the same name/game/played-outcome rules. No production module was edited. Every excluded path is recorded in results_r5.json.

| ID | Excluded eligible-season target contracts (reasons) |
|---|---|
| R5-01 | fewer_than_two_target_books: 811; not_certified_regular: 137 |
| R5-02 | fewer_than_two_synchronized_common_books: 989; fewer_than_two_target_books: 3,433; missing_or_ambiguous_auxiliary_modal: 112; not_certified_regular: 128 |
| R5-03 | fewer_than_two_synchronized_common_books: 168; fewer_than_two_target_books: 134; missing_or_ambiguous_auxiliary_modal: 579 |

Join/source coverage, fitted coefficients including all player effects, training bounds, original-box and regular-schedule SHA256 hashes, and all nine p/q values are retained in results_r5.json. r5_predictions.csv retains each test row, p0/base/candidate, real price/book/timestamp on both sides, selections and returns. Independent audit verified **24,074 offered prices across 12,037 test rows**, protocol-commit/hash, source hash, quote timing, exact selection/return arithmetic, losses, family correction, synthetic unseen-player behavior and clustered-resampling invariants.

Paper-angle review:

- The saved gap-scan numeric screen says GO for [5,10): 497 settled /253 hits, hit 50.91% [46.52%,55.28%] vs mean proxy break-even 45.54%; mean reference-vs-entry CLV +5.98pp, CLV-win CI [96.90%,99.19%]. These are existing monitoring statistics, not R5 tests or median-book ROI evidence; no new p/q is assigned.
- The full preregistered rule also requires no integrity faults. gap_scan.review checks numeric thresholds but does not check that condition. Current [5,10) frozen cohort has 406 adjusted-Dabble-payout-unknown rows and no saved sharp-close snapshot receipts. gap_scan.close_details retains generic close_at while replacing the fair probability, so that field cannot certify sharp-reference quote time. Existing gap_angle_audit explicitly calls DFS profits hypothetical and CLV a cross-reference level, not fair-price movement. **No new paper GO can be certified from this review.** No source rows or monitoring files were changed. Full numeric flags and provenance counts are saved in r5_validation.json; ungraded frozen counts have advanced since the saved scorecard.
- NHL early SOG has only 124 settled/8 games and negative ROI CI; NFL residual/B2B/news/alt leads have no qualifying saved sample. Early-season spread ledger has 13 forward first entries, zero binary forward grades in its current aggregate, and no offered prices/independent closes. No paper angle is promoted.

Limits and use:

- Source snapshots are pregame closing proxies, not independently certified executable final closes. A single near-close archive cannot estimate entry-to-later-close CLV. No postgame odds or opening prices were fabricated.
- Bootstrap resamples fixed-fit game clusters; it does not include training-parameter uncertainty. Cross-book dependence and historical coverage/selection remain limitations. NHL has only 92 full-cohort test games.
- R5-03 may only motivate a fresh prospective frozen paper protocol with synchronized main-line prices. Do not tune this cutoff or replay these exposed seasons until significant. No probability/ranking/selection/runtime/flag was shipped; tonight’s live behavior is unchanged.

Reproduce offline:

```bash
python3 research/edge_lab/r5_run.py
python3 research/edge_lab/r5_validate.py
python3 research/edge_lab/r5_report.py
```

All source database opens use file:...?mode=ro, uri=True. No network/Odds API/authenticated Kalshi/order/RFQ calls, no routines/process restarts or kills, and no push. Only research files are changed. Validation: full `python3 -m pytest -q tests/ -p no:cacheprovider` — **1,488 passed, 1 skipped, 49 subtests passed**, 69.93 seconds. Research price/artifact/inference audit also passed.
