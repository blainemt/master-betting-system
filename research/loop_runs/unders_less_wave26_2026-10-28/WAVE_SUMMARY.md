# Wave26 — expanded OOS and pregame Less readiness

Completed locally; no pushes, orders, quote fetches, or Odds API calls. Unrelated workspace changes preserved.

Code commit: `21adaeb` — chronological OOS expansion, cached pregame readiness/rebuild command, tests. Research artifacts and this summary are committed separately.

## OOS decision

**PAPER/EXPERIMENTAL; production shrink unchanged.** Only actual UTC graded dates Oct 21, 22, 23 exist. OOS_80_89_EXPANDED.md and JSON include 21→22, 21+22→23, 22→23 for both unders and overs under the existing earliest-contract tracking rules. Fixed ridge=2 estimator trained only on earlier dates; no tuning on holdouts. Existing market calibration_shrink=0.85 is never stacked onto stored model_prob.

All three target-bucket tests improve absolute calibration gap and Brier on each side. Expanding pooled unders n=63: abs gap 15.20→10.31pts, Brier .239281→.229095. Overs n=30: gap 13.37→12.80pts, Brier .228369→.224355. Pooling excludes the overlapping adjacent-date check. Oct 23 still contributes only seven unders and one over; contracts share games, players and alternate strikes. These are not independent replications. Full-holdout scores remain in JSON and can have worse aggregate calibration despite bucket improvement. **Blocker: need more graded dates after 10-23**, game-clustered replication and market stability before promotion.

## Pregame capture and board

New concrete hook: `SCHEDULER=0 RECORDER=0 python3 -m scripts.unders_pregame_refresh`. Defaults to today PT; accepts `--date` and optional readiness JSON `--output`. Lists upcoming NBA events strictly before tip through T-6h, reports exact scheduled_pregame assists/threes under contract counts still pregame for the requested PT day, then calls unders_list.rebuild offline. No paid API, order or quote-fetch path is added; retained historical snapshots remain visible. Run periodically as captures arrive.

Capture cannot be supplied by rebuilding. Less requires scheduler/pregame_freeze writing scheduled_pregame legs. SCHEDULER=0 disables automatic freezes. No automatic freeze fallback was added because pregame_freeze.run also invokes rankings and an ESPN paper hook; the general scheduler permits paid API paths. CAPTURE_GAP_10_29.md documents the ops gap and concrete offline command. No background capture service enabled.

At Oct 29 02:59 UTC / Oct 28 evening PT, today and tomorrow have zero qualifying scheduled pregame under contracts still pregame. Tomorrow evening lies beyond T-6h. The Oct 29 rebuild remains honestly empty: 55 candidates, 30 overs, 25 other selections, zero unders; NBA evening events 401909893–895 have zero scheduled PROP captures. See CAPTURE_EVENTS_10_29.json and readiness JSONs. The retained Oct 28 board still has 81 rows.

## Slip and Prefer-Less

DABBLE_LESS_SLIP_GRADE.md checks the exact 16 Wave24 pick IDs and cached event completion. All 16 remain ungraded, all cached events completed=0; no outcomes inferred. Prefer-Less skipped: the Wave25 hook assessment still applies; ticket rendering is not leg selection. No strict ticket gates changed.

## Verification

`python3 -m pytest -q tests/test_unders_oos_shrink.py tests/test_unders_pregame_refresh.py tests/test_unders_list.py tests/test_unders_tracking.py tests/test_pregame_freeze.py tests/test_daily_top50.py` — **47 passed**. After the final finite-probability guard, the OOS/refresh subset passed again (**5 passed**). Tests cover explicit chronological splits, holdout isolation, unique pooled holdouts, expanded CLI files, capture deduplication, PT date and tip-window boundaries, and rebuild invocation. Staged whitespace check passed.

App restarted on :8787; process environment verified SCHEDULER=0 RECORDER=0. `curl /unders` returned **200**. Parsed first board table has **82 tr elements: header + 81 retained rows**, with historical labels. Current empty readiness did not erase the board.
