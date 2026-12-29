# Head coach: round 128 found a hint, not a usable availability model

Round 128's two-stage decomposition was a sensible attack on optimistic marginals, but its strongest result failed the fixed BY gate and missing boxes were never authenticated as injuries or venue voids. It also supplied no priced economic comparison. This round tested a signed shared-availability adjustment and an exact-player-matched two-sided price diagnostic. The joint adjustment made both forecasts worse. Drill the underlying marginal overconfidence and pregame availability evidence next; do not polish a dependence term that moves already-high forecasts farther upward.

**Verdict: NOT_GO for both prespecified historical predictive comparisons; NEEDS_FORWARD_DATA for executable economics. No promotion.** Confidence is high in the arithmetic of this fixed replay, low in any claim about true availability dependence, and unknown for profitability. The [protocol](PREREG.md) was committed as `643ab6cae` before the test. These completed seasons and quotes have been repeatedly examined: chronological validation here is developmental, not independent prospective proof.

## P4: participation dependence and both-player scoring

For each team we select the previous-five-minute leader and forecast its appearance and conditional 20+ scoring from the same earlier-box features. Training was **2,300 games / 304 dates** in 2022–24; validation was **2,296 games / 306 dates** in 2024–26. Missing featured-player boxes were coded as zero on **338 player-games**, not authenticated injuries or contract voids. The training-only mean product of participation residuals was **+0.001849**, added to the independent joint appearance probability; no validation predictions needed the bounded-probability clip. The two scoring forecasts use the same conditional scoring probabilities and differ only by this appearance adjustment.

| Synthetic joint event | Actual hits / games | Independence → adjusted LL | Baseline − adjusted LL gain [95% game CI]; date CI | Independence → adjusted Brier | p; BH / BY q |
|---|---:|---:|---|---:|---:|
| Both players appear in box | 1,977 / 2,296 | .401619 → .401973 | −.000353 [−.000611, −.000104]; [−.000632, −.000074] | .119316 → .119390 | .00520; .02080 / .04333 |
| Both score 20+ | 465 / 2,296 | .453066 → .453129 | −.000064 [−.000115, −.000013]; [−.000115, −.000012] | .146319 → .146344 | .01440; .02880 / .05999 |

Positive gain would favor the adjustment. Both fail the preregistered improvement gate, and LL worsened in both individual seasons. Observed / independence / adjusted joint rates were **86.11% / 88.01% / 88.19%** for appearances and **20.25% / 21.95% / 21.99%** for both scoring 20+. Thus the fixed positive adjustment increased forecasts that were already optimistic; this does not prove a causal reason. The local four-test BH/BY family includes both economic directions and does not account for the wider adaptive search. Cluster intervals condition on fitted models and omit fitting error, recurring players/teams, source revision and selection uncertainty. In-sample training residuals can bias the estimated adjustment.

The completed box source is not an authenticated historical status or minute feed. Minute encodings are ambiguous, with **55 / 77** rows containing apparent seconds ≥60 in the validation seasons; seven 2024–25 game IDs were rejected or absent from the nominal game count. Source-integrity filters use completed games, possibly inducing selection, and missing boxes can be source failures, roster moves or nonparticipation. This is not a full minutes/usage/box-score simulator, not a model of actual DNP settlement, and the assumed independence of conditional scoring remains untested here. All **40/40** precommitted Monte Carlo arithmetic checks passed at 100,000 paths per game. [Verification](verification.json) recalculates saved equations, outcomes, scores, season gains, economic costs and BH/BY; it does not independently rebuild source histories, refit, repeat intervals or authenticate prices. The first run failed from colliding merge-column names; after repair, an explicit team/player identity filter required by the protocol was added and the fixed calculation rerun. No endpoint or selection rule changed.

## Preregistered, two-sided native-price diagnostic

The independently reconstructed featured-player identities were matched to the previously exposed 2025–26 NBA winner archive. In each matched game select the team whose featured player had the greater prior-box participation forecast, and separately its opponent. These are **not** winner-probability forecasts; the mechanism is only an exploratory price screen. Exact-side archived prices and results are copied, but active status, executable depth, timestamps, actual fills and final settlement are not independently verified. The 26 games on six dates are far too few and exposed to repeated analysis. ROI below is an unauthenticated **fee-proxy accounting result**, not executable paper ROI or evidence of EV.

| Side | Games / dates; wins | Hit / mean ask | Ask LL / Brier | ROI proxy at ask + fee [95% game CI]; date CI | +1¢ ROI | p; BH / BY q |
|---|---:|---:|---:|---|---:|---:|
| Higher participation forecast | 26 / 6; 18 | 69.23% / 56.23% | .42253 / .13175 | +20.65% [−2.26%, +44.43%]; [+5.00%, +65.27%] | +18.60% | .08859; .08859 / .18456 |
| Lower participation forecast | 26 / 6; 8 | 30.77% / 44.77% | .43158 / .13445 | −33.01% [−65.98%, −3.91%]; [−59.44%, −15.32%] | −34.44% | .03390; .04520 / .09416 |

The six-date date-cluster intervals are unstable; game and date intervals disagree on whether the higher side clears zero. Both directions fail the local BY .05 gate. These are strongly dependent opposite sides, not independent replicated bets; price sizes and venue fee rounding are unknown. Do not reuse the apparent positive proxy as a bet rule. [Results and deciles](results.json), [predictions](predictions.csv.gz), [matched accounting rows](economics.csv), and [study](study.py) contain the fixed calculations.

## Scoreboard and parlay readiness

| Sport / market | Model vs native mid / ask LL, Brier, calibration | Actual paper ROI at sized ask + fee / +1¢ |
|---|---|---|
| NBA paired player scoring | Unknown: no matched custodied forecasts and compatible exact-side joint prices | Unknown / unknown |
| NBA game winner | No winner-model forecast; copied ask calibration and losses above | Unknown / unknown; displayed-price proxy above is unauthenticated |
| Other sports and market types | Not newly assessed | Unknown / unknown |

New independently graded 75–<85% / 85–<95% model legs: **0 / 0**. Round-built 750x+ paper tickets / authenticated maker-priced / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; whole-day counts, actual fill, calibrated joint chance and haircut remain unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x** before fees; the calibrated model-to-fill gaps are unknown. The previously exposed selected Nov 13–15 mixed-sport sample is n=473, model/ask LL .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; it is background, not independent evidence from this round.

## Next drill

Authenticate historical pregame inactive reports, schedule completeness, player identities and contract DNP/void rules. Test a separately preregistered calibration correction to participation and conditional scoring against an equally informed baseline on past seasons; cross-fit any residual dependence and score real joint outcomes. Freeze forecasts before future games and match exact-side native quote time and displayed size before assessing market mid/ask, blend weight, fees, +1¢ and paper ROI. The current season remains sealed. An original, unverified claim for later testing: **a correlated data-feed outage can mimic a positive common-inactivity shock even when true player availability is independent.** Falsify in either direction with timestamped independent provider statuses, team/game/date clustering, a discovery/validation/prospective split, sized prices and a predeclared BH/BY family; this round cannot identify that mechanism.

A [mechanical full-file inventory](prior_reports_manifest.json) read 656 available main-loop reports; this is not a substantive review of each. Paper only: no bets, orders, RFQs, venue tickets, pushes, protected-service changes or sealed holdout access.
