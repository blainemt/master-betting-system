# CBB game-line model v1 — Blaine's report

Built 2026-11-04T16:41:27.178110+00:00. **No CBB bet type has demonstrated a paired out-of-sample edge over the closing market. Keep this version in paper mode.**

We now have our own opponent-adjusted score model for moneylines, spreads, totals and first halves. Kalshi asks are used only to calculate price edge. They never enter team ratings or probability calibration. Having an independent probability does not establish that it is better than the market.

**For daily builds:** v1 should supply paper forecasts, not approved CBB legs. High-probability alternate totals have the strongest distribution-calibration results. Moneylines and alternate spreads are overconfident in pooled high-probability buckets; opening-week errors behave differently, so a single league-wide correction is insufficient. First-half prices have not been benchmarked. None currently qualifies as sharp against the closing market.

For concrete examples in the line-covered holdouts: the 85–90% moneyline bucket predicted 87.5% and hit 83.5%; the 90–95% first-half bucket predicted 92.3% and hit 86.1%. Synthetic 85–90% totals predicted 87.6% and hit 88.1%. Strong calibration across all totals does not establish accuracy specifically where our forecast disagrees with the market.

## What we collected

| Season | Final games | Explicit closing-line games | Possession estimates | First-half results |
|---|---:|---:|---:|---:|
| 2023–24 | 6,243 | 5445 | 6,240 | 6,243 |
| 2024–25 | 6,292 | 5763 | 6,284 | 6,292 |
| 2025–26 | 6,300 | 5748 | 6,298 | 6,300 |
| 2026–27 | 212 | 140 | 212 | 212 |

The additional 2022–23 season is a warm-up for prior ratings. Historical results, team box scores, player minutes and current rosters come from the free [SportsDataverse/hoopR releases](https://github.com/sportsdataverse/sportsdataverse-data/releases). [The upstream loader source](https://github.com/sportsdataverse/hoopR/blob/main/R/load_mbb.R) documents their season-ending-year convention. Live results and summaries come directly from ESPN. Opening-week games that are scheduled, incomplete or postponed are not training results.

Older ESPN summaries frequently lack odds. We therefore fetched the [ESPN Core odds endpoint](https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events/401638645/competitions/401638645/odds?limit=100) for every final game in the three requested completed seasons. Only explicit `close` fields qualify. Missing lines/prices remain missing. Every book is archived; one is chosen using the fixed order DraftKings, ESPN BET, Caesars, then numeric provider ID. We never choose a book using the game's outcome. These are retrospectively retrieved provider-labeled closes; we cannot prove their last tradable timestamp or that an identical price was executable on Kalshi.

Raw responses have retrieval times and checksums. See [data coverage](../../data/cbb/coverage.json), [closing coverage](../../data/cbb/closing_coverage.json) and [all books](../../data/cbb/closing_all_books.parquet). Original bet files are read only and their hashes appear in [grading evidence](nov3_grades.json).

## How the model works

- Estimate possessions from the average of both teams' `FGA − offensive rebounds + turnovers + 0.475 × FTA`. Normalize tempo to 40 minutes when overtime occurs.
- Fit separate opponent-adjusted offense, defense and tempo ratings each game day, using only final games on strictly earlier days. Eight games of ridge prior weight keep tiny samples from taking over. Unknown teams receive conservative league/division priors and cannot pass the history gate.
- Carry last season's ratings forward at `40% + 40% × returning-minute share`; tempo retains 65%. Historical continuity is the share of last season's minutes belonging to players already seen on the current team in earlier games. For an opener with no timestamped roster, use an explicitly unknown 40% continuity prior. This is a lower-bound participation proxy, not a full transfer/recruiting model.
- Use the current 2026–27 roster snapshot only on dates after its retrieval time. Snapshot-specific returning-minute shares are retained so a later roster refresh cannot rewrite an earlier forecast. Historical end-of-season roster releases never supply preseason knowledge for holdout years. The new opening-week roster effect itself has no independent historical validation, so opening-week legs remain ineligible.
- Predict full-game and first-half margin/total distributions. Fit their means and separate early-season/regular-season residual uncertainty on prior-season forecasts. Scores are integer valued: thresholds receive a half-point continuity correction. Full games exclude ties; first-half home win, away win and tie form three outcomes. NO of an over includes equality, as Kalshi settles it.

There are no odds features, injury adjustments, recruiting rankings, transfer-player strength estimates or coach-change effects. Those missing inputs matter most in opening week. Ratings are [here](../../data/cbb/ratings.csv); calibration coefficients and uncertainty are [here](../../data/cbb/production_calibration.json).

## Out-of-sample evidence

2023–24 supplies development/calibration forecasts, with 2022–23 as warm-up. To predict 2024–25, fit calibration only on 2023–24. To predict 2025–26, fit only on 2023–24 and 2024–25. Each team's within-season ratings still update only from earlier days. The two holdouts contain 12,592 final games. No parameter was selected by examining these held-out scores; no closing lines train the probability model. Future daily forecasts use calibration fit to the three completed requested seasons.

Lower Brier and log loss are better. The following comparisons use exactly the same games, thresholds and selected side for our model and the closing market. Market probabilities remove vig using both sides of the same book/line. Spread/total pushes are excluded from binary scoring, rather than counted as losses. A negative Brier difference favors us; its confidence interval must be entirely below zero to demonstrate superiority.

| Type | Paired games | Our Brier | Closing-market Brier | Our minus market, 95% CI | Our / market log loss |
|---|---:|---:|---:|---|---|
| Moneyline | 11,171 | 0.1873 | 0.1777 | [0.0080, 0.0113] | 0.5539 / 0.5264 |
| Closing spread | 11,476 | 0.2690 | 0.2499 | [0.0166, 0.0214] | 0.7358 / 0.6930 |
| Closing total | 11,496 | 0.2600 | 0.2499 | [0.0083, 0.0119] | 0.7145 / 0.6930 |
| First-half winner | 0 | — | — | [—, —] | — / — |

First-half winner forecasts have no matched historical first-half prices in this collection, so their market comparison is unavailable. Their all-game Brier is 0.2024, log loss 0.5864. A strong hit rate alone cannot prove a first-half pricing edge.

| Holdout | Type | Games | Our Brier | Closing Brier |
|---|---|---:|---:|---:|
| 2024–25 | Moneyline | 5,647 | 0.1850 | 0.1769 |
| 2024–25 | Closing spread | 5,762 | 0.2661 | 0.2499 |
| 2024–25 | Closing total | 5,762 | 0.2594 | 0.2499 |
| 2025–26 | Moneyline | 5,524 | 0.1896 | 0.1785 |
| 2025–26 | Closing spread | 5,714 | 0.2720 | 0.2500 |
| 2025–26 | Closing total | 5,734 | 0.2606 | 0.2500 |

For a separate price check, select the model's favored side only if its probability exceeds the actual offered sportsbook break-even price by at least three percentage points. This uses a fixed rule, with no threshold search. Results use the original American odds and a one-unit stake per settled selection; this is not a Kalshi or parlay return forecast.

| Type | Selections at ≥3pp edge to offered price | Historical ROI | 95% CI |
|---|---:|---:|---|
| Moneyline | 4,504 | -3.6% | [-5.9%, -1.3%] |
| Closing spread | 8,100 | -4.9% | [-6.8%, -2.8%] |
| Closing total | 6,701 | -5.7% | [-7.8%, -3.3%] |

## Are the 75–95% legs calibrated?

These are empirical reliability tests, not a guarantee from the word “calibrated.” Model is the average forecast; actual is the settled hit rate. Read the observed gap and confidence interval as well as the sample size. A production probability bucket requires at least 200 unique games and a 95% interval for its calibration gap entirely within ±4 percentage points. It also needs paired market superiority for that bet type. See [validation gates](validation_gates.json). The main tables below restrict to games with paired closing prices for that full-game type, so unpriced mismatches do not inflate the evidence. First-half rows are restricted to games with full-game moneyline prices; this supplies a comparable game universe, not a first-half market benchmark.

| Type | Bucket | Rows / unique games | Model | Actual hit rate | Actual minus model, 95% CI |
|---|---|---:|---:|---:|---|
| Moneyline | 75%-80% | 1,194 / 1,194 | 77.5% | 74.5% | [-5.2%, -0.7%] |
| Moneyline | 80%-85% | 1,128 / 1,128 | 82.5% | 78.5% | [-6.5%, -1.8%] |
| Moneyline | 85%-90% | 1,088 / 1,088 | 87.5% | 83.5% | [-6.3%, -1.8%] |
| Moneyline | 90%-95% | 1,037 / 1,037 | 92.5% | 88.3% | [-6.1%, -2.4%] |
| First-half winner | 75%-80% | 1,062 / 1,062 | 77.4% | 74.3% | [-5.7%, -0.5%] |
| First-half winner | 80%-85% | 840 / 840 | 82.4% | 77.0% | [-8.3%, -2.7%] |
| First-half winner | 85%-90% | 547 / 547 | 87.2% | 81.2% | [-9.4%, -2.5%] |
| First-half winner | 90%-95% | 317 / 317 | 92.3% | 86.1% | [-9.7%, -2.4%] |
| Synthetic alt spread* | 75%-80% | 2,619 / 2,619 | 77.5% | 71.1% | [-8.1%, -4.6%] |
| Synthetic alt spread* | 80%-85% | 2,313 / 2,313 | 82.5% | 76.2% | [-7.9%, -4.5%] |
| Synthetic alt spread* | 85%-90% | 2,119 / 2,119 | 87.5% | 81.4% | [-7.8%, -4.4%] |
| Synthetic alt spread* | 90%-95% | 1,872 / 1,865 | 92.5% | 87.8% | [-6.2%, -3.2%] |
| Synthetic alt total* | 75%-80% | 6,510 / 6,510 | 77.6% | 77.8% | [-0.8%, 1.2%] |
| Synthetic alt total* | 80%-85% | 7,514 / 5,768 | 82.6% | 82.3% | [-1.1%, 0.5%] |
| Synthetic alt total* | 85%-90% | 9,572 / 6,131 | 87.6% | 88.1% | [-0.2%, 1.1%] |
| Synthetic alt total* | 90%-95% | 14,110 / 8,337 | 92.7% | 92.6% | [-0.5%, 0.4%] |

*Synthetic alternate spreads/totals use a fixed, outcome-independent threshold grid. They test the score distribution at high probabilities. They are **not captured historical alternate-line offers**, and repeated thresholds on one game are not independent trials. Gap intervals resample whole games with their thresholds kept together. No alternate-line edge over the market is established by these rows. All market-covered buckets, including 95–100%, are in [reliability_market_covered.csv](reliability_market_covered.csv). The broader universe, including unlined games, is in [reliability.csv](reliability.csv). Closing spreads/totals mostly price around 50%, so their high-probability bins are generally sparse.

Opening week deserves its own check. Here “early” means at least one team has fewer than five current-season games, not just November dates:

| Type | Bucket | Rows / unique games | Model | Actual hit rate | Actual minus model, 95% CI |
|---|---|---:|---:|---:|---|
| Moneyline | 75%-80% | 192 / 192 | 77.5% | 84.9% | [2.1%, 12.0%] |
| Moneyline | 80%-85% | 183 / 183 | 82.6% | 91.3% | [4.4%, 12.4%] |
| Moneyline | 85%-90% | 160 / 160 | 87.4% | 96.2% | [5.7%, 11.4%] |
| Moneyline | 90%-95% | 86 / 86 | 92.1% | 97.7% | [2.0%, 8.1%] |
| First-half winner | 75%-80% | 177 / 177 | 77.5% | 84.7% | [2.2%, 12.3%] |
| First-half winner | 80%-85% | 118 / 118 | 82.2% | 89.8% | [1.7%, 12.6%] |
| First-half winner | 85%-90% | 46 / 46 | 87.3% | 87.0% | [-11.2%, 8.3%] |
| First-half winner | 90%-95% | 10 / 10 | 91.7% | 90.0% | [-21.8%, 8.7%] |
| Synthetic alt spread* | 75%-80% | 431 / 431 | 77.5% | 87.0% | [6.5%, 12.6%] |
| Synthetic alt spread* | 80%-85% | 375 / 375 | 82.5% | 91.2% | [5.8%, 11.4%] |
| Synthetic alt spread* | 85%-90% | 299 / 299 | 87.4% | 96.0% | [6.3%, 10.6%] |
| Synthetic alt spread* | 90%-95% | 212 / 205 | 92.2% | 98.6% | [4.8%, 7.7%] |
| Synthetic alt total* | 75%-80% | 1,015 / 1,015 | 77.6% | 78.8% | [-1.3%, 3.8%] |
| Synthetic alt total* | 80%-85% | 1,188 / 1,166 | 82.6% | 82.2% | [-2.5%, 1.7%] |
| Synthetic alt total* | 85%-90% | 1,473 / 938 | 87.6% | 88.7% | [-0.5%, 2.6%] |
| Synthetic alt total* | 90%-95% | 2,211 / 1,448 | 92.7% | 92.6% | [-1.2%, 0.8%] |

The model has fitted probability distributions and measurable calibration results. It should be called sharp only where both reliability and a price advantage survive held-out testing. Current roster-snapshot use differs from historical participation-based continuity, so opening-week predictions are research outputs even if a pooled bucket passes.

## Nov 3 tickets: final grading

There were **15 unique Nov 3 CBB contracts: 13 wins, 2 losses, 0 pending**. Repeated contracts across tickets are counted once here. There are also 5 unique future-dated CBB contracts on those tickets; they belong to Nov 4 games, so they are kept separate. First halves settle independently of full-game results. The original logged probabilities averaged 87.8% versus 86.7% realized; original Brier was 0.0957. The reconstructed model's Brier was 0.1712, log loss 0.5313.

The losing Nov 3 contracts were:

- `KXNCAAMBGAME-26NOV03UNFCBU-CBU`: recorded p 86.0%, reconstructed p 82.5%.
- `KXNCAAMBTOTAL-26NOV03UNFCBU-148`: recorded p 71.0%, reconstructed p 58.1%.

Those two outcomes share California Baptist's game, illustrating why leg counts overstate independent evidence. This small check favors the original largely market-derived probabilities over our reconstruction. It is not evidence for increasing stakes.

**Timing limitation:** the new model was built after Nov 3 results. Original bet selection and recorded probabilities are prospective records; our reconstructed Nov 3 probabilities are retrospective, using pregame-only numerical inputs. Calling that a prospective test of this new model would be false. The real first prospective model check starts with saved forecasts made before future tips. Full grading and ticket exposures are in [nov3_grades.csv](nov3_grades.csv) and [nov3_grades.json](nov3_grades.json).

The latest retained read-only capture is [scores_20261104T163920160500Z.json](scores_20261104T163920160500Z.json), taken 2026-11-04T16:39:20.160628+00:00. It contains 582 side forecasts and 0 unresolved mapping errors. Each row records whether capture preceded tipoff. This is paper evidence; future outcomes have not been used to score it.

## Daily use

Run from the repository root (Python packages: requests, numpy, scipy, pandas, pyarrow; pytest for checks):

```bash
# First collection; historical releases and closing batches are cached/resumable.
python3 research/cbb/collect.py --through 2026-11-04
python3 research/cbb/collect_odds.py

# Refresh opening-week results/box scores, then rebuild forecasts and validation.
python3 research/cbb/collect_current.py --through 2026-11-04
python3 research/cbb/prepare.py
OPENBLAS_NUM_THREADS=1 python3 research/cbb/model.py --through 2026-11-05
OPENBLAS_NUM_THREADS=1 python3 research/cbb/evaluate.py

# Capture today's markets, fetching markets for ONE event at a time.
python3 research/cbb/score_kalshi.py --date 2026-11-04
python3 research/cbb/score_kalshi.py --event KXNCAAMBGAME-26NOV04NDSUSMC

# Recheck original tickets; outputs stay in research/cbb.
python3 research/cbb/grade_nov3.py
python3 -m pytest -q research/cbb/test_cbb.py
```

Advance the dates for subsequent days. `collect.py --refresh-current` refreshes current-season roster/release receipts while retaining older raw versions. A roster first seen later that day enters the next day's conservative daily fit. Run `collect_current.py` to fill box scores that have not yet reached the archive. The current schedule and roster release season are explicitly 2026–27; roll that configuration forward for a new season.

The scorer covers `KXNCAAMBGAME`, `KXNCAAMBSPREAD`, `KXNCAAMBTOTAL` and `KXNCAAMB1H`, and emits YES and NO with `model_p`, reported ask, edge, exact game, source and eligibility reasons. It rejects ambiguous team matches, mismatched strike text and explicitly zero-size asks. First-half ties get their own probability. Pregame scores for games already started are labeled ineligible; there is no live model here. Settled 0/1 quotes are not treated as executable asks. A displayed price does not establish available depth for a future order.

Daily builders can join the scorer's output by `(ticker, side)` and use `model_p` as their probability input. Admit only `eligible=true`, never replace a rejected/missing forecast with an ask-derived p. The scorer currently requires reliable probability buckets, a demonstrated OOS market advantage, adequate team history, at least 85% probability and at least three points of edge; it blocks unvalidated opening-week roster effects. A disagreement over 15 points requires a news review. These are research admission gates, not profitability guarantees. Use at most one leg per game until same-game joint probabilities are independently validated; do not multiply related CBB marginals as though independent.

Existing builders and frozen lists were not edited. This is a scorer handoff, not an automatic change to the live betting system. All network calls are read only, and the CBB client refuses non-GET methods or portfolio endpoints. No bets were placed, no server/recorder restarted, and no files deleted. Changes are committed locally only.

## Verification

Fourteen focused tests pass, covering quote independence, exact integer thresholds, halftime ties, ambiguous/wrong-date mapping, future-roster exclusion, earlier-day restrictions and GET-only operation. The [offline integrity audit](audit.json) verifies every retained raw/batch checksum, 50,862 earlier-day team-count checks, unchanged hashes for all four original Nov 3 bet files, agreement between ESPN finals and Kalshi settlements for all 15 graded unique Nov 3 contracts, and both sides of all 291 captured Nov 4 markets. The final capture has no unresolved mapping errors. Run `python3 research/cbb/audit.py` to reproduce that audit.
