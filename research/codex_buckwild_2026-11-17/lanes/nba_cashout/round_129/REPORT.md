# Head coach: update the game clock, but stop calling it a cash-out edge

Round 128 worked hard on a halftime scoring feature and found no reliable lift. The weakness was that it spent another round on a small variation without quantifying how stale an earlier survivor forecast can become. This round measured the actual change between first-quarter and halftime game-state forecasts on the same games. Next, drill a custodied, timestamped conditional joint forecast against a full-position native bid; no amount of synthetic forecasting identifies a sale price.

**Verdict: NOT_GO for a cash-out rule or model promotion; NEEDS_FORWARD_DATA for NBA and NFL sale economics.** The forecast-clock comparison passed its fixed developmental gate, but it uses previously exposed historical games and no venue prices. That later scores help predict a later outcome is expected; the useful result is the scale under these specific models, not a newly discovered betting edge. The [preregistration](PREREG.md) was committed as `6c8a7e2de` before this test.

## The drill

For games where the home team led after Q1, fit two fixed logistic winner models on 951 discovery games from the available 2022–24 seasons. The first uses Q1 margin and total; the second uses halftime margin and total. Target is the home winner including overtime. Both are evaluated on identical games in later historical seasons. A Q1 lead is a synthetic game state, not evidence of an official settled leg. Dates and split, regularization, feature choices and two-sided inference were set in advance. Available 2021–22 play-by-play was absent and 2022–23 incomplete. Historical validation had been exposed by prior research and is not an independent prospective test.

| Historical validation season | Games / dates | Q1 → halftime log loss | Improvement; game-cluster 95% CI | Mean absolute forecast revision |
|---|---:|---:|---:|---:|
| 2024–25 | 574 / 155 | .590863 → .506315 | +.084549 [+.053769, +.115464] | 13.62 percentage points |
| 2025–26 | 564 / 158 | .592582 → .467856 | +.124726 [+.095087, +.154869] | 14.41 percentage points |
| Pooled | 1,138 / 313 | .591715 → .487254 | +.104461 [+.083321, +.125361] | 14.01 percentage points |

The pooled date-cluster interval was [+.082708, +.126000]; two-sided date sign-flip p=.000050 and local BH q=.0000833, BY q=.0001903. Pooled Brier improved .202614 → .161432. Home wins were 70.47% of games; mean Q1 and halftime forecasts were 72.84% and 71.67%, or observed-minus-predicted −2.36 and −1.20 percentage points. Local family **m=5**, with three predictive tests run and two unavailable economic tests inserted as p=1 for multiplicity only. The wider adaptive test count is unknown. Sign flips assume date-cluster symmetry; intervals condition on the fitted models and do not capture training uncertainty, repeated teams, prior search, revisions or timestamp errors.

Averages measure a revision between two differently fitted models; they are not a direct estimate of the profit from repricing, a calibrated forecast for a combo, or proof that the historical Q1 forecast was actually published. The halftime inputs could not have been used at the first-quarter clock. No calibration or log-loss comparison to a native market ask can be made from these records. [Study](study.py) stores the source hashes, filters and fixed inference in [results](results.json); separate [reconciliation](verification.json) passed 22/22 arithmetic, multiplicity and prereg-byte checks, without independently verifying the source, stochastic calculations, venue clocks, finality or execution.

## Actual cash-out economics

Qualified contemporaneous NBA and NFL survivor-combo bid / forecast / settlement observations: **0 / 0** in this round. Thus effect, confidence intervals, fee-adjusted ROI, actual pricing and a fitted `k` are unknown. No new account, market or archive collection was performed. The three NFL tickets in the motivating case produced a real profit after sale but their outcome is selected hindsight, not an estimate of a repeatable sale edge. The 0.98/0.77/0.50 entry haircuts are not sell bids. Fee proxy is `0.07 × P × (1−P)` per contract, actual schedule and rounding unverified; no executable price means the −1¢ exit and +1¢ entry stresses cannot be evaluated.

The round 59 [forward collector](../round_59/collector.py) and [protocol](../round_59/FORWARD_PREREG.md) already exist, with a future first-tip guard; they were not deployed or used here. A future eligible sample needs a deterministic fixed roster and slot, official selected-side finality, independently custodied and timestamped correlation-aware joint probability, full-size native bid, eventual settlement, missing-slot accounting, and game-connected/date clustering. Separate NBA and NFL two-sided tests and independent validation must precede a sell threshold. An independently timed forecast is essential: simply recomputing one after outcomes cannot establish what was known at the sale time.

## Scoreboard and next claim

| Sport / market | Model vs native ask log loss and calibration | Fee-adjusted paper ROI at actual ask / +1¢ |
|---|---|---|
| NBA synthetic Q1-survivor / winner | Unknown; no native ask or prequote custody | Unknown |
| NBA and NFL actual survivor combo | Unknown; no eligible bid/forecast pair | Unknown |
| Other sports / types | Not newly assessed | Not newly assessed |

New independent 75–<85% / 85–<95% graded legs: **0 / 0**. Round-built ≥750x paper constructs / maker-priced / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts and model joint vs actual fill-implied chance are unknown. Before fees, 750x and 1000x require **0.133333% and 0.100000%** hit chances; the gap to a calibrated joint is unknown. Previously exposed Nov 13–15 mixed-sport selected legs are context only: n=473, model/ask log loss .375/.313, observed/model/ask 89.6%/79.8%/90.6%. The [round scoreboard](SCOREBOARD_ENTRY.md) is appended to the shared scoreboard.

**[OURS, OPEN]** In a survivor portfolio, a sale screen using a stale conditional joint forecast can reverse its direction after a genuinely timed game-state update, even if the quoted bid does not change. Falsify on a preregistered independent NBA/NFL cohort by comparing decisions under both custodied forecasts against the same sized bid and settlement, with fees, clustering and both directions. This round measured only winner forecast revisions; it does not establish decision reversals or profit. Six blind spots are recorded in the coaching file. The explicit round-only write boundary excludes generic shared playbook and feature-universe changes.

The 655 top-level prior reports present at inventory were read programmatically as text and hashed; relevant lane reports were reviewed in detail, not every report individually analyzed. Paper only: no bets, orders, RFQs, tickets, venue calls, protected-service edits, held-out reads, deletion or push. No model change was promoted.
