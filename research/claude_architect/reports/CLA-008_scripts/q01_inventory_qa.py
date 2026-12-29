#!/usr/bin/env python3
"""CLA-008 q01: inventory and data-quality gates (G0). UNTESTED DRAFT. Read-only.

Run:  python3 research/claude_architect/reports/CLA-008_scripts/q01_inventory_qa.py

Every later script assumes these checks passed. Stop and fix if any FAIL line prints.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla008_common import connect, show  # noqa: E402

c = connect()

show(c, "1. Events by sport and season month", """
    SELECT sport, strftime(tip_ts, '%Y-%m') AS ym, count(*) AS events
    FROM ev GROUP BY 1, 2 ORDER BY 1, 2""", max_rows=400)

show(c, "2. Featured rows by sport / phase / market", """
    SELECT sport, phase, market, count(*) AS n_rows, count(DISTINCT snap_raw) AS snapshots,
           count(DISTINCT event_id) AS events, count(DISTINCT bookmaker) AS books
    FROM gs GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")

show(c, "3. Book coverage in featured markets (share of event-snapshots carrying the book)", """
    WITH es AS (SELECT sport, count(DISTINCT (event_id, snap_raw)) AS n FROM gs GROUP BY 1)
    SELECT g.sport, g.bookmaker, count(DISTINCT (g.event_id, g.snap_raw)) AS event_snaps,
           round(count(DISTINCT (g.event_id, g.snap_raw)) * 1.0 / any_value(es.n), 3) AS share
    FROM gs g JOIN es USING (sport)
    WHERE g.bookmaker IN ('pinnacle','circasports','betonlineag','lowvig','matchbook','betfair_ex_eu',
                          'draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics','bovada','espnbet')
    GROUP BY 1, 2 ORDER BY 1, 4 DESC""")

show(c, "4. Any exchange / prediction-market keys present? (expect none: regions were us,eu)", """
    SELECT bookmaker, count(*) AS n_rows FROM gs
    WHERE bookmaker IN ('kalshi','polymarket','novig','prophetx','betopenly','sporttrade')
    GROUP BY 1""")

show(c, "5. Role lag: minutes from returned snapshot to scheduled tip (close should be 1-6 min)", """
    SELECT t.sport, t.role, count(*) AS n,
           round(quantile_cont(date_diff('second', pts(t.snap_raw), t.tip_sched) / 60.0, 0.05), 1) AS p05_min,
           round(median(date_diff('second', pts(t.snap_raw), t.tip_sched) / 60.0), 1) AS med_min,
           round(quantile_cont(date_diff('second', pts(t.snap_raw), t.tip_sched) / 60.0, 0.95), 1) AS p95_min,
           sum(CASE WHEN pts(t.snap_raw) >= t.tip_sched THEN 1 ELSE 0 END) AS n_after_tip
    FROM tg t GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "6. In-play contamination: rows whose snapshot is at/after that row's own commence_time", """
    SELECT sport, count(*) AS n_rows, sum(CASE WHEN snap_ts >= tip_ts THEN 1 ELSE 0 END) AS inplay_rows,
           round(avg(CASE WHEN snap_ts >= tip_ts THEN 1.0 ELSE 0 END), 4) AS inplay_share
    FROM gs GROUP BY 1 ORDER BY 1""")

show(c, "7. commence_time drift: snapshot-row tip vs events-table tip (minutes), role = close", """
    SELECT g.sport, count(DISTINCT g.event_id) AS events,
           round(avg(abs(date_diff('second', g.tip_ts, t.tip_sched)) / 60.0), 2) AS mean_abs_drift_min,
           sum(CASE WHEN abs(date_diff('second', g.tip_ts, t.tip_sched)) > 300 THEN 1 ELSE 0 END) AS rows_drift_gt5m
    FROM gs g JOIN tg t ON g.sport = t.sport AND g.event_id = t.event_id AND g.snap_raw = t.snap_raw
    WHERE t.role = 'close' AND g.bookmaker = 'pinnacle' AND g.market = 'h2h'
    GROUP BY 1 ORDER BY 1""")

show(c, "8. Quote age at snapshot (seconds) by book: feed latency confound for lead-lag", """
    SELECT bookmaker, count(*) AS n,
           round(median(date_diff('second', quote_ts, snap_ts)), 0) AS med_age_s,
           round(quantile_cont(date_diff('second', quote_ts, snap_ts), 0.9), 0) AS p90_age_s,
           round(avg(CASE WHEN date_diff('second', quote_ts, snap_ts) > 300 THEN 1.0 ELSE 0 END), 4) AS share_gt5m
    FROM gs WHERE snap_ts < tip_ts
      AND bookmaker IN ('pinnacle','circasports','betonlineag','lowvig','draftkings','fanduel','betmgm',
                        'williamhill_us','betrivers','fanatics','bovada')
    GROUP BY 1 ORDER BY 3""")

show(c, "9. Duplicate featured calls: distinct requested times vs distinct returned snapshots (60 credits each)", """
    SELECT sport,
           CASE WHEN sport = 'mlb' THEN year(tip_sched) ELSE year(tip_sched - INTERVAL 7 MONTH) END AS season,
           count(DISTINCT requested_date) AS requested_calls, count(DISTINCT snap_raw) AS distinct_snapshots,
           count(DISTINCT requested_date) - count(DISTINCT snap_raw) AS duplicate_calls,
           (count(DISTINCT requested_date) - count(DISTINCT snap_raw)) * 60 AS credits_wasted
    FROM tg GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "10. Role coverage per event (open / t60 / close present with a Pinnacle h2h quote)", """
    WITH r AS (
      SELECT t.sport, t.event_id, t.role,
             max(CASE WHEN g.bookmaker = 'pinnacle' AND g.market = 'h2h' AND g.snap_ts < g.tip_ts THEN 1 ELSE 0 END) AS has_pin
      FROM tg t LEFT JOIN gs g ON g.sport = t.sport AND g.event_id = t.event_id AND g.snap_raw = t.snap_raw
      GROUP BY 1, 2, 3)
    SELECT sport, role, count(*) AS events, sum(has_pin) AS with_pinnacle,
           round(avg(has_pin), 3) AS share FROM r GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "11. Event-odds rows by sport / kind / market / book-count", """
    SELECT sport, kind, market, count(*) AS n_rows, count(DISTINCT event_id) AS events,
           count(DISTINCT bookmaker) AS books,
           round(avg(CASE WHEN outcome IN ('Under') OR outcome = away_team THEN 1.0 ELSE 0 END), 3) AS share_b_side
    FROM eo GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""", max_rows=400)

show(c, "12. Is Pinnacle in event odds? (expect 0 rows: event odds were pulled with regions=us)", """
    SELECT sport, kind, bookmaker, count(*) AS n_rows FROM eo
    WHERE bookmaker IN ('pinnacle','circasports','betonlineag','lowvig') GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")

show(c, "13. Lead time of event-odds snapshots (hours before tip) by kind: 'open' is heterogeneous", """
    SELECT sport, kind, count(DISTINCT event_id) AS events,
           round(quantile_cont(date_diff('second', snap_ts, tip_ts) / 3600.0, 0.1), 2) AS p10_h,
           round(median(date_diff('second', snap_ts, tip_ts) / 3600.0), 2) AS med_h,
           round(quantile_cont(date_diff('second', snap_ts, tip_ts) / 3600.0, 0.9), 2) AS p90_h
    FROM (SELECT DISTINCT sport, kind, event_id, snap_ts, tip_ts FROM eo) GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "14. One-sided share of alternate prop ladders (one-sided rungs cannot be de-vigged)", """
    WITH k AS (
      SELECT sport, kind, market, event_id, bookmaker, player, point, count(DISTINCT outcome) AS sides
      FROM eo WHERE market LIKE '%\\_alternate' ESCAPE '\\' GROUP BY ALL)
    SELECT sport, kind, market, bookmaker, count(*) AS rungs,
           round(avg(CASE WHEN sides = 1 THEN 1.0 ELSE 0 END), 3) AS one_sided_share
    FROM k GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""", max_rows=400)

print("\nG0 gates: (5) n_after_tip = 0; (6) in-play rows are filtered by every script (snap_ts < tip_ts);")
print("          (10) Pinnacle share >= 0.95 for close; (7) rows_drift_gt5m investigated; else FAIL.")
