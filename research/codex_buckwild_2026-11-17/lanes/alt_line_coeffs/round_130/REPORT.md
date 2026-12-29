# Round 130 — exploratory rebound fatigue × form interaction

## Head-coach review

Round 129's matchup interaction did not improve either proper score and lacked prices. That left the distinct fatigue × form interaction for the final eligible look on the rebound sample. The comparison needs both main effects; an unpriced historical gain still would not establish a betting edge.

## NOT_GO — interaction did not improve predictions

For **32,292 manufactured 5+ and 10+ rebound events across 792 games**, the fatigue × recent-form interaction produced no detectable improvement over a model that already includes both factors. This is exposed, unpriced historical research, not a blind validation. Four expanding monthly folds ran February–May 2021; January did not meet the training minimum. Candidate minus comparator is shown below: negative favors the interaction. Intervals are paired 95% whole-game bootstrap intervals conditional on fitted predictions; p-values use Holm correction across both planned metrics.

| Score | Main effects | Plus interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.358037507 | 0.358037657 | +0.000000150 [−0.000002777, +0.000003025] | 1.000 |
| Brier | 0.112928348 | 0.112928310 | −0.000000038 [−0.000000972, +0.000000953] | 1.000 |

The last training fold's interaction coefficient was **+0.01639** on the log-odds scale, with a training-game bootstrap 95% CI **[−0.00255, +0.03406]**, from 200 successful refits. The coefficient is not a probability-point effect. Baseline log loss was 0.358221 and Brier 0.113055 on the same events. The prior R112 look also found no significant interaction on a different exposed sample. Neither result shows a priced edge.

## Limits and next drill

YES and NO are exact complements, counted once per event; the thresholds are manufactured and condition on recorded appearances. Actual contract availability, original publication times, later corrections, lineups, and settlement terms are unverified. B2B uses a team appearance proxy. Game bootstrap does not account for repeated players, shared dates, model-fit uncertainty, or the broader adaptive search. There were no matched asks or fills, so market log loss, fees, +1-cent stress, paper ROI and 750x+ ticket economics cannot be computed. No tickets were built or graded, and no model change is promoted or wired.

The [protocol](PREREG.md) was committed as `61eda626f`, and the planned exploratory look was appended to the shared ledger before accessing outcomes. The [scorer](study.py), [synthetic tests](test_study.py) and local registration copy were committed as `0c6310f46` before scoring; all three synthetic tests passed. [Results](results.json) include fold counts, coefficients and source hash. [Look records](LOOK_RECORDS.jsonl) preserve both registrations. This was the **third and final** look at this overlapping sample: it is **CLOSED**. The shared ledger contained unrelated changes, so the two round entries were appended without committing other work. Future work must use an eligible family and sample with independently verified timing and actual prices; do not reopen this sample or touch gated and sealed cohorts.
