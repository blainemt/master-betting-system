# scout359: NFL late-season (weeks 15-18) bad teams vs the closing spread (nflverse games in data/raw/nfl_games.csv). Read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_csv('data/raw/nfl_games.csv'); g=g[(g.game_type=='REG')].copy()
g=g.sort_values(['season','week'])
rows=[]
rec={}
for _,r in g.iterrows():
    for side in ('home','away'):
        t=r[side+'_team']; w,l,n=rec.get((r.season,t),(0,0,0))
        rows.append(dict(game_id=r.game_id,side=side,team=t,wpct=(w+0.5*(n-w-l))/n if n else np.nan,n=n))
    if pd.notna(r.result):
        for side,sg in (('home',1),('away',-1)):
            t=r[side+'_team']; w,l,n=rec.get((r.season,t),(0,0,0)); m=sg*r.result
            rec[(r.season,t)]=(w+(m>0),l+(m<0),n+1)
pre=pd.DataFrame(rows)
h=pre[pre.side=='home'].set_index('game_id'); a=pre[pre.side=='away'].set_index('game_id')
g=g.set_index('game_id'); g['hw']=h.wpct; g['aw']=a.wpct; g['hn']=h.n; g['an']=a.n
g=g[g.result.notna()&g.spread_line.notna()]
g['res']=g.result-g.spread_line  # >0 home beat the close
g['tres']=g.total-g.total_line
late=g.week>=15
P('REG games with result + close spread:',len(g),'seasons',g.season.min(),'-',g.season.max())
def bad_rows(q,thr=0.30,lab=''):
    hb=q[(q.hw<=thr)&(q.aw>thr)&(q.hn>=10)]; ab=q[(q.aw<=thr)&(q.hw>thr)&(q.an>=10)]
    r=np.r_[hb.res.values,-ab.res.values]; t=np.r_[hb.tres.values,ab.tres.values]
    if len(r)<30: return
    cov=np.mean(r[r!=0]>0)
    P(f"  {lab:34s} n {len(r):4d} bad-team ATS resid {r.mean():+.2f} (se {r.std(ddof=1)/np.sqrt(len(r)):.2f}) cover {cov:.3f} | total resid {t.mean():+.2f} (se {t.std(ddof=1)/np.sqrt(len(t)):.2f})")
for lo,hi,lab in ((2006,2025,'2006-25'),(2006,2015,'2006-15'),(2016,2025,'2016-25'),(2021,2025,'2021-25')):
    q=g[(g.season>=lo)&(g.season<=hi)]
    P(lab)
    bad_rows(q[late],0.30,'weeks 15+, bad team (wpct<=.30)')
    bad_rows(q[late],0.20,'weeks 15+, very bad (wpct<=.20)')
    bad_rows(q[(~late)&(q.week>=11)],0.30,'weeks 11-14, bad team (control)')
    bad_rows(q[late&(q.week==18)|late&(q.week==17)&(q.season<=2020)],0.30,'final week, bad team')
P('Holdout so far (2026 weeks 15+):'); bad_rows(g[(g.season==2026)&late],0.30,'2026 weeks 15+')
open('research/web_scout/scout359_nfl_late_bad_teams.out.txt','w').write('\n'.join(out)+'\n')
P('Baselines (total resid = points - close total):')
for lo,hi,lab in ((2006,2025,'2006-25'),(2016,2025,'2016-25')):
    q=g[(g.season>=lo)&(g.season<=hi)]; L=q[q.week>=15]
    nb=L[~(((L.hw<=0.30)&(L.hn>=10))|((L.aw<=0.30)&(L.an>=10)))]
    bb=L[((L.hw<=0.30)&(L.hn>=10))&((L.aw<=0.30)&(L.an>=10))]
    for nm,x in (('all weeks 15+',L),('weeks 15+, no bad team',nb),('weeks 15+, both bad',bb),('weeks 1-14',q[q.week<15])):
        if len(x)>=20: P(f"  {lab} {nm:26s} n {len(x):4d} total resid {x.tres.mean():+.2f} (se {x.tres.std(ddof=1)/np.sqrt(len(x)):.2f}) under {np.mean(x.tres[x.tres!=0]<0):.3f}")
    bt=L[(((L.hw<=0.30)&(L.hn>=10))|((L.aw<=0.30)&(L.an>=10)))]
    for nm,x in (('bad-team games, outdoor wind>=15',bt[(bt.roof=='outdoors')&(bt.wind>=15)]),('bad-team games, dome/closed',bt[bt.roof.isin(['dome','closed'])]),('bad-team games, outdoors',bt[bt.roof=='outdoors'])):
        if len(x)>=20: P(f"  {lab} {nm:34s} n {len(x):4d} total resid {x.tres.mean():+.2f} (se {x.tres.std(ddof=1)/np.sqrt(len(x)):.2f})")
open('research/web_scout/scout359_nfl_late_bad_teams.out.txt','w').write('\n'.join(out)+'\n')
