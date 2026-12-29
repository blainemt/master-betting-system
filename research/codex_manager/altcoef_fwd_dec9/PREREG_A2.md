# PREREG_A2 — back-to-back fatigue (altcoef_fwd_dec9_A2)

Written Thu 2026-12-10 about 12:25 PM PT by Codex Manager (Grok-run, paper only), as step 1 of the Dec 9 3:15 PM PT redirect at the top of
`research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/MISSION.md`. Sample id **altcoef_fwd_dec9_A2**. Scorer: `score_altcoef_fwd.py` (this folder).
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
Hypothesis: the model mis-prices alt-line player legs when the player's team (or the opponent) is on the second night of a back-to-back.
The candidate is the **already frozen** Matchup Engineer term, not a new fit: `engine/matchup_terms.shadow(term, model_p, side, ctx)` with params from
`data/iteration/matchup_terms_v1.json` (prereg commit `a7f990528`; fitted on Nov 15-Dec 7 Dabble picks, all live flags false). The scorer refuses to run if the canonical-json
sha256 of that file differs from `daa592970081974b4f43f196dcb1e91d76e4125afcf7eccb20d6e46aaa9a7710`.
- NBA: term `nba_b2b`, logit(p') = icpt + logit_model*logit(model_p) + x_b2b*s*b2b + x_opp_b2b*s*opp_b2b, s = +1 for a YES (over) leg and -1 for a NO (under) leg.
  Features from `engine/matchup_feed.py` (read-only `Logs.is_b2b`): the player's team (taken from the logged `team`) and opponent played the previous calendar day per the ESPN
  schedule (a schedule fact known before tip, independent of any result). `b2b` or `opp_b2b` unavailable => leg not eligible (never treated as 0).
- NHL: term `nhl_b2b_side`, same formula family with separate over/under coefficients. Feature: the logged `team` appears in the NHL schedule
  (`data/raw/nhl_v2/schedule/*.json`, regular-season games with gameScheduleState OK) on the previous US/Eastern calendar day. Schedule for the game day or the previous day missing => not eligible.
  (The original NHL B2B flag came from per-game TOI files, which are not updated live; the schedule is the as-of source, with the same previous-calendar-day definition.)
- NCAAB: **not computable.** Rounds 155-159 built revision-aware schedule inputs for college fatigue but no fitted or frozen NCAAB coefficient exists, and fitting one now would be a new,
  unregistered model. NCAAB legs are excluded from A2 (counted as "no frozen candidate for sport").
- The A2 coefficients frozen in commit `e67974c3e` (fwd_dec3_altcoef) are NBA game-line coefficients and are deliberately not reused here.
- Input to the term: tracker `model_p` (probability for the leg's side; the same family as the term's `raw_model_prob` input but not identical, a disclosed mismatch).
Known limits: Dec 9 had no NBA slate, so the first NBA prospective day (Dec 10) has few or no b2b teams and the factor may be near-neutral for a while; the NHL YES side is tiny (NHL
legs are mostly NO). The frozen term also shrinks high-p legs toward 0.5 (coefficient ~0.47-0.70 on logit(model_p)), so "candidate vs ask" mostly measures that
recalibration; the verdict therefore also requires the isolating `p_iso` comparison above.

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
  `research/codex_manager/look_ledger/altcoef_fwd_dec9_A2.jsonl` (+ `.manifest.json`, sample frozen from settled-status only, outcome values not read) and that ledger is committed
  BEFORE scoring, (3) the factor has >= 150 settled prospective legs, >= 30 distinct games and >= 3 PT tip dates (stricter than the lane's 150-leg floor because
  hundreds of legs share one game). A side is tested only if it meets the same bar on its own, otherwise it is reported INSUFFICIENT_SIDE. Otherwise it prints
  `NEEDS_FORWARD_DATA` with counts only.
- **One look per factor.** Family ids and caps (look_ledger/RULES.md: 3 scored looks per sport x target x feature idea, across all windows): `nba|player_prop_alt|b2b_fatigue` and `nhl|player_points_alt|b2b_fatigue`. None of these
  families has a scored look in the ledger today (the existing b2b/ewm3 ledger rows are the separate interaction families `*|b2b_x_ewm3_form_interaction`).
  This look uses the first of three. Not touched: frozen `fwd_dec3_altcoef` sample and scorer, sealed R803 alt-line cohort (to Dec 18), r223 (to Dec 11 noon PT), r101/r119 (to Dec 22), Exp 166.
