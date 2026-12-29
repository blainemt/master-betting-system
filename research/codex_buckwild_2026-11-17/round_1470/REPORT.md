# Round 1470 — older NBA winner replication

## Head-coach review
R1469 made the fatigue interaction slightly worse than R1468, and the older and newer NBA development samples have each exhausted three looks. Repeated status-only rounds and repeated use of closed samples did not produce a priced edge. This round extends the fixed R1467 baseline to an earlier, disjoint era. It ties Elo and cannot tell us whether there is a market edge. The next productive drill is a genuinely pre-tip, custody-backed injury and price comparison on fresh data, or an already frozen cohort when its gate opens.

## Results
On **5,636** nonneutral games from January 6, 2014 through April 11, 2018, with at least 500 earlier eligible games and a new fit on each date, the model / Elo log losses were **0.605461 / 0.605382**, and Brier scores were **0.209315 / 0.209260**. Lower is better.

| Model minus Elo | Difference | Simultaneous 95% game-bootstrap interval | Holm p |
|---|---:|---:|---:|
| Log loss | +0.000079 | [−0.003955, +0.004295] | 1.000 |
| Brier | +0.000055 | [−0.001590, +0.001798] | 1.000 |

Holm covers four prespecified comparisons: these two plus two unavailable closing-line comparisons assigned p=1. The intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game resamples, seed 1470, not Holm-inverted intervals. Resampling individual games does not account for shared teams, dates or overlapping fitted histories. This is an exposed historical replication after adaptive model development, not an untouched prospective holdout; significance adjustment does not cure broader research selection.

Descriptive both-side calibration: 70–80% predictions averaged **74.83%**, with **945/1,298 (72.80%)** wins; 80–90% averaged **84.45%**, with **724/871 (83.12%)** wins. These rows are not independent tests.

## Inputs, boundaries and missing market
The fixed price-free model uses earlier Elo, trailing team margin, rest, back-to-back and approximate scheduled-city travel. Ratings and form update only after all games on a date; fitting and scaling use strictly earlier dates. Source inventory has 6,150 regular-season games, 1,230 per season across 2013–14 through 2017–18, including 11 neutral games; no postseason correction was needed. Neutral games update ratings but are not scored. The public source's game and venue designations have not been independently audited, and scheduled-city distance is not actual travel.

No authenticated historical pre-tip injury reports were established, so the requested injury component remains incomplete. `data/odds_hist.db` was opened read-only: its price table contains NBA player points, assists, rebounds and threes, with no NBA game moneyline prices. Thus a same-game de-vigged closing-line comparison is **unavailable**. There are no matched native Kalshi asks, fees or verified fills; paper ROI, actual-fill joint probability and 750x/1000x EV are unavailable. Independent forward legs / new 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No promotion, bet, order or RFQ.

## Custody and verification
The look and protocol were registered and locally committed before downloading the 2013–18 outcomes. The sample is disjoint by date from the two closed NBA samples; prior broader historical exposure remains possible. The source checksum is recorded in [results](results.json). The date-isolation test passed; score with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_1470/score.py`. No sealed forward cohort was opened. NHL v1 includes unplayed December 4 games; NHL v2's first assessment is no earlier than December 6 noon PT; Dec 3 forward looks remain sealed until Dec 4 noon PT. No new forward cohort was opened.

Free disk fell from approximately 24.1 GiB at the start to 10–11 GiB during concurrent workspace activity. This round created only small artifacts, none suitable for meaningful compression; no other person's or raw files were modified for disk cleanup.
