# Exp 209 ADDENDUM 1 — IDEA-280: score the frozen IDEA-272 candidates on Kalshi forward-tracker NHL legs
Hashed before the first look on this venue. The frozen exp209_ledger_272.py (SHA c7d31950...6afb) is NOT edited. Paper only, read-only inputs.

## Venue change (disclosed)
- Exp 209 scored Dabble NHL pick'em rows (research/matchup_features/scratch_calib_nhl_dabble.pkl, ends Dec 7). This addendum scores Kalshi NHL player-points legs
  logged pre-tip by the forward tracker (research/forward_tracker/log.jsonl), graded by forward_tracker/results.jsonl.
- Model probability: tracker `model_p` (side probability) instead of Dabble `model_prob`.
- Side: Kalshi YES on points N+ = over (sgn +1); NO = under (sgn -1).
- Kalshi mid = (ask + bid)/2 of the leg's side at the last pre-tip snapshot. Reported as a descriptive benchmark Brier only; the gate compares candidate vs B1 as preregistered.

## Frozen coefficients (unchanged from exp209_ledger_272.py)
- C-G1: logit(p) = 0.1673 + 0.6605*logit(model_p) - 0.1836*backup*over - 0.0482*backup*under
- C-PP1: logit(p) = 0.0870 + 0.7179*logit(model_p) + 0.2754*x_pp_z - 0.0931*oppq_s
- B1:    logit(p) = 0.08860118 + 0.7192571*logit(model_p)

## Rows
Forward rows = tracker NHL player_points legs, last pre-tip snapshot per (ticker, side), leg date (ticker 26DECdd) >= 2026-12-08, graded finalized, and with the goalie/PP features available.
Feature sources (read, not edited): NHL Specialist team_goalie_flags.pkl and Matchup Engineer scratch_nhl_games.pkl via p2_role_nhl.asof/add_x.
Known at writing: both feature files end Dec 7, so feature coverage for Dec 8+ rows is 0 until the NHL Specialist refreshes them. Rows without features are counted as "awaiting features", not scored.

## Gate (same as preregistered)
n >= 300 forward rows AND delta-Brier (candidate - B1) CI upper < 0 (game-clustered bootstrap, B=1000, seed 7) AND nights won >= 60% (night = leg date) AND realised sign matches the frozen sign.
Sign proxy: sign of mean((p_cand - p_B1) * feature) on rows where the feature is nonzero, vs frozen (backup*over -, backup*under -, x_pp_z +, oppq_s -).
One look per candidate when n >= 300: writes exp209_LOOK_280_<cand>.json once.
