import pandas as pd, numpy as np
# scout #316: mechanism check of #314 (NBA January over penalty): absences, starters, line level, B2B? (exploratory)
a=pd.concat([pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','date','y','market_p','starter','prior_rotation_absences','back_to_back','home','line','missed_previous']].dropna(subset=['y','market_p']).assign(mkt=m) for m in ['points','rebounds','assists','threes']])
a['date']=pd.to_datetime(a.date); a['r']=a.y-a.market_p; a['mo']=a.date.dt.month
a['ph']=np.select([a.mo.isin([10,11,12]),a.mo==1],['OctDec','Jan'],'FebApr')
def cse(x):
    if len(x)<100: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} ({np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)})"
print('mean prior_rotation_absences by phase', a.groupby('ph').prior_rotation_absences.mean().round(3).to_dict())
print('b2b share by phase', a.groupby('ph').back_to_back.mean().round(3).to_dict(),'| starter share', a.groupby('ph').starter.mean().round(3).to_dict())
def row(lab,m): print('  ',lab,' | '.join(f"{p}: {cse(a[m&(a.ph==p)])}" for p in ['OctDec','Jan','FebApr']))
print('== split')
for k in [0,1,2,3]:
    row(f'absences=={k}' if k<3 else 'absences>=3', (a.prior_rotation_absences==k) if k<3 else (a.prior_rotation_absences>=3))
row('starter',a.starter==1); row('bench',a.starter==0)
row('b2b',a.back_to_back==1); row('not b2b',a.back_to_back==0)
row('home',a.home==1); row('away',a.home==0)
row('missed_previous',a.missed_previous==1)
q=a.groupby('mkt').line.transform(lambda s:s.rank(pct=True))
row('line top third',q>2/3); row('line bottom third',q<1/3)
# reweight: Jan gap after matching OctDec composition on absences x starter x b2b
a['cell']=a.prior_rotation_absences.clip(upper=3).astype(str)+'_'+a.starter.astype(str)+'_'+a.back_to_back.astype(str)
od=a[a.ph=='OctDec'].groupby('cell').r.mean(); jw=a[a.ph=='Jan'].cell.value_counts(normalize=True)
print('OctDec rate reweighted to Jan composition',round((od.reindex(jw.index)*jw).sum(),4),'| raw OctDec',round(a[a.ph=='OctDec'].r.mean(),4),'| Jan',round(a[a.ph=='Jan'].r.mean(),4))
