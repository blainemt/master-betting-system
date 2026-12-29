import pandas as pd, numpy as np
exec(open('/workspace/master-betting/research/web_scout/scout176_player_residual_persistence.py').read().split('for sp in')[0])
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nfl.pkl')
q=q[q.modal&q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
c=q.groupby(['market','pid','gid']).agg(p=('p','mean'),y=('y','first'),commence=('commence','first')).reset_index()
t=pd.to_datetime(c.commence,utc=True).dt.tz_convert('America/New_York')
c['prime']=~((t.dt.dayofweek==6)&(t.dt.hour<19)); c['r']=c.y-c.p
g=c.groupby(['gid','prime']).r.agg(['mean','size']).reset_index()
for pr,x in g.groupby('prime'):
    w=x['size']; m=np.average(x['mean'],weights=w)
    # game-cluster se of the player-weighted mean
    se=np.sqrt(np.sum((w*(x['mean']-m))**2))/w.sum()
    print('prime' if pr else 'Sunday day slate', 'games',len(x),'props',int(w.sum()),'resid',round(m,4),'cluster_se',round(se,4))
