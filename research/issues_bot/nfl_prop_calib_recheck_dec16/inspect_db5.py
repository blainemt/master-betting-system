"""Read-only (mode=ro): NFL activity Dec 9-16 in forecasts, sched_log, list_snapshots, ticket_log."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',800); pd.set_option('display.max_colwidth',160)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
print('## forecasts NFL by start date')
print(pd.read_sql("""select substr(start_utc,1,10) sd, model, source, market, status, count(*) n, sum(y is not null) graded, min(locked_at) first_lock, max(locked_at) last_lock
 from forecasts where lower(league) like '%nfl%' and start_utc>='2026-12-09' group by 1,2,3,4,5""",c).to_string())
print('\n## sched_log NFL-ish jobs since Dec 9')
s=pd.read_sql("""select id, at, job, substr(detail,1,160) detail from sched_log where at>='2026-12-09' and (lower(job) like '%nfl%' or lower(detail) like '%nfl%' or lower(job) like '%football%' or lower(detail) like '%football%' or lower(detail) like '%predict%')""",c)
print(len(s)); print(s.to_string())
print('\n## sched_log distinct jobs since Dec 9')
print(pd.read_sql("select job, count(*) n, min(at) first, max(at) last from sched_log where at>='2026-12-09' group by job",c).to_string())
print('\n## list_snapshots by tag/date since Dec 9')
print(pd.read_sql("select tag, list_date, count(*) n, sum(n) rows_, min(created_at) first, max(created_at) last from list_snapshots where list_date>='2026-12-09' or created_at>='2026-12-09' group by tag, list_date",c).to_string())
print('\n## ticket_log since Dec 9')
print(pd.read_sql("select id, shown_at, venue, mode, size, result, substr(legs_keys_json,1,160) legs from ticket_log where shown_at>='2026-12-09'",c).to_string())
