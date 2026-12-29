# Wave17 W2 game-line model coverage

Connected existing frozen NFL ML, spread and total estimators to game_model → top_lists.model_prob → placeable. No training or new probability model. The selected saved estimator supplies Model %; no market pool, mid or price is used. Signed away spreads are converted to the equivalent home threshold before complementing the predicted side. Integer spread/total classifiers remain unsupported because training excludes pushes.

The old adapter only consumed daily ML forecasts (the only cached export is October 21), rejected totals, and never called the saved spread/total estimators. The new adapter reconstructs prior-only NFL team features from cached nfldata results, with the saved parameters. NBA/NHL artifacts remain retired for SBR provenance; no supported replacement estimator was found. No NBA rule was softened.

Offline identical-cutoff before/after audit:

| Date | Candidates | Scores before | Scores after | Admitted |
|---|---:|---:|---:|---:|
| 2026-10-28 | 3083 | 0 | 0 | 0 |
| 2026-10-29 | 374 | 0 | 88 | 0 |

The new scores comprise 50 NFL spreads and 38 NFL totals. No cached NFL ML candidates are present; real-artifact ML and exact-side complement tests pass. None of the 88 reaches 89%. Conditional ticket rebuild was not triggered. October 28 candidates are all retired NBA/NHL coverage. Counts are overlapping captured observations, not unique contracts. W2_model_coverage.json records full per-observation model/ask diagnostics and exclusions. Cached asks are historical evidence, not live validation.

Validation: 68 targeted tests passed covering frozen estimator routing, exact strike and side, prior-date features, retirement guards, model purity, placeable integration and canonical admission rules. Rules remain our model_p ≥89%, 0 < captured Kalshi ask ≤90¢, model_p − ask ≤15pp, plus existing production gates.

No orders, network calls, or paid services. Odds API calls/credits consumed: 0 (no quota decrement). Existing wave15 near-tip process/output was not changed. Local commit only; never pushed.
