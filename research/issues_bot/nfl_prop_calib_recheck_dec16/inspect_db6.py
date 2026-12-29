"""Read-only (mode=ro): what leagues/dates exist in forecasts; sched_log v2-predict details in full."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',800); pd.set_option('display.max_colwidth',400)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
print(pd.read_sql("select league, count(*) n, max(start_utc) last_start, max(locked_at) last_lock from forecasts group by league",c).to_string())
print(pd.read_sql("select league, substr(start_utc,1,10) sd, count(*) n from forecasts where start_utc>='2026-12-09' group by 1,2",c).to_string())
for r in c.execute("select at, job, detail from sched_log where job='v2-predict' and at>='2026-12-09'"): print(r)
print(pd.read_sql("select at, job, substr(detail,1,300) d from sched_log where at>='2026-12-11' and at<'2026-12-16' and job in ('tick','tick-error','pregame-freeze-empty','pregame-freeze-error','grade','lock','data') order by at",c).to_string())
