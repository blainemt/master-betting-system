# PRE-REGISTRATION: re-test of the under|nba ask-offset blend candidate (frozen, NOT scored)

Registered Tue Dec 8 2026, ~4:51 PM PT by Codex Manager. Source of the candidate: `REPORT.md` in this folder ("under|nba candidate (not shipped)":
refit on all graded tracker legs through Dec 11 and test Dec 12+; ship under|nba only if b CI excludes 0 on >=15 train games AND test Brier beats the ask with a CI excluding 0).
Look-ledger rules: `research/codex_manager/look_ledger/RULES.md`.

## Family / look count
- **family_id:** `blend|cal_blend_v1|ask_offset_refit` (BLEND calibrator, ask-offset refit).
- **sample_id:** `BLEND-UNDER-NBA-OFFSET-RETEST-DEC12PLUS`.
- The Dec 8 offset refit (train Dec 3-5, test Dec 6-7) was logged as a descriptive audit, not a look
  (`look_ledger/BLEND_OFFSET_REFIT_20261208_AUDIT.jsonl`). This re-test is **look 1 of max 3** for the family. One run only.

## Model (unchanged from refit.py)
logit(p) = logit(ask) + a + b * (logit(model_p) - logit(ask)), ridge lambda 0.1 on (a, b) toward 0, probabilities clipped to [1e-3, 1-1e-3].
Model input = **raw `model_p`** from the tracker. The calibrated `cal_p` variant is NOT part of this re-test.

## Exact cell
- **under|nba**: forward-tracker legs with `sport == 'nba'` and `side == 'no'`.
- Source: `research/forward_tracker/log.jsonl` (last pre-tip snapshot per leg) joined to cached Kalshi results in
  `research/forward_tracker/results.jsonl`, built by the frozen `build_dataset.build_tracker()`. Graded legs only; ungraded tickers are absent
  (same handling as the discovery fit). Cluster = `game|date`.
- Verified at freeze time: rebuilding in memory reproduces `legs_tracker.csv` exactly for under|nba (1,595 legs, 0 field mismatches on ask, model_p, y, game, date).

## Split (by Kalshi ticker date, PT)
- **Train:** all graded under|nba tracker legs dated **<= 2026-12-11**.
- **Test:** all graded under|nba tracker legs dated **>= 2026-12-12**, through the test end fixed at run time: the latest date >= Dec 12 before the
  first later date that is not yet graded. A date counts as graded when >= 90% of its logged pre-tip under|nba legs are in `results.jsonl`
  (past dates keep a few never-settled legs: Dec 5 192/200, Dec 6 568/581, Dec 7 364/381 at freeze time).

## Pass rule (ship the under|nba offset blend only if ALL hold)
1. **b > 0** and the 95% percentile CI of b from a game-clustered bootstrap on the TRAIN legs (B = 2000, seed 1) **excludes 0**.
2. **Test Brier(offset) < Brier(ask)** and the 95% percentile CI of Brier(offset) - Brier(ask) from a game-clustered bootstrap on the TEST legs
   (B = 2000, seed 2) **excludes 0** (upper end < 0).
3. **>= 15 train games** (REPORT.md clause). If 1 and 2 hold but train games < 15, the verdict is `PASS_STAT_CRITERIA_BUT_TRAIN_LT_15_GAMES`: not shipped.

Anything else: `FAIL_NO_SHIP`. If train < 40 legs or < 5 games, or test < 10 legs: `NOT_EVALUABLE` (same minimums as refit.py).
No other cell, variant, window or model input may be scored in this re-test. Descriptive log loss is reported, not a criterion.

## Run time / embargo
- Run on or after **Sun Dec 13 2026 00:00 PT**, once Dec 12 is graded. `retest.py` refuses to run earlier (checked before any file with outcomes is opened),
  refuses if Dec 12 is not graded, refuses if the frozen script hashes differ, and refuses to overwrite an existing `RETEST_RESULT.json` (one look).
- At freeze time no Dec 8+ outcomes were read: the only checks were outcome-free counts of logged/graded legs per date and an equality check of the
  rebuilt rows against the already-scored `legs_tracker.csv` (Dec 3-7).

## Command
    cd /workspace/master-betting/research/codex_manager/blend_offset_refit && python3 retest.py
Output: `RETEST_RESULT.json` (this folder).

## Freeze hashes
See `PREREG_RETEST_FREEZE.json` (sha256 of this file, retest.py, refit.py, build_dataset.py).
