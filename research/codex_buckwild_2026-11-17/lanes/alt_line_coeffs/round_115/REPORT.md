# Round 115 — exploratory college alt-spread coefficients

## Head-coach review

Round 114 identified a statistically detectable interaction with an extremely small player-point effect, but did not establish a priced edge. This round finished the separate college spread coefficient test. A predictive gain against a simple historical baseline still does not prove an executable edge.

## Verdict: NEEDS_FORWARD_DATA

On **5,623 games and 11,246 manufactured spread-threshold events**, evaluated over five monthly folds in the exposed 2023–24 season, the opponent scoring-defense proxy improved both scores after Holm correction. Fatigue and recent form did not survive. The previous-day schedule is only a fatigue proxy; coaching was unavailable because a dated coaching history was not established. These are individual, separately fitted coefficients, not a combined model.

| Term | Log-loss change, candidate minus baseline [95% game CI] | Holm p | Brier change [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Back-to-back differential | −0.000225 [−0.000409, −0.000047] | 0.0852 | −0.000083 [−0.000156, −0.000012] | 0.1070 |
| Recent form differential | −0.000004 [−0.000015, +0.000007] | 1.0000 | −0.000002 [−0.000006, +0.000002] | 1.0000 |
| Opponent scoring-defense proxy | −0.002697 [−0.003619, −0.001753] | 0.0016 | −0.000874 [−0.001269, −0.000486] | 0.0016 |
| Coaching | Unavailable | — | Unavailable | — |

Negative changes favor the candidate. The baseline log loss was **0.495771** and Brier **0.161129**; the matchup candidate scored **0.493074** and **0.160255**. The last fold's matchup coefficient was **+0.3278 [0.2692, 0.3876]** on the logit scale per 20-point differential in the teams' prior points allowed; fatigue was **−0.1194 [−0.1743, −0.0628]**, and form **+0.0241 [−0.0005, +0.0468]**. Coefficient intervals are training-game bootstrap intervals for the last fold, not causal effects; 497–500 of 500 refits succeeded. All eight prespecified term-by-metric comparisons, including unavailable coaching, entered the Holm correction. YES and NO are complements and contribute one event per threshold, not two independent samples.

## What this does and does not show

The historical target is a manufactured −10.5/+10.5 margin threshold, with one team orientation chosen by team ID. The proxy measures prior points allowed, which mixes pace, opponent strength, and defense. The baseline uses recent margins but no home-court, roster, or opponent-quality adjustment, so the gain may reflect information missing from that weak baseline or confounding; it does not establish a coaching or causal matchup effect. Training histories may include previous-season games and player turnover. Retrospective data do not authenticate receipt times, later corrections, neutral venues, lineups, real exchange contract terms, or asks. Score intervals condition on the fitted predictions and omit training uncertainty, repeated-team/date dependence, and the larger adaptive research search.

No market comparison, fees, one-cent price stress, paper ROI, fills, or 750x+ ticket EV could be measured from these unpriced boxes; none is claimed. No model was promoted or wired. The next meaningful drill is a separately eligible, prospectively frozen, timestamped and priced cohort with a stronger opponent- and venue-aware baseline. Respect all existing seals and caps.

## Custody and verification

The [preregistration](PREREG.md) was committed as `74a259348`, and the planned look was appended to the shared ledger before outcome scoring. The [scorer](study.py) and [five synthetic tests](test_study.py) were committed as `c8d3d0640` before the single run. Tests covered target and previous-day score isolation, team reversal and complementary probabilities, reciprocal-game validation, Holm arithmetic, and both coefficient signs. Three conflicting team games were excluded. [Results](results.json) contain fold counts, all coefficients, intervals, and selected-column source hashes; [look records](LOOK_RECORDS.jsonl) preserve the planned and scored registration.

Count this as the **third and final conservative overlapping look** on the round-113/114 2023–24 game sample; it is closed. The shared ledger already contained unrelated working-tree changes, so this round's entries are appended there and preserved in its local look records without committing other lanes' changes. No fwd_dec3 gate, sealed cohort, live database, real-bet data, placement code, or protected process was touched.
