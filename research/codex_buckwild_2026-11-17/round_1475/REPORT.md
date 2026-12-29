# R1475 — altitude and short-rest NBA winner model

## Head-coach review

R1474's direction feature worsened both scores against R1473 and had no injury or closing-price data. Earlier status-only rounds, overused samples and unpriced historical replications did not establish an edge. This final open-sample look tests a fixed altitude transition feature, but another exposed historical result cannot establish market profitability. The next drill is a properly timestamped forward injury and native-ask comparison once eligible cohorts unseal.

## Results

On 5,406 nonneutral games, January 5, 2009–April 17, 2013, the date-walk-forward altitude model / R1473 / Elo home-win log loss was **0.593340 / 0.593126 / 0.595072**, and Brier was **0.203415 / 0.203455 / 0.204567**. Lower is better.

| Candidate minus comparator | Log-loss difference [simultaneous 95% CI], Holm p | Brier difference [simultaneous 95% CI], Holm p |
|---|---|---|
| R1473 | +0.000214 [−0.002560, +0.003417], 1.000 | −0.000041 [−0.001063, +0.001025], 1.000 |
| Elo | −0.001732 [−0.008338, +0.005318], 1.000 | −0.001152 [−0.003815, +0.001447], 1.000 |

Holm covers all 16 planned comparisons across the three looks, including six unavailable market tests assigned p=1. Earlier comparisons also have adjusted p=1.000 in this combined family. Intervals are simultaneous Bonferroni percentile intervals from 10,000 paired game resamples, not Holm-inverted intervals. Game resampling does not capture shared teams, dates or overlapping training histories. This is exposed historical development; multiple-testing adjustment does not account for the full adaptive research history.

Descriptive both-side calibration: forecasts in 70–80% averaged **74.91%** with **959/1,302 (73.66%)** wins; 80–90% averaged **84.59%** with **820/981 (83.59%)** wins. These are not independent tests.

## Data and limitations

The price-free candidate extends R1473's earlier-date Elo, adjusted form, rest, back-to-back and scheduled-city distance features with indicators for each team arriving in Denver or Utah from a non-altitude venue, plus their back-to-back interactions. Unknown venues and first games have zero transition indicators. These are crude schedule proxies; actual travel and acclimatization are unverified. Features, rating updates and model training are isolated by date, with a 500-game warmup. IDs, dates, outcomes and Elo match the preceding model one-to-one.

`data/odds_hist.db` was opened read-only; its NBA price inventory contains player points, assists, rebounds and threes, not verified game-moneyline closes. The de-vigged game close comparison is **unavailable**. Authenticated pre-tip historical injury inputs were not established, so the requested injury feature is **not included**. No Kalshi ask, fee, depth or actual fill was matched: paper ROI, actual-fill joint probability, and 750x/1000x EV are **unavailable**. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No betting, RFQs, orders or promotion.

The preregistration and look were committed before scoring. The historical sample is **CLOSED after three looks**, including further variants and sensitivities. The NHL and college forward assessments have not met their gates and the Dec 3 forward looks remain sealed until noon PT. Periodic consolidation cannot override seals and closed samples. No prospective cohort was opened or graded.

Verification: the synthetic altitude-transition and same-date-isolation test passed, followed by the preregistered scorer with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1`. The test does not authenticate actual travel, historical injury reporting or source custody. Free space was about 10 GiB, below 25 GB; this round created only small outputs and no bulky derived files to compress. No raw data or other parties' files were deleted or compressed. See [preregistration](PREREG.md), [scorer](score.py), and [results](results.json).
