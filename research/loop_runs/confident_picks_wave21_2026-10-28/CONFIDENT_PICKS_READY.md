# Wave21 W5 — ready board refresh

**TONIGHT EMPTY · admitted 0 · HC paper tickets 0. PAPER / not placed. cal89 NOT-READY.**

Snapshot: 2026-10-28T21:59:14.196769+00:00 (2:59 PM PT). PHI@WSH tip is 2026-10-28T23:30:00+00:00 / 4:30 PM PT: **90 minutes to tip**, as rendered by `/status` (about 90.8 minutes at snapshot time). Countdown is timestamped, not live in this document.

| Evidence | Count / state |
|---|---:|
| Admitted | 0 |
| HC paper tickets | 0 |
| Section-A candidates, PAPER / not admitted | 27 |
| confirmed_in | 0 |
| projected lineup rows | 600 |
| cal89 | NOT-READY |
| App PID | 153924, running on :8787 |
| Watchdog PID | 158149, running |
| Near-tip PID | 164515, running; lifetime lock held per status |

Section-A count comes from the latest [saved candidate audit](../confident_picks_wave19_2026-10-28/W4_CANDIDATES.json), evaluated 2026-10-28T21:42:58.603988+00:00, using the current `ui_status.section_a_evidence` reader. These 27 cached source observations fail only starter / confirmed lineup evidence; repeated contracts may occur. They are not admitted legs or live executable opportunities. The running :8787 app does not yet render the newer Section-A field; this count was verified separately from saved evidence.

The [saved board](../confident_picks_wave19_2026-10-28/confident_board_2026-10-28.json) at the same evaluation timestamp reports EMPTY, admitted 0 and paper tickets 0. Near-tip receipt at 2026-10-28T21:58:16.072545+00:00 reports confirmed_in 0, projected 600 and capture_error null. These are saved NHL slate source rows, potentially repeated observations, not unique players or PHI@WSH-only counts. Watchdog receipt at 2026-10-28T21:59:02.525215+00:00 reports WAITING, confirmed_in 0 and orders_placed false. Process identity was checked with `ps`; liveness does not prove future captures succeed.

Model % means **OUR model_p**, never Kalshi mid or implied probability. Admission requires model_p ≥0.89, 0 < Kalshi YES ask ≤0.90, model_p − ask ≤0.15, confirmed participation and all shared safety gates. NBA rules remain unchanged. Projected rows and numeric candidates do not establish admission. Quotes must also pass the five-minute freshness gate before paper READY. Keep EMPTY until genuine confirmation and every gate passes. Calibration remains NOT-READY per the status page's saved w11_backtest verdict (2026-10-28T19:56:44.497709+00:00).

Curl smoke against the existing service at `http://127.0.0.1:8787`, with curl exit 0 for all routes:

| Route | HTTP | Seconds |
|---|---:|---:|
| `/` | 200 | 0.236182 |
| `/status` | 200 | 0.653178 |
| `/placeable` | 200 | 0.596839 |
| `/hc` | 200 | 0.025016 |
| `/top50` | 200 | 0.121691 |

[Machine-readable curl receipt](W5_SMOKE.json). `/status` and `/hc` both show TONIGHT EMPTY, admitted 0, tickets 0, confirmed_in 0 and cal89 NOT-READY. HTTP success establishes route availability, not pick readiness. `/status` reports Kalshi backoff until 2026-10-28T22:51:14.744026+00:00 and latest ladder timestamp 2026-10-28T21:51:12.739153+00:00; fresh executable quotes are not verified. Pending picks also reports “Unavailable: table missing or database locked.” Cached Odds API remaining is 10,255 as of 2026-10-28T21:23:01.289761+00:00, not a fresh quota check.

No orders, process restarts, duplicate collectors, push, or direct paid API requests performed by W5. Validation was the requested read-only route smoke and saved-evidence/process checks.

DONE
