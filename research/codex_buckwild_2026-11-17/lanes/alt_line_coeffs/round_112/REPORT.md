# Round 112 — NBA rebounds, fatigue × recent form

## Head-coach review

Round 111's college matchup result beat a weak baseline with stale history; it was not a market win. Round 109's NBA points interaction also had a potentially contaminated timing boundary. This round used a different target, a fixed two-day training embargo and a nested main-effects comparator. The interaction did not survive correction. Keep it out of the model.

## NOT_GO — no surviving interaction

For manufactured **5+ and 10+ rebound thresholds**, the exposed October-to-November fold contained **3,744 threshold events from 90 evaluation games across 12 UTC dates**. Training used **540 events from 21 games**, ending before October 30 UTC; October 30–31 target labels were excluded from the fit. The baseline had log loss **0.340308** and Brier **0.105412**. The main-effects model scored **0.341753 / 0.106009**, and the fatigue × recent-form interaction model **0.341732 / 0.106000**. The mean baseline YES probability was 23.31% against 21.50% observed; this is an overall average across two manufactured thresholds, not a reliability curve.

Differences are interaction model minus comparator; negative favors the interaction. The 95% intervals are unadjusted game-cluster bootstrap intervals conditional on the fitted predictions. P-values are Holm-adjusted over the four prespecified comparisons.

| Comparator | Metric | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|
| Fatigue and form main effects | Log loss | −0.0000201 | [−0.0000732, +0.0000232] | 0.7650 |
| Fatigue and form main effects | Brier | −0.00000861 | [−0.00002971, +0.00000895] | 0.7650 |
| Baseline | Log loss | +0.001425 | [+0.000239, +0.002675] | 0.0732 |
| Baseline | Brier | +0.000588 | [+0.000153, +0.001088] | 0.0696 |

The training interaction coefficient was **+0.0919**, with a training-game bootstrap 95% interval **[+0.0156, +0.2195]** (483 of 500 successful fits). That conditional logit-scale association is not evidence that it improves out-of-sample predictions: neither nested comparison survived, and both scores were worse than the baseline. The confidence intervals are unadjusted, so a baseline interval excluding zero does not contradict a Holm-adjusted p-value above 0.05.

## Limits and next drill

YES and NO are exact complements of each binary event and have identical proper scores; they are not independent observations. The thresholds were constructed from historical recorded appearances and are not verified Kalshi contracts. The source gives no authenticated pregame roster, original receipt time, stat-correction history, asks, fills or settlement wording. Features update with a two-calendar-day lag, but the archive itself is retrospective. Whole-game resampling does not address repeated players, date shocks, forecast-fit uncertainty or the wider adaptive search. A single 21-game training sample makes the coefficient fragile. The score does not measure market log loss, fees, +1 cent stress, paper ROI, or 750x+ ticket economics. No paper ticket was built or graded; no change is promoted or wired live.

All 171 selected boxes were present; 732 DNP or invalid entries were excluded. The [preregistration](PREREG.md) was committed as `d5d327f83` and the shared planned look registered before reading selected rebound statistics. The [scorer](study.py) and five passing synthetic [tests](test_study.py) were committed as `2fbb0bad9` before the single score. [Results](results.json) preserve source hashes, sample sizes, coefficients and adjusted comparisons. The ledger records this as the **third and final conservative overlapping look** on the early-season NBA sample, which is now closed; do not rerun a variant or shifted sample. The shared ledger has unrelated edits and is not included in this commit.

The next useful coefficient test needs a genuinely eligible sample, defensible pregame feature and receipt timestamps, enough independent training games, and matched pre-tip Kalshi asks. Do not reopen closed families or samples, touch the as-of/fwd_dec3 gates, or access sealed cohorts.
