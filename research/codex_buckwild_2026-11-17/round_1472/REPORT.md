# Round 1472 — travel and consecutive-day games, older NBA replication

## Head-coach review
R1471 tied Elo and had no authenticated pre-tip injuries or matched closes. R1469's same travel interaction did not help in the later era; this replication also fails to show improvement. The repeated status-only rounds and earlier reuse of closed samples did not prove a priced edge. The next drill is an eligible frozen forward cohort with real asks or independently timestamped prices and injury data, not more variants on this now-closed sample.

## Results — no promotion
On **5,636** nonneutral games, January 6, 2014–April 11, 2018, with 500 earlier games for warmup and fitting once per date on earlier dates, candidate / R1471 / R1470 / Elo log loss was **0.605458 / 0.605245 / 0.605461 / 0.605382**, and Brier was **0.209275 / 0.209225 / 0.209315 / 0.209260**. Lower is better. These are exposed historical walk-forward results, not a prospectively untouched test.

| Candidate minus comparator | Log loss difference [simultaneous 95% interval], Holm p | Brier difference [simultaneous 95% interval], Holm p |
|---|---|---|
| R1471 | +0.000213 [−0.000802, +0.001272], 1.000 | +0.000050 [−0.000396, +0.000513], 1.000 |
| R1470 | −0.000003 [−0.002876, +0.002907], 1.000 | −0.000041 [−0.001313, +0.001210], 1.000 |
| Elo | +0.000076 [−0.005191, +0.005982], 1.000 | +0.000015 [−0.002281, +0.002291], 1.000 |

Holm covers all **18 prespecified tests across the three looks**, including six unavailable market tests assigned p=1. Earlier comparisons also have adjusted p=1.000 in this expanded family. Intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game resamples, not Holm-inverted; games share teams, dates and overlapping training histories, which this bootstrap does not capture. Multiplicity correction does not undo the broader adaptive research history.

Descriptive both-side calibration: 70–80% forecasts averaged **74.82%**, with **955/1,301 (73.41%)** hits; 80–90% averaged **84.37%**, with **719/869 (82.74%)** hits. These are not independent tests.

## Data, limits and custody
The candidate extends R1471's Elo, opponent-adjusted form, rest, back-to-back and approximate scheduled-city travel with each team's back-to-back indicator multiplied by its own prior-venue distance. Scheduled distance is a proxy, not verified travel. Ratings and form update after the full date; training and scaling use only previous dates. Predictions match R1471 one-to-one by game, date and outcome, with identical Elo; R1471 already verified R1470. Venue and schedule data have not been independently audited.

No authenticated historical pre-tip injury inputs were established. `data/odds_hist.db` was opened read-only; its NBA price inventory contains only player points, assists, rebounds and threes, not verified game moneyline closes. A de-vigged closing-line comparison is **unavailable**. No Kalshi ask, fee or fill was matched; paper ROI, actual-fill joint probability and 750x/1000x EV are **unavailable**. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No bets, orders, RFQs or promotion.

The protocol and third look were registered before scoring; the 2013–18 sample is now **CLOSED**, including all variants and sensitivities. The other NBA samples and forward embargoes were not opened. NHL v1 includes unplayed December 4 games, NHL v2 is gated to December 6 noon PT, and the CBB cohort needs 14 dates, 200 games and release of applicable seals. No new forward cohort was opened. See [preregistration](PREREG.md), [results](results.json), and `research/codex_manager/look_ledger/NBA_R1472_20261204_LOOK.jsonl`.

Verification: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_1472/test_date_isolation.py` passed; the same environment running `python3 research/codex_buckwild_2026-11-17/round_1472/score.py` produced the result. Date-isolation is synthetic; it does not authenticate the historical data. Free space was about 10 GiB during the round, below the 25 GB threshold. This round created only small outputs and has no bulky derived files worth compressing; no raw or other people's files were modified for disk cleanup.
