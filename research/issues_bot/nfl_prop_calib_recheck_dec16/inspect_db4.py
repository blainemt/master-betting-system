"""Read-only (mode=ro): look at other master.db tables for NFL Dec 12-15 activity (forecasts, ticket_log, list_snapshots, parlay_legs, receipts)."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',500); pd.set_option('display.max_colwidth',120)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
for t in ['forecasts','ticket_log','tickets','list_snapshots','list_grades','parlay_legs','receipts','sched_log','decisions','pick_settlement']:
    cols=[r[1] for r in c.execute(f'pragma table_info({t})')]
    n=c.execute(f'select count(*) from {t}').fetchone()[0]
    print(f'\n## {t} rows={n} cols={cols}')
