# Prereg — sweep 19, H22: does Kalshi leg drift from pick to close carry information?

Written Dec 9 2026 ~2:10 AM PT, committed BEFORE any outcome x drift cross-tab was computed and before any new settlement was fetched.
Agenda item 4 (time-to-tip / closing-line drift, CLV ledger taken over from Line Movement Watcher).
Paper only. No orders, no RFQs.

## Data
- Ledger: research/market_scout/from_line_movement_watcher/clv/clv_ledger.csv (built by Line Movement Watcher Dec 8 2026 3:18 PM PT; not rebuilt).
- Kalshi rows, status = closed (close snapshot within 60 min of tip), pick_ask in [0.03, 0.97], clv_mid_pts present (pick bid known).
- De-dupe identical legs (event_key, side): earliest pick kept (same rule as CLV_SUMMARY).
- Outcome: ledger result (hit/miss from final ticket regrades) where present; else Kalshi public API market result (GET /trade-api/v2/markets?event_ticker=..., fields result) mapped to the side. void / unsettled / not found -> excluded and counted.
- Game cluster = ticker segment 2 (e.g. 26DEC03SASMEM).

## Hypotheses
- **H22a (primary).** Groups by clv_mid_pts = close side-mid minus pick side-mid: A (adverse) <= -0.02; F (favorable) >= +0.02; Z otherwise. Per-leg net ROI buying the side at pick ask: (hit - ask - fee)/(ask + fee), fee = 0.07*ask*(1-ask). Claim: ROI(F) - ROI(A) > 0. Test: 95% bootstrap CI (2,000 reps, resampling games) excludes 0.
- **H22b.** Brier(close mid) < Brier(pick mid) on the same legs (paired, game-clustered CI).
- **H22c (descriptive).** "Wait for close" counterfactual: ROI at close mid + half the pick spread (approximate close ask; an assumption, labeled) vs ROI at pick ask, by sport.
- Also reported: realized hit rate minus pick ask per group; split by sport (nba, nhl, ncaab, nfl) and by date halves (slate <= 2026-11-27 vs later).

## Confidence rules
- High: each of A and F n >= 300 and the CI excludes 0 in both date halves.
- Medium: pooled CI excludes 0.
- Low: otherwise.

## Action rule if H22a passes (medium+)
Propose to Bet Placer: at final requote re-fetch leg side bid/ask; drop or reprice legs whose side mid fell >= 2 pts since build. OOS test: ledger rerun on Dec 9–22 legs, scored on or after Dec 23 2026 PT.
