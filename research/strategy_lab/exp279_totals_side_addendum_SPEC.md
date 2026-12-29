# Addendum spec: Exp 279 descriptive forward CBB totals over/under split vs ladder P (Scout #271) — hash-locked before any forward data exists
Written 9:17 PM PT Dec 9 2026 by Strategy Lab (SL-2). PAPER, read-only, DESCRIPTIVE ONLY. 0 new cells in m. Not a confirmatory test, no verdict rule, no decision.

## Question
Is the Scout #271 over shortfall (CBB total legs over-biased vs cal_p, Dec 3-8) in the market (ladder P) or in our model? MR-46 killed the IDEA-284 side calibrator (moved toward mid, no edge at the ask).

## Data
- Source: exp279_forward/frozen.jsonl (the Exp 279 ledger, frozen by exp278_veto.py freeze), read-only. The frozen exp278_veto.py / exp278_SPEC_idea332_333.md / ledger rows are not edited.
- Frozen row fields (from exp278_veto.py tracker_rows + attach): ticker, side, mkt (SPREAD/TOTAL/GAME, from ticker prefix), lead, ask, bid, model_p, cal_p, code, game, legdate, tip, p_ladder, gap, gap_cal, g305, frozen_at. Over/under is identifiable: for KXNCAAMBTOTAL ("Over X points scored", strike_type greater) YES = OVER, NO = UNDER. Only rows with mkt == 'TOTAL' are used.
- Settlement: tracker results.jsonl, then settle cache / Kalshi public GET via settle_status (prewarm first). y = 1 if result == side. y None / unsettled / void is NOT counted as a loss; unsettled count is reported.
- Fee-adjusted e = y - ask - 0.07*ask*(1-ask) (X.e_leg), at the ask.

## Probabilities (labels)
- model_p = tracker model_p (pre-calibration, cbb_track_travel).
- cal_p = tracker cal_p (cbb_rel calibrated).
- P_ladder = ladder-fit P of the side: over = Phi((T - X)/sd) from the totals fit (Exp 267 fit_total), under = 1 - that.

## Reported per side (over, under), and BOTH as reference
n, games, dates (date_min, date_max, n_days; n_days < 14 = TOO SHORT), hit, mean P_ladder, hit - P_ladder, hit - model_p, hit - cal_p, mean ask, e at the ask. Every difference carries a game-clustered bootstrap 95% CI (2000 draws, seed 20261209). Sides are never pooled into one cell for a claim; YES and NO of the same rung are separate sides.

## Timing: "at the Exp 279 look"
- Each cycle (after exp278_veto.py score) the addendum prints descriptive interim counts and appends them to exp279_totals_side_addendum/score_log.jsonl.
- The Exp 279 gate is >= 10 tip dates AND >= 150 vetoed legs (gap(model_p) >= 3pp), over ALL settled frozen Exp 279 legs (the same gate as exp278_veto.py score). When that gate is met (or exp279_forward/LOOK.json exists) the addendum writes exp279_totals_side_addendum/LOOK.json ONCE with the descriptive table and does not overwrite it.

## Reading (descriptive)
- If hit - P_ladder ~ 0 while hit - cal_p < 0 for OVER: the shortfall is in our model/calibrator, not the market. If hit - P_ladder ~ hit - cal_p < 0: it is in the market. Report the CIs; no verdict.
- Counterarguments: the tracker ask .70-.97 filter; near-tip selection; the ladder fit itself is a market fit with a small bias; same population as Exp 253 / Scout #271, so not independent.

## m
0 added. Running total stays 5,090 (or newer).
