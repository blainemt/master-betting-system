
import sqlite3, os, json
def ro(p):
    c=sqlite3.connect(f"file:{p}?mode=ro",uri=True); c.execute("PRAGMA query_only = ON"); return c
out={}
for p in ["data/odds_hist.db","data/game_lines.db","data/lineups.db","data/early_season_spreads.sqlite"]:
    try:
        c=ro(p); tabs=[r[0] for r in c.execute("select name from sqlite_master where type='table'")]
        info={}
        for t in tabs[:15]:
            cols=[r[1] for r in c.execute(f"pragma table_info('{t}')")]
            n=c.execute(f"select count(*) from '{t}'").fetchone()[0]
            d={}
            sc=next((x for x in cols if x in("sport","sport_key","league")),None)
            dc=next((x for x in cols if x in("commence_time","game_date","date","snapshot_date","event_date","ts","captured_at")),None)
            if sc:
                q=f"select {sc},count(*)"+(f",min({dc}),max({dc})" if dc else "")+f" from '{t}' "+(f"where {dc}<='2026-12-26T99'" if (dc and 'odds_hist' in p) else "")+f" group by 1 order by 2 desc limit 25"
                d=c.execute(q).fetchall()
            elif dc:
                d=c.execute(f"select min({dc}),max({dc}) from '{t}'").fetchall()
            info[t]={"n":n,"cols":cols[:14],"agg":d}
        out[p]=info
    except Exception as e: out[p]=str(e)
print(json.dumps(out,default=str)[:12000])
