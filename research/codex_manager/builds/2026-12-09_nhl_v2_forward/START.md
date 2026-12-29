# Paper-only loop

From the repository root, restart only after checking that the PID in `forward_loop.pid` is not already running:

```sh
cd research/codex_manager/builds/2026-12-09_nhl_v2_forward
nohup bash loop.sh >> forward_loop.log 2>&1 < /dev/null &
```

The loop takes an exclusive lock, checks disk space, tries every 15 minutes until a complete same-day Pacific slate is frozen, and never overwrites a forecast. It stops if the log reaches 10 MiB or disk falls below 3 GiB. A slate with any started game is rejected in full; an incomplete prior slate is retried. The lock and PID are local runtime files; the log and later daily predictions are not committed automatically. The runner fetches public NHL scores and box scores only to update lagged features, never places bets or accesses prices.
