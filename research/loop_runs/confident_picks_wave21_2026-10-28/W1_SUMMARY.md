# Wave21 W1 — NHL player_points under calibration

OUR probability only: pick_log.model_prob; list hit_prob with prob_source=model (legacy missing prob_source defaults to model). Never Kalshi mid/implied confidence.

Earliest exact contract capture per source, selected before probability, ask or outcome filtering. Later captures supply grades only. Binary win/loss only; conflicting grades and void/ungraded rows excluded. All list snapshot versions are diagnostic, not official-list performance. Source cohorts overlap and must not be pooled. Bins are lower-inclusive, upper-exclusive except 1.0 is included in the last bin. Any ask includes missing asks. Ask subset requires 0<ask<=0.90; no gap or confidence filter applied except in explicitly labeled >=0.89 summaries. Pick ask is venue_implied only for Kalshi; list ask is yes_ask/100 or Kalshi venue_price fallback.

| Source / subset | Model bin | Wins/n | Hit | Mean model | Model minus hit | Wilson 95% |
|---|---|---:|---:|---:|---:|---|
| pick_log / any_ask | ALL | 37/67 | 55.22% | 60.41% | 5.18% | 43.36%–66.52% |
| pick_log / any_ask | <0.50 | 6/9 | 66.67% | 47.15% | -19.52% | 35.42%–87.94% |
| pick_log / any_ask | 0.50-0.70 | 23/48 | 47.92% | 59.70% | 11.78% | 34.47%–61.67% |
| pick_log / any_ask | 0.70-0.80 | 6/6 | 100.00% | 72.15% | -27.85% | 60.97%–100.00% |
| pick_log / any_ask | 0.80-0.89 | 2/4 | 50.00% | 81.14% | 31.14% | 15.00%–85.00% |
| pick_log / any_ask | 0.89-0.90 | 0/0 | — | — | — | — |
| pick_log / any_ask | 0.90-0.95 | 0/0 | — | — | — | — |
| pick_log / any_ask | 0.95-1.00 | 0/0 | — | — | — | — |
| pick_log / any_ask | >=0.89 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | ALL | 0/0 | — | — | — | — |
| pick_log / ask_le90 | <0.50 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | 0.50-0.70 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | 0.70-0.80 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | 0.80-0.89 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | 0.89-0.90 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | 0.90-0.95 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | 0.95-1.00 | 0/0 | — | — | — | — |
| pick_log / ask_le90 | >=0.89 | 0/0 | — | — | — | — |
| list_snapshots / any_ask | ALL | 22/25 | 88.00% | 89.14% | 1.14% | 70.04%–95.83% |
| list_snapshots / any_ask | <0.50 | 0/0 | — | — | — | — |
| list_snapshots / any_ask | 0.50-0.70 | 2/4 | 50.00% | 65.11% | 15.11% | 15.00%–85.00% |
| list_snapshots / any_ask | 0.70-0.80 | 1/1 | 100.00% | 75.61% | -24.39% | 20.65%–100.00% |
| list_snapshots / any_ask | 0.80-0.89 | 1/1 | 100.00% | 81.02% | -18.98% | 20.65%–100.00% |
| list_snapshots / any_ask | 0.89-0.90 | 0/0 | — | — | — | — |
| list_snapshots / any_ask | 0.90-0.95 | 9/9 | 100.00% | 94.42% | -5.58% | 70.08%–100.00% |
| list_snapshots / any_ask | 0.95-1.00 | 9/10 | 90.00% | 96.17% | 6.17% | 59.58%–98.21% |
| list_snapshots / any_ask | >=0.89 | 18/19 | 94.74% | 95.34% | 0.60% | 75.36%–99.06% |
| list_snapshots / ask_le90 | ALL | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | <0.50 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | 0.50-0.70 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | 0.70-0.80 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | 0.80-0.89 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | 0.89-0.90 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | 0.90-0.95 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | 0.95-1.00 | 0/0 | — | — | — | — |
| list_snapshots / ask_le90 | >=0.89 | 0/0 | — | — | — | — |

## Evidence and decision

- pick_log, any_ask, model≥0.89: 0/0, mean model —, observed —; 0 games on []. Overall Brier: 0.25169535054194075; ECE: 0.1541406418573909.
- pick_log, ask_le90, model≥0.89: 0/0, mean model —, observed —; 0 games on []. Overall Brier: None; ECE: None.
- list_snapshots, any_ask, model≥0.89: 18/19, mean model 95.34%, observed 94.74%; 2 games on ['2026-10-21']. Overall Brier: 0.08521324486131919; ECE: 0.08630953892661446.
- list_snapshots, ask_le90, model≥0.89: 0/0, mean model —, observed —; 0 games on []. Overall Brier: None; ECE: None.

The >=0.89 snapshot evidence covers only two games on one date (2026-10-21). All 19 priced graded snapshot contracts have asks above 90 cents; six other graded snapshots and all 67 eligible pick-log contracts have missing asks. Six binary pick-log contracts lack a valid model probability and are excluded. The ask<=90 subset is empty, so it provides no reliability evidence.

Validation: independently recomputed source counts, bin partitions, wins and >=0.89 subsets from JSON audit rows; scoped git diff whitespace check passed.

Retrospective descriptive calibration, not locked multi-day OOS validation.
Wilson 95% intervals assume independent trials; shared games/dates reduce effective evidence.
Earliest captures lacking model_p are excluded rather than replaced with later estimates.
No payout/ROI or executable-strategy claim; ask subset does not assert all admission gates.

NOT-YET: no rule changes or weight promotion without a multi-day OOS win.

JSON includes exact contract rows, coverage, date breakdowns, empty bins, Brier scores and ECE. Empty bins have null reliability, not a pass. No orders, network calls, production changes, rules or weights changed. Local only.
