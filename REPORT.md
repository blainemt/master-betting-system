Raw data recovery completed on November 5, 2026. Marker: `rawdata_restore_20261105`.

Restored and independently hash-checked 48,476 missing files (14.75 GB) from the
28 local maintenance archives. All 48,535 archived paths now exist; 59 existing
paths were preserved. Disk maintenance caused the accidental removals on
November 4 and now preserves originals and backups even with `--apply`.

Fixed NHL's filename-based season selection, which silently loaded zero
players when ESPN IDs sorted above NHL IDs. A fresh runtime now loads 749
skaters. NBA, NHL and NFL prop prediction CLIs pass, with each final run below
1 GiB RSS. The supported NFL game prediction also passes; intentionally retired
NBA/NHL game artifacts remain blocked.

Read-only Dabble candidate checks returned model probabilities in all three
leagues: 102 NBA rows, 246 NHL rows and 21 NFL rows. Unsupported markets retain
explicit coverage limits. Official NHL records confirm Evangelista on NJD and
McTavish on STL. Vancouver–Winnipeg still has a one-hour NHL/ESPN start-time
conflict, and its projection guard remains in place.

The detailed [recovery report](research/overnight_nov3/queue/rawdata_restore_20261105_1110/REPORT.md)
contains the cause, receipts, verification, coverage limits and cached-runtime
activation caveat. All 83 selected tests pass. No services were restarted, no
bets/orders/RFQs were placed, no protected lists or real-bet files were written
by this task, no data was deleted and nothing was pushed. The old root
operations report is preserved at [research/ops/REPORT.md](research/ops/REPORT.md).

## Served probability cap — 2026-12-02 (paper-only)

Added `models/serve_cap.py`, capped new paper-trial candidates in `data/paper_trial_2026-11-06_to_2026-12-05/_build_day1.py`, research scores in `research/megaparlay/score.py`, and future `k_legs` builds in `research/mass_search/build_data.py`. These outputs retain `model_p_raw` and `model_p_capped`; coherent score NO sides also retain `no_p_raw` and `no_p_capped`. Invalid non-finite inputs are rejected or omitted. Added `tests/test_serve_cap.py`. No frozen cohort or generated dataset was rewritten.

The 154 trace rows all exceed 0.99, so all 154 would change to 0.99 under this bound (153 NBA, one NFL); this is calculated from the trace values, not a regenerated cohort. The research 0.95 rule in `research/strategy_lab/exp39_forward.py:65` is an ask fallback, not a numeric cap: it remains in place and must not be replaced by 0.99.

The NBA daily predictor exports a PMF without a line or side, not a served model probability. It remains unchanged to preserve the Out `[1.0]` assertion and byte-for-byte carry-forward. This patch does **not** establish a universal serving guarantee: live/shared paths still calculate raw PMF probabilities at `models/v2/runtime.py:87` and `:117`, `models/nba_event_forecasts.py:61`, and `models/capture_alias.py:44`. Bet Placer should apply the helper at its final selected-side boundary, preserve push semantics and report raw/capped values. No direct PMF read was found in `scripts/place_combo.py`; it consumes model probability fields at lines 372 and 556. Other uncapped candidate paths include `scripts/alt_parlay_build.py:35`, `scripts/tonight_candidates.py:35`, and `scripts/weekend_football_slate.py:27`; the first builds live-eligible tickets and was left to its owner. This patch does not change live placement code or promise a cap for its readers.

Validation: 28 tests passed across `tests/test_serve_cap.py`, `tests/test_nba_predict_carryforward.py`, `tests/test_nba_injury_scheduler.py`, and `tests/test_nba_injury_freshness.py`. The NBA `verify.py` check fails at line 15 before the PMF assertions: all five `results.json` selections disagree with `artifacts/selection.json`. The artifacts predate and were not changed by this work. Verification was run with the output write suppressed; no verification artifact was modified.
