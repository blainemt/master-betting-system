# Round 109 — NBA fatigue × recent form

## Head-coach review

Round 108 correctly avoided protected and closed outcomes but delivered no coefficient result. This round found a distinct early-season sample and scored the preregistered interaction. The result is small and unconvincing; worse, the time boundary has a possible training-label leak. Treat the score as exploratory and invalid for an out-of-sample success claim.

## Result: no surviving interaction

Using **3,744 binary threshold events from 90 evaluation games** across 12 UTC dates, the normal-baseline model had log loss **0.390901** and Brier **0.123891**. The model with fatigue, recent form and their interaction had log loss **0.390967** and Brier **0.123945**. The 10+ and 20+ points thresholds were manufactured from box scores; each YES is paired with an exactly complementary NO, so NO has identical proper losses and is not a second independent observation. There were **1,132 training events from 37 games**. The evaluated period and the entire October sample are retrospective, previously exposed history, not a blinded holdout.

Differences below are interaction model minus comparator; negative favors the interaction. Intervals are unadjusted 95% whole-game bootstrap intervals, conditional on the trained predictions. P-values shown are Holm-adjusted across the four prespecified comparisons.

| Comparator | Metric | Difference | 95% game-clustered CI | Holm p |
|---|---|---:|---:|---:|
| Fatigue and form main effects | Log loss | +0.00000465 | −0.00002626 to +0.00003712 | 1.000 |
| Fatigue and form main effects | Brier | −0.00000156 | −0.00001191 to +0.00000839 | 1.000 |
| Base probability | Log loss | +0.00006686 | −0.00060970 to +0.00067413 | 1.000 |
| Base probability | Brier | +0.00005345 | −0.00015335 to +0.00024757 | 1.000 |

The fitted interaction coefficient was **+0.0376**, with a training-game bootstrap 95% CI **−0.0349 to +0.1234** (497/500 successful fits). The coefficient is on the logit scale for the specified binary back-to-back flag times log relative EWM form, with ridge shrinkage; it is neither a causal estimate nor a probability-point adjustment. No comparison survives the fixed multiplicity rule. The coefficient interval conditions on the October training sample's construction; evaluation intervals condition on the fitted forecasts. Neither accounts for repeated players, team or date shocks, all fit uncertainty, or the broader adaptive research history.

## Timing defect and limits

The protocol and implementation admit all October 31 UTC labels to training at the November 1 00:00 UTC boundary, using a date-after-game availability convention. Schedule metadata show an October 31 game tipping at **23:00 UTC** and a November game tipping at **00:00 UTC**. The former could not reasonably have finished before the latter started. The study did not establish that every eligible training label was available at the first evaluation decision. **The fold is potentially contaminated and its metrics must not be represented as a clean walk-forward result.** No fixed version, new sample or sensitivity was scored after seeing the result; the look remains consumed. Future independent work must impose a defensible finish-and-observation timestamp or a conservative multi-day embargo between the training and evaluation folds.

The cached box scores were assembled retrospectively; their historical receipt times, stat corrections, pregame roster knowledge, contract settlement and availability are not authenticated. Recorded appearances condition on playing. Team back-to-back is a schedule proxy, and the historical EWM term is not the frozen forward A3 formula. The baseline uses a short scoring history and fixed normal approximation. There were 171 scheduled boxes read, no missing boxes, 3,854 valid player-games and 732 DNP or invalid entries excluded. No actual Kalshi prices, fills or fees were joined, so market log loss, +1 cent stress, paper ROI, and long-ticket EV are unknown. Nothing is promoted or wired live.

The requested matchup × side interaction is **not completed**: with equally represented complementary YES and NO observations, an unconstrained separate side coefficient can break probability coherence, while a coherent binary model determines NO from YES. Round 94 demonstrated that issue on synthetic data. A valid future test needs a prespecified coherent design with independently selected side-specific contracts; duplicating the same outcome cannot manufacture a side effect. The four individual coaching, fatigue, streak and matchup coefficient studies also remain unfinished.

## Reproducibility and custody

The [protocol](PREREG.md) was committed as `46f854960`, and the planned exploratory look was appended to the shared ledger before opening any selected box. The [scorer and tests](study.py) were committed as `57777c1e5` before the one scoring run. Four synthetic tests passed for date exclusion, complementary losses, game-cluster resampling and Holm, and optimizer/degeneracy behavior. The scorer refuses to rerun once [results.json](results.json) exists; its numerical output omits unadjusted p-values. Only selected game-specific boxes before November 14 UTC and projected non-score schedule fields were read. No fwd_dec3 gate check, forward as-of fit, sealed outcome, live database, placement code, protected process or real-bet file was touched. The shared ledger had pre-existing uncommitted edits; this round preserves them.
