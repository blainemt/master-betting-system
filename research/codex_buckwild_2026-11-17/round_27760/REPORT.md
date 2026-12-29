# Round 27760 — NHL price-free: v2 frozen grade and v3 workload

## Coach review

Rounds 27750–27758 repeated gate status instead of delivering a result. That was not progress. This round closes a due, frozen NHL assessment and tests a fixed new idea on past data; neither is a reason to claim an executable edge.

Five ideas for later, subject to family and sample closure: recent goalie workload; time-zone shift combined with goalie workload; opponent special-teams mismatch using pregame strength-state data; confirmed-starter versus last-starter uncertainty; and live clock plus possession and pregame spread. This round selected only workload: it can be computed from the existing historical archive without inferring game-day starters or touching live data. Future ideas are not preregistered by this list and require independent eligibility checks.

## Frozen December 4 v2 cohort

All four games were final, forecast and prereg hashes matched the earlier registration, and the Dec 6 noon PT assessment gate had passed. The existing one-shot grader recorded **2 home wins, 2 away wins, no voids**. V2 log loss **0.62619**, Brier **0.21821**; overlapping frozen v1 forecasts scored **0.64228 / 0.22458**. Both selected-side calibration buckets 70–80% and 80–90% had zero observations. The v1 initial 16-game assessment had already been scored; these four games overlap it and must not be counted as independent evidence. Four outcomes cannot support an improvement claim. The existing prereg makes the v2–v1 comparison descriptive; no inferential p-value is claimed. Timestamp-matched Kalshi asks, fees and paper ROI were unavailable.

## Historical v3 test

Added for each side the number of team games and opponent shots on goal during the seven preceding calendar dates. These are team workload proxies, not evidence of which goalie starts or tires. An expanding daily refit and an earlier-OOS-only calibrator predict **4,383 games** from October 2023 through December 2, 2026, with all same-date games featurized before any same-date update. Saved v2 predictions cover exactly the same game IDs. This sample was already examined in v1 and v2: the walk-forward predictions respect chronology, but this is exposed, exploratory history, not an untouched test. This is conservatively the third and final look on the sample; do not rerun variants or shift the window.

| Metric | v3 | v2 | v3 − v2 | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---:|---:|
| Log loss | 0.671099 | 0.670958 | +0.000142 | [−0.000832, +0.001093] | 1.000 |
| Brier | 0.239247 | 0.239200 | +0.000046 | [−0.000424, +0.000495] | 1.000 |

Lower is better; negative difference would favor v3. Neither comparison survives the preregistered two-metric Holm family. CIs resample whole games 5,000 times; shared teams and dates are not separately clustered. This does not prove the feature useless or quantify execution value. No promotion, fit to sealed outcomes, or live wiring.

## Scoreboard and parlay readiness

NHL game winner: frozen v2 n=4, log loss .62619, Brier .21821; model 70–90% calibration unavailable (zero sides); ask log loss and ask-based ROI unavailable. Historical v3 n=4,383, log loss .67110, Brier .23925; no matched market. No 750x+ paper ticket was built in this round; joint probability, fill price, realized hit and paper ROI are unavailable. Gross break-even at 750x/1000x is 0.1333%/0.1000% before costs; this result does not establish it. Other sport/market rows retain their prior scopes.

## Checks and custody

The v2 grader's six synthetic tests passed; two workload tests verify seven-day boundaries and same-day exclusion. Source hashes, exact metrics, prereg and paired score registration accompany this report. The original forecasts and protected processes were not changed. Disk had 21 GB free (<25 GB); this round created no bulky derived files to compress and did not delete or archive another process's files. The shared scoreboard already had unrelated working-tree changes, so this round's entry is staged separately without including those edits.
