# Scout 177 (read-only, exploratory): is the NFL prop over bias bigger in national-TV windows (TNF/SNF/MNF, Sat, holidays) than in the Sunday early/late afternoon slates?
import pandas as pd, numpy as np
exec(open('/workspace/master-betting/research/web_scout/scout176_player_residual_persistence.py').read().split('for sp in')[0])
for sp in ['nfl','nba']:
    q=pd.read_pickle(f'/workspace/master-betting/data/engine/quotes_{sp}.pkl')
    q=q[q.modal&q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
    q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
    c=q.groupby(['market','pid','gid']).agg(p=('p','mean'),y=('y','first'),season=('season','first'),commence=('commence','first')).reset_index()
    t=pd.to_datetime(c.commence,utc=True).dt.tz_convert('America/New_York')
    c['dow']=t.dt.day_name().str[:3]; c['hr']=t.dt.hour
    if sp=='nfl':
        c['slot']=np.where((c.dow=='Sun')&(c.hr<16),'Sun early',np.where((c.dow=='Sun')&(c.hr<19),'Sun late',np.where(c.dow=='Sun','SNF',c.dow)))
    else:
        c['slot']=np.where(c.hr>=21,'late (9pm+ ET)',np.where(c.hr>=19,'7-9pm ET','before 7pm ET'))+' / '+np.where(c.dow.isin(['Sat','Sun']),'wknd','wkday')
    c['r']=c.y-c.p
    print(f'\n===== {sp.upper()} over-side residual by slot')
    t2=c.groupby('slot').agg(n=('r','size'),p=('p','mean'),hit=('y','mean'),resid=('r','mean'),games=('gid','nunique'))
    t2['se']=c.groupby('slot').r.agg(lambda s:s.std()/np.sqrt(len(s)))
    print(t2.round(4).to_string())
    if sp=='nfl':
        c['prime']=~c.slot.isin(['Sun early','Sun late'])
        for key,x in c.groupby(['season','prime']): print(key,len(x),round(x.r.mean(),4))
        for key,x in c.groupby(['market','prime']): print(key,len(x),round(x.r.mean(),4),round(x.r.std()/np.sqrt(len(x)),4))
