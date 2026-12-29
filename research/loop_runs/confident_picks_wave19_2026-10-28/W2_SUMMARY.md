# Wave19 W2 admission reliability burn

**NOT-READY. Report only; no admission or model-weight changes.**

Refreshed 14,400 earliest-contract source records. Additional full admitted graded contracts versus Wave18: 0. Full admitted graded sample: 9 contracts on 1 night(s).

Fixed intersection: OUR model_p ≥0.89, 0 < Kalshi ask ≤0.90, model_p − ask ≤0.15. Full admissions also retain every production gate, including NBA role confirmation. Numeric props below remain diagnostics.

| Source / timing / kind | Gate | Wins/N | Hit rate | Wilson 95% | Mean model | Mean ask | Hit − ask | Model Brier / ask Brier |
|---|---|---:|---:|---|---:|---:|---:|---:|
| list_snapshots/pregame/props | numeric | 20/23 | 86.96% | 67.87%–95.46% | 96.10% | 88.39% | -1.43% | 0.1203 / 0.1112 |
| list_snapshots/pregame/props | full_admission | 0/0 | — | —–— | — | — | — | — / — |
| live_scans_v1/live/game_lines | numeric | 9/9 | 100.00% | 70.08%–100.00% | 93.10% | 85.78% | 14.22% | 0.0051 / 0.0212 |
| live_scans_v1/live/game_lines | full_admission | 9/9 | 100.00% | 70.08%–100.00% | 93.10% | 85.78% | 14.22% | 0.0051 / 0.0212 |
| live_scans_v1/live/props | numeric | 0/1 | 0.00% | 0.00%–79.35% | 91.10% | 82.00% | -82.00% | 0.8299 / 0.6724 |
| live_scans_v1/live/props | full_admission | 0/0 | — | —–— | — | — | — | — / — |

The nine admitted contracts remain October 21 live NBA spreads/totals across two games. Alternate lines share outcomes. There is no admitted graded pregame or confirmed-prop sample and no multi-night admitted evidence. A 9/9 result cannot justify a promotion; the descriptive lower Wilson bound is below the mean ask.

Expanded coverage checks include local master records, every scan with local finals, frozen real-Kalshi archive, local ESPN final receipts, and auxiliary game-line/snapshot inventories. No additional admitted graded night was recoverable. Existing game results and high-probability forecasts cannot supply missing contemporaneous exact-contract model/ask pairs. Re-reading the prior ESPN receipt recovers the same diagnostic prop grade, not a new observation versus Wave18.

Earliest exact contract before filtering, later outcomes only; conflicting grades excluded by inherited loader.
Source cohorts overlap and are never pooled. Numeric diagnostics do not waive NBA role or other full admission gates.
Frozen captured model probabilities only; never market mid or reconstructed probabilities. Post-start and live cohorts are separate from pregame.
Wilson 95% is descriptive and assumes independent contracts; shared games, alternate lines and one night invalidate an independent OOS claim.
Ask is a price benchmark including spread/fees limitations, not a calibrated fair probability. Profit excludes fees/slippage.
No new held-out dates can be manufactured from grades: historical game_results lack paired frozen model probabilities and exact Kalshi asks; forecasts are not joined to unrelated contracts.
No historical fit cutoff or untouched multi-day holdout is established. This is an observational reliability audit, not certified OOS validation.
Local grade receipts never establish pregame starter/lineup confirmation. Missing grades remain missing; no DNP-to-win inference.

Odds API calls: 0; latest logged remaining: 10255 (>10,000). Network calls: 0. Orders: 0. No production writes. Local-only commit; no push.

Reproduce: `python3 -m research.cal89.wave19_reliability`. Exact candidates, exclusions, nightly coverage, source hashes, price comparison and Brier metrics are in `W2_reliability.json`.
