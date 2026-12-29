# Round 27791 — opposing punter unders

The strongest objection: this improvement compares two unpriced equations on previously exposed history, and the marginal forecasts are too low. It does not establish a correlation estimate or a betting edge. **Verdict: historical model comparison only; confidence in generalization and economic value is low. No promotion or live wiring.**

## Head coach

R27790 improved its punt-count score at 5+ while worsening 3+ Brier; there were no matched prices. That is a useful warning against treating a distribution result as universally better. Earlier work repeatedly recycled data, used weak baselines, or reported gate checks as progress. A substantive individual critique of every previous round remains unfinished. This round's [preregistration](PREREG.md) considered six hypotheses and selected the idea bank's same-game-under dependence idea, adapted to opposing punters. It does not observe or identify pace.

## Historical comparison

The planned look and protocol were committed as `c514856c9` before scoring. For each team, the eligible punter with the highest prior-eight-appearance mean punt count is selected; ties use player ID. Their prior-only, Beta(1,1)-smoothed marginal forecasts estimate at most four punts. The baseline multiplies these probabilities; the fixed candidate adds positive dependence using `p*q*(1+0.5*(1-p)*(1-q))`. The 0.5 coefficient is an assumed adaptation, not estimated or supplied by the idea bank. The target is both punters at or below four punts.

The chronological evaluation includes **486 games**, 241 in 2024 and 245 in 2025, and 42 distinct punters. Of 1,025 eligible player rows, 53 lacked an unambiguous reciprocal opponent and were excluded; no duplicate player/game or player/week rows were found. Prior appearances can include earlier weeks of the evaluation seasons. These historical seasons were already examined, so they are out of fit for the fixed equation, not an independently blinded holdout. This is the **second look** on the overlapping R27790 punter-appearance sample; family and sample caps remain in force.

| Metric | Independent | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.268234 | 0.262060 | −0.006174 | [−0.008170, −0.004237] | 0.000400 |
| Log loss | 0.739640 | 0.724001 | −0.015638 | [−0.020682, −0.010859] | 0.000400 |

Both improvements meet the preregistered two-test Holm criterion. The 95% percentile intervals use 5,000 game bootstrap draws and are not multiplicity-adjusted. They do not separately account for recurring punters or shared week shocks, and the adjustment does not account for the wider adaptive research program.

Joint occurrence was **54.12%**, versus **40.35%** predicted by independence and **42.41%** by the candidate. The two marginal mean forecasts were **63.94% and 62.56%**, versus **68.72% and 68.72%** observed. These marginal errors plausibly explain part of the joint score difference, so it cannot identify dependence. The candidate's 70–90% band had **22 games**, mean prediction **74.13%** and hit rate **59.09%**; this small selected group is descriptive.

A recorded appearance does not establish that a punter was known to be active before the game or that zero-punt appearances were fully captured. Data receipt times, venue contract definitions, voids, fees, liquidity and fills are not authenticated. No contemporaneous Kalshi asks were joined, so market log loss, ask-based paper ROI and executable value are unavailable.

## Custody and scoreboard

[Study code](study.py), [results and source hashes](results.json), the planned and scored ledger records, and the [scoreboard entry](SCOREBOARD_ENTRY.md) preserve this comparison. Two synthetic tests passed for prior-only inputs, duplicate removal, reciprocal pairing and copula bounds. The runner refuses to score again after a result or scored record exists.

No priced 750x+ paper ticket or paper hit was created; joint-ticket probability and fill-adjusted EV remain unknown. Gross fair break-even probabilities are 0.1333% for 750x and 0.1000% for 1000x, before fees. The pre-existing shared scoreboard edits are not staged; this round's entry is preserved separately. The requested full settled-leg regrade and individual critique of every prior round were not performed in this single-item round.

The as-of A1/A3/A4 coefficient prereg remains unfit and unscored under its original 30-slate and input-coverage conditions. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed. Disk was below 25 GB free; this round generated no bulky derived files to compress, and deleted nothing.
