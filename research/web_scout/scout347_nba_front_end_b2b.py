"""scout-2026-12-11-347: NBA front end of a back-to-back (team plays again tomorrow). Do coaches trim starters' minutes the night before,
and do props price it? Read-only, exploratory. player_features.pkl + projection_cache NBA scored props (modal)."""
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
f=pd.read_pickle('data/nba_factors/player_features.pkl')
f['dt']=pd.to_datetime(f.date)
tg=f[['team','gid','dt']].drop_duplicates(['team','gid']).sort_values(['team','dt'])
tg['next_gap']=(tg.groupby('team').dt.shift(-1)-tg.dt).dt.days
f=f.merge(tg[['team','gid','next_gap']],on=['team','gid'],how='left')
f['grp']=np.select([(f.b2b==1)&(f.next_gap==1),(f.b2b==1),(f.next_gap==1)],['middle','second_night','front_end'],'normal')
g=f[(f.dnp==0)&(f.min_ewm10>=24)&f.season.isin([2023,2024,2025])].copy()
g['dmin']=g['min']-g.min_ewm10
P('A. starters (min_ewm10>=24), minutes vs EWM10; by star flag')
for k in ['normal','front_end','second_night','middle']:
    q=g[g.grp==k]; st=q[q.star==1] if 'star' in q else q.iloc[0:0]
    P(f"  {k:12s} n {len(q):6d} dmin {q.dmin.mean():+.2f} | star n {len(st)} dmin {st.dmin.mean():+.2f} | margin abs {q.margin.abs().mean():.1f}")
P('A2. DNP rate (rest) among players with min_ewm10>=24')
a=f[(f.min_ewm10>=24)&f.season.isin([2023,2024,2025])]
for k in ['normal','front_end','second_night']:
    q=a[a.grp==k]; P(f"  {k:12s} n {len(q)} dnp {q.dnp.mean():.3f}")
key=f[['gid','pid','grp','min_ewm10']].copy(); key['gid']=key.gid.astype(str); key['pid']=key.pid.astype(str)
P('B. props over y - no-vig p (event-clustered se), all players with a prop; and starters (EWM>=24)')
xs=[]
for m in ['points','rebounds','assists','threes']:
    x=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl'); x=x[x.modal].copy(); x['mkt']=m; x['gid']=x.gid.astype(str); x['pid']=x.pid.astype(str); xs.append(x)
x=pd.concat(xs).merge(key,on=['gid','pid'],how='inner'); x['rm']=x.y-x.market_p
def row(q,lab):
    gg=q.groupby('event_id').rm.sum(); se=float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
    P(f"  {lab:28s} n {len(q):6d} y-mkt {q.rm.mean():+.4f} (se {se:.4f}) mu-act {(q.mu-q.actual).mean():+.2f}")
for k in ['normal','front_end','second_night','middle']:
    row(x[x.grp==k],k)
for k in ['normal','front_end']:
    row(x[(x.grp==k)&(x.min_ewm10>=30)],k+' EWM>=30')
x['season']=np.where(pd.to_datetime(x.date).dt.month>=9,pd.to_datetime(x.date).dt.year,pd.to_datetime(x.date).dt.year-1)
for s in sorted(x.season.unique()):
    q=x[x.season==s]; a1=q[q.grp=='front_end'].rm.mean(); a0=q[q.grp=='normal'].rm.mean()
    P(f"  season {s}: front {a1:+.4f} normal {a0:+.4f} diff {a1-a0:+.4f}")
for m in ['points','rebounds','assists','threes']:
    q=x[x.mkt==m]; P(f"  {m}: front {q[q.grp=='front_end'].rm.mean():+.4f} normal {q[q.grp=='normal'].rm.mean():+.4f}")
open('research/web_scout/scout347_nba_front_end_b2b.out.txt','w').write('\n'.join(out)+'\n')
