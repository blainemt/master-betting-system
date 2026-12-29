# Round 18 — NHL player-points NO

The strongest counterargument to the apparent model advantage is that these are already-exposed, ticket-selected legs from only four nights. Both overall uncertainty intervals cross zero, and the original extract missed later losses. This is not evidence of a deployable edge. **Verdict: DONE as an exposed measurement; confidence: high in the reproduced counts and arithmetic, low that the observed advantage generalizes.**

We preregistered the inclusion and scoring rules before aggregation. The [refreshed result](results_refreshed.json) contains **381 unique settled recorded model/ask comparisons across 51 ticker-identified games and 4 recorded dates**, November 21, 25, 27 and 28. All 381 are associated with at least one recorded placed ticket; the all-paired and ticket-associated subsets therefore coincide in the checked sources. This is **381 exposed real-Kalshi comparisons, not 381 independent held-out OOS comparisons**: the selection and some outcomes were already known, and forecast/quote chronology was not independently authenticated. There were **0 independently verified held-out OOS comparisons**. Unique contract-side legs, not repeated ticket occurrences, are the unit.

The model averaged **88.45%**, the legs hit **336/381 = 88.19%**, and the recorded asks averaged **85.43%**. Model minus ask Brier was **−0.00158 [−0.00426, +0.00208]**; model minus ask log loss was **−0.00710 [−0.01697, +0.00452]**. Negative favors the model. These are paired differences, not return on a trade. Intervals are percentile bootstraps resampling whole recorded dates, 10,000 draws with seed 18; only four nights make them fragile. The ask is the side price recorded in a source leg file, not a verified standalone fill or the combo's executable per-leg price. The original collector can supplement missing fields from other files; every included p/ask pair matches at least one original record, but not necessarily the particular placed-ticket record. Each included row's recorded date agrees with its ticker date. The source `live` flags are false for all 381; that flag alone does not independently prove pregame timing.

| Recorded line | Legs / games / nights | Model / hit / ask | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---|---|---|
| NO 2+ | 320 / 51 / 4 | 87.68% / 87.19% / 84.65% | −0.00129 [−0.00482, +0.00308] | −0.00618 [−0.02042, +0.01037] |
| NO 3+ | 59 / 30 / 4 | 92.33% / 93.22% / 89.46% | −0.00302 [−0.00687, −0.00095] | −0.01070 [−0.03693, +0.00422] |
| Other | 2 / 1 / 1 | 96.01% / 100% / 91.50% | −0.00580; CI unavailable | −0.04822; CI unavailable |

The NO 3+ split has an apparently favorable Brier interval, but its log-loss interval crosses zero; this exposed subset is not a preregistered held-out pass. The previous Ideas Bot counts are not reproduced by this refreshed scope and must not be copied as today's result.

| Matched p_method | Legs / games / nights | Model / hit / ask | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---|---|---|
| raw-uncalibrated | 252 / 38 / 3 | 88.79% / 90.48% / 85.52% | −0.00336 [−0.00582, +0.00003] | −0.01347 [−0.02682, +0.00056] |
| unknown | 129 / 25 / 2 | 87.79% / 83.72% / 85.25% | +0.00189 [−0.00062, +0.00320] | +0.00533 [−0.00119, +0.00871] |

There were **0 identified blend** and **0 identified ask-fallback** observations under the exact p/ask matching rule; unknown is not proof either route was absent. The runtime's [calibration fallback](../../../engine/tail_runtime.py#L37) returns `raw-uncalibrated` when neither an exact fit nor a same-league book-strike proxy exists. The checked [calibrator file](../../../data/engine/tail_calibrator.json) has no NHL points fit and its NHL shots entry has no book-strike proxy; this supports the ledger's description for this runtime path, not a claim about every production path.

The original [snapshot analysis](results.json) had **339 legs, 48 games and 4 dates**, with 301 hits; its Brier difference was −0.00234 [−0.00651, +0.00208] and log-loss difference −0.01031 [−0.02614, +0.00452]. After seeing the snapshot and the ledger's later named losses, we preregistered a disclosed [refresh addendum](PREREG.md), then requested public market records for all **48** initially nonbinary in-scope records with p and ask. **42** were final binary results, **35 NO and 7 YES**; the other **6 were scalar** and were excluded. This is not a blinded discovery. The complete response records and UTC capture times are in [settlement_refresh.json](settlement_refresh.json). The broader source contains no additional valid-p/ask in-scope pending rows in that extract; this does not prove complete exchange or ticket coverage.

The requested November 28 ticket killers are below. Probabilities and asks are the values in the named ticket's leg file; a dash means that file does not contain the value. Each result is a loss on NO. The ticker-only UCDHPLBAM file does not contain Lapierre's model, ask or method, so safe47's values must not be silently copied onto it. A blank `p_method` is labeled unknown even when a ledger narrative describes the broader route.

| Player and NO line | Placed ticket | Model p | Recorded ask | p_method | Result |
|---|---|---:|---:|---|---|
| Jack Eichel 3+ | NHL C3 | 0.8990 | 0.89 | raw-uncalibrated | loss |
| Mitch Marner 2+ | BIG250 | 0.7383 | 0.73 | unknown | loss |
| Mitch Marner 2+ | BIG500 | 0.7383 | 0.73 | unknown | loss |
| Mitch Marner 2+ | BIG750 | 0.7383 | 0.73 | unknown | loss |
| Darren Raddysh 2+ | NHL E | 0.8540 | 0.85 | raw-uncalibrated | loss |
| Hendrix Lapierre 2+ | safe47 | 0.9542 | 0.93 | raw-uncalibrated | loss |
| Hendrix Lapierre 2+ | UCDHPLBAM | — | — | unknown | loss |
| Logan Cooley 2+ | NHL A | 0.8380 | 0.78 | raw-uncalibrated | loss |
| Brock Nelson 3+ | eve BIG | 0.9635 | 0.92 | unknown | loss |
| Brock Nelson 3+ | eve BB | 0.9635 | 0.92 | unknown | loss |
| Artturi Lehkonen 2+ | NHL T2 | 0.8036 | 0.74 | raw-uncalibrated | loss |

Ticket links, additional occurrences, exact probabilities, and per-record source hashes are in [results_refreshed.json](results_refreshed.json). The individual prices are recorded estimates, not leg fills. [verify.py](verify.py) independently checks source hashes, unique counts, game/date counts, score arithmetic and refreshed settlement outcomes; [analyze.py](analyze.py) contains the bootstrap. Scalar contracts were never counted as wins or losses.

**Next:** leave this segment OPEN, capture an unselected, timestamped prospective cohort and measure both proper scores against exact native asks over many nights; separately proceed to the queue's P2 probability-path work, including its rollback switch and required checks. No model or policy was promoted, and no production code, registry or gate was changed. No bets, orders, RFQs, spending or Firecrawl calls were made.

VERDICT_SUMMARY: DONE; 381 exposed real-Kalshi comparisons across 51 games and 4 dates, 0 independently verified held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
