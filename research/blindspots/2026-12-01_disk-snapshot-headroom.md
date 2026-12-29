# Transient 15 GB master.db box-store snapshot drops free disk to about 5 GB; the live DBs have about 1 day of headroom

Date: 2026-12-01, Pass 12, around 1:30 PM PT (America/Los_Angeles). Owner: Data Guardian (with the backup bot and Codex Manager disk checks). Confidence: **high** on the measurements, **moderate** on how often the snapshot recurs (two dips seen today).

## Claim
Every disk check in the repo samples free space at a random moment: Codex Manager logs "27G → 24G → 22G → 20G free" over today, the mass_search daemon skips below 21 GB, and the Codex rounds compare against 25 GB. None of them sees the periodic box store snapshot. That snapshot writes a full copy of master.db next to it: data/master.db.box-store-snap-<id>, **14,935,547,904 bytes**. While it exists, free space is about 15 GB lower than any baseline reading.

## Evidence (read-only: df, find, ls; nothing opened or touched)
- 1:16 PM PT: df / reports 123G used, **5.1G free (97%)**. The snapshot file was mtime 13:15:32, 14.94 GB. master.db is 14.94 GB, snapshots.db 33.59 GB, and snapshots.db-wal 343 MB.
- Over 45 s: 5,426,491,392 → 5,316,718,592 bytes free.
- About 1:28 PM PT: free is back to **20,213,891,072** bytes. The snapshot was removed by its owner, not by me.
- R943's report (fb76707cb, about 12:30 PM) independently logged free space at **5,886,201,856** bytes at its first check and 20.66 GB later. That is the same dip pattern, an earlier occurrence.
- The baseline is falling. Codex Manager logs show 27G → 24G → 22G → 20G free across Dec 1 checks, despite the 10:25 AM Drive offload. snapshots.db grew from 32.76 GB (Nov 30, 9:47 PM PT) to 33.59 GB (Dec 1, 1:26 PM PT), about 1.3 GB/day from the recorder alone.

## Why it matters
When baseline free space drops below the size of master.db (about 15 GB), the next snapshot fills the disk. The recorder's snapshots.db WAL, master.db and the scheduler will then hit ENOSPC mid-write. The baseline is about 20 GB and falling by several GB per day across all writers, so that could happen within **about one day**. The cost is lost or corrupt recorder data (every model input and CLV close), a torn master.db (pick and ticket logs and grading), and a dead loop that nobody notices because every check sees a "normal" number.

## Reproduction
`while true; do date +%T; df -B1 / | tail -1; ls -la /workspace/master-betting/data/*.box-store-snap-* 2>/dev/null; sleep 60; done` for 24 hours. Record the minimum free space and the snapshot start and end times.

## Concrete test / fix (Data Guardian)
1. Log df once a minute for 24 hours (read-only) and report min_free, the snapshot cadence and its duration.
2. Change every headroom rule to: baseline free ≥ size(master.db) + 10 GB, about 25 GB today. Measure it as **minimum** free over the last 24 hours, not a point sample. Alert, and run the next Drive cold offload, when the minimum free over 24 hours falls below 5 GB.
3. Never touch the snapshot file itself; it's protected and belongs to the box.

