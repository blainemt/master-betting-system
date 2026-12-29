# Round 118 — college matchup by baseline-favorite orientation

## Head-coach review

Round 117's fatigue interaction did not improve either score, and its historical probabilities had no matched prices. Round 98 had left a coherent matchup-by-favorite design untested on historical data. This round completed that exploratory test without treating duplicated YES/NO representations as independent contracts.

## Verdict: NEEDS_FORWARD_DATA

The interaction improved Brier score after Holm correction, but **did not survive correction for log loss**. The exposed 2022–23 college team-total sample comprised **17,652 manufactured threshold events in 4,413 games** across four chronological evaluation folds. Each monthly fit used earlier results with a two-calendar-day boundary. Candidate minus comparator is below; negative favors the interaction. The comparator already includes both matchup and baseline-favorite orientation.

| Score | Comparator | Interaction | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---:|---:|
| Log loss | 0.536258 | 0.536011 | −0.000247 | [−0.000508, +0.000020] | 0.0666 |
| Brier | 0.178631 | 0.178480 | −0.000152 | [−0.000262, −0.000040] | 0.0180 |

The last fold's interaction coefficient was **+0.1337** on the logit scale, with a conditional training-game bootstrap 95% interval **[+0.0649, +0.2002]** from 500 successful refits. Because orientation is +1 or −1, the implied matchup-slope difference between the two favorite orientations is twice that coefficient, approximately +0.2674. It is not a direct probability-point improvement or causal effect. Fold coefficients, counts and source hash are in [results.json](results.json).

The test uses the model's favored side as a prespecified proxy, not an independently selected or priced side. YES and NO are exact complements and each threshold event is counted once. The opponent's prior points allowed mixes pace, schedule and defense. The baseline is simple and does not establish that the finding adds value to a stronger opponent-aware model. Whole-game intervals condition on fitted predictions and do not address all repeated-team, date, training or adaptive-search uncertainty.

## Protocol deviation and practical limits

The scorer reused round 116's bootstrap implementation and therefore used seeds **11402** for score differences and **11401** for coefficient intervals, instead of the preregistered **11802** and **11801**. This was an implementation error identified after the scoring run started; no rerun was made. The number of draws, resampling unit, estimands and correction followed the registered protocol. Treat the reported intervals and p-values as exploratory with this deviation.

The source is retrospective and cannot authenticate historical receipt times, corrections, lineups, availability, actual market thresholds or settlement. There were no matched Kalshi asks or fills, so market log loss, fee and +1-cent stress, paper ROI and 750x+ ticket EV are unknown. No tickets were built or graded, and no model was promoted or wired live.

The [protocol](PREREG.md) was committed as `1d245c0b7` and the planned exploratory look registered before reading historical outcomes. The [scorer](study.py), [synthetic checks](test_study.py), and planned [look record](LOOK_RECORDS.jsonl) were committed as `efc1cfb15` before the single run. Six synthetic tests passed, including no target/previous-day score leakage, complementary probabilities, monthly fit boundary, optimizer failures and Holm arithmetic. The clustering test checks event-to-game grouping, not full bootstrap statistical coverage. Three conflicting team-games were excluded.

This is the **third and final conservative overlapping look** on the 2022–23 game sample: it is closed. The shared ledger has other lanes' uncommitted changes; both records were appended there and preserved in the round, without committing unrelated work. Future work needs a genuinely independent, timestamped and priced cohort, a stronger baseline, and the actual side-selection rule; do not rescore this sample or touch the closed forward fit, sealed looks, live databases or protected processes. There is no new market scoreboard value.
