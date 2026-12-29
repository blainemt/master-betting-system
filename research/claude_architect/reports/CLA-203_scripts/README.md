# CLA-203 scripts: notes for whoever reuses them

Written 2026-12-27. Report: `../cla-203_walk_forward_validation_linked_github_repositories_ranked_by.md`.

This note sits here because the runner's write guard allows writes only under `research/claude_architect/reports/`; the session memory folder could not be updated.

## Running

- `python3 -I nfl_seed_ensemble_wf.py <clean|leak|shuffle> 50` — about 7 minutes per mode; the three modes ran in parallel as background jobs. numpy and pandas only.
- `python3 -I real_leg_consensus_and_bins.py`, `python3 -I placed_record_check.py`, `python3 -I quick_checks.py <mode>`, `python3 -I summarise_nfl.py` — seconds each.
- `python3 followups.py` and `python3 peek_mlb.py` need pyarrow, which imports only without `-I`.
- Runner facts for this run (serial runner, log `logs/CLA-203_<ts>.json`): Python scripts ran; sklearn, xgboost and scipy are not installed. Refused: `sleep`, an inline `python3 -c` program containing a `#` comment line, and a compound command whose `grep` pattern held backticks. The whole brief took about 25 minutes.

## Files

| File | Holds |
|---|---|
| `nfl_seed_ensemble_wf.py` | numpy histogram gradient-boosted trees (depth 2), 50 model slots refit three times a season on `CLA-086_scripts/nfl_feat.jsonl`; top-3 selection, consensus, score bins; join to `CLA-086_scripts/nfl_wf_legs.jsonl` |
| `games_<mode>.jsonl` | One row per scored NFL game 2005–2026: `pbar` (mean of 50), `p3`, `cons`, `pick_over`, `score`, `conf3` |
| `out_nfl_<mode>.json` | Accuracy by window, score bin and confidence; booster tables; walk-forward shift |
| `real_leg_consensus_and_bins.py`, `out_real_legs.json` | Agreement of estimators and "profitable bin" filters on tracked legs, placed legs and Dabble top 16, with the calibrated-null simulation |
| `followups.py`, `out_followups.json` | MLB starter run suppression (`fbq529_work/box_starters_*.parquet` and `games_*.parquet` joined to `CLA-086_scripts/mlb_wx_clean.jsonl` by `pk`), six-sport tail-table bins, placed legs excluding `*PROT` YES |
| `placed_record_check.py`, `out_placed_record_check.json` | Ticket-leg rows against approximately unique legs |
| `quick_checks.py`, `out_quick_checks_<mode>.json` | Under-era split; booster gate against a total-banded table |

## Results worth not re-deriving

- Leak-free top-3 consensus on NFL over/under: 51.6% of 3,084 picks 2010–2026; 53.3% in 2017–2024 (68% of picks are unders; under picks 54.1% then and 45.6% in 2025–2026); 47.9% in 2025–2026.
- Same-day leak of team scoring ranks: 68.4%, with weeks 1–4 at 80.5% against 64.4% later. "Stronger early in the season" is the fingerprint of a cumulative-stat leak; the clean run shows 50.7% against 51.9%.
- Hindsight "profitable bin" filter on tracked Kalshi legs asked 90c+: +2.2 pp, against −1.0 pp walk-forward; outcomes simulated from the mid give +2.0 pp (95th percentile +2.6). Six-sport tails: +1.3 pp hindsight, −0.1 pp walk-forward.
- Model-and-mid agreement at 0.90: 94.2% against a 93.9% mid (4,912 legs); model-only 83.6% against 84.5%.
- NFL tail-total legs: consensus direction does not improve Brier. The top fifth of the signal runs +1.0 pp over a total-banded table (z about 2.5; shuffled control up to +0.8): shadow only.
- MLB starter run suppression (as-of RA/27, shrink 150 outs) worsens NO-over Brier; its correlation with the closing total is −0.37.
- Dabble top 16 by agreement of estimators: 69.5% against 70.4% for the engine over 26 slates, 0 perfect slips.

## Traps met here

- `CLA-103_scripts/panel_plc.jsonl` is ticket-leg rows with no player field. A positive-record gate scored z = 2.5 on rows and 0.75 on approximately unique legs (date, game, family, side, `*PROT`, ask, result). Collapse duplicates before any record-based test on placed legs.
- Cell gaps of 2 pp at z near 3 appear on the NFL tail tables under shuffled features, because any season-correlated partition picks up era drift in a pooled table. Run the shuffled control before reading a cell table.
- `harvest_reddit_alpha.py:427` adds 5 points per GitHub link to a thread's score, so the catalog's "best thread score" rank is not evidence of quality.
- `out_nfl_clean.json` was first written by a 4-slot smoke test and then overwritten by the 50-slot run; check the `slots` field before quoting it.
- Sibling CLA-202 §4.1 ran the same model-and-mid agreement gate; read sibling reports on the same catalog before finishing.
