"""Read-only (mode=ro): NFL pick_log rows shown Dec 11 UTC; quotes for NFL events Dec 12-15."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',800)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
print(pd.read_sql("""select substr(shown_at,1,13) h, substr(start_utc,1,10) sd, market, venue, page, count(*) n, sum(result in ('win','loss')) graded
 from pick_log where league='nfl' and shown_at>='2026-12-10T20' group by 1,2,3,4,5""",c).to_string())
print(pd.read_sql("""select substr(fetched_at,1,10) d, league, book, count(*) n from quotes where fetched_at>='2026-12-10' and lower(league) like '%nfl%' group by 1,2,3""",c).to_string())
