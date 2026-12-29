import pandas as pd, numpy as np
exec(open('/workspace/master-betting/research/web_scout/scout176_player_residual_persistence.py').read().split('for sp in')[0])
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nfl.pkl')
q=q[q.modal&q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
c=q.groupby(['market','pid','gid','date']).agg(p=('p','mean'),y=('y','first'),season=('season','first'),line=('line','mean')).reset_index().sort_values(['market','pid','date'])
c['r']=c.y-c.p; g=c.groupby(['market','pid','season'])
c['prev5']=g.r.transform(lambda s: s.shift(1).rolling(5,min_periods=5).mean())
c['prevline']=g.line.shift(5); c['dline']=c.line-c.prevline
d=c[c.prev5.notna()].copy(); d['q']=pd.qcut(d.prev5,5,labels=False)
for key,x in d.groupby(['season']):
    print('season',key,{int(k):(len(v),round(v.r.mean(),4)) for k,v in x.groupby('q') if k in (0,4)})
for key,x in d.groupby(['market']):
    print(key,{int(k):(len(v),round(v.r.mean(),4),round(v.r.std()/np.sqrt(len(v)),4)) for k,v in x.groupby('q') if k in (0,4)})
t=d[d.q==4]; b=d[d.q==0]
print('top: under hit',round(1-t.y.mean(),4),'under price',round(1-t.p.mean(),4),'n',len(t),' line change vs 5 games ago (mean, yardage only):',round(t[t.market!='player_receptions'].dline.mean(),2),'bottom:',round(b[b.market!='player_receptions'].dline.mean(),2))
