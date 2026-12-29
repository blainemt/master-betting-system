"""Scout exploratory, read-only: how often do NBA starters' floor legs (pts>=10 etc.) miss, and how much of the
miss mass sits in blowouts (ex-post |final margin|). Uses data/nba_factors/player_features.pkl (seasons 2023-2025
plus 41 rows of 2026). NOT preregistered; not proof; ex-post margin is NOT known pregame."""
import pandas as pd, numpy as np
p=pd.read_pickle('data/nba_factors/player_features.pkl')
p=p[(p.dnp==0)&(p.starter==1)&p.min_ewm10.notna()&(p['min']>0)].copy()
p['am']=p.margin.abs()
p['b']=pd.cut(p.am,[-1,4.5,9.5,14.5,19.5,100],labels=['0-4','5-9','10-14','15-19','20+'])
print('starters with min_ewm10:',len(p),'seasons',p.season.value_counts().sort_index().to_dict())
hi=p[p.min_ewm10>=28]
print('subset min_ewm10>=28:',len(hi))
g=hi.groupby('b',observed=True)
print((g.agg(n=('min','size'),mean_min=('min','mean'),ewm=('min_ewm10','mean'))).round(2).assign(share=lambda d:(d.n/d.n.sum()).round(3)))
hi=hi.assign(short=(hi['min']<0.8*hi.min_ewm10).astype(int), d=hi['min']-hi.min_ewm10)
print(hi.groupby('b',observed=True).agg(short_rate=('short','mean'),mean_gap=('d','mean')).round(3))
for col,k in [('pts',10),('pts',15),('reb',4),('ast',3),('tpm',1)]:
    h=(hi[col]>=k).astype(int)
    miss=1-h
    by=hi.assign(h=h).groupby('b',observed=True).h.agg(['mean','size']).round(3)
    big=(hi.am>=15)
    print(f'{col}>={k}: overall hit {h.mean():.3f} (n={len(hi)}); hit in |m|>=15: {h[big].mean():.3f} (n={big.sum()}), in |m|<15: {h[~big].mean():.3f}; share of misses in |m|>=15: {miss[big].sum()/miss.sum():.3f} vs share of games {big.mean():.3f}')
    print('   by bucket hit:',by['mean'].to_dict())
# conditional on a high floor: those with pts_ewm >= some level? use rolling points proxy: season mean pts per player prior games
p=p.sort_values(['pid','date'])
p['pts_prior']=p.groupby('pid').pts.transform(lambda s:s.shift(1).expanding(min_periods=10).mean())
q=p[p.pts_prior.notna()&(p.min_ewm10>=28)]
q=q.assign(r=q.pts_prior)
for lo,hi_ in [(14,18),(18,22),(22,26),(26,40)]:
    s=q[(q.r>=lo)&(q.r<hi_)]
    big=s.am>=15
    print(f'prior mean pts {lo}-{hi_}: n={len(s)} P(pts>=10)={((s.pts>=10).mean()):.3f}; |m|>=15 share {big.mean():.3f}; P(pts>=10| |m|>=15)={((s.pts>=10)[big].mean()):.3f}; |m|<15 {((s.pts>=10)[~big].mean()):.3f}')

# ---- Part 2: ANTE-ish proxy. Pregame spread is not on disk for 2023-25 (game_lines NBA spreads are 2026-27 only), so
# build a crude proxy from each team's prior-20-game mean margin (shifted; excludes current game) + home term.
t=pd.read_pickle('data/nba_factors/team_games.pkl')[['gid','team','opp','date','home','margin','season']].copy()
t=t.sort_values(['team','date'])
t['pm20']=t.groupby('team').margin.transform(lambda s:s.shift(1).rolling(20,min_periods=8).mean())
o=t[['gid','team','pm20']].rename(columns={'team':'opp','pm20':'opp_pm20'})
t=t.merge(o,on=['gid','opp'],how='left')
t['x']=t.pm20-t.opp_pm20
tt=t.dropna(subset=['x'])
tr=tt[tt.season<=2024]
import numpy as np
A=np.c_[np.ones(len(tr)),tr.x,tr.home]; beta=np.linalg.lstsq(A,tr.margin,rcond=None)[0]
te=tt[tt.season==2025]; pred=np.c_[np.ones(len(te)),te.x,te.home]@beta
print('\nPART 2 proxy spread: fit on seasons<=2024, coef (const,x,home)=',beta.round(3),'; 2025 holdout corr(pred,margin)=',round(float(np.corrcoef(pred,te.margin)[0,1]),3),'resid sd',round(float((te.margin-pred).std()),2))
t['pred']=np.c_[np.ones(len(t)),t.x.fillna(0),t.home]@beta
t.loc[t.x.isna(),'pred']=np.nan
q=p.merge(t[['gid','team','pred']],on=['gid','team'],how='left')
q=q[(q.min_ewm10>=28)&q.pred.notna()].copy()
q['pa']=q.pred.abs()
q['sb']=pd.cut(q.pa,[-1,2,4,6,8,100],labels=['0-2','2-4','4-6','6-8','8+'])
q['fav']=(q.pred>0)
print('n starters (min_ewm10>=28, proxy available):',len(q))
for fav in [True,False]:
    s=q[q.fav==fav]
    r=s.groupby('sb',observed=True).apply(lambda d:pd.Series({'n':len(d),'P|m|>=15':(d.am>=15).mean(),'min_gap':(d['min']-d.min_ewm10).mean(),'short<0.8':(d['min']<0.8*d.min_ewm10).mean(),'P(pts>=10)':(d.pts>=10).mean(),'P(pts>=15)':(d.pts>=15).mean(),'P(reb>=4)':(d.reb>=4).mean()}),include_groups=False).round(3)
    print('\n', 'FAVORITE side starters' if fav else 'UNDERDOG side starters'); print(r)
# by season stability for favorites with proxy |spread|>=6
s=q[(q.fav)&(q.pa>=6)]
print('\nfav proxy>=6 by season:',s.groupby('season').apply(lambda d:pd.Series({'n':len(d),'min_gap':(d['min']-d.min_ewm10).mean(),'P(pts>=10)':(d.pts>=10).mean()}),include_groups=False).round(3).to_dict('index'))
s2=q[(q.pa<4)]
print('proxy<4 by season:',s2.groupby('season').apply(lambda d:pd.Series({'n':len(d),'min_gap':(d['min']-d.min_ewm10).mean(),'P(pts>=10)':(d.pts>=10).mean()}),include_groups=False).round(3).to_dict('index'))

# ---- Part 3: do floor legs' hits cluster? (same-team pairs, opposing-team pairs, different-game same-date pairs)
import itertools, random
random.seed(7)
p2=p.sort_values(['pid','date']).copy()
p2['ppts']=p2.groupby('pid').pts.transform(lambda s:s.shift(1).expanding(min_periods=10).mean())
L=p2[(p2.ppts>=16)&(p2.min_ewm10>=28)].copy(); L['h']=(L.pts>=10).astype(int)
print('\nPART 3 legs: starters prior-mean pts>=16 and min_ewm10>=28, leg = pts>=10; n legs',len(L),'base rate',round(L.h.mean(),4))
def stats(pairs,name):
    a=np.array([x for x,_ in pairs]);b=np.array([y for _,y in pairs])
    pa,pb,pab=a.mean(),b.mean(),(a*b).mean()
    phi=(pab-pa*pb)/np.sqrt(pa*(1-pa)*pb*(1-pb))
    print(f'{name}: n pairs {len(a)}, P(A)={pa:.3f} P(B)={pb:.3f} P(both)={pab:.4f} product={pa*pb:.4f} ratio={pab/(pa*pb):.4f} phi={phi:.3f}  P(both miss)={((1-a)*(1-b)).mean():.4f} vs prod {((1-pa)*(1-pb)):.4f}')
same,opp=[],[]
for gid,g in L.groupby('gid'):
    for (t1,d1),(t2,d2) in itertools.combinations(list(g.groupby('team')),2):
        for x in d1.h.values:
            for y in d2.h.values: opp.append((x,y))
    for t,d in g.groupby('team'):
        v=d.h.values
        for i,j in itertools.combinations(range(len(v)),2): same.append((v[i],v[j]))
stats(same,'same team, same game'); stats(opp,'opposing teams, same game')
# different-game same-date control
diff=[]
for date,g in L.groupby('date'):
    gids=g.gid.unique()
    if len(gids)<2: continue
    for _ in range(min(len(g),40)):
        r=g.sample(2,random_state=random.randint(0,10**9))
        if r.gid.iloc[0]!=r.gid.iloc[1]: diff.append((r.h.iloc[0],r.h.iloc[1]))
stats(diff,'different games, same date (control)')
# team-win leg with star floor leg, favorites by proxy
q2=q.merge(p2[['gid','pid','ppts']],on=['gid','pid'],how='left')
q2=q2[(q2.ppts>=16)]
for lo,hi_ in [(0,100),(6,100)]:
    s=q2[(q2.fav)&(q2.pa>=lo)&(q2.pa<hi_)]
    a=(s.margin>0).astype(int).values; b=(s.pts>=10).astype(int).values
    pa,pb,pab=a.mean(),b.mean(),(a*b).mean()
    print(f'fav proxy>={lo}: team-win x (pts>=10): n={len(s)} P(win)={pa:.3f} P(10+)={pb:.3f} P(both)={pab:.4f} product={pa*pb:.4f} ratio={pab/(pa*pb):.3f}')

# ---- Part 4: mid-probability legs (over own prior mean pts; ~45-50%): do they cluster? pace/usage links
M=p2[(p2.ppts>=12)&(p2.min_ewm10>=24)].copy(); M['h']=(M.pts>M.ppts).astype(int)
print('\nPART 4 legs: starters prior-mean pts>=12, min_ewm10>=24, leg = pts > own prior mean; n',len(M),'base',round(M.h.mean(),4))
same,opp=[],[]
for gid,g in M.groupby('gid'):
    ts=list(g.groupby('team'))
    if len(ts)==2:
        for x in ts[0][1].h.values:
            for y in ts[1][1].h.values: opp.append((x,y))
    for t,d in ts:
        v=d.h.values
        for i,j in itertools.combinations(range(len(v)),2): same.append((v[i],v[j]))
stats(same,'same team, same game'); stats(opp,'opposing teams, same game')
diff=[]
for date,g in M.groupby('date'):
    for _ in range(min(len(g),40)):
        r=g.sample(2,random_state=random.randint(0,10**9))
        if r.gid.iloc[0]!=r.gid.iloc[1]: diff.append((r.h.iloc[0],r.h.iloc[1]))
stats(diff,'different games, same date (control)')
# same-team pairs by season for stability
for sea in [2023,2024,2025]:
    pr=[]
    for gid,g in M[M.season==sea].groupby('gid'):
        for t,d in g.groupby('team'):
            v=d.h.values
            for i,j in itertools.combinations(range(len(v)),2): pr.append((v[i],v[j]))
    stats(pr,f'  same team season {sea}')
