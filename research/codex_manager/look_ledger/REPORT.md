# Exposed-sample look ledger backtest

Paper-only retrospective audit; source snapshot: completed round results through round 345. No round output was rewritten. `nba_points_84sides` denotes the round 208 parent sample (84 selected sides, 39 games), including overlapping subsets; it is not a claim that every analysis has n=84. The ledger is comparison-level: each reported sign, comparator and metric is a separate look; a zero-score screen is recorded as unavailable. Closure at three looks is a signal for future callers, not retroactive deletion.

The NBA family contains **379 registered comparisons in 37 rounds**, including subsets and unavailable screens. **12** saved intervals exclude zero, across **5 rounds** (317, 325, 330, 344, 345); **0** survive Holm at 5%. Within the original 208–321 request, **1** comparisons in **1 round(s) exclude zero**, and **0** survive adjustment against the entire recorded family through 345. These counts cover every captured comparison, not only comparisons with the ask.

| Round | Comparison | n | Estimate | Original 95% CI | Holm p | Survives? |
|---:|---|---:|---:|---|---:|---|
| 317 | plus-control-brier | 84 | 0.0025884505 | [4.2109859e-05, 0.0054249279] | 1 | no |
| 325 | p-ask-brier | 22 | -0.020257397 | [-0.036889859, -0.00043635148] | 1 | no |
| 330 | minus-control-brier | 84 | -0.00073299174 | [-0.0014744919, -0.00011927294] | 1 | no |
| 330 | plus-control-brier | 84 | 0.00078447864 | [0.00017344485, 0.001530799] | 1 | no |
| 330 | plus-control-logloss | 84 | 0.001947046 | [0.0001252585, 0.004127285] | 1 | no |
| 344 | minus-control-brier | 84 | -0.00041449621 | [-0.0008760521, -3.5436511e-05] | 1 | no |
| 344 | plus-control-brier | 84 | 0.00042512344 | [4.7695332e-05, 0.00088475691] | 1 | no |
| 344 | plus-control-logloss | 84 | 0.0010472703 | [2.83118e-05, 0.0023199893] | 1 | no |
| 345 | minus-control-brier | 84 | -0.001778675 | [-0.003109024, -0.00050953394] | 1 | no |
| 345 | minus-control-logloss | 84 | -0.0046276733 | [-0.0085927719, -0.0010864611] | 1 | no |
| 345 | plus-control-brier | 84 | 0.0019747328 | [0.00068444099, 0.0033355684] | 1 | no |
| 345 | plus-control-logloss | 84 | 0.0052011455 | [0.0015902974, 0.0092471042] | 1 | no |

Round 325 is the only captured ask-relative interval above: its Brier difference favors the model on a 22-side subset, but does not survive Holm. All remaining listed intervals compare sensitivities to an arbitrary control; their sign is not a claim that a forecast beats the ask. The blindspot’s 12 rounds were a historical snapshot; additional rounds and overlapping subsets occurred before and after it.

The backfill records all saved aggregate comparisons found in the selected NBA and CBB round `results.json` files, CBB spread/total subgroups, the separately saved initial round 315 analysis, and the eight documented player-tail primary candidate-minus-ask log-loss results (the last is an overlapping earlier-date split). Round 208 baseline intervals appear only at report precision. CBB first-spec round 312 had no usable scored results. Initial round 335 had zero qualifying NBA sides. Families can contain further unrecorded prior searches, other subgroups, or results outside this scoped audit; counts and adjustment are lower bounds, not proof of completeness. Player-tail secondary metrics and earlier searches are not comprehensively inventoried.

Holm uses one family per sample across all registered comparisons and treats missing results as p=1. The script approximates two-sided p values by a split-normal distribution fitted to each saved 95% interval and point estimate; adjusted intervals invert Holm for each candidate null. Percentile bootstrap intervals can be asymmetric and non-normal, so the reconstructed p values and intervals are approximate. Source clustering, date dependence, selection, exposure, and authentication limitations still apply; no result is prospective validation or a promotion.

To use: call `register_look(sample_id, round, variant, effect, ci, n)` for every result and check `is_closed(sample_id)` before initiating new sensitivity work. Registration remains allowed after closure to preserve the audit trail. Re-run `python3 research/model_continuous/look_ledger.py --render` after changes. `SEGMENT_SCOREBOARD.md` remains owned by the running loop.
