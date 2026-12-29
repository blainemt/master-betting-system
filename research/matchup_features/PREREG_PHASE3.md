# Preregistration: phase 3 candidate terms (frozen Tue Dec 8 2026 3:29 PM PT, before Dec 8 2026 games tip)
The coefficients are frozen in phase3_frozen_terms.json. Each was fit on all settled live Dabble rows with game dates Nov 15 to Dec 7 2026 (PT), first pregame forecast per contract. Definitions are in p3_terms.py (feature code in p2_form.py / features.py / p3_data.py). Nothing below changes after this commit.

Terms (all are logistic layers on logit(model_prob); B1 is the same layer without the x terms, frozen alongside):
1. nba_form_ewm3: x_ewm = side × log((EWM hl3 of stat + 0.5) / (projected_stat + 0.5)), clipped ±1.5.
2. nba_b2b: side × own-team B2B, side × opponent B2B.
3. nhl_b2b_side: own-team B2B × over, and own-team B2B × under (separate, not sign-tied).
4. nhl_points_under_cal: its own intercept and own slope on logit(model_prob) for NHL player_points unders.

## Forward gate (prospective; only games with PT game date >= 2026-12-08, settled after this commit)
- **Rows:** venue Dabble, model_prob present, settled win/loss, first pregame forecast per contract. Term 4 is also reported on the Kalshi KXNHLPTS legs in data/real_kalshi_combos.jsonl.
- **G1, every-night gate** (the scripts/fit_cal_blend.py rule, with the frozen term vs frozen B1): every night with at least 30 rows in the term's affected scope must beat B1 on Brier AND log loss. Fewer than 30 rows is "insufficient sample". The scopes are:
  - all rows for terms 1 and 2;
  - NHL rows for term 3;
  - NHL points rows for term 4.
- **G2, pooled:** the game-clustered bootstrap (1,000 draws) 95% CI of term minus B1 excludes 0 on both Brier and LL, with Holm correction across these 4 terms.
- **G3, minimum:** at least 7 evaluable nights.
- **Verdict** is PASS only if G1, G2 and G3 all hold. Otherwise it is FAIL or PENDING (still accruing).
- **Promotion** still requires the project's promotion path, which no file drop provides: an engine/projection code change plus a calibration-registry release. See PROMOTION_PACKAGE.md.

Scorer: `python3 research/matchup_features/p3_forward.py` (read-only on master.db; no cron).
