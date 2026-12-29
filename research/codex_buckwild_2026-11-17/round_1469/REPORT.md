# Round 1469 — NBA travel and consecutive-day games

## Head-coach review
R1468 improved descriptively on R1467 but did not clear its multiplicity-adjusted test, and neither result addressed actual prices or injuries. The many earlier status-only rounds produced no scored edge; repeatedly testing the same closed samples was worse than gathering independent evidence. This final permitted older-sample look tests a concrete schedule interaction, and it also fails to establish a gain. The next drill is a genuinely prospective, custody-backed market comparison, with validated pre-tip injury coverage.

## Results — no promotion
On **5,224** nonneutral NBA games from Dec 27, 2018 through Apr 9, 2023, forecasts were fit separately for each date using only earlier dates, after a 500-game warmup. This is exposed, adaptively selected historical development, not an untouched holdout. Lower scores are better.

| Model | Log loss | Brier |
|---|---:|---:|
| R1469 travel interaction | 0.635221 | 0.222085 |
| R1468 opponent-adjusted form | 0.634731 | 0.221884 |
| R1467 base | 0.635951 | 0.222536 |
| Elo | 0.636714 | 0.222926 |

| R1469 minus comparator | Log loss difference [simultaneous 95% interval], Holm p | Brier difference [simultaneous 95% interval], Holm p |
|---|---|---|
| R1468 | +0.000490 [−0.000658, +0.001667], 1.000 | +0.000201 [−0.000251, +0.000673], 1.000 |
| R1467 | −0.000730 [−0.003240, +0.001672], 1.000 | −0.000451 [−0.001596, +0.000648], 1.000 |
| Elo | −0.001493 [−0.007347, +0.004813], 1.000 | −0.000840 [−0.003388, +0.001681], 1.000 |

Holm covers the **18 prespecified comparisons across all three looks**, including six unavailable market tests assigned p=1. In this enlarged family R1467 vs Elo has adjusted p=1.000 for both metrics. R1468 vs R1467 has adjusted p=1.000 / 0.900 for log loss / Brier, and R1468 vs Elo 1.000 / 1.000. These replace smaller-family p-values when interpreting all three looks. The intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game resamples, not Holm-inverted intervals. Games share teams, dates and training history, which this bootstrap does not account for; adjustment also does not correct the broader adaptive research history.

Descriptive both-side calibration: for 70–80% forecasts, mean p **74.61%**, **851/1,167 (72.92%)** wins; for 80–90%, mean p **83.94%**, **408/509 (80.16%)** wins. Neither is a new independent test.

## Inputs and limits
The candidate extends R1468's Elo, opponent-adjusted margin, trailing form, rest, back-to-back and scheduled-city distance with the product of each team's back-to-back indicator and its own approximate travel distance. Distance is a city-to-city proxy, not observed travel. Missing prior venues remain flagged and contribute zero interaction. This adds no information about actual arrival times. Neutral games update subsequent ratings but are excluded from scoring. The R1467 source correction removed 13 mislabeled play-in games after its first score; the same corrected source was used here.

No authenticated historical pre-tip injury snapshots were established. Read-only SQLite inventory shows `odds_hist.db` contains NBA player assists, points, rebounds and threes, but no NBA game-moneyline quotes; the requested matched de-vigged closing comparison is **unavailable**, not zero. No Kalshi asks, fees or verified fills were joined, so paper ROI, joint chance at payout and 750x/1000x EV are unavailable. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. There is no evidence here of a tradable edge.

## Custody and verification
The protocol and third-look entry preceded scoring; the sample is now **CLOSED** and must not be scored again, including variants or sensitivities. No closed 2023–26 sample or embargoed forward cohort was accessed. The Dec 3 forward looks remain sealed until Dec 4 noon PT. The NHL v1 look includes four Dec 4 games not yet played; NHL v2 is gated until Dec 6 noon PT; the college cohort has sample and seal requirements. See [preregistration](PREREG.md), [results](results.json), and the look registration in `research/codex_manager/look_ledger/NBA_R1469_20261204_LOOK.jsonl`.

The synthetic date-isolation and travel-interaction test passed. Previous and current forecasts matched one-to-one on game, date, result and Elo. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_1469/test_date_isolation.py` and the same environment followed by `python3 research/codex_buckwild_2026-11-17/round_1469/score.py`. The market database was opened read-only. Roughly 11 GB was free at the start; this round created only small files and none of this round's derived files warranted compression. No bets or orders were placed.
