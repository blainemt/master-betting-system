# Wave18 W5 — tip countdown board

**TONIGHT EMPTY · admitted 0 · paper tickets 0. PAPER / not placed.**

As of 2026-10-28T21:25:25.793402+00:00: **PHI@WSH tips at 4:30 PM PT (23:30 UTC), 124 minutes to tip**. `/status` recomputes minutes when rendered; this document is a timestamped snapshot.

| Saved evidence | Count / state |
|---|---:|
| confirmed_in | 0 |
| projected | 580 |
| admitted | 0 |
| tickets | 0 |
| near-tip collector | running (lifetime lock held) |

Lineup receipt observed 2026-10-28T21:16:05.050305+00:00 from the existing Wave15 watcher. These are NHL slate source-row counts, potentially repeated observations, not unique players or PHI@WSH-only counts. Projected rows do not establish confirmed participation. No confirmed-IN evidence has arrived; keep EMPTY until genuine confirmations and every admission gate passes. Confirmation alone does not guarantee tickets.

[Canonical cached rebuild](confident_board_2026-10-28.json) generated 2026-10-28T21:24:02.199037+00:00: {"admitted": 0, "ask90": 95, "considered": 414, "model89": 104, "model89_and_ask90": 28, "numeric_admitted": 25}. Numeric qualification is insufficient for admission. Rebuilt from local caches with no snapshot append; no live quote validation claimed. Future handoffs from the existing watcher are discovered by `/status` across wave output folders.

Model % is **OUR model_p**, never Kalshi mid or implied probability. Admission remains model_p ≥0.89, 0 < Kalshi YES ask ≤0.90, model_p − ask ≤0.15, plus all existing participation and safety gates. NBA rules unchanged. Paper ticket READY additionally requires the Wave18 quote freshness gate; calibration remains NOT-READY per Wave17 evidence.

Curl smoke on current-source HTTP handler at 127.0.0.1:8788: `/status` 200 (0.853s), `/` 200 (0.319s), `/placeable` 200 (0.132s). The handler starts no scheduler or recorder. Existing :8787 `/status` also returned 200 (0.762s); its already loaded source needs the normal W1 app restart to display the new countdown. Existing watcher left running; no duplicate collector started.

Validation: 16 targeted tests passed across countdown, status readiness and status page. No orders, no push, no Odds API calls or credits consumed. Last documented remaining quota: 10,258 (cached, not freshly verified); no paid API used by W5.

DONE
