"""Read-only (mode=ro): distinct NFL prop slate dates (PT) and grading status in pick_log, plus shown_at range."""
import sqlite3, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True,timeout=60)
p=pd.read_sql("""select id,shown_at,market,venue,model_prob,result,start_utc,graded_at from pick_log where league='nfl' and market like 'PROP:%'""",c)
p['start']=pd.to_datetime(p.start_utc,utc=True,errors='coerce',format='mixed')
p['pt']=p.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
p['graded']=p.result.isin(['win','loss'])
print(p.groupby('pt').agg(n=('id','size'),graded=('graded','sum'),first_shown=('shown_at','min'),last_shown=('shown_at','max'),last_graded=('graded_at','max')).to_string())
print(p.groupby(['pt','result'],dropna=False).size().unstack(fill_value=0).to_string())
q=pd.read_sql("""select start_utc, shown_at, market, result from pick_log where league='nfl' and shown_at>='2026-12-10'""",c)
print('NFL rows shown since Dec 10 by market:'); print(q.groupby(['market','result'],dropna=False).size().unstack(fill_value=0).to_string())
