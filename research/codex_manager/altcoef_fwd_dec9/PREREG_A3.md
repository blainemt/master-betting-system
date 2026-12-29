# PREREG_A3 — hot streak / recent form f_ewm3 (altcoef_fwd_dec9_A3)

Written Thu 2026-12-10 about 12:25 PM PT by Codex Manager (Grok-run, paper only), as step 1 of the Dec 9 3:15 PM PT redirect at the top of
`research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/MISSION.md`. Sample id **altcoef_fwd_dec9_A3**. Scorer: `score_altcoef_fwd.py` (this folder).
Committed BEFORE any outcome value is read. A change after commit is a new, separately labelled test, not this one.

## Leakage caveat (read first)
**Dec 9 outcomes were already settled when this prereg was written.** Dec 9 is a forward sample in time (the logger recorded the legs before tip) but it is
**NOT preregistered in advance**. The only strictly prospective part is legs tipping at or after **2026-12-10 14:00 PT** (the prereg commit precedes this time).
Reports show Dec 9 (and Dec 10 tips before 14:00 PT) separately as "retro"; only the prospective part is gated, Holm-tested and given a verdict.
What the author had seen before writing this: aggregate counts of settled yes/no results per sport and market for Dec 9 (used only to size the sample),
and nothing joined to asks, model probabilities, features or hit rates.

## Sample (shared by A1-A4)
- Source: `research/forward_tracker/log.jsonl` (read-only, owned by Results & Grading). Sports: NCAAB, NBA, NHL. Games tipping on or after 2026-12-09 00:00 PT.
- A leg = (ticker, side). Use the **LAST** pre-tip snapshot per (ticker, side): `logged_at` < `tip`, real as-of ask (0 < ask < 1).
  The lane text says "earliest pre-tip row". This prereg deliberately deviates: Grok rounds 001-002 found that the earliest asks (about 20 h before tip) distort
  results, so the as-of ask closest to tip is used. Every snapshot is logged pre-tip, so no row uses post-tip information.
- Outcomes: `research/forward_tracker/results.jsonl`, binary `yes`/`no` only (void and scalar skipped). A leg wins iff its side equals the market result.
- Cost: logged `fee`; pnl per contract = 1 - ask - fee on a win, -ask - fee on a loss; ROI per $1 = sum(pnl) / sum(ask + fee).
- Segments by tip time: `dec9` (PT date Dec 9), `dec10_precutoff` (Dec 10 before 14:00 PT), `prospective` (>= Dec 10 14:00 PT). The retro segments are descriptive only.
- Clustering unit: game (`sport:game_id`). Legs on the same game and player are heavily correlated, so read the game count, not the leg count.

## Factor and candidate
Hypothesis: a player's recent form (EWM of the stat, half-life 3 games) relative to the model's projection predicts residual error in alt-line player legs.
Candidate = the frozen `nba_form_ewm3` term (prereg commit `a7f990528`, same params file and sha pin as A2):
logit(p') = icpt + logit_model*logit(model_p) + x_ewm*s*clip(log((f_ewm3+0.5)/(projected_stat+0.5)), -1.5, 1.5), s = +1 YES / -1 NO.
- NBA only. `f_ewm3` from `engine/matchup_feed.features` (EWM, half-life 3 of the player's PRIOR box scores, game date strictly before the leg's game date, >= 3 prior games;
  combo stats need every component). `projected_stat` = the `mean` of the player's market in the prediction file under `data/predictions/` whose `generated`
  timestamp equals the leg's logged `model_generated` (so the projection is the one the logged model_p came from). No matching file or fewer than 3 prior games => not eligible.
- NHL: **not computable.** There is no frozen NHL form term, no NHL f_ewm3 feed, and no NHL projection file in the matching format. NHL legs are excluded from A3.
- NCAAB: **not computable.** There is no player-level as-of form feed and no frozen coefficient (team-level last-5 margin residual vs rating has no frozen beta). NCAAB legs are excluded.
- Input mismatch disclosure as in A2 (tracker model_p vs the term's raw_model_prob; terms fitted on Dabble picks).
- NBA legs only exist from Dec 10 (no NBA slate on Dec 9), so A3 has no retro segment and the whole sample is prospective.
The frozen term also recalibrates (shrinks) model_p; verdict logic therefore also uses the `p_iso` comparison (feature set to f_ewm3 = projected_stat, i.e. x = 0).

## Statistics (per factor and side; YES and NO are separate tests)
For each test the scorer reports: n legs, n games, hit rate, mean ask, **hit rate minus mean ask** (game-clustered 95% CI), **ROI per $1 after the logged fee**
(game-clustered 95% CI), and for the frozen candidate probability `p_cand` the **log-loss and Brier deltas versus the ask** (candidate minus ask; negative = candidate better),
each with a game-clustered percentile bootstrap 95% CI (4000 draws, seed 20261210) and a two-sided bootstrap p-value. Secondary deltas versus `p_iso` (the same frozen
recalibration with the factor feature set to its neutral value) isolate what the factor adds beyond the recalibration itself.
- **Holm** across the 8 tests (A1-A4 x YES/NO), family size 8, on the log-loss-versus-ask p-values. Tests not yet scored or not testable enter at p = 1 (conservative);
  `REPORT.md` recomputes Holm once over every scored test.
- **Verdict per test (prospective only):** PASS = Holm-adjusted p < 0.05 AND log-loss-vs-ask CI upper bound < 0 AND log-loss-vs-`p_iso` CI upper bound < 0.
  MODEL_ONLY = first two hold but the factor adds nothing over `p_iso`. FAIL = log-loss-vs-ask CI lower bound > 0. Otherwise INCONCLUSIVE.
  Hit rate minus ask and ROI are descriptive and never override the verdict. A PASS is a candidate only, never a promotion.
- **Gate (refusal rule):** the scorer refuses to score unless (1) this PREREG is committed and unmodified, (2) the look is registered in
  `research/codex_manager/look_ledger/altcoef_fwd_dec9_A3.jsonl` (+ `.manifest.json`, sample frozen from settled-status only, outcome values not read) and that ledger is committed
  BEFORE scoring, (3) the factor has >= 150 settled prospective legs, >= 30 distinct games and >= 3 PT tip dates (stricter than the lane's 150-leg floor because
  hundreds of legs share one game). A side is tested only if it meets the same bar on its own, otherwise it is reported INSUFFICIENT_SIDE. Otherwise it prints
  `NEEDS_FORWARD_DATA` with counts only.
- **One look per factor.** Family ids and caps (look_ledger/RULES.md: 3 scored looks per sport x target x feature idea, across all windows): `nba|player_prop_alt|hot_streak_ewm3`. None of these
  families has a scored look in the ledger today (the existing b2b/ewm3 ledger rows are the separate interaction families `*|b2b_x_ewm3_form_interaction`).
  This look uses the first of three. Not touched: frozen `fwd_dec3_altcoef` sample and scorer, sealed R803 alt-line cohort (to Dec 18), r223 (to Dec 11 noon PT), r101/r119 (to Dec 22), Exp 166.
