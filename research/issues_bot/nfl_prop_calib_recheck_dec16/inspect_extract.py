"""Read-only inspection of the regenerated /tmp/nfl_graded.pkl vs Dec 9 legs_fresh.csv. Writes nothing."""
import sys, sqlite3
from pathlib import Path
import pandas as pd
ROOT=Path('/workspace/master-betting'); sys.path.insert(0,str(ROOT/'research/nfl_specialist'))
from prep import load
raw=pd.read_pickle('/tmp/nfl_graded.pkl')
L=load(); L=L[L.mtype.isin(['receptions','reception_yds','rush_yds','pass_yds'])&L.model_prob.notna()]
print('load_legs prop rows:',len(L)); print(L.groupby(['pt']).size().to_string())
old=pd.read_csv(ROOT/'research/issues_bot/nfl_prop_calib_fix/legs_fresh.csv')
print('old legs_fresh rows',len(old)); print(old.groupby('pt').size().to_string())
oid=set(old.id); nid=set(L.id)
print('old ids in new:',len(oid&nid),'/',len(oid)); print('new ids not in old:',len(nid-oid))
new_only=L[~L.id.isin(oid)]; print(new_only.groupby(['pt','venue']).size().to_string())
gone=old[~old.id.isin(nid)]; print('old ids missing now:',len(gone)); 
if len(gone): print(gone.groupby(['pt','venue']).size().to_string())
# compare y / model_prob for common ids
m=old.merge(L[['id','y','model_prob','mkt_p','result']],on='id',suffixes=('_old','_new'))
print('common',len(m),'y changed',(m.y_old!=m.y_new).sum(),'model_prob changed',((m.model_prob_old-m.model_prob_new).abs()>1e-9).sum(),
      'mkt_p changed',((m.mkt_p_old-m.mkt_p_new).abs()>1e-9).sum(), 'mkt_p nan mismatch', (m.mkt_p_old.isna()!=m.mkt_p_new.isna()).sum())
# grading completeness from master.db read-only
c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=60)
cols=[r[1] for r in c.execute('pragma table_info(pick_log)')]; print('pick_log cols:',cols)
q="""select * from pick_log where upper(league) in ('NFL','AMERICANFOOTBALL_NFL') and market like 'PROP:player_%'"""
p=pd.read_sql(q,c)
p['start']=pd.to_datetime(p.start_utc,utc=True,errors='coerce',format='mixed')
p['pt']=p.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
p['mtype']=p.market.str.replace('PROP:player_','',regex=False)
p=p[p.mtype.isin(['receptions','reception_yds','rush_yds','pass_yds'])]
x=p[(p.pt>='2026-12-10')]
print(x.groupby(['pt','result'],dropna=False).size().unstack(fill_value=0).to_string())
print(x.groupby(['pt','venue','result'],dropna=False).size().unstack(fill_value=0).to_string())
