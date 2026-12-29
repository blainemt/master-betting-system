# Wave20 W2 joint ticket backtest burn

**NOT-READY. Rules unchanged; paper analysis only.**

Frozen historical inventory: 14,400 records; 33 numeric qualifying legs, 9 fully admitted. No confirmed-prop sample.

| Scope / source / timing / class / capture / legs | Wins / graded | Mean independent product | Realized | Realized − product | Brier |
|---|---:|---:|---:|---:|---:|
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:30.073636+00:00/2 | 3/6 | 95.08% | 50.00% | -45.08% | 0.4486 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:30.073636+00:00/3 | 0/3 | 92.48% | 0.00% | -92.48% | 0.8553 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:32.089439+00:00/2 | 3/6 | 91.83% | 50.00% | -41.83% | 0.4177 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:32.089439+00:00/3 | 1/4 | 87.99% | 25.00% | -62.99% | 0.5790 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:32.089439+00:00/4 | 0/1 | 84.32% | 0.00% | -84.32% | 0.7109 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:34.059614+00:00/2 | 45/45 | 93.12% | 100.00% | 6.88% | 0.0050 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:34.059614+00:00/3 | 119/119 | 89.83% | 100.00% | 10.17% | 0.0106 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:34.059614+00:00/4 | 203/203 | 86.62% | 100.00% | 13.38% | 0.0182 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:36.074268+00:00/2 | 3/6 | 91.18% | 50.00% | -41.18% | 0.4153 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:36.074268+00:00/3 | 1/4 | 87.06% | 25.00% | -62.06% | 0.5695 |
| same_capture/list_snapshots/pregame/numeric_only_unconfirmed_props/2026-10-21T19:06:36.074268+00:00/4 | 0/1 | 83.12% | 0.00% | -83.12% | 0.6910 |
| same_capture/live_scans_v1/live/full_admission/2026-10-22T02:46:07.857351+00:00/2 | 36/36 | 86.68% | 100.00% | 13.32% | 0.0183 |
| same_capture/live_scans_v1/live/full_admission/2026-10-22T02:46:07.857351+00:00/3 | 70/70 | 80.57% | 100.00% | 19.43% | 0.0383 |
| same_capture/live_scans_v1/live/full_admission/2026-10-22T02:46:07.857351+00:00/4 | 60/60 | 74.86% | 100.00% | 25.14% | 0.0637 |
| night_inventory/list_snapshots/pregame/numeric_only_unconfirmed_props/all_captures/2 | 190/252 | 92.37% | 75.40% | -16.97% | 0.2120 |
| night_inventory/list_snapshots/pregame/numeric_only_unconfirmed_props/all_captures/3 | 1125/1733 | 88.78% | 64.92% | -23.86% | 0.2821 |
| night_inventory/list_snapshots/pregame/numeric_only_unconfirmed_props/all_captures/4 | 4608/8325 | 85.32% | 55.35% | -29.97% | 0.3345 |
| night_inventory/live_scans_v1/live/full_admission/all_captures/2 | 36/36 | 86.68% | 100.00% | 13.32% | 0.0183 |
| night_inventory/live_scans_v1/live/full_admission/all_captures/3 | 70/70 | 80.57% | 100.00% | 19.43% | 0.0383 |
| night_inventory/live_scans_v1/live/full_admission/all_captures/4 | 60/60 | 74.86% | 100.00% | 25.14% | 0.0637 |

Use frozen Wave19 historical candidates, earliest exact-contract capture before admission/outcome filtering; no model refit or market-mid substitution.
Enumerate every unordered 2–4 leg combination, without outcome-based selection. Sources, timing, dates and admission classes remain separate.
Primary same_capture cohort requires identical freeze timestamp or scan_ts; night_inventory is a sensitivity diagnostic with no claim quotes coexisted. Never pool scopes or overlapping source cohorts.
Full-admission tickets call unchanged combo_reasons, including player uniqueness, two legs/game, model floor and estimated EV. Numeric-only unconfirmed props retain structural caps but are never admitted tickets.
Independent model product compared with all-legs-win binary result; missing/nonbinary grades remain unknown. Ask product is only a price benchmark, not an actual combo/RFQ quote. No profit or executable EV is inferred.
Combinations reuse legs and games, and alternate lines share outcomes. Ticket count is not independent sample size; no binomial confidence interval or significance claim is valid here.
Only one graded night; no established historical fit cutoff or untouched holdout. Observational paper burn cannot validate independence or justify promotion.

Same-capture rows may represent multiple separate captures: exact groups, rejected-combination counts, leg identifiers, timestamps and every ticket are in W2_joint_backtest.json. All admitted live legs won, but they cover just two games on October 21. A high combinatorial win count adds no independent nights. Numeric-only prop outcomes provide diagnostics without evidence of confirmed lineup admission.

Reproduce: `python3 -m research.cal89.wave20_joint_backtest`. Frozen Wave19 inputs and original local scans only; zero network/API calls, orders or production writes.
