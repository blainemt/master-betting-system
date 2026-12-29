"""Read-only (mode=ro) look at NFL rows in pick_log since Dec 8: what is there, graded or not."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',500)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
print(pd.read_sql("select league, count(*) n, max(shown_at) last_shown, max(start_utc) last_start from pick_log group by league",c).to_string())
p=pd.read_sql("""select id,shown_at,page,league,event_id,player,market,selection,line,venue,model_prob,result,actual,start_utc,graded_at,model_version,ranking_source,leg_key
 from pick_log where (upper(league) like '%NFL%' or upper(league) like '%FOOTBALL%') and (start_utc >= '2026-12-08' or shown_at >= '2026-12-08')""",c)
print('NFL/football rows since Dec 8:',len(p))
p['start']=pd.to_datetime(p.start_utc,utc=True,errors='coerce',format='mixed')
p['pt']=p.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
print(p.groupby(['league','pt','market','result'],dropna=False).size().unstack(fill_value=0).to_string())
print(p.groupby(['pt','venue'],dropna=False).size().to_string())
print('rows with null start_utc since Dec 8:',p.start_utc.isna().sum())
print(p[p.start_utc.isna()].groupby(['market','result'],dropna=False).size().to_string())
