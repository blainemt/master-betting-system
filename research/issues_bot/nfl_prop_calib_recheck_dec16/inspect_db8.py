"""Read-only (mode=ro): dabble_lines NFL by date; pick_log all leagues shown per day Dec 10-16; quotes NFL per day."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',800)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
print(pd.read_sql("select date, league, count(*) n, min(created_at) first, max(created_at) last from dabble_lines where date>='2026-12-06' group by 1,2",c).to_string())
print(pd.read_sql("select substr(shown_at,1,10) d, league, count(*) n from pick_log where shown_at>='2026-12-10' group by 1,2",c).to_string())
cols=[r[1] for r in c.execute('pragma table_info(quotes)')]; print('quotes cols',cols)
