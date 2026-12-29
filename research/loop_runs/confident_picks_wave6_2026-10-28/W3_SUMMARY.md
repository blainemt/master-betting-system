# Worker 3 — NOT-READY; history_n NOT-YET

Completed offline five-point calibration curves, expanding-date Platt and ask-shrink diagnostics, exact-contract history grade joins and regression tests. No production defaults, weights, orders, pushes or commits changed.

Artifacts:
- `research/cal89/W6_CALIBRATION_2026-10-28.md`
- `research/cal89/w6_calibration_2026-10-28.json`
- `data/iteration/model_prob_platt_wf.json`

## Calibration

Source cohorts overlap and must remain separate. Cumulative NBA official-list ≥89 is 91/100 (91.0%, mean prediction 95.88%, descriptive Wilson 83.8–95.2%); pick_log is 35/49 (71.4%, mean prediction 94.90%, Wilson 57.6–82.2%). This difference rules out pooling into a confident-model claim.

| NBA cohort | Bucket | Wins/n | Mean prediction | Hit |
|---|---|---:|---:|---:|
| Official lists | 80–85 | 24/31 | 82.49% | 77.42% |
| Official lists | 85–90 | 9/13 | 87.19% | 69.23% |
| Official lists | 90–95 | 19/25 | 93.32% | 76.00% |
| Official lists | 95–100 | 71/73 | 96.94% | 97.26% |
| pick_log | 80–85 | 32/64 | 82.32% | 50.00% |
| pick_log | 85–90 | 12/21 | 87.13% | 57.14% |
| pick_log | 90–95 | 14/18 | 92.24% | 77.78% |
| pick_log | 95–100 | 20/27 | 97.47% | 74.07% |

The JSON/Markdown include every 0.05 bin, empty bins, exact 1.0 boundary, other leagues and confidence intervals. Official-list hit_prob can include previously market-blended calibration; the report does not claim these are unblended raw model outputs.

## Earlier → later test

Only Oct 21 → Oct 22 PT is available; there is no multi-day held-out pass. Minimum training size is 30, explicitly diagnostic. Outcome availability at historical fit time is not reconstructed, so this is retrospective date separation, not a locked executable forward replay.

- Official NBA: train 209 legs/11 games; test 16 legs/one game. Platt improves overall log loss 0.51110 → 0.49232 but worsens the same raw ≥89 rows (n=2, both wins): 0.08710 → 0.13729. No Platt-adjusted leg remains ≥89.
- Official NBA ask-shrink chooses alpha=.75 using earlier-date log loss. On ten paired priced test rows, overall log loss worsens 0.48563 → 0.49792. On the two raw ≥89 rows, it improves 0.08710 → 0.06812; mean moves 91.66% → 93.42% against 100% observed. Seven adjusted predictions reach ≥89, all seven win, but all belong to one game and zero pass the requested joint filter. This is insufficient evidence of calibrated confidence.
- pick_log NBA: train 1,916 legs/11 games; test 184 legs/two games. Platt improves overall log loss 0.66998 → 0.66598 but worsens the sole raw ≥89 row 0.05924 → 0.29610 and leaves no adjusted ≥89 predictions. Ask-shrink lacks sufficient earlier priced training rows.
- pick_log NHL: Platt worsens held-out overall log loss 0.67543 → 0.68117; no held-out raw ≥89 rows.

Parameters and shrink selection use earlier dates only. Raw/adjusted comparisons use identical eligible rows; same-raw-≥89 and newly selected adjusted-≥89 results are separate. JSON includes Brier, log loss, calibration gap, game counts, requested-joint counts and full-admission counts. No OOS winner or promotion.

## history_n — NOT-YET

Joined available list grades across all snapshot versions and available pick_log grades by exact league/event/player/market/selection/line. Only the earliest pregame history-bearing ≥89 metadata is used; conflicting/nonbinary grades are rejected. Outcome joins never replace metadata with a later version.

Coverage: 932 history-bearing snapshot rows, 193 ≥89 rows, 25 unique pregame ≥89 history contracts, **zero binary grade matches**. All history strata remain unvalidated. Unknown history must not become zero history or rookie status. NOT-YET for a history-based adjustment; await actual outcomes for frozen contracts and a locked earlier/later comparison. Existing official-list ≥89 grades without captured history cannot establish history_n performance.

## Produce legs without relaxing 89/90

Prioritize well-supported alternative strikes with calibrated model ≥89%, executable ask ≤90 cents and model–ask gap ≤15 points; capture confirmed starting-lineup evidence for props. Game lines bypass player-role gates but still need calibrated probabilities and current executable prices. Main lines near 50–60 cents paired with ≥89 model predictions remain disagreement failures.

Live-only is not justified by existing one-night results. Collect multiple later dates of first-admission live probability/state/bid/ask and grades, counting distinct contracts/games rather than repeated scans. A live candidate must also pass market-mid, lineup, foul and blowout rules.

READY requires a method locked before multiple future held-out dates, sufficient independent games and surviving ≥89/ask≤90 legs, paired calibration/Brier/log-loss improvement with game/date-clustered uncertainty, and all full admission rules. Better calibration alone can reduce eligible coverage to zero. Current status: **NOT-READY**.

Validation: `python3 -m pytest -q tests/test_cal89_deeper.py tests/test_cal89_report.py tests/test_cal89_backfill.py tests/test_history_freeze.py` — **21 passed, 5 subtests passed**. Report generation completed against a read-only SQLite transaction; scoped `git diff --check` passed.
