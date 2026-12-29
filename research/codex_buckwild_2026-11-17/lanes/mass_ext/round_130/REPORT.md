# Head coach: the last round still had no market test

Round 129's recent-volatility model worsened both synthetic total-tail forecasts and left native-ask economics unmeasured. Its quote-admission fixtures are useful safeguards, but fixture success does not authenticate a single actual market or settlement. This round drills venue-conditioned team scoring and checks both tails, both directions and two fixed penalty settings. It still does not deliver a native-price search: that remains the next lane priority.

**Verdict: NOT_GO** for the four fixed historical development comparisons; **NEEDS_FORWARD_DATA** for venue-specific native-ask economics and promotion. Confidence is high that these preregistered development gates failed on these files; whether venue features can beat actual executable prices remains unknown. [Preregistration](PREREG.md) was committed locally as `db36418fc` before reading the test outcomes. No model or betting rule was promoted.

## Historical NBA game totals

The challenger adds each team's prior-ten home/away-specific scoring and points-allowed deviations to the overall recent scoring, allowance, win rate, last margin and back-to-back baseline. Last-ten histories required at least two home and two away games, reset by season and updated after each complete game date. Discovery fit used **2,096 games** from 2022–24. Validation used **1,054 games/144 dates** in 2024–25 and **1,053/144** in 2025–26. These historical seasons were already repeatedly explored by the program; chronological validation here is development evidence, not independent prospective OOS. Outcomes are synthetic full-game totals >240.5 and <210.5, including overtime, and are not mapped to a real venue contract.

Positive log-loss gain favors the challenger. CIs are unadjusted 95% game- or date-clustered percentile bootstraps conditional on the fitted models. BH and BY adjust six preregistered slots, including two unavailable economic slots assigned p=1. Date sign-flip p-values assume exchangeable sign symmetry under the null; repeated-team dependence and fitting uncertainty are not captured by the bootstraps.

| Endpoint / fit | 2024–25 gain | 2025–26 gain | Pooled gain | Game 95% CI | Date 95% CI | BH / BY q |
|---|---:|---:|---:|---|---|---|
| >240.5 / ridge | −0.001988 | +0.002545 | +0.000277 | [−0.002553, +0.003108] | [−0.002727, +0.003341] | 1 / 1 |
| >240.5 / unpenalized | −0.001972 | +0.002550 | +0.000288 | [−0.002614, +0.003126] | [−0.002769, +0.003390] | 1 / 1 |
| <210.5 / ridge | −0.001855 | −0.000088 | −0.000972 | [−0.002919, +0.000970] | [−0.002949, +0.001004] | 1 / 1 |
| <210.5 / unpenalized | −0.001872 | −0.000094 | −0.000984 | [−0.002907, +0.000960] | [−0.002953, +0.000986] | 1 / 1 |

No comparison met the development gate. Pooled ridge high-tail observed / baseline / challenger event rates were **27.34% / 27.12% / 27.28%**, log losses **0.559302 / 0.559025**, and Brier **0.188370 / 0.187973**. Low-tail rates were **17.37% / 16.67% / 17.08%**, log losses **0.435814 / 0.436786**, and Brier **0.134919 / 0.135178**. These are model-versus-model results, not market comparisons. A small pooled gain cannot rescue a reversed year or intervals spanning zero.

All source-hash, reconstruction and sample gates passed. The four source files excluded 10, 8, 4 and 8 games respectively, with seven games already missing from the 2024–25 source before exclusions; missing games can alter later ten-game histories. The feature's actual neutral-site labels, source publication vintages, minute interpretations and corrections remain unauthenticated. [Forecast verification](verification.json) independently recomputes targets, score differences, intervals, sign flips and BH/BY from saved forecasts; it does not independently rebuild features, refit the models, or establish source authenticity. Full numbers and reproducible code: [results](results.json), [study](study.py), [verification](verify.py).

## Priced search and scoreboard

No authenticated, unsealed native-price cohort was built or queried, and no 1–4-way priced cell search was executed. The round did not authenticate native ticker/line/settlement identity, positive side-specific depth, timestamps, actual execution or forecast custody. Thus model-versus-ask log loss, calibration and fee-adjusted ROI (including +1¢ stress) are **unknown**, not zero; no economic survivor or edge was demonstrated. The lane's next drill should audit an unsealed native quote-to-final-settlement chain first, freeze the full search universe and count, then test both directions with clustered inference and BH/BY. Keep the current NBA season and named protected pools sealed; independently preregister and collect prospective data for any promotion.

Four predictive comparisons were executed and zero priced cells were tested. The inherited heterogeneous tally is **11,382 → 11,386**; it is neither a count of unique priced cells nor the local FDR denominator. [Local counts](TEST_COUNTS.csv) separate the four executed tests from six planned multiplicity slots. This round did not run the separate mass-search daemon or count its passes as lane tests. A lane-root cumulative ledger and edge-lab survivor are outside this round's allowed write scope; no survivor exists.

[Scoreboard](SCOREBOARD.md): no newly graded independently priced legs and no round-built ≥750x paper tickets or hits. The 750x/1000x gross break-even chances are **0.133333% / 0.100000%** before fees. Model joint chance, verified maker price, fill haircut and the gap to break-even remain unknown. Zero round-built tickets is not a system-wide daily count.

**[OURS, OPEN; archive novelty unverified]**: at the same displayed ask, an unstable or asymmetric sequence of side-specific depth changes may predict worse subsequent fill quality than stable depth; a timestamped prospective chain with size, fill receipts and paired subsequent movement can falsify this in either direction. No actual fill-quality result was measured here.

Paper only; no bets, orders, RFQs, venue tickets, model changes, protected services or sealed outcome pools were touched. Commits are local only.
