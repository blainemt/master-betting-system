import sqlite3,os,time
os.chdir('/workspace/master-betting')
t=time.time()
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True,timeout=20)
rows=c.execute("select event_id,start_utc,completed from events where league='nba' and start_utc>'2026-12-01T05:55' order by start_utc").fetchall()
done=[r for r in rows if r[2]==1]
have=[r for r in done if os.path.exists(f'data/raw/nba_v2/summary/{r[0]}.json')]
print(len(rows),len(done),len(have),round(time.time()-t,1)); print(done[-3:] if done else None)
