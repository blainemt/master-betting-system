# News-Latency Trigger — SHADOW Mode & Promotion Rule (GB-209)

**Started:** Dec 30, 2026 (PT). **Mode:** SHADOW ONLY — never places bets, never hands legs to a placer.

## Components
- Loop: `research/live_snipe/news_latency_shadow.py --loop --interval 120`
- Supervisor (same pattern as `scripts/kalshi_readonly_listener_supervisor.sh`: flock, pid files, auto-restart with backoff 5→300 s, STOP file):
  `bash research/live_snipe/news_latency_shadow_supervisor.sh start|stop|restart|status`
- Outputs (`research/main_line_75/news_shadow/`): `news_events.jsonl` (detected OUT/Doubtful transitions), `fires.jsonl` (gated fires),
  `blocked.jsonl` (candidates rejected by gates, with reasons), `status.json`, `daily_grades.jsonl`.

## News sources
- ESPN NBA/NHL injuries API (each item carries ESPN `date`; our poll time = `first_seen`). First cycle seeds state without firing.
- `data/edge_watch/news_watch.db` (read-only) incremental by id. Its loop only runs 09:00–20:59 PT, so ESPN polling covers overnight.

## Fire definition (all gates intact)
1. New NBA transition to OUT/Doubtful (active 6 h).
2. Teammate NBA player-prop legs (*PROT props) on the shocked team, pregame only; the injured player's own props excluded; blind `KXNBASPREAD` fades hard-blocked.
3. Live side ask from the Kalshi listener bronze `market_snapshot`: 0.87 ≤ ask ≤ 0.95.
4. `mandatory_model_gate.gate_legs(floor=0.87)` (promoted models via `MB_PROMOTED_MAINLINE_GATE`): model_p ≥ 0.87, model_p ≥ ask, recal_p ≥ ask + fee, side-first, fresh injury snapshot, blowout/minutes filters.

## Logged per fire
leg (ticker, side, player), model_p, recal_p, model source, side ask at fire, side ask +15/+30/+60 min, closing side ask (1 min pre-tip), shock metadata.

## Forward grading
Every cycle: fires whose market is `determined` in the Kalshi listener bronze `lifecycle` stream get hit/miss, taker fee = ceil(0.07·p·(1−p)) to the cent, PnL per contract, CLV = close_ask − ask_at_fire.
Daily at/after 06:15 PT: grades the NHL totals + NCAAB spreads shadow log (`shadow_log_r4.jsonl`) and writes `daily_grades.jsonl`.

## Promotion rule (shadow → live)
Hand candidates to the Live Parlay Sniper path (all gates intact, placement rules unchanged) only when ALL hold on graded shadow fires:
1. N ≥ 60 graded fires.
2. Hit rate ≥ mean(ask at fire + fee), with the one-sided 95% Wilson lower bound of the hit rate strictly above mean(ask + fee).
3. Mean CLV > 0.
Until then the loop stays in shadow. `status.json.promotion.promote_to_live` reports the check; switching live is a separate, explicit change.
