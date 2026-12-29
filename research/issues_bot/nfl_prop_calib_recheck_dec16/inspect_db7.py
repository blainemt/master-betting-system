"""Read-only (mode=ro): scheduler tick activity per day Dec 9-16, and dabble_lines NFL captures per day."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',800); pd.set_option('display.max_colwidth',300)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
print(pd.read_sql("select substr(at,1,10) d, job, count(*) n, min(at) first, max(at) last from sched_log where at>='2026-12-09' group by 1,2",c).to_string())
print(pd.read_sql("select at, job, substr(detail,1,300) d from sched_log where job in ('tick-error','pregame-freeze-error') and at>='2026-12-09'",c).to_string())
cols=[r[1] for r in c.execute('pragma table_info(dabble_lines)')]; print('dabble_lines cols',cols)
