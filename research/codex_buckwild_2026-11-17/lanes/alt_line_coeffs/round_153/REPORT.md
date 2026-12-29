# Round 153 — free-throw-attempt interactions

## Head-coach review

Round 152 improved the handling of historical corrections but produced no coefficient or predictive result. That guard alone does not verify a point-in-time data source. This round tested a different, registered interaction question on existing historical data; reusing exposed data still cannot establish an executable edge.

## NOT_GO — neither interaction survived

In the **exploratory, exposed, unpriced** monthly walk-forward, 37,244 manufactured 2+ and 5+ NBA free-throw-attempt events in 952 games were evaluated during December 2002–April 2003. The YES and NO of each event are complements and count once. The table compares the interaction model with its corresponding model containing both main effects; negative changes favor the interaction. Intervals are pointwise 95% paired game-cluster bootstrap intervals; p-values are Holm-adjusted over all four interaction-by-metric tests.

| Interaction | Log-loss change [95% CI]; Holm p | Brier change [95% CI]; Holm p |
|---|---:|---:|
| Back-to-back × recent form | −0.00000097 [−0.00000906, +0.00000674]; 0.8016 | −0.00000128 [−0.00000400, +0.00000134]; 0.6677 |
| Opponent attempts allowed × baseline-favored orientation | +0.00005198 [−0.00000458, +0.00010857]; 0.3218 | +0.00001437 [−0.00000684, +0.00003712]; 0.6522 |

Neither interaction met the preregistered requirement of improvement in both scores at Holm p < 0.05. For context, the simple, unpriced baseline's log loss was 0.530785 and Brier was 0.165686. The last-fold fatigue × form coefficient was +0.0123 on the log-odds scale, with a 95% training-game bootstrap interval [−0.0150, +0.0391]. The matchup-orientation coefficient was −0.0088 [−0.0620, +0.0505]. All 200 refits succeeded for each interval. These are associations, not causal effects.

Baseline-favored orientation is **not** an observed YES/NO side selection. Actual selection behavior and prices are absent, so the requested matchup-by-selected-side effect remains untested. The archive lacks authenticated historical receipt and revision times; the back-to-back and opponent terms are proxies, and forecasts condition on appearing rather than modeling DNP settlement. The historical games were already exposed by round 150. The intervals condition on fitted predictions and do not capture retraining uncertainty, repeated players, teams, dates, or the wider adaptive search. No claim of market advantage follows.

No actual asks, fills or contract terms were available, so market log loss, fee-adjusted paper ROI, one-cent price stress, and 750x+ ticket economics are unknown. No ticket was built or graded, and neither interaction was promoted or wired. The next useful test requires authentic point-in-time observations and matched prices when the independent forward protocol permits it.

## Custody and verification

The [preregistration](PREREG.md) was committed as `252bc7cb1`; its planned exploratory look was appended to the shared ledger before outcome scoring. The [scorer](study.py), [tests](test_study.py) and copy of the planned registration were committed as `98e352173` before the single scoring run. All four synthetic tests passed. [Results](results.json) and [look records](LOOK_RECORDS.jsonl) preserve hashes and the scored entry. This was the second identified look on the exposed 2002–03 sample and the first for these interaction families. The shared ledger contains unrelated work, so the required planned and scored records were appended without committing other lanes' changes.
