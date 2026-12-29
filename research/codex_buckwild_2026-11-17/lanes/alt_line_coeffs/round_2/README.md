# Forward collector

Run after the coefficient artifact and collector are committed:

```sh
nice -n 10 ionice -c3 python3 research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_2/forward_logger.py
```

The process is paper-only and polls the existing local read-only databases. It appends the first qualifying ticker/side observation to `forward_legs.jsonl` under a file lock; each entry records actual ask/depth, feature timestamps, calibrated base, the artifact SHA-256 and any available coefficient-adjusted probability. It does not query results, settlements or order endpoints. Each run should be bounded to less than two hours; an external supervisor can restart it. `--once` performs a single pass. The current source-backed A2 extractor cross-checks recent team fixtures against the independent game-lines schedule and excludes unknown or future histories. For alternative certified data, `--schedule path.json` accepts `published_at` (timezone-aware), `complete_since` (Pacific date), and `games` (objects containing `start_utc`, `home_abbr`, `away_abbr`, `known_at`, `completed`). The producer must establish completeness: this flag is not inferred from a partial list.

`betas.json` is the only frozen coefficient artifact. Missing factors are null or explicitly marked NOT_FITTED; no adjusted probability or scoring eligibility can be inferred for them. A1 needs timestamped head-coach assignments, close-game starter minutes and market closes. A3 needs player-stat and team-rating histories with publication times. A4 needs dated position, defensive and pace/rating histories. `features.py` supplies timestamp-checked primitives for the portions that can be defined, but does not certify or supply those missing sources. No future refitting can retroactively qualify already logged legs. `train_fatigue.py` trains only on pre-cutoff historical NBA game-line quotes and final box scores, not settlement records; no closed player-prop sample or sealed CBB cohort is selected. Its independent reference schedule checks completeness only; timestamps for the actual input schedule are from the recorded master event. `fit_betas.py` provides the general offset-ridge fit and validates timestamps and sample exclusions for a future approved training input.

No scoring is authorized before Dec 4 noon PT, 150 settled observations per test, and a look-ledger registration made before results are read. Report Holm-adjusted results and game-clustered intervals. Stop capture if the coefficient artifact or code changes; a changed artifact requires a new prospectively valid freeze.
