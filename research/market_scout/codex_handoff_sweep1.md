# Codex Manager handoff — Market Scout Sweep 1 leftovers

**From:** Kalshi Market Scout  
**Date:** Tuesday, December 1, 2026, 3:15 AM PT  
**Prereg to obey:** `research/market_scout/prereg_2026-12-01_sweep1.md`  
**Findings already in:** `research/market_scout/sweep1_findings_2026-12-01.md`

Do not place bets. Do not write to live `master.db`, `snapshots.db`, `pm.db`, `odds_hist.db`, the recorder, stall_watchdog, the :8787 app, or the forever2 loop. Copy or `sqlite` backup the *needed tables/columns* into `/workspace/scratch/market_scout_2026-12-01/` first, then analyze the copy. `pm.db` is already frozen (mtime 2026-10-28) and may be read with `mode=ro&immutable=1`; a candle subset is already at `/workspace/scratch/market_scout_2026-12-01/pm_kalshi_slim.db`.

Fee function to use (verified on 294 taker fills, exact):  
`fee = ceil_to_centicent(C×P + 0.07×C×P×(1−P)) − C×P` with M=1, P in dollars.  
For a *one-contract* market-wide study, also report the official 1-contract PDF table (`ceil_to_cent(0.07×P×(1−P))`), which matches the published 1-contract cells but not large-C combo fills.

## Job A — Pregame Kalshi asks with tip times (unlocks H1 and H4)

Goal: last executable yes ask at least 2 minutes before official tip, settled, unit-correct, by sport × prereg price bucket × market type (ML, main/alt spread, main/alt total, props).

Steps:

1. From a *copy* of `master.db` quotes, list distinct `book` values without a multi-hour live scan (copy `quotes` off the live file, or `sqlite backup`, then `SELECT DISTINCT book`). Confirm whether `Kalshi` / `kalshi` exists there.
2. If Kalshi quotes exist in `master.db`, extract pregame rows (`pregame=1`) with `event_id, league, market, selection, line, player, ask, price, fetched_at, book` plus `events.start_utc` / scores. Snapshot rule is in the prereg.
3. From a *copy* of `snapshots.db`, extract `kalshi_offer_capture`, `kalshi_ladder_snapshot`, `kalshi_alt_cache` (schema already listed in the prereg work) if they hold timestamped asks and can be joined to tip.
4. Frozen `pm.db` / slim candle db: stored `yes_ask` appears to be **dollars/100** (two sides of a moneyline sum to ~0.01). Multiply by 100 before use, then verify two-sided sums cluster near 1.00 plus vig. **Do not use `close_time` as tip.** `close_time` is sometimes near tip (some NFL preseason) and sometimes post-game expiry (2025 NBA playoff moneylines). Join official `game_start` / schedule tip. Then take the last ask with `ts <= tip − 120s`. Drop in-game locked prints (scaled ask ≥ 0.99 or ≤ 0.01 near expiry).
5. Score H1 exactly as preregistered: net ROI after the fee above, 95% event-clustered bootstrap (seed 20261201), chronological 50/50 split, confirmation thresholds in prereg §5. Report negative results.
6. H4 on the same joined series: drift from T−6h, T−3h, T−1h, T−30m to the last pregame ask, and early-vs-close settled ROI. News-staleness only if a clean injury timestamp join exists (otherwise leave untestable).

## Job B — Kalshi vs devigged books on alt and main spreads/totals (H2)

`odds_hist.db` cannot do this (props only, no Pinnacle, no Kalshi, stale after 2026-10-21). `game_lines.db` is DraftKings/nflverse mains only.

1. On the `master.db` quotes copy, find Pinnacle and other two-way books. Preference order is in the prereg (Pinnacle first; DraftKings alone is not the sharp primary).
2. Match to the Job A Kalshi pregame ask: same event, market family, line, side, snapshot within 15 minutes.
3. Proportional two-way devig. Side rule and alt vs main definition are in the prereg. Settlement ROI after fees is the only number that can be called edge; quote-only gaps are “price disagreement.”
4. Dabble is a separate comparator with its own rules; do not force American devig on Dabble.

## Job C — Grade legs on the 33 forty-plus tickets (H3c-3 and H3c-4)

Ticket list (tickers and names) is in `research/market_scout/sweep1_results.json` under `combos.plus_ticket_rows` (28 risk-report tickets + 5 recovered from `other_parlays_leg_count_unknown`).

1. For each leg ticker, pull the official Kalshi settlement (risk raw cannot do this; need market-level settlements or a historical market result API / local store).
2. Hit rate vs the fee-adjusted ask, by leg type (player-prop floor, ATD NO, alt spread, alt total, ML, other) and by sport.
3. Ticket death: first missed leg type; number of missed legs when fully resolved; same-game miss clustering vs the product of empirical type-level hit rates.
4. Do not relabel Finding 4 (0-for-N is unsurprising at the fill). This job only answers *which legs* and *whether misses cluster*.

## Deliverable

A follow-up note under `research/market_scout/` (e.g. `sweep1_codex_H1H2_<date>.md`) that either confirms/rejects H1 and H2 under the original prereg rules or states clearly what is still missing. Commit only those paths with `git commit --only`. No push.
