# Exp 209 ADDENDUM 2 — IDEA-272 coefficient correction + NHL games feature source (Strategy Lab)
Written and hash-locked before the addendum-2 ledger ran. n was 0 on both arms at writing, so no look has been taken on any version.
Not edited: frozen exp209_ledger_272.py (SHA c7d31950...6afb), addendum-1 files (exp209_ADDENDUM_1_IDEA280.md, exp209_addendum1_ledger_280.py). Paper only.
Source of the corrections: NHL Specialist commit 48358924e (research/nhl/PROGRESS_2026-12-08.md, coef_check_2026-12-08.json).

## 1. Coefficients
- C-G1 (own-backup), REPLACED. Exp 209 paired the all-goalie-fit intercept/logit (0.1673 / 0.6605) with the backup terms and dropped the other goalie terms,
  but the backup coefficients are conditional on those dropped terms. Use the own-backup-only full-window fit on the 6,584 team-joined Dabble rows:
  logit(p) = 0.150242 + 0.673607*logit(model_p) - 0.201701*backup*over - 0.041084*backup*under
  (coef_check_2026-12-08.json key own_backup_only_on_team_joined).
- B1 PRIMARY (like-for-like, same 6,584 team-joined rows): logit(p) = 0.090425 + 0.710889*logit(model_p)   (key B1_full_on_team_joined)
- B1 SECONDARY (all 6,673 Dabble rows, the exp209 value): logit(p) = 0.088601 + 0.719257*logit(model_p)   (key B1_full; exp209 used 0.08860118 / 0.7192571)
- C-PP1 unchanged: logit(p) = 0.0870 + 0.7179*logit(model_p) + 0.2754*x_pp_z - 0.0931*oppq_s

## 2. Feature source
Both arms take the NHL skater-games table (player->team map, pp_z) from research/nhl/goalie_features_cache/nhl_games.pkl
(same 17 columns as research/matchup_features/scratch_nhl_games.pkl, fuller points coverage) instead of research/matchup_features/scratch_nhl_games.pkl.
Goalie flags stay research/nhl/goalie_features_cache/team_goalie_flags.pkl.
Before each look: cd /workspace/master-betting && python3 research/nhl/refresh_forward.py --since 2026-12-08
(NHL Specialist: idempotent, completed games only, writes only under research/nhl/goalie_features_cache/.)

## 3. Arms and rows
- Dabble arm: Dabble NHL rows (scratch_calib_nhl_dabble.pkl) with pt_date >= 2026-12-08 and settled y.
- Kalshi-tracker arm (IDEA-280): forward-tracker NHL player_points legs, last pre-tip snapshot per (ticker, side), leg date >= 2026-12-08, graded finalized;
  YES = over, NO = under; Kalshi mid = (ask + bid)/2 reported as a descriptive benchmark only.
- Scoreable row = settled AND joined to a team with goalie flags AND model p present.

## 4. Gate (unchanged from the NHL spec)
n >= 300 scoreable forward rows AND delta-Brier (candidate - B1 primary) CI upper < 0 (game-clustered bootstrap, B=1000, seed 7)
AND nights won >= 60% (night = leg date; candidate Brier < B1 primary Brier) AND realised sign matches the frozen sign
(backup*over -, backup*under -, x_pp_z +, oppq_s -; proxy = sign of mean((p_cand - p_B1) * feature) on rows where the feature is nonzero).
Secondary: the same contrasts vs B1 secondary, reported, not gated.
One look per arm per candidate when n >= 300: writes exp209_LOOK_ADD2_<arm>_<cand>.json once and refuses a second look.

## 5. Log note
The 4:03 PM PT row in exp209_ledger_272_log.jsonl (16:03:16-08:00) is a second run of our own frozen Exp 209 ledger (Exp 210 cycle), n = 0, no look. It is committed with this addendum.
