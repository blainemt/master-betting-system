# PREREG_A1 — coaching (altcoef_fwd_dec9_A1)

Written Thu 2026-12-10 about 12:25 PM PT by Codex Manager (Grok-run, paper only), as step 1 of the Dec 9 3:15 PM PT redirect at the top of
`research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/MISSION.md`. Sample id **altcoef_fwd_dec9_A1**. Scorer: `score_altcoef_fwd.py` (this folder).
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

## Factor: NOT COMPUTABLE AS-OF FOR ANY SPORT (so nothing is scored)
Coaching needs, as of tip: head-coach identity and tenure per team with `known_at` timestamps, rolling close-game starter minutes, and ATS/total rates vs close
(FREEZE_SPEC Family A, A1). The lane's own artifact (`round_2/betas.json`, README) records `A1: NOT_FITTED` with 'dated coach, close and rotation history unavailable'.
`engine/matchup_feed.py`, `research/codex_manager/matchup_forward/` and the lane's `features.py` contain no coach source. There is also no frozen candidate. Sports checked: NCAAB, NBA, NHL: none computable.

Consequence: the scorer reports `NEEDS_FORWARD_DATA` for A1 with counts only (0 eligible legs). No look is registered, no look-ledger family is consumed, and no
outcome is read for A1. A1 stays a placeholder so the 8-test Holm family (A1-A4 x YES/NO) is declared up front. Nothing is invented: no proxy feature, no refit.
To make A1 testable, a NEW prereg addendum must first (a) name a timestamped source (known_at before tip), (b) freeze a candidate (coefficients fitted on data before that commit),
(c) be committed before any outcome is read, and apply only to games tipping after that commit; it cannot reuse the legs already logged.
Gate, statistics, verdict and ledger rules would be those of PREREG_A2 (>= 150 settled prospective legs, >= 30 games, >= 3 PT dates, one look, Holm over 8).
Untouched: frozen `fwd_dec3_altcoef`, sealed R803 alt-line cohort (to Dec 18), r223, r101/r119, Exp 166.
