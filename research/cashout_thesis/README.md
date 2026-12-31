# GB-218 thesis-driven live parlay cash-out (SHADOW)

Live auto-cash-out is OFF. This system only recommends and logs. It never sells.

## How it decides
1. For every unsettled leg, our live hit probability comes from in-game state (ESPN play-by-play and box score as of now):
   score and margin, time left, the player's stat vs the line, minutes played and projected, starter/bench, fouls, close-game or blowout rotation.
   Settled legs use the Kalshi result. A leg we cannot model falls back to our pregame model_p; if that is missing the ticket is NO_MODEL and we hold.
2. Our live ticket probability is the product of the unsettled legs. Hold EV = that probability x max payout.
3. The Kalshi sell value (combo bid, read-only, net of fees) is only a comparison. Dust bids under $0.01 are treated as no bid.
   No bid -> NO_SELL_VALUE, hold.
4. Default H9 (PREREG_ADDENDUM_2.md). Near-max payout: ratio = cash-out net / max payout.
   ratio >= 90% -> cash out unless the thesis veto applies. Thesis veto: hold when our live ticket p >= ratio + 5pp.
5. Single dead leg: otherwise cash out only when one specific player-prop leg has our live p <= 0.25 with a concrete reason
   (player out, foul trouble, blowout benching, close-game rotation) and the cash-out locks a profit.
   A low combined ticket probability alone no longer triggers a cash-out.
6. Every decision is logged with a one-line thesis for the weakest leg and a reason code ("near max payout" or "thesis").

## Comparison rules (preregistered, PREREG_ADDENDUM_1.md; logged for comparison only; H1-H9 family m=9, BH q=0.10)
H1 75%, H2 80%, H3 85% (Blaine's starting idea), H4 90%, H5 80/85 band, H6 EV/thesis rule, H7 >=75% plus risk check,
H8 context floor (legs remaining, time left). compare_rules.py scores them on backfill_sold.json plus provisional_holds.json.

## Files
- shadow_daemon.py / supervisor.sh: shadow loop every 90s, started by the fleet supervisor via research/ops/fleet_manifest.d/gb218_cashout_thesis.json
- decisions.jsonl, grades.jsonl, heartbeat.json
- research/live_tracker/cashout_thesis_recommendations.json: recommendations for the Live Tracker
- backfill.py -> backfill_sold.json; provisional_holds.py -> provisional_holds.json; compare_rules.py -> rule_comparison.json
- sell_path.py: live sell only if LIVE_CASHOUT_ENABLED exists AND GB218_LIVE_CASHOUT=1 AND golive_gate.json passed. Default OFF, dry-run only.

## Go-live bar (PREREG.md)
>= 30 graded recommended tickets, mean delta > 0, one-sided bootstrap p < 0.05, total delta > 0,
zero recommendations on tickets that later won >= 20x while our p >= 0.50 and no leg was thesis-dead, dry-run tests pass.

## Added Dec 30 ~9:50 PM PT
- quote_feed.py: reads recorded RFQ cash-out quotes (read-only listener lake). The shadow daemon uses the latest quote <= 10 min old when the combo book is empty.
- timeline_backfill.py -> timeline_backfill.json; score_timeline.py -> timeline_scores.json. Results: RESULTS.md.
- sell_path.cashout_combo_dry_run exercises scripts/cashout_combo in dry-run; live_sell_fn refuses unless all gates pass.
