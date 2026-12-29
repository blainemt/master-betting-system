# Head coach: the travel drill lost; stop adding travel knobs

Round 135's three directional-travel challengers worsened historical winner forecasts and supplied no authenticated native-price test. Its schedule and roster were still unverified. This round drills a different coaching question: does a team's recent mix of close games or large wins and losses change its next-day winner forecast? These final-margin proxies do not actually measure starter workload. The next drill needs authentic rotations, schedule custody and executable quote evidence, not another fit to the same exposed seasons.

**Verdict: NOT_GO** for all three fixed historical forecast changes; **NEEDS_FORWARD_DATA** for executable economics. Confidence is moderate that the fixed challengers performed as stated on these particular files, low that the proxies identify physical fatigue, and unknown for a real trading edge. The [preregistration](PREREG.md) was committed as `cbac1d2b4` before this round's feature construction and results. No model or ticket rule was promoted. No 2026–27 outcome or sealed pool was accessed.

## What the drill measured

Three two-sided challengers each added home and away next-day × prior-ten script-frequency interactions to a baseline that already included the script frequency, recent team margins, rest, approximate venue travel, time-zone shift and road streak. The three scripts were final margin within five points, win by at least 15 and loss by at least 15. Prior games were date-batched. Final margin alone does not establish close game minutes or early substitution; omitted appearances and games, historical corrections and unverified publication timing can affect all results. Different baselines include different script main effects, so their absolute loss comparisons are not a ranking of mechanisms.

Training used 2,112 games from 2022–24; the previously exposed chronological replay covered 1,052 games in 2024–25 and 1,058 in 2025–26, with 144 November 2025 games as a descriptive slice. Source files included 4,913 games; 623 lacked ten recorded prior games and 68 failed the previous-game lag guard. The seasonal replay is not fresh independent confirmation. Gain below means baseline minus challenger log loss, so positive favors the new interaction.

| Prior script × next-day | Active games, 2024–25 / 2025–26 | Baseline → challenger LL, pooled | Gain [95% game-cluster CI] | Local BY q |
|---|---:|---:|---:|---:|
| Close game | 307 / 307 | .625066 → .627773 | −.002706 [−.004359, −.001045] | .0293 |
| Win by 15+ | 249 / 253 | .625792 → .627247 | −.001455 [−.002481, −.000479] | .0433 |
| Loss by 15+ | 261 / 262 | .625176 → .625957 | −.000781 [−.002048, +.000509] | 1.000 |

Seasonal gains were −.002440 / −.002971, −.001502 / −.001408, and +.000558 / −.002114, respectively. November gains were −.006432, −.002426 and −.001456. Both game- and date-cluster intervals for the first two challengers were below zero, and their two-sided local q-values passed in the **worsening** direction. This does not prove the underlying human mechanism is absent or wrong: it rejects the preregistered positive-gain gate for these fitted specifications on this replay. The loss interaction's intervals cross zero and its signs change between seasons.

Pooled baseline/challenger Brier scores were .217867/.218991, .218224/.218833 and .217966/.218337. Home wins were 54.74%; baseline/challenger mean probabilities were 55.92%/55.91%, 56.48%/56.51%, and 55.82%/55.80%, respectively. These averages do not establish calibration across probability buckets. Three predictive tests and six copied-price side diagnostics were attempted. BH and BY use all nine preregistered slots; the six economically underpowered p-values were assigned 1. This local adjustment does not account for the large adaptive research history, recurrent teams, revision timing or fitted-parameter uncertainty. Full season and date-cluster results are in [results.json](results.json). An [independent Newton refit and price-arithmetic check](verification.json) reproduces pooled gains within 2.7×10⁻⁹; it does not independently authenticate source records or bootstrap coverage.

## Copied-price diagnostic: not an executable result

The copied 2025–26 NBA winner archive yields only **6–8 matched games across 4–5 dates per feature**. The archive's quote time, displayed size, final settlement and prequote forecast custody were not independently authenticated. Both sides were evaluated using the specified fee proxy and one-cent stress; none meets the 30-game / 20-date inferential threshold, and each economic p and local q is 1. These are retrospective, selected, descriptive calculations, **not verified fills or prospective Kalshi edge**.

| Script; selected side | n / hits | Model / copied-ask LL | Hit / model / ask | Fee-proxy ROI [95% game-cluster CI] | +1¢ ROI |
|---|---:|---:|---:|---:|---:|
| Close; higher interaction | 8 / 2 | .578 / .661 | 25.0% / 48.6% / 56.4% | −56.6% [−100.0%, −13.8%] | −57.3% |
| Close; opposite | 8 / 6 | .578 / .642 | 75.0% / 51.4% / 44.6% | +63.5% [+13.3%, +150.1%] | +60.0% |
| Win; higher interaction | 6 / 2 | .692 / .792 | 33.3% / 59.2% / 67.3% | −51.4% [−100.0%, −4.5%] | −52.1% |
| Win; opposite | 6 / 4 | .692 / .771 | 66.7% / 40.8% / 33.7% | +90.9% [−0.6%, +247.3%] | +85.5% |
| Loss; higher interaction | 7 / 2 | .471 / .441 | 28.6% / 45.5% / 51.7% | −46.1% [−100.0%, −3.5%] | −47.1% |
| Loss; opposite | 7 / 5 | .471 / .431 | 71.4% / 54.5% / 49.3% | +41.2% [−2.6%, +88.8%] | +38.4% |

Intervals from so few games/dates are unstable; the apparent positive intervals are not a discovery. Each copied-ask row uses a different feature-specific subset and opposite sides of the same games. The repeated selection and prior exposure are further reasons not to extrapolate. Both model and ask Brier values, all date-cluster intervals and costs are recorded in the result file.

## Market and long-parlay readiness

| Sport / market | Independently frozen, feature-matched settled legs | Model vs native ask LL, Brier, calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA game winner | 0 established | Unknown | Unknown / unknown |
| NBA player props | 0 established | Unknown | Unknown / unknown |
| Other sports / markets | Not assessed | Unknown | Unknown / unknown |

The earlier selected mixed-sport Nov 13–15 benchmark remains 473 legs, model/ask log loss approximately .375/.313, observed/model/ask 89.6%/79.8%/90.6%; it is neither new nor evidence for these features. New independently graded 75–<85% / 85–<95% model legs: **0 / 0**.

This round constructed **0** paper 750x+ tickets, obtained **0** authenticated maker prices, and recorded **0** newly settled paper hits; whole-day counts are unknown. Gross break-even chances are **0.133333% at 750x** and **0.100000% at 1000x**, before fees. The calibrated joint chance, actual maker payout, fill haircut and model-to-break-even gap are unknown. No executable 99%-versus-50% gap was established.

## Next drill

Acquire timestamped official rotation/availability and schedule data independently of these incomplete player logs, then freeze a new test of actual starter minutes and late-game workload versus rest. Pair preregistered forecasts with authentic pregame exact-side asks, displayed size and compatible settlement, assess both directions and stress costs; do not retune the failed final-margin interactions on this replay. A new open claim for a separately preregistered future test: **a close final reached through a late comeback may have a different next-day rotation burden than a game close throughout**. Comparing verified starters' actual high-leverage minutes, with both directions allowed, can falsify that claim; no result here establishes it.
