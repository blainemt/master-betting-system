# scout366: first on-disk test of TESTABLE_IDEAS #5 NFL-QB-CHANGE (props after a starting-QB change). Read-only, exploratory.
import math, numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_csv('data/raw/nfl_games.csv',low_memory=False)
g=g[(g.season>=2022)&g.home_qb_id.notna()&g.away_qb_id.notna()].copy()
g['gameday']=pd.to_datetime(g.gameday)
tg=pd.concat([g.assign(team=g.home_team,qb=g.home_qb_id,qbn=g.home_qb_name,home=True,spread=g.spread_line),
              g.assign(team=g.away_team,qb=g.away_qb_id,qbn=g.away_qb_name,home=False,spread=-g.spread_line)])[['game_id','season','week','gameday','team','qb','qbn','home','spread','game_type']]
tg=tg.sort_values(['team','gameday'])
tg['prev_qb']=tg.groupby(['team','season']).qb.shift(1)
tg['qb_change']=(tg.prev_qb.notna())&(tg.qb!=tg.prev_qb)
# starts by this QB for this team so far this season (0 = first start)
tg['qb_starts_before']=tg.groupby(['team','season','qb']).cumcount()
P('team-games 2022+',len(tg),'QB changes vs previous game',int(tg.qb_change.sum()))
for mk in ['receptions','receiving_yards','rushing_yards']:
    pr=pd.read_pickle(f'data/projection_cache/nfl_{mk}_scored.pkl')
    if 'modal' in pr: pr=pr[pr.modal==True]
    pr['home']=pr['home'].astype(bool)
    m=pr.merge(tg[['game_id','home','qb_change','qb_starts_before','team']].rename(columns={'game_id':'gid','team':'tm'}),on=['gid','home'],how='inner')
    m['d']=m.y-m.market_p
    P(f'\n== {mk}: modal props joined {len(m)} (of {len(pr)}) games {m.gid.nunique()} dates {m.date.min()}..{m.date.max()}')
    def show(lab,h):
        if len(h)<30: return
        gs=h.groupby('gid')['d'].sum(); se=math.sqrt(len(gs)*gs.var(ddof=0))/len(h)
        P(f'{lab:44s} n={len(h):5d} games={h.gid.nunique():4d} over hit {h.y.mean():.3f} mkt {h.market_p.mean():.3f} y-mkt {h.d.mean():+.4f} (cl se {se:.4f})')
    show('same QB as last game',m[~m.qb_change]); show('QB changed vs last game',m[m.qb_change])
    show(' changed, QB first start of season',m[m.qb_change&(m.qb_starts_before==0)])
    show(' changed, QB returning starter',m[m.qb_change&(m.qb_starts_before>0)])
    if 'target_share' in m and mk!='rushing_yards':
        # prior-volume proxy: player's line rank within team-game (top-2 lines = primary targets)
        m['rk']=m.groupby(['gid','tm']).line.rank(ascending=False,method='first')
        show(' changed, top-2 line on team (primary)',m[m.qb_change&(m.rk<=2)]); show(' same QB, top-2 line',m[~m.qb_change&(m.rk<=2)])
        show(' changed, other pass-catchers',m[m.qb_change&(m.rk>2)]); show(' same QB, other pass-catchers',m[~m.qb_change&(m.rk>2)])
    m['ss']=pd.to_datetime(m.date).dt.year.where(pd.to_datetime(m.date).dt.month>=8, pd.to_datetime(m.date).dt.year-1)
    for s,h in m.groupby('ss'):
        a=h[h.qb_change]; b=h[~h.qb_change]
        if len(a)>=30: P(f'  season {s}: changed {a.d.mean():+.4f} (n{len(a)}) vs same {b.d.mean():+.4f} (n{len(b)})')
open('research/web_scout/scout366_nfl_qb_change_props.out.txt','w').write('\n'.join(out)+'\n')
