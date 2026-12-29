# Round 27813 — quarterback rushing and teammate receiving joint

## Head-coach review

R27812 found a split result for relief-pitcher strikeout tails against a simple baseline and had no priced comparison. The recent run has repeatedly used exposed history, so even an improvement against a simplistic comparator would not prove a betting edge. Status-only reports, sample hopping and unpriced historical replays have not solved the actual problem. A substantive individual critique of every previous report remains unfinished. The [preregistration](PREREG.md) considered five directions and selected IDEAS_BANK round 113's quarterback-rushing-over / teammate-receiving-under idea.

## Registered comparison

For each qualified 2024–25 NFL team-game, select the recorded QB with the greatest prior-eight-appearance mean pass attempts and the recorded WR with the greatest prior mean targets. Each needs at least five earlier valid appearances; target-week outcomes never enter those statistics. Their smoothed prior event rates forecast a QB rushing for **20+ yards** and the teammate receiving **under 40 yards**. The baseline multiplies those probabilities. The candidate adds fixed positive FGM dependence, `p*q*(1+0.5*(1-p)*(1-q))`; the +0.5 is assumed, not fitted.

There were **1,033 team-games / 544 games** (519 team-games in 2024, 514 in 2025), involving 78 QBs and 103 WRs. For the joint event, independence predicted **13.86%**, the candidate **15.65%**, and the observed frequency was **13.17%**. Marginal QB forecast / hit was 37.99% / 35.91%; WR-under forecast / hit was 34.95% / 34.56%.

| Metric | Independence | Positive-dependence candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.105893 | 0.106640 | +0.000746 | [−0.000186, +0.001654] | 0.2160 |
| Log loss | 0.346902 | 0.349363 | +0.002460 | [−0.001062, +0.005775] | 0.2160 |

Lower is better. **Neither metric establishes an improvement.** The intervals are unadjusted percentile intervals; p-values are Holm-adjusted across the two declared comparisons. The 5,000 bootstrap draws cluster whole games and do not separately address shared weeks, repeated players, adaptive hypothesis selection, or marginal-model uncertainty. Just two candidate predictions fell in the 70–90% band (mean 72.72%, one hit), far too few for a useful calibration claim.

The data and seasons were already exposed in other research; the estimates are chronological and out of fit for the fixed rule, but not blind validation. Selection conditions on players actually appearing, so it is not an authenticated pregame selection rule. The design does not isolate a causal game-script mechanism, and cannot establish whether dependence itself is absent: the marginal forecasts and fixed coefficient could both be misspecified. Source receipt times, corrections, void treatment and pregame availability were not authenticated. There were no matched Kalshi asks, fee, depth or fill records, so market log loss and ask-based paper ROI are unavailable. No model is promoted or wired live.

## Custody and scoreboard

The protocol and [planned look](../../codex_manager/look_ledger/NFL_R27813_QB_WR_JOINT_LOOK.jsonl) were committed as `0c24e733e` before reading the selected outcome columns. The [study](study.py) refuses a second score and verifies the committed registration; [results](results.json) contain source hashes, counts and exact estimates, and the [scored record](../../codex_manager/look_ledger/NFL_R27813_QB_WR_JOINT_SCORED.jsonl) records the first family and sample look. The source hashes matched after the run. Three synthetic tests passed for prior-only selection and duplicate exclusion, probability and Holm calculations, and game clustering.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model comparison; no priced 750x+ paper ticket or paper hit was produced. Joint fill-adjusted EV is unknown. Gross fair break-even chance is 0.1333% at 750x and 0.1000% at 1000x, before costs. The as-of A1/A3/A4 coefficient prereg remains unfit and unscored under its unchanged 30-slate and coverage gates. The fwd_dec3 gate was not checked. No sealed outcomes, live databases, real-bet files, protected processes or placement code were accessed. Broad regrading of settled legs remains unfinished.

Free disk was about **5.1 GiB**, below the 25 GB threshold. This round made no bulky derived files eligible for compression; it deleted nothing and did not compress another process's files.
