# C2_NO_FWD — C2 NO-side resting limit, forward PAPER test (frozen spec v1)

**Status:** New test, counted separately in the multiple-testing ledger as C2_NO_FWD. Built from the Dec 27 draft (C2_NO_FORWARD_PAPER_DRAFT.md) with the cloud session's review changes. Frozen Dec 27, 2026 PT, before any capture. Paper only. A pass leads only to a discussion with Blaine, never to live orders.

**Background:** C2 Step 2 NO was Parked: harsh PSG mean +0.61¢ (t 4.81) versus the **closing mid**, not settlement. Fee stress was +0.28¢ (t 2.26) unrounded and +0.23¢ (t 1.83) cent-rounded. With no-later-quote fills counted as total losses it was −0.81¢. The mean faded by period: +1.01, +0.67, then +0.22¢ (t 1.36). **If the true edge is near the December level (+0.22¢), this test will most likely fail, and that is an acceptable answer.**

## Hard limits
- Paper only: no live orders, RFQs, logger or live-code changes. Public GET endpoints only, no keys, no protected DBs.
- One small detached process, under about 300 MB RSS. It stops itself if available memory falls below 2 GiB.
- A daily heartbeat logs counts only. No means are computed before the final check.
- One version, no tuning after the freeze.

## Universe and dates
- Games with a scheduled start on or after **Dec 28, 2026 PT**. No games from Dec 27.
- ESPN scoreboard start times are recorded **before** each game and logged with the capture time.
- A day whose capture fails is logged as a gap and not silently backfilled.
- Public trades and candles may be backfilled only for games whose start was captured pregame, and those rows are flagged `backfilled`.
- Regular NBA player props only: KXNBAPTS, REB, AST, 3PT, STL, BLK, PRA, PR, PA, RA. No *PROT, combos or MVE.
- Each series' live maker `fee_type` is logged every day. If a maker fee changes, the real fee is used from that point.

## Order and fill rules (unchanged from frozen Step 2)
- **Order:** NO side, 10 contracts, limit = 100¢ − yes_ask_0, taken from the 1-minute candle's two-sided quote at T−60m. Spread must be 2–10¢ inclusive.
- **Timing:** the order exists from `order_start_ts = max(T0, quote_candle_end_ts)`. It is never moved and expires at the scheduled start.
- **Fills:** public trades after the order start and before the scheduled start. Block trades are excluded and trades are deduped by trade id.
  - Harsh = ≥10 contracts strictly through (yes_price > yes_ask_0).
  - Generous = at or through.

## Scoring (CHANGED from Step 2, disclosed)
- **Primary score:** last two-sided closing mid (NO side) after the fill and before the start, minus entry and maker fee.
- **Fills with no later quote:** in the primary decision score these are scored at **actual settlement** (NO payout minus entry and fee), instead of being dropped.
  - This changes the frozen Step 2 bar. It was chosen before any new data, because settlement replaces a guess with the real outcome.
  - No settlement is read until the final check.
- The total-loss stress (no-later-quote fills counted as −entry) is still reported, as description only.
- **Fees:** primary $0 maker fee; stresses at 0.0175·P·(1−P), unrounded and cent-rounded per 10-contract order. The real fee applies if `fee_type` changes.
- **Unit:** player-stat-game (PSG). SE = the larger of game-clustered and date-clustered.

## No-later-quote cause table (descriptive)
For each filled market with no two-sided quote after the fill and before the start, record one cause:
- halted or closed early,
- quote returned only after the start,
- player ruled out (injury timestamp),
- quiet.

Report the count and share for each cause.

## Sample size, single look, decision
- **Decision point:** at least 3,500 harsh-filled PSGs **and** at least 45 game dates, whichever comes later.
  - At 1,000 PSGs the SE would be about 0.24¢, too wide for t ≥ 3 even at +0.61¢.
- **One look**, at the end. Counts-only progress checks are allowed before then.
- **Pass:** primary harsh mean > 0 with t ≥ 3.0, and > 0 under both maker-fee stresses.
- **Anything else is a fail:** stop, no retry.
- Report harsh and generous side by side. Queue position cannot be observed without live orders.

## Outputs
- Daily append-only capture files for schedules, orders, trades, fills, closing quotes and fee_type, plus the heartbeat.
- A dry run before the first capture checks the endpoints without storing game data.
- Final report with every cell, the period trend and the cause table, posted to the C2 note `eymnv2131w`.
