# PREREG — IDEA-96: exclude NBA YES legs on REB / STL / BLK below 0.80 (forward test)

Frozen 2026-11-30 (~22:25 PT), before any Dec 1 2026 game starts. Strategy Lab. PAPER ONLY. No builder / ticket / standing-order change;
adopting the exclusion needs Blaine's approval after the look. This reverses IDEA-10's direction, so only forward data count.

## Why forward-only (counterargument first)
The cut was chosen after seeing Nov 6-27 (Exp 45c, NBA YES, ask below 0.80): REB −4.52 [−7.86, −1.07] (n 704), STL −4.91 [−9.63, −0.37]
(n 346), BLK −8.47 [−17.06, −0.21] (n 101). The cut was chosen by looking at those numbers, and the cells are small. Every NBA YES 70-80% cell is negative
(about −2.8), so the excluded stats may just be the noisy tail of a market-wide overprice, not a separate effect. Expected size of the true
difference is small (perhaps 1-2 pts) against a forward SE of several pts at 14 days, so NOT CONFIRMED is the likely outcome.

## Population (frozen)
- Kalshi NBA player-prop series KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA, KXNBASTL, KXNBABLK; event date (from the event ticker)
  on or after 2026-12-01; status finalized.
- Snapshot = Exp 43 rule (T = ESPN start − 2 h, candle ending in [T − 60 min, T], open before T, 0 < bid <= ask < 1). YES side only,
  a = yes_ask, ask in [0.70, 0.80). All rungs (no de-duplication); binary and scalar settlements as in Exp 43.
- EXCLUDED = KXNBAREB, KXNBASTL, KXNBABLK. KEPT = KXNBAPTS, KXNBAAST, KXNBA3PT, KXNBAPRA.
- Grader: research/strategy_lab/exp56_forward_prop_grader.py (one-shot; `fetch`, then `count` (no outcomes), then `score96`). Verified to
  reproduce Exp 43's snapshot asks exactly on 2026-11-27 (4,879 of 4,879 markets, 0 mismatches). The nightly paper build stopped after Nov 29,
  so this grader is the forward data source; nobody runs it on a schedule unless Blaine / Grok Bot decide to.

## Metric and one look
- r = (y − a − 0.07·a·(1 − a)) × 100. Primary: delta = r(EXCLUDED) − r(KEPT), game-clustered bootstrap B = 2000, seed 96, 95% CI.
- (ii) beats the price: r per group with 95% CI and one-sided 90% LCB. (i) signal vs actual, price-free: raw hit − ask per group.
- Per-series cells reported, descriptive only.
- ONE look: the first run of `score96` after the EXCLUDED set reaches n_days >= 14 (the script refuses before that). Print date_min,
  date_max, n_days, n_games (IDEA-56). Only `count` (window and n, no outcomes) may be run before the look.

## Verdicts (fixed now)
- SUPPORTED: delta 95% CI upper bound < 0 (excluded legs worse than kept). Recommend the exclusion to Blaine; no automatic change.
- SIGN FLIP: lower bound > 0 -> loss for IDEA-96; keep current behaviour.
- Otherwise NOT CONFIRMED -> keep current behaviour. No re-cut of series, band or snapshot after the look.
