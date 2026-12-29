# Head coach: a better audit is still not a winning model

R147 checked frozen ladder wording and exposed five unresolved Clippers labels, but it produced no settlement, calibrated forecast, or market edge. R144 already checked workload scenarios at quoted costs. The next useful drill is to quantify how fragile the existing R140 test is under every possible game-result pattern, then grade its real frozen cohort only after the gate. Do not mistake a favorable pattern among five games for proof.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high in the enumerated arithmetic, subject to the saved prices and the check described below; confidence in any economic edge is unknown. This cycle opened **zero** economic preregistrations, scored **zero** economic tests, formally reports **four** open studies and promoted nothing. Formal WAITING reports do not score, close or retire a study. The [diagnostic plan](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed in `e7bb7d9fc` before computation.

## What five games can and cannot say

R140 prospectively froze five sized native Kalshi NBA total books on Dec 1: factor A (at least one team with 170+ previous starter minutes) has two games; B (at least one team with 145 or fewer) has three; C (both 165+) has none. Workload proxies are not direct fatigue measurements. Its speculative fixed forecasts shift the market midpoint by ±3 percentage points; they are not trained or calibrated probabilities.

[The offline program](scenario.py) enumerated all **32 logically possible** YES/NO result assignments across the five physical games, and de-duplicated the assignments relevant to each factor. No target results were fetched, examined, or inferred. The table counts possible binary patterns, not likely outcomes, observed results, p-values or independent experiments. A model condition means its fixed sign beats **both** the YES ask and midpoint in **both** aggregate log loss and Brier. The economic condition means the direction's corresponding side has positive hypothetical aggregate paper ROI after the original +1¢ stress and fee proxy. There are no outcomes or empirical CIs here.

| Factor / fixed direction | Games / distinct possible patterns | Model condition | Positive stressed ROI | Both conditions |
|---|---:|---:|---:|---:|
| A / minus, NO | 2 / 4 | 2 | 1 | 1 |
| A / plus, YES | 2 / 4 | 1 | 1 | 1 |
| B / minus, NO | 3 / 8 | 4 | 4 | 4 |
| B / plus, YES | 3 / 8 | 4 | 4 | 4 |
| C / both directions | 0 / 0 | Not defined | Not defined | Not defined |

Across the imagined patterns, stressed ROI ranges from **−100% to +93.24%** for A/NO, **−100% to +81.02%** for A/YES, **−100% to +89.58%** for B/NO, and **−100% to +84.92%** for B/YES. None of these is a realized or expected return. The saved fee convention is `0.07 × p × (1 − p)` per contract, recalculated at the stressed ask; no stressed price was excluded. Actual fee rounding, depth persistence and fills are not established.

These ranges reinforce a concrete danger: either sign can look good on a handful of games, and the same actual games will determine both signs and opposing sides. The 32 assignments are not equally likely by assumption; the counts do not estimate the chance of a false discovery. Regardless of which outcome occurs, one captured date and five games cannot meet R140's original **100-game, 10-date**, independent-replication and other promotion requirements. Its fixed seven-date validation window also cannot meet the ten-date requirement without a separately preregistered extension; no extension was opened.

The [results](scenario_results.json) include the pregame cohort SHA-256, log-loss and Brier gain ranges, ROI ranges, and empty factor. Built-in arithmetic and 32-assignment checks passed. [A separate offline comparison](verify.py) passed **32 numerical checks** against the original scorer on one explicitly fabricated five-game vector and checked its 12-slot family and empty C. This is a numerical cross-check, not independent verification of actual scores, contract terms, finality, price execution, or inference machinery. R140's scorer itself writes to the older round directory and its original finality guard is insufficient by itself; use an independently validated grader and preserve unknowns after the gate. No actual sign-flip or BH/BY economic tests ran this round; R140 retains its original 12-slot family and p=1 placeholders where required.

## Four original studies remain open

| Protocol | Frozen sample | Earliest gate, PT | Status |
|---|---:|---|---|
| [R137 adjacent ladders](../round_137/PREREG.md) | 286 pairs / 8 games | Dec 2, 4:00 AM | WAITING; verify event, exact terms, participants and final venue settlement. |
| [R138 recovery and altitude](../round_138/PREREG.md) | 4 overlapping factor-side rows / 1 game | Dec 2, 1:30 AM | WAITING; verify winner terms, finality and identity. |
| [R139 previous game script](../round_139/PREREG.md) | 8 factor-side rows / 4 games | Dec 2, 4:00 AM | WAITING; establish historical full-game terms and settlement. |
| [R140 starter workload](../round_140/PREREG.md) | 5 games | Dec 2, 4:00 AM | WAITING; verify normal finals and exact venue total settlements. |

The clock gate is necessary, not proof of finality. After each original gate, retain every missing, canceled, void, disputed and nonbinary case; apply the original game/date clustering, prices, stress and multiple-test family. Do not inspect the Dec 8–14 holdout or the separately sealed cohorts. R147's five unmatched literal Clippers labels remain unresolved by this round. This round does not authenticate historical rule versions or actual fills.

## Scoreboard and paper parlay readiness

| Sport / market | Newly scored legs | Model / market log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA winners (R138–139) | 0 | Unknown; awaiting finals | Unknown / unknown |
| NBA totals (R140) | 0 | Unknown; awaiting finals | Unknown / unknown |
| NBA spread, total, player-points ladders (R137) | 0 | Unknown; awaiting finals | Unknown / unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

The previously exposed, selected Nov 13–15 mixed-sport benchmark is 473 legs: model/ask log loss approximately **0.375 / 0.313** and hit/model/ask **89.6% / 79.8% / 90.6%**. It is neither new OOS evidence nor a sport-specific score. New 75–<85% / 85–<95% model legs graded: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker payouts / positive EV proven / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint chance and fill haircut remain unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**; joint-to-break-even and real-fill EV are unknown. No 99%-versus-50% opportunity is established.

Next round, after original gates and once venue settlement is final, score the eligible frozen cohorts with independent identity, terms, normal-final and outcome checks; prioritize closing these studies over opening new ones. Respect all seals and the lane cap. No bets, orders, RFQs or venue tickets were placed, and no production service or model was changed.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; four studies reported WAITING, zero new economic preregs or settled tests; 32 hypothetical result assignments show that both model directions can appear favorable in tiny samples; no promotion.
