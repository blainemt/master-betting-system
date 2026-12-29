"""Read-only (mode=ro): check for NFL rows whose start_utc falls on Dec 12-16 UTC, regardless of league label, and event ids."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',500); pd.set_option('display.max_colwidth',80)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
q=pd.read_sql("""select league, substr(start_utc,1,10) sd, market, venue, count(*) n, sum(result in ('win','loss')) graded, min(event_id) ev
 from pick_log where start_utc >= '2026-12-11' and start_utc < '2026-12-17' and (upper(coalesce(league,'')) like '%NFL%' or upper(coalesce(league,'')) like '%FOOTBALL%' or league is null)
 group by 1,2,3,4""",c)
print(q.to_string())
q2=pd.read_sql("""select league, substr(shown_at,1,10) sh, market, venue, count(*) n from pick_log where shown_at >= '2026-12-11' and shown_at < '2026-12-16' and upper(coalesce(league,'')) like '%NFL%' group by 1,2,3,4""",c)
print(q2.to_string())
tabs=[r[0] for r in c.execute("select name from sqlite_master where type='table'")]
print('tables:',tabs)
