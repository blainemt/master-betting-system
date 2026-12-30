
import sqlite3, json, os, glob
import pandas as pd
o={}
c=sqlite3.connect("file:data/odds_hist.db?mode=ro",uri=True); c.execute("PRAGMA query_only = ON")
o["oddshist_last_ledger"]=c.execute("select ts,remaining,used from ledger order by ts desc limit 1").fetchall()
c2=sqlite3.connect("file:data/game_lines.db?mode=ro",uri=True); c2.execute("PRAGMA query_only = ON")
o["gl_seasons"]=c2.execute("select sport,count(distinct season),min(season),max(season) from game_events group by 1").fetchall()
o["gl_results_unmatched_sport"]=c2.execute("select count(*) from game_results r join game_events e on e.event_key=r.event_key where r.sport<>e.sport").fetchall()
o["gl_lines_unmatched_sport"]=c2.execute("select count(*) from (select event_key,sport from game_lines group by 1,2) l join game_events e on e.event_key=l.event_key where l.sport<>e.sport").fetchall()
for f in ["data/nba_factors/team_games.pkl","data/nba_factors/player_features.pkl"]:
    try:
        d=pd.read_pickle(f)
        cols=list(d.columns) if hasattr(d,'columns') else None
        dc=next((x for x in (cols or []) if 'date' in x.lower()),None)
        sc=next((x for x in (cols or []) if 'season' in x.lower()),None)
        o[f]={"rows":len(d),"dates":[str(d[dc].min()),str(d[dc].max())] if dc else None,"seasons":sorted(map(str,d[sc].unique()))[:30] if sc else None}
    except Exception as e: o[f]=str(e)[:200]
try: o["odds_api_manifest"]=json.load(open("data/odds_api_historical/manifest.json")) if os.path.getsize("data/odds_api_historical/manifest.json")<20000 else "big"
except Exception as e: o["odds_api_manifest"]=str(e)[:200]
print(json.dumps(o,default=str)[:6000])
