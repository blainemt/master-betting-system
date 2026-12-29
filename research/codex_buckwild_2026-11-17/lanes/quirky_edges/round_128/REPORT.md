# Head coach: the opponent-style gain still has no price

Round 127's 5+ assist result was tiny and came from repeatedly explored seasons. It did not distinguish scorer/venue effects from opponent style, select active players before tip, or beat an executable ask. This round drilled the first question: does a prior home-away concession contrast add to a model already using the opponent's overall concession profile? Next, authenticate box-score and schedule coverage, then freeze an active-player forecast before future exact-side, sized native asks. A historical increment is not a betting edge.

**Verdict: NOT_GO for all ten developmental comparisons; NEEDS_FORWARD_DATA for the economic question.** None met the prespecified development gate; no model was promoted. Preregistration was committed as `ec4693e4e3094ece4dd9f6c0c54ee2b88bb050c8` before running the study. The seasons have been explored in earlier rounds: these are developmental replays, not fresh independent OOS evidence.

Five proposed home-minus-away contrasts in the home opponent's last ten valid games measured assists per make, three makes per make, turnovers forced per game, offensive rebounds allowed per game and free throws allowed per attempt. Each was tested for visitors' 3+ and 5+ assist outcomes against a baseline already using that opponent's overall prior-ten rate. Player histories and opponent histories used prior dates only; model fitting was fixed to 2023–24, with 2024–25 and 2025–26 evaluated separately. Venue groups needed at least three prior games each. The contrast mixes venue, scorer, opponent mix, personnel and strategy; it cannot identify scorer causation.

All rows use the same **14,530 player appearances in 2,020 games across 289 dates**: 7,109 appearances / 1,005 games in 2024–25 and 7,421 / 1,015 games in 2025–26. The 95% intervals resample dates, retaining same-game players in the same cluster. Gain is baseline minus challenger log loss; positive means the added contrast helped.

| Contrast / floor | 2024–25 gain | 2025–26 gain | Pooled gain [95% date-cluster CI] | BH / BY q |
|---|---:|---:|---:|---:|
| Assist share, 3+ | +.000020 | +.000090 | +.000056 [−.000033, +.000149] | 1 / 1 |
| Three share, 3+ | +.000018 | −.000285 | −.000137 [−.000397, +.000128] | 1 / 1 |
| Turnovers, 3+ | −.000045 | −.000045 | −.000045 [−.000146, +.000059] | 1 / 1 |
| Offensive rebounds, 3+ | −.000078 | +.000062 | −.000006 [−.000155, +.000144] | 1 / 1 |
| Free throws, 3+ | +.000005 | +.000015 | +.000010 [−.000007, +.000027] | 1 / 1 |
| Assist share, 5+ | −.000025 | −.000001 | −.000013 [−.000042, +.000016] | 1 / 1 |
| Three share, 5+ | −.000061 | −.000064 | −.000062 [−.000164, +.000040] | 1 / 1 |
| Turnovers, 5+ | +.000022 | +.000036 | +.000029 [−.000102, +.000162] | 1 / 1 |
| Offensive rebounds, 5+ | +.00000002 | −.000003 | −.000002 [−.000007, +.000003] | 1 / 1 |
| Free throws, 5+ | −.000058 | −.000077 | −.000068 [−.000130, −.000006] | .693 / 1 |

The relevant follow-up to round 127 is assist share at 5+: baseline/challenger log loss **.359509/.359522**, observed hit **20.64%**, baseline/challenger mean forecasts **21.29%/21.29%**. The interval includes both signs, and local BY q=1. This does not refute round 127's overall opponent-style finding; it says the additional contrast did not pass here. Ten predictive comparisons and ten unavailable economic endpoints were included in the 20-slot BH/BY family. The documented lane minimum rises from 263 to **273** distinct comparisons, or from 268 to **278** including both inspected round-126 variants; the total adaptive project-wide search is unknown. The p-values use two-sided date-cluster sign flips. Intervals and local multiplicity correction do not remove reuse of seasons or repeated player/team dependence across dates.

The rows include players retrospectively known to have appeared; availability, DNPs, true pregame lineup, source corrections and exact game-log completeness are not authenticated. Prior games can be missing. The 2021–23 part of the requested primary window was not tested. There is no matched pregame native ask, displayed size, close, settlement or fill, so market log loss, selected-side calibration, closing-price return, `0.07*P*(1-P)` fee-adjusted ROI and +1¢ stress are **unknown**. The available verification checks input hashes, committed prereg, pooling and BH/BY arithmetic; it is **not** an independent refit or reconstruction. See [study](study.py), [results](results.json), and [verification](verification.json).

No round-built 750x+ paper constructs, authentic maker payouts, settled constructs or hits were established; whole-day counts and a model joint probability are unknown. Gross 750x/1000x requires >0.133333%/>0.100000% joint win chance before fees; the gap and actual haircut cannot be calculated without a quote. The prior Nov 13–15 mixed-sport selection of 473 legs remains background only: model/ask log loss .375/.313, hit/model/ask 89.6%/79.8%/90.6%. The [scoreboard entry](SCOREBOARD_ENTRY.md) separates unpriced development from economic results.

Five [original proposals](QUIRKS_CATALOG.csv) were tested; archive-wide novelty is unverified. The online-source requirement, podcast/transcript collection, recent rule-change tests, half-line capture and forward prop grading remain incomplete. The required Firecrawl collector writes shared accounting files outside this round; bypassing them would compromise the concurrent shared credit budget. The mandatory guard did refresh the shared live-balance cache before this conflict was noticed; no billed search was run. Details are in [collection status](FOUND_QUIRKS.md). The MLB 2026 holdout and current NBA season were not opened. The [claim handoff](CLAIM_HANDOFF.md) records the MLB 2022–23 total-column corruption warning for historical_trends without altering another lane. No orders, RFQs, bets or tickets were placed; protected services were not touched.
