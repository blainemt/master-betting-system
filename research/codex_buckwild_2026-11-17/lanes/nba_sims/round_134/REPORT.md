# Head coach: the clock improved; the rank theory did not

Round 133 proved a small reconstruction improvement on selected, already exposed boxes, but it did not show a better simulator or any market edge. This round drilled the untested assumption that rotation rank predicts the missing seconds. The discovery-fitted adjustment was essentially zero and both later-sample errors moved the wrong way. Stop adding rank complexity to this tiny sample. Next drill: authenticate independent complete second-level boxes and pregame availability, then evaluate a separately frozen simulator against later exact-side native asks; repair labels only when the entire historical roster and official final clock are available.

**Verdict: NOT_GO for this rank correction; NEEDS_FORWARD_DATA for a model or economic promotion.** Confidence is high in the reported arithmetic, low in generalization from nine selected later games, and unknown for any market edge. [Preregistration](PREREG.md) was committed as `98688c7a1` before running the test. No change was promoted or deployed.

## The drill and result

The source is round 132's cached NBA official-box text and prior matching, whose underlying PDF bytes were not independently authenticated. Of 36 team boxes, four had missing or unresolved appearances and were excluded; the other 32 teams had 336 matched appearances in 18 games. We artificially floored the official minutes, including in later seasons. The baseline allocated each team's known completed-game lost seconds equally across appearing players, as in round 133. The challenger added a fixed rank adjustment estimated from 15 discovery teams, 160 players, nine games in 2022–24. Tied floor minutes receive the same rank. The fitted slope was +0.1522 seconds per unit of centered normalized rank. Both methods use the final game clock and roster **only as historical label-repair information**, never as inputs to a forecast for that game.

In the 2024–26 chronological validation sample, 17 teams, 176 players and nine games produced:

| Endpoint | Baseline | Rank challenger | Baseline minus challenger [95% game-cluster CI] | Two-sided p / BH q / BY q |
|---|---:|---:|---:|---:|
| Absolute error, seconds/player | 13.727273 | 13.727566 | −0.000293 [−0.010564, +0.010658] | .96020 / .96020 / 1.000 |
| Squared error, seconds²/player | 257.470280 | 257.522115 | −0.051835 [−0.366770, +0.287950] | .77566 / .96020 / 1.000 |

The absolute-error gains were −0.005811 in 2024–25 and +0.003438 in 2025–26; squared-error gains were −0.285751 and +0.106337. Each season used only four or five games. None of the 336 predictions fell outside the 0–59-second feasible range, and team-clock totals were preserved numerically. The two local BH/BY corrections cover the two tests run here, not the many adaptive tests across prior rounds. Game-cluster percentile intervals condition on the fitted slope and sample selection; recurring players/teams and uncertainty about source retrieval and matching are not captured. The two-sided game sign-flip test assumes cluster sign symmetry. Both periods were examined previously: this is chronological development, **not independent OOS evidence**. The 2026–27 season and named sealed pools were not accessed.

[Study code and results](study.py) reproduce the fixed test; [results.json](results.json) includes source hashes, each team's errors and season breakdowns. [Independent verification](verify.py) reconstructs tie ranks, the coefficient, and validation gains separately and enumerates all 512 game sign flips: exact p=.9609375 and .78125. It does not independently verify official documents, matching, bootstrap intervals or selection. The tiny slope and unstable seasonal signs give no basis for a real rotation or injury claim.

## Market and ticket readiness

| Sport / market | Independent priced graded legs | Model vs native ask log loss, calibration, blend | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA player props | 0 | Unknown | Unknown / unknown |
| NBA game lines | 0 | Unknown | Unknown / unknown |
| Other sports / market types | Not newly assessed | Unknown | Unknown / unknown |

New independent 75–<85% / 85–<95% graded legs: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker prices / validated positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Daily counts, model joint chance, fill price, haircut and actual payout-implied chance are unknown. Before fees, 750x and 1000x require joint probabilities of **0.133333%** and **0.100000%**, respectively. For a future authenticated exact-side ask q, use the preregistered fee proxy `.07*q*(1-q)` and recalculate it at q+.01; actual fee rounding, depth and settlement still require authentication. No executable 99%-versus-50% discrepancy was verified.

Original unverified claim: **when a postgame team clock is known, within-roster floored-minute rank may add so little information about discarded seconds that a uniform clock allocation is more stable than a fitted rank correction.** Falsify in either direction on new independently sourced complete boxes using separate dated fit and validation sets, game clusters, two-sided errors and a predeclared multiple-test family. Even a successful label repair needs a separately preregistered future pregame economic test before model use.
