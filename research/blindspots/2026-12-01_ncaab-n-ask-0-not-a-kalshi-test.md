# NCAAB results with T0 n_ask=0 are not tests against Kalshi prices

**Date:** 2026-12-01, 3:00 AM PT (America/Los_Angeles)
**Rank:** 6
**Confidence:** High
**Responsible bot:** Model Researcher; Bet Placer (do not put uncertified CBB on a real ticket)

## Claim

A CBB / NCAAB study with official **T0 n_ask=0** has not tested this model's pre-start probability against a live Kalshi ask. Retrospective last-pregame asks, DraftKings closes, or "Beats price OOS" row labels do not change that. Coaching already flagged the Dec 1 coefficient rebuild (`971f8ddf4`) for this. It is still a reporting hazard.

## Evidence

- `research/cbb_track_2026-11-30/REPORT.md`: official T0 n_ask = 0, explicitly **NON-EVIDENCE**, do not bet. Last pre-start Kalshi candles in the joined file have starts no later than 2026-11-28T19:00Z; no last-candle row starts after T0 (2026-11-29 00:25:44 PST).
- `research/cbb_alt_coeffs_2026-11-30/RESULTS.md`: **Promotion status remains NON-EVIDENCE.** T0 n_ask=0: this official model's `p` was never captured with a live Kalshi ask before start. The 2026 table still has n_ask in the 750–1,164 range and cells labeled **"Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0)"**. That "beats price" language is easy to quote without the caveat. Those asks are retrospective last prices, not a sealed capture of this model's p.
- Standing orders: NCAAB is paper only until OOS evidence against real Kalshi prices. Factors must be scored vs actuals **and** vs Kalshi price.
- Real-money precedent: HAK3LIMOW (Nov 29 7-leg "safe" stack) lost on **Rice @ Arkansas St under 189.5** (total 233), a CBB game-line leg from a paper/uncertified model. That is the failure mode this reporting gap leads to.

Captured Kalshi CBB asks exist (Model Researcher rounds 137/138 ladder captures, per coaching). The coefficient study has not been joined to those as a proper n_ask>0 test of **this** model's pre-start p.

## Money at stake

Medium. No certified NCAAB market should be on a real ticket. One already was, and it killed a 78% model-joint "safe" stack (see the p-product finding). A misread table could put more on the next slip.

## Concrete test

Model Researcher: join the alt-coefficient / coaching-fatigue-form-matchup scores to the captured Kalshi CBB asks (round 137/138 ladders or later sealed captures) where **this model's p was recorded before start**. Report n_ask, Brier/log-loss vs ask with a game-clustered CI, and a hard rule that a row may not say "beats the ask" unless T0 n_ask>0 for that official p. Until then, Bet Placer: zero uncertified CBB legs on real tickets.

## Status

Confirmed. The authors already labeled NON-EVIDENCE; the blind spot is the "Beats price OOS" wording and the risk of betting from it anyway.
