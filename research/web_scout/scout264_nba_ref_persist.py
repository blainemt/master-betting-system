# scout264: NBA referee tendencies, persistence season to season (2023 -> 2024 -> 2025 seasons in data/nba_factors).
# Per official: mean game FTA (both teams) and total points, each net of a team-season baseline (home+away team avg FTA for/against).
# Does an official's prior-season net FTA / points predict the next season's? read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
o=pd.read_pickle('data/nba_factors/officials.pkl')
t=pd.read_pickle('data/nba_factors/team_games.pkl')
t=t[t.season.isin([2023,2024,2025])]
g=t[t.home==1][['gid','season','team','opp','fta','o_fta','pts','opp_pts','pf','poss','o_poss']].copy()
g['gfta']=g.fta+g.o_fta; g['gpts']=g.pts+g.opp_pts
# team-season expected game FTA: avg of (team FTA for + FTA against) from all its games
tf=t.groupby(['season','team']).apply(lambda x:(x.fta+x.o_fta).mean(),include_groups=False).rename('tfta')
tp=t.groupby(['season','team']).apply(lambda x:(x.pts+x.opp_pts).mean(),include_groups=False).rename('tpts')
g=g.join(tf,on=['season','team']).join(tf.rename('ofta'),on=['season','opp']).join(tp,on=['season','team']).join(tp.rename('opts'),on=['season','opp'])
g['nfta']=g.gfta-(g.tfta+g.ofta)/2; g['npts']=g.gpts-(g.tpts+g.opts)/2
o['gid']=o.gid.astype(str); g['gid']=g.gid.astype(str)
m=g.merge(o,on='gid'); m=m.explode('officials')
P('games with officials:',m.gid.nunique(),'by season',m.drop_duplicates('gid').season.value_counts().sort_index().to_dict())
s=m.groupby(['officials','season']).agg(n=('gid','size'),nfta=('nfta','mean'),npts=('npts','mean')).reset_index()
s=s[s.n>=25]
for a,b in ((2023,2024),(2024,2025)):
    x=s[s.season==a].merge(s[s.season==b],on='officials',suffixes=('_a','_b'))
    if len(x)<15: P(f'{a}->{b}: n={len(x)} (too few)'); continue
    P(f'{a}->{b}: officials with 25+ games both seasons n={len(x)} | net FTA corr {np.corrcoef(x.nfta_a,x.nfta_b)[0,1]:+.2f} slope {np.polyfit(x.nfta_a,x.nfta_b,1)[0]:+.2f} (sd across officials {x.nfta_a.std():.2f}) | net pts corr {np.corrcoef(x.npts_a,x.npts_b)[0,1]:+.2f} slope {np.polyfit(x.npts_a,x.npts_b,1)[0]:+.2f} (sd {x.npts_a.std():.2f})')
# crew-level out-of-sample: crew score = mean prior-season net FTA of the 3 officials; does it predict game net FTA / net pts next season?
prior=s.set_index(['officials','season'])
for b in (2024,2025):
    mm=m[m.season==b].copy(); mm['pf']=[prior.nfta.get((r,b-1),np.nan) for r in mm.officials]; mm['pp']=[prior.npts.get((r,b-1),np.nan) for r in mm.officials]
    c=mm.groupby('gid').agg(cf=('pf','mean'),cp=('pp','mean'),k=('pf','count'),nfta=('nfta','first'),npts=('npts','first')).dropna()
    c=c[c.k>=2]
    q=pd.qcut(c.cf,3,labels=['low-FTA crew','mid','high-FTA crew'])
    P(f'season {b} games scored by prior-season crew FTA (>=2 rated officials) n={len(c)}: slope game net FTA on crew score {np.polyfit(c.cf,c.nfta,1)[0]:+.2f}; game net pts on crew FTA score {np.polyfit(c.cf,c.npts,1)[0]:+.2f}')
    for lbl,y in c.groupby(q,observed=True): P(f'    {lbl:14s} n={len(y):4d} net FTA {y.nfta.mean():+5.2f} (se {y.nfta.std()/np.sqrt(len(y)):.2f}) net pts {y.npts.mean():+5.2f} (se {y.npts.std()/np.sqrt(len(y)):.2f})')
open('research/web_scout/scout264_nba_ref_persist.out.txt','w').write('\n'.join(out)+'\n')
