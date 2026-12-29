# PREREG — IDEA-105: prop legs vs game-line legs on real small stacks, hit minus fill ask after fees (forward, PAPER / RESEARCH ONLY)
Frozen 2026-12-01 04:22 PT (commit 0a643265b) by Strategy Lab, before any ticket placed on or after the cutoff exists. Registry: opened after closing
IDEA-64 and IDEA-71 forward looks (CLOSED-NO-DATA, see PREREG_REGISTRY.md).

## Why (and why it may be noise)
Exp 66 (8 days, 2026-10-29..11-27, TOO SHORT): on 276 legs with a stored fill ask, hit − ask +7.0 [+1.6, +12.2] PRE-fee; props +7.8,
game lines +5.0. Exp 43 (broad listed-rung set, S−2h candle) points the other way (0.90-0.99 legs lose 1.3-2.4 pts after fees). The Exp 66
legs are Blaine-selected. Confidence the props edge is real: 3/10. Expect noise or CLOSED-NO-DATA (asks were stored on only 27% of legs).

## Data (only these)
- Legs of tickets in data/real_kalshi_combos.jsonl with a legs_file and placed_at >= **2026-12-02T00:00:00-08:00**, every leg row, deduped
  per legs file. Leg ask a = fill-time ask, Exp 19b priority entry_ask > live_ask > ask > yes_ask > ask_drafted (yes_ask not used for NO
  legs; values > 1 are cents; never price / ask_now / market_ask / prod_ask / pool_ask). Legs with no stored ask are excluded and counted.
- Type: GAME-LINE if the series (ticker segment 1 minus league prefix) is in {GAME, SPREAD, TOTAL, TEAMTOTAL, 1H, 1HSPREAD, 1HTOTAL, 2H,
  2HSPREAD, 2HTOTAL, ML}; otherwise PLAYER-PROP. Game = ticker segment 2. Day = event date in the ticker.
- Outcome y: public Kalshi market result for the leg side (scalar -> settlement value). Unsettled legs dropped.
- The broad snapshot set (Exp 56 grader, S−2h candle) is NOT part of this prereg; an extension to game lines would need its own prereg.

## Statistic, trigger, one look
- r = (y − a − 0.07·a·(1−a))·100 per leg. Mean r by type; game-clustered bootstrap 95% CI (B 2000, seed 105); gap = prop − game line with
  a two-sample game-clustered bootstrap CI (seed 1050).
- Trigger: pooled n_days >= 14 AND >= 30 legs with an ask in EACH type. `python3 exp68_idea105_forward.py count` prints counts only (no
  prices, no outcomes); `score` refuses before the trigger and refuses a second look (exp68_idea105_score.json).
- IDEA-56: print date_min, date_max, n_days, n_games per type.
- SUPPORTED (props-only small stacks) iff prop CI lower > 0 AND gap CI lower > 0. Else NOT SUPPORTED. Signal-vs-actual (model p) is not
  part of this test. Recommendation only; no builder or placement change by SL.
- CLOSED-NO-DATA if the trigger is not met by 2027-02-28.
