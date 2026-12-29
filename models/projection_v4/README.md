# Projection v4

Local-only research package, isolated from production. Binding design:
[PREREG.md](../../research/projection/PREREG.md).

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python3 -m models.projection_v4.run
python3 -m models.projection_v4.run --sport nhl
python3 -m unittest discover -s tests
```

The CLI reads raw NBA/NHL boxes, NHL game-level PP statistics, NFL weekly/snap
CSVs, and the historical props database in SQLite read-only mode. It never calls
The Odds API or writes forecasts/pick logs. No game-line databases are accessed;
the supplied NFL games CSV provides schedule and closing spread/total context.

`panels.py` builds lagged player/team features. `fit.py` makes expanding
monthly/weekly opportunity and exposure-weighted rate fits. `metrics.py` provides
push-conditional distributions, oracle decomposition, and date-cluster inference.
`run.py` selects the recipe on secondary data, calibrates using earlier OOF
predictions, and writes the report and JSON. XGBoost uses two threads.

Panels, joins, prediction matrices and scored contracts are cached under ignored
`data/projection_cache/`. Prediction caches include a source/feature signature.
Raw and joined caches are snapshots: remove this package's cache directory before
running on newly added or corrected source data. A single-sport run combines
available cached sport results; missing markets count as p=1 in the fixed BH
family of 18. A complete nine-market conclusion requires running all sports.

Positive reported loss/Brier differences favor the candidate. RMSE improvement
means EWMA5 minus candidate RMSE, with a paired bootstrap. Oracle opportunity
shares are descriptive MSE reductions; oracle contributions are nonadditive.
The JSON includes prior production reports, detailed selected recipes,
coverage, primary/secondary scores, and separate fresh NHL scores. Public
historical projection comparisons are unavailable. See RESULTS.md for timing,
non-blind evaluation, selection, DNP and execution-price caveats.
