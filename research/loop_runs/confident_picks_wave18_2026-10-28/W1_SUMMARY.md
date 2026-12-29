# Wave18 W1 — app status performance

Found a 60-second SQLite lock wait in the shared page header, including cached home responses. Home, placeable and HC frozen reads also inherited SQLite's five-second default wait. SQLite connection context managers did not close these read handles. Status repeatedly parsed canonical readiness/audit JSON and loaded/scanned all HC sources before replacing the results with newer canonical rebuild counts.

GET readers now use read-only handles with 25ms busy waits, a 150ms connection-wide SQLite VM budget, and guaranteed close. The shared header renders unavailable exposure/limit/quota honestly during contention. Home SQL and scorecard reads, status queries, placeable snapshot reads and frozen HC reads use the same bounded helper. Freeze reports close their handles and bound SQL work; NFL pending classification closes its handle and uses a short read-only wait (write-mode timeout retained).

Saved readiness, audit and near-tip JSON is cached by path, mtime, ctime, inode and size, invalidating on producer updates or atomic replacements. Parse failures are not cached. A superseding canonical rebuild bypasses redundant frozen HC loading/combo enumeration. No GET rebuilds, writes master.db, polls a provider, or submits orders. Model % wording explicitly names OUR model_p; Kalshi mid is never confidence. Existing admission and NBA rules remain unchanged.

Validation: 162 tests passed plus four subtests, covering exclusive master.db writer contention on all three GET routes (200 under two seconds), expensive SQL interruption, handle closure, JSON cache reuse/atomic replacement, canonical HC bypass, status/home/placeable behavior, quote freshness, countdown, admission, grading audit and watchdog regressions. `git diff --check` passed.

Restarted only the app using the existing identity-checked watchdog stop/start helpers, serialized by ensure_running.lock. Final curl smoke on :8787:

| Route | HTTP | Seconds |
|---|---|---|
| / | 200 | 0.304436 |
| /status | 200 | 0.270749 |
| /placeable | 200 | 0.009863 |

Verified served copy names OUR model_p and excludes mid. Near-tip PID 140391 remains alive and sleeping on its expected 900s cadence; latest receipt 21:16:05 UTC has confirmed_in=0, projected=580, capture_error=null (next capture around 21:31 UTC). PHI@WSH remains 4:30 PM PT. Cached Odds API remaining=10,255 at 21:23:01 UTC; this work made zero Odds API requests. No orders and no push. Commit is local only.

DONE
