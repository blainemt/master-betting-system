"""Read-only (mode=ro): Dec 10 NFL prop grading completeness by result and model_version; Dec 10 legs by event."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',800)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
p=pd.read_sql("""select id,shown_at,event_id,market,venue,model_prob,result,start_utc,graded_at,model_version,page from pick_log where league='nfl' and market like 'PROP:player_%' and start_utc>='2026-12-10'""",c)
p['mtype']=p.market.str.replace('PROP:player_','',regex=False)
p=p[p.mtype.isin(['receptions','reception_yds','rush_yds','pass_yds'])]
p['start']=pd.to_datetime(p.start_utc,utc=True,format='mixed'); p['pt']=p.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
print(p.groupby(['pt','event_id','venue','result'],dropna=False).size().unstack(fill_value=0).to_string())
print(p.groupby(['pt','model_version'],dropna=False).size().to_string())
print('last graded_at', p.graded_at.max())
print(pd.read_sql("select max(graded_at) last_graded_any_nfl from pick_log where league='nfl'",c).to_string())
