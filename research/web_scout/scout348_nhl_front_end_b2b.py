# scout #348: NHL boundary test of #347 (front end of a team back-to-back: overs worse?). Read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def Pr(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
P=pd.concat([pd.read_pickle(f'data/projection_cache/nhl_{m}_predictions.pkl')[['gid','date','team']] for m in ['sog','points']])
sch=P.drop_duplicates(); sch['date']=pd.to_datetime(sch.date); sch=sch.drop_duplicates(['team','date']).sort_values(['team','date'])
sch['prev']=sch.groupby('team').date.shift(); sch['nxt']=sch.groupby('team').date.shift(-1)
sch['b2b']=(sch.date-sch.prev).dt.days==1; sch['front']=(sch.nxt-sch.date).dt.days==1
sch['grp']=np.select([sch.b2b&sch.front, sch.b2b, sch.front],['middle','second','front'],'normal')
cols=['gid','date','team','y','market_p','event_id','pid','modal']
a=pd.concat([pd.read_pickle(f'data/projection_cache/nhl_{m}_scored.pkl') for m in ['sog','points']],keys=['sog','points']).reset_index(level=0).rename(columns={'level_0':'mkt'})
a=a[a.modal==True].dropna(subset=['y','market_p']); a['date']=pd.to_datetime(a.date)
a=a.merge(sch[['team','date','grp']],on=['team','date'],how='left')
o=sch[['gid','team','grp']].rename(columns={'team':'oteam','grp':'ogrp'})
a=a.merge(o,on='gid',how='left'); a=a[a.oteam!=a.team]
Pr('matched',round(a.grp.notna().mean(),3),'rows',len(a))
a['r']=a.y-a.market_p; a['season']=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x):
    if len(x)<30: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
for k in ['normal','front','second','middle']: Pr(' own',k,cse(a[a.grp==k]))
for k in ['normal','front','second']: Pr(' opp',k,cse(a[a.ogrp==k]))
for m,s in a.groupby('mkt'): Pr('  ',m,'front',cse(s[s.grp=='front']),'| normal',cse(s[s.grp=='normal']))
for yr,s in a.groupby('season'): Pr('  ',yr,'front',cse(s[s.grp=='front']),'| normal',cse(s[s.grp=='normal']))
# high-p unders (market_p<=0.25) on front end
h=a[a.market_p<=0.25].copy(); h['r']=(1-h.y)-(1-h.market_p)
Pr(' high-p unders: front',cse(h[h.grp=='front']),'| normal',cse(h[h.grp=='normal']),'| second',cse(h[h.grp=='second']))
open('research/web_scout/scout348_nhl_front_end_b2b.out.txt','w').write('\n'.join(out)+'\n')
