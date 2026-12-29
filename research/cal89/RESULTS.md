# 89% calibration refreshed 2026-10-28

Earliest exact contract capture before threshold filtering, later duplicates supply outcome only; conflicts excluded. pick_log includes paper/display legs and is not a real-money-only sample. Source cohorts overlap and must not be added. Binary win/loss only, voids excluded. Kalshi asks are not no-vig probabilities; Dabble has no single-leg market probability. Wilson 95% intervals assume independent trials; correlated props reduce effective sample size.

| Source | Timing | Venue | Field ≥89% | Hits/n | Hit rate | Wilson 95% |
|---|---|---|---|---:|---:|---|
| pick_log | pregame | all | model_ge89 | 36/50 | 72.0% | 58.3%–82.5% |
| pick_log | pregame | all | market_ge89 | 166/185 | 89.7% | 84.5%–93.3% |
| pick_log | pregame | Dabble | model_ge89 | 35/49 | 71.4% | 57.6%–82.2% |
| pick_log | pregame | Kalshi | model_ge89 | 1/1 | 100.0% | 20.7%–100.0% |
| pick_log | pregame | Kalshi | market_ge89 | 166/185 | 89.7% | 84.5%–93.3% |
| pick_log | post_start | all | market_ge89 | 5/5 | 100.0% | 56.6%–100.0% |
| pick_log | post_start | Kalshi | market_ge89 | 5/5 | 100.0% | 56.6%–100.0% |
| real_kalshi | pregame | all | model_ge89 | 1/1 | 100.0% | 20.7%–100.0% |
| real_kalshi | pregame | all | market_ge89 | 15/17 | 88.2% | 65.7%–96.7% |
| real_kalshi | pregame | Kalshi | model_ge89 | 1/1 | 100.0% | 20.7%–100.0% |
| real_kalshi | pregame | Kalshi | market_ge89 | 15/17 | 88.2% | 65.7%–96.7% |
| official_list | pregame | all | model_ge89 | 91/100 | 91.0% | 83.8%–95.2% |
| official_list | pregame | all | market_ge89 | 149/159 | 93.7% | 88.8%–96.5% |
| official_list | pregame | Dabble | model_ge89 | 5/9 | 55.6% | 26.7%–81.1% |
| official_list | pregame | Kalshi | model_ge89 | 86/91 | 94.5% | 87.8%–97.6% |
| official_list | pregame | Kalshi | market_ge89 | 149/159 | 93.7% | 88.8%–96.5% |

Empty cells have n=0 and null hit rates/CIs in JSON. The all-venue cohort includes other books. Post-start captures and stale pregame model values cannot validate a live model. Real legs are box-derived results, not official venue settlement. Lists, real legs and pick_log overlap; do not pool.

Conflicting exact pick contracts excluded: 0. No snapshots exist after Oct 22. Legacy frozen audit is preserved separately in JSON.
