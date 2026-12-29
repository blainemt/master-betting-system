# Round 113 — exploratory college player-point coefficients

## Head-coach review

Round 112 had too few independent training games and failed to improve its baseline; its overlapping evaluation sample is closed. This test used five chronological monthly folds and more training games, but still relies on exposed retrospective appearances and a simple baseline. Small statistical improvements here do not prove a Kalshi edge.

## Result: recent form and opponent proxy improve both scores

The evaluation covers encoded 2024 season games from **November 2023 through March 2024**. Fatigue and form cover **207,372 manufactured player-threshold events in 6,119 games**; the matchup proxy has enough opponent history for **199,582 events in 5,694 games**. Events are 10+ and 20+ points conditional on a recorded appearance. YES and NO are complementary and counted once for inference. Coefficients were fit on prior months only, with the prespecified two-day boundary embargo. Each fold had 4,739–10,121 training games for fatigue and form, and 4,525–9,482 for matchup.

Candidate minus baseline: negative improves prediction. The 95% intervals resample whole evaluation games and condition on the fitted monthly predictions. Holm-adjusted p-values cover eight prespecified family-by-metric tests, including unavailable coaching.

| Term | Metric | Baseline | Candidate | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---:|---:|
| Back-to-back | Log loss | 0.344470 | 0.344453 | −0.0000168 | [−0.0000375, +0.0000042] | 0.3521 |
| Back-to-back | Brier | 0.108447 | 0.108435 | −0.0000121 | [−0.0000196, −0.0000047] | 0.0072 |
| Recent form | Log loss | 0.344470 | 0.344120 | −0.0003498 | [−0.0003768, −0.0003220] | 0.0016 |
| Recent form | Brier | 0.108447 | 0.108333 | −0.0001138 | [−0.0001235, −0.0001039] | 0.0016 |
| Opponent points allowed | Log loss | 0.341061 | 0.340572 | −0.0004889 | [−0.0006052, −0.0003722] | 0.0016 |
| Opponent points allowed | Brier | 0.107309 | 0.107177 | −0.0001317 | [−0.0001719, −0.0000911] | 0.0016 |

Form and the opponent proxy survive the prespecified correction on both metrics; fatigue survives for Brier only. The effects are numerically small. The matchup baseline excludes opponent defense, and the proxy mixes pace, schedule and defense; this is a comparison to a weak baseline, not evidence of a causal coaching or defensive effect. Coaching was unavailable because a dated history was not established.

The last fold's training coefficients, on the logit scale, were fatigue **−0.0360** (95% training-game bootstrap CI **[−0.0532, −0.0202]**, 498 successful draws), form **+0.1721** (**[+0.1607, +0.1827]**, 500), and matchup **+0.1951** (**[+0.1777, +0.2148]**, 500). These are conditional fold-specific associations, not probability-point changes. All five coefficients and sample counts per term are in [results.json](results.json).

## Qualification and next drill

The archive and its 2023–24 seasons were previously used as history, so these folds are exposed, not blind. Three conflicting team games were removed. A protocol limitation discovered after scoring: the scorer verifies each **target** player row against the reciprocal team-game record only after constructing prior player histories. As a result, an otherwise valid past appearance with an unmatched or invalid team record can contribute to a later player's baseline or form. This falls short of the preregistration's team-game matching requirement if read to apply to all historical rows; its prevalence and effect are unknown. Do not rerun this sample to repair it. Also, the scorer's degeneracy guard examines row-level paired differences rather than every game-bootstrap distribution, a narrower guard than stated; observed intervals are nondegenerate. Treat the result as **exploratory with protocol deviation**, not a clean confirmatory test.

The historical archive cannot establish when box scores, corrections, player availability or team assignments were known. Previous-day game flags are retrospective schedule proxies; two-day score lag reduces, but does not authenticate, information timing. Game clustering does not separately account for repeated players, teams or shared dates, coefficient-fit uncertainty, or the broader adaptive search. Manufactured thresholds lack actual contracts and matched asks. Market log loss, fees, +1 cent stress, paper ROI and 750x+ ticket economics are unavailable; no ticket was built or graded and no model is promoted or wired live.

The [protocol](PREREG.md) was committed as `7737593a0` and the shared planned look registered before reading the selected outcomes; the [scorer](study.py) and five passing [synthetic tests](test_study.py) were committed as `04cebb6b5` before the single run. Source selected-row hashes and folds are retained in results. The next meaningful test needs an independently eligible forward sample, verified source timestamps and pregame lineups, a stronger opponent-aware baseline, and matched Kalshi asks. Respect all sample and family caps; do not touch sealed cohorts or the closed forward gates.
