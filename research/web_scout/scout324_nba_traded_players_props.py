# scout324: first on-disk test of #66 (in-season traded players' props underpriced in first ~10 games on the new team).
# Team change = player's team differs from his previous prop row's team within the same NBA season (Jul-Jun). read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
a=pd.concat([pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','pid','player','date','team','y','market_p','line','starter','nb']].dropna(subset=['y','market_p']).assign(mkt=m) for m in ['points','rebounds','assists','threes']])
a['date']=pd.to_datetime(a.date); a['season']=a.date.dt.year-(a.date.dt.month<7)
a['r']=a.y-a.market_p
# per player-season game sequence (one row per player-game)
pg=a.drop_duplicates(['pid','gid'])[['pid','gid','date','team','season','player']].sort_values(['pid','date'])
pg['prev_team']=pg.groupby(['pid','season']).team.shift()
pg['chg']=pg.prev_team.notna()&(pg.team!=pg.prev_team)
pg['stint']=pg.groupby(['pid','season']).chg.cumsum()
pg['k_on_team']=pg.groupby(['pid','season','stint']).cumcount()+1
pg['traded']=pg.groupby(['pid','season']).stint.transform('max')>0
a=a.merge(pg[['pid','gid','stint','k_on_team']],on=['pid','gid'])
moves=pg[pg.chg]
P('in-season team changes:',len(moves),'by season',moves.groupby('season').size().to_dict())
P('examples:',[f"{p} {d.date()} {o}->{t}" for p,d,o,t in moves[['player','date','prev_team','team']].head(10).itertuples(index=False)])
def rep(x,lbl):
    if len(x)<80: P(f'    {lbl:40s} n={len(x)} (too few)'); return
    gg=x.groupby('gid').r.sum(); se=np.sqrt((gg**2).sum())/len(x)
    nbx=x.dropna(subset=['nb']); nbr=(nbx.y-nbx.nb).mean() if len(nbx) else float('nan')
    P(f'    {lbl:40s} n={len(x):6d} players={x.pid.nunique():4d} over hit-novig {x.r.mean():+.4f} (se {se:.4f}) | hit-nb {nbr:+.4f} | line {x.line.mean():5.2f}')
post=a[a.stint>=1]
P('== over-side hit minus no-vig p, all markets')
rep(a[a.stint==0],'all other rows (baseline)')
rep(post[post.k_on_team<=5],'new team games 1-5')
rep(post[(post.k_on_team>5)&(post.k_on_team<=10)],'new team games 6-10')
rep(post[post.k_on_team>10],'new team games 11+')
pre=a.merge(pg[pg.traded][['pid','season']].drop_duplicates(),on=['pid','season'])
rep(pre[pre.stint==0],'traded players, before the move')
P('== by market, new team games 1-10 vs baseline')
for m in ['points','rebounds','assists','threes']:
    rep(post[(post.k_on_team<=10)&(post.mkt==m)],f'{m} new-team 1-10'); rep(a[(a.stint==0)&(a.mkt==m)],f'{m} baseline')
P('== by season, new team games 1-10')
for s in sorted(a.season.unique()): rep(post[(post.k_on_team<=10)&(post.season==s)],f'season {s}')
P('== starters vs bench on new team 1-10')
rep(post[(post.k_on_team<=10)&(post.starter==1)],'starter'); rep(post[(post.k_on_team<=10)&(post.starter==0)],'bench')
open('research/web_scout/scout324_nba_traded_players_props.out.txt','w').write('\n'.join(out)+'\n')
