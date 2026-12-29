# Wave10 W1 — NHL skater capture and snapshot inserts

Implementation complete; live capture blocked by DNS; local commit blocked by read-only .git.

## Production evidence

Checked data/snapshots.db at 2026-10-28T19:13:14Z. Each event has zero NHL lineup_snapshot rows: confirmed/starter=1, confirmed/starter=0, projected, and unknown are all zero.

| Event ID | Match | Start UTC | NHL rows |
|---|---|---|---:|
| 401892596 | PHI@WSH | 2026-10-28 23:30 | 0 |
| 401892597 | CGY@EDM | 2026-10-29 00:30 | 0 |
| 401892598 | NJ@COL | 2026-10-29 01:00 | 0 |
| 401892599 | TOR@SEA | 2026-10-29 02:00 | 0 |

Raw attempt/error and structured counts: [nhl_capture_receipt.json](nhl_capture_receipt.json).
RotoWire https://www.rotowire.com/hockey/nhl-lineups.php and NHL schedule retrieval both failed with `URLError: <urlopen error [Errno -3] Temporary failure in name resolution>` through recorder.http.Client. The failure occurred fetching robots.txt; no content request, Cloudflare bypass, paid service, order, or Odds API request occurred. No new HTML exists. This attempt was at 19:12–19:13 UTC, over four hours before the first game; no near-tip receipt is claimed.

## Diagnosis and fixes

- Production snapshot_run contains no runs at all for either `NHL skater roster` or `RotoWire NHL lines`, while older `NHL gamecenter` runs exist. Thus the new hooks have no recorded execution in this database; there is no evidence that NHL inserts themselves failed. A stale running recorder is a plausible explanation, but was not established. Existing hooks and T-15m/T-3m scheduling already exist in recorder/run.py; no scheduling changes were needed. A running process must load the updated code for those hooks to execute.
- Storage connections previously used implicit transactions. The first append (including raw receipts) held SQLite's writer lock until a later commit, across intervening network requests. Even a duplicate INSERT OR IGNORE opened a transaction. Changed recorder/storage.py connections to autocommit so each append releases its lock immediately; explicit BEGIN/rollback remains supported. This is shared storage behavior, not a claim that the old lock caused the zero NHL rows. Source batches are append-by-append durable rather than implicitly atomic.
- Normalized RotoWire NHL team abbreviations at published event matching (`NJD` -> `NJ`, plus LAK/LA, SJS/SJ, TBL/TB). NJ@COL otherwise failed matching against ESPN master identities.
- nhl_published_lines now returns actual inserted row count, including zero on duplicate capture, rather than parsed row count.
- Confirmation policy remains conservative: explicit Confirmed Lines/Lineup labels can write confirmed active skaters; explicit scratches write confirmed/starter=0; goalie-only confirmation leaves skaters projected. No admission or threshold changes.

## Verification

`python3 -m pytest -q tests/test_recorder_nhl_lines.py tests/test_nhl_confirmed_lineup.py tests/test_recorder_confirmed_lineup.py tests/test_recorder.py`

Result: **62 passed, 1 skipped** (opt-in live dry call), 1.54s.

Added regressions cover first NHL inserts into a new file DB, durable close/reopen, deduplication and actual insertion counts, two independent writers with zero busy timeout, explicit transaction rollback, all four tonight identities, and goalie-only confirmation surviving insertion as projected. Existing tests cover confirmed/skater and scratch rows, ambiguous identity/date/late failures, conflicts, and admission staying closed for unconfirmed evidence.

Offline replay of the saved Wave9 HTML with a synthetic test timestamp yields 80 projected skaters across all four event IDs. That receipt is historical test evidence only; none was inserted into production or presented as newly fetched evidence.

## Rebuild / near-tip handoff

Once networking works, the existing recorder's T-15m and T-3m hooks call Sources.nhl_published_lines(games). For an NHL-only refresh without other feed calls, use the existing APIs directly:

```python
import sqlite3
from datetime import datetime, timezone
from recorder.http import Client
from recorder.sources import Sources
from recorder.storage import connect

now = datetime.now(timezone.utc)
with sqlite3.connect('file:data/master.db?mode=ro', uri=True) as master:
    master.row_factory = sqlite3.Row
    events = [dict(r) for r in master.execute(
        "SELECT * FROM events WHERE event_id IN ('401892596','401892597','401892598','401892599')")]
c = connect()
try:
    src = Sources(c, Client(backoff=c), now, 'wave10-W1:' + now.isoformat())
    print('Inserted:', src.nhl_published_lines(events))
finally:
    c.close()
```

The call honors robots/backoff, stores the compressed raw receipt in raw_blob, and rejects started games. Projected rows still do not qualify for admission. Export the raw receipt and fresh status/starter counts for downstream rebuilds.

## Commit

Commit SHA: **unavailable**. Attempted `git add -- recorder/nhl_lines.py recorder/sources.py recorder/storage.py tests/test_recorder_nhl_lines.py` for commit message `Wave10 W1: NHL skater capture + snapshot insert fix`; git failed before staging with `fatal: Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`. The environment explicitly mounts .git read-only and disallows approval escalation. No commit or push occurred. Changes and this evidence remain in the workspace, limited to W1's exclusive files.
