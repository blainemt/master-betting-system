# scout362: NBA whistle by month vs #314 January over penalty. Read-only, exploratory.
import math, numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
f=pd.read_pickle('data/nba_factors/player_features.pkl')
f=f[f['dnp']!=1] if 'dnp' in f else f
f['date']=pd.to_datetime(f['date']); f['mon']=f['date'].dt.month
tg=f.groupby(['gid','team']).agg(fta=('fta','sum'),pf=('pf','sum'),pts=('pts','sum'),fga=('fga','sum'),mon=('mon','first'),season=('season','first'),date=('date','first')).reset_index()
tg=tg[tg['fga']>50]
order=[10,11,12,1,2,3,4]
P('team-game means FTA / PF / PTS by month (n team-games)')
for s,g in tg.groupby('season'):
    P(f'season {s}: '+' | '.join(f'{m}: {g[g.mon==m].fta.mean():.1f}/{g[g.mon==m].pf.mean():.1f}/{g[g.mon==m].pts.mean():.1f} (n{(g.mon==m).sum()})' for m in order if (g.mon==m).sum()>=40))
x=tg[tg.date<'2026-07-01']
for lab,ms in [('Oct-Dec',[10,11,12]),('Jan',[1]),('Feb-Apr',[2,3,4])]:
    h=x[x.mon.isin(ms)]
    P(f'2023-26 pooled {lab}: n {len(h)} FTA {h.fta.mean():.2f} (se {h.fta.std()/math.sqrt(len(h)):.2f}) PF {h.pf.mean():.2f} PTS {h.pts.mean():.2f} (se {h.pts.std()/math.sqrt(len(h)):.2f})')
# props: points over penalty by player FT reliance (FTA per FGA, previous season, >=500 min)
pl=f.groupby(['pid','season']).agg(fta=('fta','sum'),fga=('fga','sum'),mn=('min','sum')).reset_index()
pl=pl[pl.mn>=500]; pl['ftr']=pl.fta/pl.fga.clip(lower=1); pl['season']=pl['season']+1
pr=pd.read_pickle('data/projection_cache/nba_points_scored.pkl')
pr['date']=pd.to_datetime(pr['date']); pr['mon']=pr['date'].dt.month
pr['season']=np.where(pr['mon']>=9,pr['date'].dt.year,pr['date'].dt.year-1)
P('props season values',sorted(pr.season.unique()),'features season values',sorted(f.season.unique()))
m=pr.merge(pl[['pid','season','ftr']],on=['pid','season'],how='inner')
m=m[m.get('modal',True)==True] if 'modal' in m else m
q=m['ftr'].quantile([1/3,2/3]).values
m['grp']=np.where(m.ftr>=q[1],'highFTr',np.where(m.ftr<q[0],'lowFTr','mid'))
m['d']=m['y']-m['market_p']
P(f'points props joined {len(m)}; FTr tercile cuts {q[0]:.3f} {q[1]:.3f}')
for g in ['highFTr','mid','lowFTr']:
    row=[]
    for lab,ms in [('Oct-Dec',[10,11,12]),('Jan',[1]),('Feb-Apr',[2,3,4])]:
        h=m[(m.grp==g)&m.mon.isin(ms)]
        gs=h.groupby('gid')['d'].sum(); se=math.sqrt(len(gs)*gs.var(ddof=0))/len(h) if len(h) else float('nan')
        row.append(f'{lab} {h.d.mean():+.3f} (se {se:.3f}, n {len(h)})')
    P(f'{g}: over y - market_p: '+' | '.join(row))
open('research/web_scout/scout362_nba_whistle_month.out.txt','w').write('\n'.join(out)+'\n')
