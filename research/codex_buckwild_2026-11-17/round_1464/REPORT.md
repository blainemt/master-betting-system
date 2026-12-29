# Round 1464 — opponent-adjusted NBA form, final historical look

## Head-coach review
R1463's possession feature made the forecast slightly worse than R1462 and did not beat Elo after multiplicity correction. The next drill adds an opponent-strength adjustment to the actual past margins rather than repeating the same possession calculation. The result is a small descriptive improvement, not evidence of an edge. Further variants on this historical sample are now prohibited: this was look three.

## Results
On 3,186 NBA games from January 4, 2024 through April 12, 2026, with at least 500 earlier games for training and a separate model fit for each date, log loss was **0.60754** for the candidate, **0.60819** for R1462, **0.60880** for R1463 and **0.61508** for Elo. Brier was **0.21001 / 0.21035 / 0.21056 / 0.21342**, respectively. Lower is better. The sample is exposed historical development, even though each forecast uses only earlier dates.

| Candidate minus comparator | Log-loss difference, simultaneous 95% interval, Holm p | Brier difference, simultaneous 95% interval, Holm p |
|---|---|---|
| Elo | −0.00754 [−0.01712, +0.00213], 0.328 | −0.00341 [−0.00753, +0.00060], 0.223 |
| R1462 | −0.00064 [−0.00427, +0.00298], 1.000 | −0.00035 [−0.00183, +0.00121], 1.000 |
| R1463 | −0.00126 [−0.00325, +0.00072], 0.804 | −0.00056 [−0.00148, +0.00039], 0.804 |

Holm covers the 18 declared comparisons across all three looks, including six unavailable price tests with p=1. Under the enlarged family, R1462 vs Elo Holm p is **0.444 / 0.394** for log loss / Brier; R1463 vs Elo **0.660 / 0.466**, and R1463 vs R1462 **1.000 / 1.000**. These replace the smaller-family adjusted p-values for interpreting all three looks. The conservative intervals are Bonferroni simultaneous 95% game-bootstrap intervals, not Holm-inverted intervals. Resampling games does not account for shared teams, dates, or overlapping walk-forward fits; the multiplicity adjustment does not undo earlier adaptive research.

Both-side candidate calibration is descriptive: 70–80% predictions averaged **74.65%**, with **523/712 (73.46%)** wins; 80–90% averaged **84.39%**, with **415/505 (82.18%)** wins. Candidate / R1462 / Elo log loss by season: 2023–24 partial **0.62591 / 0.62803 / 0.62307** (724 games); 2024–25 **0.60668 / 0.60611 / 0.61712** (1,231); 2025–26 **0.59760 / 0.59859 / 0.60834** (1,231). These slices are descriptive.

## Coverage and integrity
The new feature averages each team's prior 20 margins adjusted using its opponent's **pregame** Elo, with five fixed zero pseudo-games. The model inherits R1462's Elo, trailing form, rest, back-to-back and approximate scheduled-city travel inputs. Ratings and form update only after each date; fitting and standardization use earlier dates. The neutral-site orientation and sample are inherited, and saved prior predictions matched one-to-one by game ID, date, result and Elo. A date-isolation test changes a game's outcome without changing that game's inputs, while changing later form. The divisor and shrinkage were fixed before this score and are modeling conventions, not proven physical relationships.

Authenticated historical pre-tip injury snapshots were not established or included, so the requested injury component remains incomplete. Read-only `data/odds_hist.db` inventory has NBA player points, assists, rebounds and threes only, with no NBA game moneyline close; there is no valid de-vigged close comparison. There are no joined Kalshi asks, fees or executable fills, so paper ROI and 750x joint EV are unavailable. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No promotion, no orders.

The scheduled NHL v1 cohort includes four games not yet started on Dec 4; NHL v2 cannot be assessed before Dec 6 noon PT; CBB requires 14 dates, 200 eligible games and lifted seals; the Dec 3 forward cohorts remain embargoed until Dec 4 noon PT. No forward cohort was opened here. The historical home-win sample has reached three looks and is **CLOSED**. Ledger registration preceded scoring; see `research/codex_manager/look_ledger/NBA_R1464_20261204_LOOK.jsonl`. The test passed with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q .../test_date_isolation.py`; scoring is reproducible via the same environment and `python3 .../score.py`. Available disk was ~11 GB; this round created no large derived file eligible for compression without changing someone else's files.
