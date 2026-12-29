# Head coach — another zero-eligible test is not a market score

Round 137 correctly rejected 816 CBB public-split pairs without a pre-tip receipt, but did not reach a real-price test. This round changed the drill to a precommitted CBB short-rest/total hypothesis and captured native Kalshi listings before the games. It still produced **zero eligible priced games**. That is a coverage failure, not a profitable model and not evidence that the market is efficient. Next drill: prospectively preserve a complete timestamped CBB schedule and team-ID history, plus native listings and sized order books, then test a separately preregistered factor on a new slate. Do not re-run these same rows or enter a protected forward cohort.

**Verdict: NEEDS_FORWARD_DATA; no model change promoted.** Confidence is high in the recorded exclusion arithmetic; confidence in source completeness, signal prevalence, execution and economic effect is unknown. The [coaching prompts](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `0c5143fe3`; the [capture code](capture.py) was separately committed as `370605bc1` before source capture. Discovery was qualitative prior work; this single previously seen slate is outcome-forward, but not independent blind-slate confirmation. Firecrawl's sealed forward pool was not accessed, so this is a supplementary team-level CBB price study, not a result for F1–F6.

## Capture and funnel

At **Nov 30, 11:57 p.m. PT**, the paper-only GET captured the Dec 1 Eastern schedule and active full-game winner and total listings. The prior-game feature read only five local parquet columns: game ID, start, final indicator and the two team IDs. It did not read scores. There were 15 previous-day final games in that source under the fixed date filter. This is an observed source count, not a completeness guarantee.

| Sequential result | Count |
|---|---:|
| ESPN pregame schedule entries | 65 |
| Native winner / total event suffixes on target date | 56 / 56 |
| Shared winner + total event suffixes | 56 |
| Excluded: fewer than two valid winner-team quote rows | 8 |
| Excluded: no unique schedule/team-name match | 5 |
| Excluded: no team with qualifying previous-day start in the source | 43 |
| Eligible sized total order books, priced forecasts, settled outcomes | **0 / 0 / 0** |

The 43 exclusions apply only after the two preceding identity gates; the other 13 games have unknown rest eligibility. A prior-game start must be 12–36 hours before the next scheduled tip; that is an imperfect recovery proxy and depends on source coverage and revision history. No target order-book request was made, because no game reached that gate. Therefore native listing retrieval did **not** establish a usable total ask, available depth, executable decision or after-fee economics. No bets, orders, RFQs or tickets were made.

Two fixed ±0.10 log-odds scenarios were planned, 0 of 2 scored. Effect size, confidence intervals, p-values, BH/BY q-values, model-versus-ask Brier and log loss, calibration, ROI and +1¢ stress are **unknown**, not zero. A game- and date-cluster inferential test requires at least 30 settled games across 10 PT dates; this one-slate pilot cannot satisfy it. No prices or outcomes were simulated or replaced with sportsbook data. No target settlement may be examined before noon PT Dec 5 and all preregistered authentication gates; with an empty cohort, there is nothing to grade.

The [capture summary](capture_summary.json) retains request timing, response byte counts and hashes, selected rows and exclusion counts. The independent [verification](verification.json) confirms the internal count partition, code/protocol hashes, three successful responses and no order-book calls. **Raw schedule and listing responses were not retained**: their hashes alone cannot reproduce the mapping or verify source content. The local input snapshot was not hashed, so later source changes prevent a fully independent replay. These are material custody weaknesses to fix before the next capture; the verifier does not independently validate event identity, previous-day source completeness, venue rules or fills.

## Scoreboard and long-ticket readiness

| Sport / market | Independently forecast, native-sized, settled legs | Model / ask log loss, calibration | ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB totals, short-rest proxy, OVER and UNDER | 0 | Unknown / unknown | Unknown / unknown |
| NFL, NHL, CFB, NBA, MLB and other types | Not newly assessed | Unknown | Unknown |

Previous selected mixed-sport Nov 13–15 reference: n=473, model/ask log loss **.375/.313** and hit/model/ask **89.6%/79.8%/90.6%**. It is exposed history and not a CBB result. Newly graded model legs in 75–<85% / 85–<95% buckets: **0 / 0**. Round-built >=750x paper constructs / authenticated maker prices / proven +EV / settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide counts and actual fill haircut are unknown. Gross 750x and 1000x require joint chances above **0.133333% and 0.100000%**, respectively, before fees. No calibrated joint or 99%-versus-50% gap was established.

**Original claim [OURS, OPEN]:** A short-rest team's total-price bias may change sign with whether its opponent also has compressed recovery, because slower pace and worse defensive execution can offset. Falsify using a new preregistered, fully timestamped, multi-date CBB cohort, both directions and asymmetric-rest interaction, exact sized native asks, independently authenticated terminal settlement, game/date clustering, correction over all tested coefficients, fee `0.07*P*(1-P)` and +1¢ stress. This is a hypothesis, not a measured effect. Novelty across all lanes is unknown. Shared playbook and global feature-universe files are outside this lane's authorized write scope.

For broad context, 711 accessible direct prior-round reports were read as bytes (ordered path/NUL/content SHA-256 `9a79473180bc2ea7e59026163af7702b6a27adb135f0f79a65f0d9782f521a37`); that is not an independent substantive reanalysis of each one. No protected holdout or real-bet data was read; no frozen list or other prereg was modified; no daemon, app or watchdog was touched; no files were deleted and no push was made.
