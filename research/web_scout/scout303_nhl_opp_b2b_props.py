import pandas as pd, numpy as np
ds=[]
for m in ['sog','points']:
    d=pd.read_pickle(f'data/projection_cache/nhl_{m}_scored.pkl')
    if m=='sog': print('cols', [c for c in d.columns if c in ('back_to_back','rest','player_rest','home','team','gid')])
    d=d[['gid','pid','date','team','home','back_to_back','y','market_p','line']].dropna(subset=['team','y','market_p'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds); a['date']=pd.to_datetime(a.date); a['team']=a.team.astype(str)
tr=a.groupby(['gid','team']).agg(b2b=('back_to_back','max')).reset_index()
o=tr.rename(columns={'team':'opp','b2b':'opp_b2b'})
a=a.merge(tr[['gid','team']].merge(o,on='gid').query('team!=opp'),on=['gid','team'],how='left')
def cse(x):
    if len(x)<2: return 'n<2'
    r=x.y-x.market_p; g=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)}, games {x.gid.nunique()})"
print('rows',len(a),'opp found',round(a.opp.notna().mean(),3),'own b2b',round(a.back_to_back.mean(),3),'opp b2b',round(a.opp_b2b.mean(),3))
own=a.back_to_back==1; opp=a.opp_b2b==1
for mk in ['sog','points','all']:
    b=a if mk=='all' else a[a.mkt==mk]
    o_=b.back_to_back==1; p_=b.opp_b2b==1
    print(mk,'| neither',cse(b[~o_&~p_]),'| opp b2b only',cse(b[~o_&p_]),'| own only',cse(b[o_&~p_]),'| both',cse(b[o_&p_]))
season=lambda x: np.where(x.date.dt.month>=8,x.date.dt.year,x.date.dt.year-1)
b=a[(a.back_to_back!=1)&(a.opp_b2b==1)]; c=a[(a.back_to_back!=1)&(a.opp_b2b!=1)]
for yr in sorted(set(season(a))):
    print(' season',yr,'opp-b2b only',cse(b[season(b)==yr]),'| neither',cse(c[season(c)==yr]))
for nm,mm in [('home',1),('away',0)]:
    print(' ',nm,'opp-b2b only',cse(b[b.home==mm]),'| neither',cse(c[c.home==mm]))
s=a[a.mkt=='sog']; ow=s[(s.back_to_back==1)&(s.opp_b2b!=1)]; ne=s[(s.back_to_back!=1)&(s.opp_b2b!=1)]
for yr in sorted(set(season(s))):
    print(' SOG season',yr,'own-b2b only',cse(ow[season(ow)==yr]),'| neither',cse(ne[season(ne)==yr]))
print(' SOG own-b2b over legs p>=0.65',cse(ow[ow.market_p>=0.65]),'| under side (p_over<=0.35) over-rm',cse(ow[ow.market_p<=0.35]))
