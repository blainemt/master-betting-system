# DRAFT — new proposal for review, NOT approved, NOT started
# C2 NO-side resting limit: forward PAPER test on new games

**Status:** Draft by Claude (box session), Dec 27, 2026. C2 Step 2 NO was **Parked**, and under the frozen decision table a Parked side does **not** earn a forward test. This is a separate new proposal for the cloud session's and Blaine's review. Nothing runs until it is approved in writing on the C2 note.

**Why propose it at all:** NO harsh PSG mean was +0.61¢ (t 4.81) versus the closing mid, but the no-later-quote stress (those fills counted as total losses) was −0.81¢, and the mean faded by period (Nov 4–13 +1.01¢, Nov 14–Dec 2 +0.67¢, Dec 3–26 +0.22¢, t 1.36). History can't show what really happens to fills that are never re-quoted, or our queue position. Only new games can.

## Hard limits
- Paper only. No live orders, no RFQs, no logger changes, no live code edits. Public GET endpoints only; no keys.
- New games only: scheduled start on or after the approval date. No Nov 4–Dec 26 data is used for anything except the frozen parameters below.
- No tuning after approval. One version, counted in the multiple-testing ledger as a new test (C2_NO_FWD).

## Rules (copied unchanged from the frozen Step 2 spec)
- Regular NBA player props only: KXNBAPTS, REB, AST, 3PT, STL, BLK, PRA, PR, PA, RA. No *PROT, combos or MVE.
- Scheduled start from ESPN scoreboard, captured **before** the game (logged at capture time).
- Order: NO side, 10 contracts, limit = 100¢ − yes_ask_0, from the 1-min candle two-sided quote at T−60m; spread 2–10¢ inclusive.
- Order exists from `order_start_ts = max(T0, quote_candle_end_ts)`; never moved, expires at scheduled start.
- Fills from public trades after order start and before scheduled start, block trades excluded, deduped by trade id. Harsh = ≥10 contracts strictly through (yes_price > yes_ask_0); generous = at or through.
- Score = last two-sided closing mid (NO side) after the fill and before start − entry − maker fee. Primary fee $0; stress 0.0175·P·(1−P), unrounded and cent-rounded per 10-contract order.
- Unit: player-stat-game; SE = larger of game-clustered and date-clustered.

## New in the forward test (the reason to run it)
1. **No-later-quote fills are tracked, not guessed.** For every filled market with no two-sided quote after the fill and before start, record what happened: market halted/closed early, quote returned after start, player ruled out (injury news timestamp from the ESPN/NBA injury feed already captured on the box), or simply quiet. Report count and share by cause.
2. **Settlement of those fills only, after the fact**, as a descriptive check of the "total loss" stress assumption (allowed only because these are new games, after they settle). The decision still uses the frozen score.
3. Queue position cannot be observed without live orders; report harsh and generous side by side, as in Step 2.

## Sample size and stopping
- Pre-registered minimum: **1,000 harsh-filled PSGs** (Step 2 produced ~3,572 harsh PSGs over 50 dates, about 70 per date, so ~15–20 game dates). No interim looks at the mean; a counts-only progress check is allowed.
- Pass bar (same as frozen): harsh mean > 0 with t ≥ 3.0, and > 0 under both fee stresses **and** under the no-later-quote stress. Anything else: stop, no retry.

## Outputs
- Daily append-only capture file of orders, trades, fills and closing quotes (no settlements until the final check).
- Final report with every cell, the period trend, and the no-later-quote cause table, posted to the C2 note.
- A pass earns only a further discussion with Blaine. It does not authorise live orders.
