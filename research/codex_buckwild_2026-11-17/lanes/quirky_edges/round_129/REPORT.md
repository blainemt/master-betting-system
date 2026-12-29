# Head coach: stop confusing a pattern with a price

Round 128 tested opponent venue contrasts, but all ten failed its gate and the apparent player pool was selected after games. It added no executable advantage. This round drilled whether five pregame shapes in a visitor's own recent game history improve an average-based assist forecast. Next: establish a time-custodied active-player universe and source-completeness audit, then evaluate a separately frozen forecast against actual sized native Kalshi asks. Do not deploy a replay result.

**Verdict: NOT_GO for all ten developmental tests; NEEDS_FORWARD_DATA for the economic question.** No feature passed the prespecified BY q < .10 gate and none was promoted. [Preregistration](PREREG.md) was committed as `381cb30fa6c24005fcc920b165143351903aee51` before running the study. Prior seasons were repeatedly examined in earlier rounds, so these are developmental replays rather than fresh independent out-of-sample proof. Archive-wide novelty of the five ideas is unverified.

Using 2023–24 for fitting, the study added each feature to a baseline of previous assist mean, minutes mean, smoothed threshold frequency and team assist mean, then evaluated on 2024–25 and 2025–26 separately. Each feature uses only the player's appearances in the preceding ten valid team games, at least eight appearances, and targets visiting players' 3+ and 5+ assist outcomes. All ten comparisons use **15,407 appearances / 2,141 games / 289 dates**, comprising 7,570 / 1,068 / 144 in 2024–25 and 7,837 / 1,073 / 145 in 2025–26. Intervals resample dates and hence preserve all players and games on each sampled date. Positive gain means lower challenger log loss.

| Feature / target | 2024–25 gain | 2025–26 gain | Pooled gain [95% date-cluster CI] | BH / BY q |
|---|---:|---:|---:|---:|
| Recent assist momentum / 3+ | +.000921 | +.000731 | +.000824 [+.000316, +.001328] | .044 / .158 |
| Assist dispersion / 3+ | +.000155 | +.001048 | +.000609 [−.000138, +.001352] | .429 / 1 |
| Assist lag-one / 3+ | +.000153 | −.000056 | +.000047 [−.000136, +.000225] | 1 / 1 |
| Assist concentration / 3+ | +.000090 | −.000554 | −.000237 [−.000613, +.000153] | .747 / 1 |
| Minutes dispersion / 3+ | +.000015 | +.000028 | +.000022 [−.000177, +.000215] | 1 / 1 |
| Recent assist momentum / 5+ | +.000701 | +.000894 | +.000799 [+.000250, +.001359] | .045 / .162 |
| Assist dispersion / 5+ | −.000611 | +.000200 | −.000198 [−.001203, +.000795] | 1 / 1 |
| Assist lag-one / 5+ | −.000086 | −.000023 | −.000054 [−.000103, −.000006] | .146 / .527 |
| Assist concentration / 5+ | +.000498 | +.000213 | +.000353 [+.000077, +.000637] | .102 / .367 |
| Minutes dispersion / 5+ | −.000020 | +.000023 | +.000002 [−.000118, +.000119] | 1 / 1 |

The momentum result is the strongest candidate for a new, independently frozen future study, not a pass: BH is below .05 for both floors but the stricter prespecified BY threshold fails. For 3+, pooled baseline/challenger log loss was .503780/.502956 and Brier .165808/.165500; hit rate was 43.14%, versus forecast means 43.00%/42.99%. For 5+, log loss was .351441/.350642 and Brier .108713/.108433; hit rate was 20.71%, versus forecasts 21.30%/21.29%. Ten predictive comparisons plus ten unavailable economic endpoints at p=1 form the 20-slot family. The documented lane lower bound is now **283** predictive comparisons, or **288** including both round-126 variants; project-wide adaptive search count is unknown. Repeated teams and players across dates, repeated season reuse and the testing history limit interpretation.

Players are retrospectively selected because they appeared; DNPs, pregame lineup, completeness of source and correction timestamps are unauthenticated. The 2021–23 part of the required primary window was not tested. No matched pregame native ask, depth, exact contract, close, fill or settlement is available here. Therefore model-versus-market log loss, fee-adjusted ROI using `0.07*P*(1-P)` and +1¢ stress are **unknown**. A model comparison is not evidence of positive expected value.

The round built **0** 750x+ paper constructs and established **0** authentic payouts or settled hits; whole-day count, joint model chance and fill haircut remain unknown. A gross 750x/1000x payout requires joint win probability above .133333%/.100000% before fees; our probability gap cannot be measured without an authenticated quote and prospectively calibrated joint model. The previously exposed mixed-sport Nov 13–15 cohort remains background: n=473, model/ask log loss .375/.313, actual/model/ask hit rate 89.6%/79.8%/90.6%; it is not a result of this round.

[Study](study.py), [all results](results.json), [verification](verification.json), [local scoreboard entry](SCOREBOARD_ENTRY.md), [original catalog](QUIRKS_CATALOG.csv), and [claim handoff](CLAIM_HANDOFF.md). Verification checks committed prereg, source hashes, arithmetic and BH/BY; it is not an independent data reconstruction or refit. Five required new Firecrawl leads, transcript and paper intake, rule-change tests, half-line capture and forward prop grading remain incomplete: the mandated collector writes shared files outside the authorized round folder, as explained in [collection status](FOUND_QUIRKS.md). The guard refreshed a shared balance cache before this restriction was recognized. No billed search ran. The sealed 2026–27 and MLB 2026 holdouts were not opened. No bets, orders, RFQs or tickets were placed; protected services were untouched.
