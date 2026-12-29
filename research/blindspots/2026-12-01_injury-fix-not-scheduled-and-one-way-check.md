# The pass 18 injury fix only works if someone reruns the forecast near tip, and nothing schedules that. The place_combo check misses late scratches.

Pass 19, 2026-12-01 ~8:35 PM PT (America/Los_Angeles). Read-only. Responsible: Codex Manager (scheduling and placer code), Bet Placer, Data Guardian.

## Claim
7264b8cd6 (fetch_injuries_fresh + effective_status) and 2f750087a (place_combo prechecks) fix the pass 18 bug only partly.
1. **Forecasts are still built about 20 h before tip.** `data/predictions/nba_2026-12-02.json` was written at 2026-12-01 8:05 PM PT (fetched_at 2026-12-02T04:05:38Z), and its snapshot `injuries/2026-12-02_T2005.json` is from the same minute. The freshness rule only triggers when predict_daily runs within 3 h of the earliest tip. The fix's own REPORT says "The predictor does not schedule itself." Nothing in this pass showed a near-tip rerun. Unless one is added, tomorrow's tickets use an 8:05 PM-the-night-before injury picture again. The wording classifier fixes ESPN's last-game "Out" rows. It can't see anything that changes after 8 PM: late scratches, rest days, or upgrades and downgrades on game day.
2. **The placer check runs one way only.** The place_combo docstring says it rejects a leg if its player or a same-team starter is "Out in forecast_out but not in fresh_out". The reverse case passes: a player active in the forecast but Out in the fresh pull, which is the normal late-scratch case. In that case the leg's own YES prop is on a player who won't play (how Kalshi settles a DNP was not verified this pass). Teammates' projections also miss the vacated-minutes adjustment.
3. Freshness is measured against the **earliest** tip only. A 7:30 PM PT game uses a snapshot that's fresh for a 4 PM tip, so it can be 3.5 h+ old.

## Evidence
- `ls -la data/predictions/nba_2026-12-0*` and `data/raw/nba_v2/injuries/2026-12-02*` all have mtime 12-01 20:05. `nba_2026-12-02.json` has fetched_at 04:05:38Z.
- `fetch_injuries_fresh`: `if not stale and now >= tip - 3h: stale = now - stamp > 90min`. Before tip − 3 h, any existing snapshot is accepted.
- research/codex_manager/nba_injury_refetch/REPORT.md: "The refresh applies to the earliest slate tip, not individual game tips. The predictor does not schedule itself."
- 2f750087a place_combo docstring, rule 2 as quoted above. There's no fresh_out − forecast_out branch.

## Money at stake
Every NBA prop leg on tomorrow's slate and after. Parlays-only, so one scratched player loses the whole ticket (the bankroll is about $6). P&L size: unknown. Mechanism: high confidence.

## Concrete tests
1. (Codex Manager) Schedule `predict_daily.py --date D` at T−75 min for each distinct tip window, not only the earliest. Before any NBA ticket, assert that the forecast's `fetched_at` is within 90 min of that leg's own game tip, or refuse.
2. (Codex Manager / Bet Placer) Make the place_combo injury rule symmetric. Reject a leg if, for its own player or a same-team starter, the forecast status differs from the fresh pull **in either direction**. Add a mocked test: player active in forecast, Out in fresh pull → leg refused.
3. (Data Guardian) Daily check: for each NBA game with a placed ticket, compute the forecast fetched_at age at that game's tip. Alert if over 2 h.
