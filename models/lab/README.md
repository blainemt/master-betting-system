# Projection signal lab

Run `python3 -m models.lab.run` from the repository root with the cached data
snapshot and the existing v2 training dependencies installed. It does not fetch
external data or modify base model pickles. Reports are written to
`research/SIGNAL_LAB_RESULTS.md` and `research/signal_lab_results.json`.
Intermediate date-ordered fold frames are gitignored in `data/lab_*.pkl`.
`SIGNAL_LAB_REPORT_ONLY=1 python3 -m models.lab.run` rebuilds the reports from
those frames without refitting the base models.

Each clue is a prespecified group of prior-game features, fitted as an additive
ridge correction to the current model's stat residual. Scaling, coefficients,
intercept, base models and probability distributions are fitted on training data
only. Probabilities use each base model's native distribution. Features inferred
from realized participation, untimestamped starters and historical closing game
lines are excluded. Every tested clue and both replacement-model ablations enter
one global Benjamini–Hochberg family at q=0.10. Train-only hyperparameters are
fixed (ridge penalty 100). A positive discovery lift is required in MAE, RMSE,
log loss and Brier; later confirmation additionally requires improved ECE.

`python3 -m models.lab.promote nba` and `python3 -m models.lab.promote nfl`
materialize the currently approved role-trend corrections with coefficients fit
only through the selected operational base artifact's cutoff. The two small JSON
artifacts are versioned. NBA/NFL daily prediction generators apply them before
exporting distributions. Family/cutoff mismatches and retrospective prediction
dates fail closed. Rerun the reports after materializing corrections to record
runtime status. Existing saved daily snapshots are not rewritten; corrections
apply when the next daily forecast is generated. Base model training artifacts
remain intact. The app retains its existing paper-only validation policy.

All historical test thresholds are synthetic. The captured NFL forecasts are
six-target study contracts without odds; prop quote captures postdate the test
seasons. Neither synthetic-line hit rates nor small residual lifts establish a
profitable live betting edge. See the reports for provenance, effect sizes,
before/after metrics, multiplicity adjustment and unavailable clues.

App integration: `/api/picks?date=YYYY-MM-DD&league=nba&sort=margin` returns
`projected_stat`, `line`, `projection_margin` (projection minus line), and
`projection_margin_sd` (null if predictive SD is unavailable). Ranking modes
`margin` and `margin_sd` orient the signed gap toward the selected over/under;
`probability` and the existing `balanced` default are also available. The UI has
a sort selector and sortable projection columns. Each shown snapshot stores the
same fields immutably in `pick_log`, including after a venue-line change.

Verification: `MB_DB=/tmp/mb_signal_tests.db SCHEDULER=0 python3 -m unittest discover -s tests`.

Vacated usage proxy study: `python3 -m models.lab.vacated` evaluates NBA, NFL
and NHL using cached historical box scores, checkpointing features, base fold
predictions and completed candidates in `data/vacated_*`. Reports are
`research/VACATED_USAGE_RESULTS.md` and `research/vacated_usage_results.json`.
This study explicitly assumes box-score absences were known pregame; it does
not establish historical announcement timestamps. Both EB and learned candidates
enter the existing global BH family and later confirmation gates. A selected
winner is fit through the operational artifact cutoff and materialized under
`models/lab/artifacts/vacated_*`; daily generators consult the recorder's
read-only injury snapshots and export `vacated_adj` and flags per market/leg.
Missing/stale (>12h) snapshots and rejected markets leave means unchanged.
Delete study checkpoints before changing the feature protocol or source snapshot;
otherwise reruns resume completed results. No base model pickles are changed.

`python3 -m models.lab.vacated_real` adds the **vs real closing lines**
diagnostic using the read-only `data/odds_hist.db` copy and
`odds_hist.eval.contracts` matching/devig/strike-selection helpers. It reuses
original OOS fold fits, scores both candidate methods against actual modal
contracts, and writes per-market checkpoints under `data/vacated_real_*`.
Delete those checkpoints when changing inputs or the diagnostic protocol.
PRA uses summed same-book P/R/A lines with unknown prices (-110 assumed),
not a real PRA market. A failed PRA subset retention gate writes a persistent
`vacated_runtime_policy.json` demotion: runtime becomes a zero adjustment and
subsequent synthetic report regeneration or promotion cannot restore it.
Previously rejected markets are never automatically promoted by this diagnostic.
