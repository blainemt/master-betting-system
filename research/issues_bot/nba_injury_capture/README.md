# NBA injury snapshot capture (Issues Bot, Dec 9 2026)

## Root cause of the gap
The NBA injury capture did NOT stop. The standalone `research/codex_manager/nba_injury_scheduler.py`
(pid 491416, running since Dec 3) runs `models/v2/nba/predict_daily.py`, which calls
`models/v2/nba/data.py:fetch_injuries_fresh`; it wrote 2026-12-08_T1453.json and _T1717.json on Dec 8.
The historical dated audit files the test reads (2026-11-27, 2026-11-28, 2026-12-01) were removed by
two disk offloads early Dec 9:
- offload_20261209T0010_issues (~12:10 AM PT): injuries/updates with mtime < Dec 7 -> Drive 1Yccaf5RAUdxJFoDap8ON9GtLQ5NJUSHl
- offload_20261209T0040 (~12:48 AM PT): remaining pre-Dec-8 raw snapshots incl. 2026-12-08.json -> Drive 1z04spAjHSuc9hihBPgK120Nl-S0cQdLE
Separately, the scheduler only writes injury files inside predict_daily at tip-75 min, so nothing is
written on no-game days (Dec 9 has no NBA games) or if predict_daily fails first.

## Restore
All 42 archived injury files were restored byte-identical (sha256 = offload members lists), original
mtimes preserved, never overwriting an existing file. See PROVENANCE.json.

## Standalone capture
`capture_nba_injuries.py` calls the same `fetch_injuries_fresh` out of process for the today and
tomorrow PT slates (the scheduler's own offsets). Cron (every 30 min, offset from :00/:30):
```
7,37 * * * * cd /workspace/master-betting && /usr/bin/flock -n /tmp/issues-nba-injury-capture-cron.lock /usr/bin/timeout 5m /usr/bin/nice -n 10 /usr/bin/python3 research/issues_bot/nba_injury_capture/capture_nba_injuries.py >/dev/null 2>>logs/nba_injury_capture.cron.err # issues_bot: standalone NBA injury snapshot capture (today+tomorrow PT slates), Dec 9 2026
```
Log: logs/nba_injury_capture.log. It never overwrites: fetch_injuries_fresh refuses to replace an
existing _T file and creates the dated audit file exclusively; the timestamped write is temp+rename.
On a no-game slate it passes a synthetic tip 1h ahead so the 90-min near-tip freshness rule applies.

## Warning for future offloads
Do not archive/delete `data/raw/nba_v2/injuries/` by mtime: tests/test_nba_injury_freshness.py reads
dated audit files there, and fetch_injuries_fresh uses these files for freshness.
