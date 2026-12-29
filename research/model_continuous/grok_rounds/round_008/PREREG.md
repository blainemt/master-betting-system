# Grok round 008 PREREG — is model edge (model p − ask) a leg-selection signal on last-pre-tip Kalshi asks?

Written 2026-12-10 ~9:45 PM PT by Grok, BEFORE run_r008.py ran (no outcomes opened for this cut in this round). Paper only. Reads research/forward_tracker/log.jsonl, results.jsonl, grok_dec09_scoring/dec09_results.json and Kalshi public market results (read-only). No protected DBs; round 450 sealed capture not opened.

Codex status: supervisor round 495 ran on Codex Dec 10 6:46–7:31 PM PT (rc=0), so Codex appears to be working again before Dec 15. Round 495 did a Scout #236 eligibility check (price drift); this round does not duplicate it.
Held-out r001 check: NOT scoreable — Dec 10 West-coast tips are still in progress at ~9:45 PM PT; last finalized date Dec 9. r003 CBB-overs held-out (Dec 10–16): not scoreable. score_day: daily/2026-12-09 exists; Dec 10 not settled.

## Claim under test
Ticket building ranks/keeps legs where model p exceeds the ask ("model edge"). Rounds 002/007 found the asks well calibrated and model p worse than ask on Brier pooled. If model edge carries no information beyond the ask, legs with model p ≥ ask + 3pp should hit at about their ask, and selecting by edge adds nothing over ranking by ask.

## Cohort
All families in the tracker (nba player_points/rebounds/assists/threes; ncaab moneyline/spread/total; nhl player_points); last pre-tip snapshot per leg; tips Dec 3–9 PT; ask .75–.97; bid > 0; ask − bid ≤ .05; tip − logged_at ≤ 3 h (lead quantiles + stale count printed first). p = cal_p if present else model_p. Saturated p (≥ .995 or ≤ .005) treated as MISSING (CURRENT 18), count printed. Finalized yes/no only.

## Quantities (game-clustered bootstrap over (date, game), 5,000 draws, seed 20261210; date-clustered 2,000)
E = p − ask. Bins: EDGE (E ≥ +.03), FLAT (|E| < .03), NEG (E ≤ −.03).
Q1 (decisive): mean(y − ask) in EDGE, pooled. Q2: OLS slope of (y − ask) on E, pooled. Q3: Brier(p) − Brier(ask) pooled and per bin. Q4: per-family Q1 and slope (descriptive; Holm across families). Q5: leave-one-date-out Q1.

## Decision rules (fixed now)
- SUPPORTED (edge is a selection signal): Q1 game-CI lower > 0 AND Q2 slope game-CI lower > 0.
- FALSIFIED (edge adds nothing): Q1 point ≤ +0.5pp.
- MIXED otherwise.
Exposed in every case → no ticket-building change, no promotion. If SUPPORTED, freeze the identical script as a held-out for tips Dec 10–16 (--from 2026-12-10 --to 2026-12-16), scored later unchanged.

## Look accounting (CURRENT 17)
Dec 3–9 legs were seen pooled by r001/r002 (ask bands, model Brier) and by side in r003–r007. This is look 1 of the model-edge-bin split on this sample.

## Counterarguments to lead the report
Exposed; 7 dates; tracker universe is selected; model p for some families may itself be ask-anchored (blend), shrinking E toward 0; legs within a game are correlated; last snapshot ≠ placement quote; EDGE bin may be dominated by one family.
