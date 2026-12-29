# Round 1473 — opponent-adjusted NBA winner model, 2008–13

## Head-coach review

R1472's schedule interaction failed to improve R1471 and exhausted its sample's three looks. The previous historical runs, repeated status-only rounds and overused prop samples have not produced a priced, prospective edge. This round goes to disjoint earlier games and retains an already-defined model, rather than tuning on a closed sample. The result is still exposed historical development; it does not authorize promotion.

## Results

On **5,406 nonneutral NBA games**, January 5, 2009–April 17, 2013, after 500 earlier nonneutral warmup games, the date-walk-forward model / Elo home-win log loss was **0.593126 / 0.595072**, and Brier was **0.203455 / 0.204567**. Lower is better.

| Model minus Elo | Difference | Simultaneous 95% game-bootstrap interval | Holm-adjusted p |
|---|---:|---:|---:|
| Log loss | −0.001945 | [−0.006970, +0.003468] | 1.000 |
| Brier | −0.001111 | [−0.003065, +0.000892] | 0.650 |

Neither beats Elo under the preregistered test. Holm covers four tests, including two unavailable market comparisons assigned p=1. Intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game resamples, not Holm-inverted intervals. Games share teams, dates and overlapping training histories; game resampling does not capture these dependencies. Adjustment does not cover the whole adaptive research history.

Both-side model calibration is descriptive: 70–80% forecasts averaged **74.91%**, with **954/1,307 (72.99%)** wins; 80–90% averaged **84.59%**, with **805/961 (83.77%)** wins. Per-season model / Elo log loss: 2008–09 partial **0.589598 / 0.583489** (730 games); 2009–10 **0.587110 / 0.591993** (1,230); 2010–11 **0.591650 / 0.595530** (1,228); 2011–12 **0.603206 / 0.605519** (990); 2012–13 **0.594600 / 0.596160** (1,228). Season slices are not independent tests.

## Data and limits

The model extends R1471's fixed definitions: earlier-date Elo, trailing margin and opponent-adjusted form, rest, back-to-backs and approximate scheduled-city travel. It trains and standardizes only on prior dates; team state is updated after every game on the prediction date has been predicted. Neutral games update state but are not scored. The archive contains 5,909 regular-season rows, including three neutral games; the 2012–13 season has 1,229 regular-season source rows. There were no source rows beyond the fixed regular-season end dates. It maps 312 New Jersey Nets games to the Brooklyn Nets franchise for continuity, using approximate East Rutherford and Newark home locations before Brooklyn. Scheduled city distances are proxies rather than observed travel; venue assignments and source custody are not independently audited.

No authenticated pre-tip historical injury input was available, so injuries are not included. `data/odds_hist.db` was opened read-only: its NBA price inventory contains player points, rebounds, assists and threes, not verified game moneyline closes. The required paired de-vigged winner close is **unavailable**. No native Kalshi ask, fee, depth or actual fill was matched, so paper ROI, joint probability at fill and 750x/1000x expected value are **unavailable**. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. Other sports and market types were not newly scored.

The protocol and first exposed look were registered before retrieving outcomes. The historical sample is **OPEN with one look**, subject to the three-look limit and combined-family adjustment on future looks; all closed samples and forward embargoes remain in force. The NHL v1 cohort includes unplayed December 4 games; NHL v2 is gated to December 6 noon PT; the CBB cohort requires 14 dates, 200 eligible games and lifted seals. No new prospective cohort was opened.

Verification: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider research/codex_buckwild_2026-11-17/round_1473/test_date_isolation.py` passed. The registered scorer ran with the same environment; [results](results.json), [preregistration](PREREG.md), and the manager look ledger preserve the record. The synthetic test checks same-game outcome isolation, not historical data provenance. Available space was about 11 GiB, below 25 GB; this round created no bulky derived file worth compressing, so no other party's files or raw data were modified for cleanup. No bets, orders, RFQs or promotion.
