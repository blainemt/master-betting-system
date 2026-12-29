import os, sys, time, math, itertools
import numpy as np
import pandas as pd

FS = 'research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet'
T0=time.time()
def log(*a): print(f'[{time.time()-T0:6.1f}s]',*a, flush=True)
COLS=['season','sport','date','gid','price_source','market','player_key','line','side','fair','ask','hit']
d=pd.read_parquet(FS, columns=COLS, filters=[('price_source','!=','translated_main_fair')])
for c in ['season','sport','date','gid','market','player_key','side']: d[c]=d[c].astype(str)
d['p']=d['fair'].astype(float); d['a']=d['ask'].astype(float); d['y']=d['hit'].astype(int)
d=d[(d.p>0)&(d.p<1)&(d.a>0)&(d.a<1)&np.isfinite(d.p)&np.isfinite(d.a)].reset_index(drop=True)
log('rows',len(d))

SET_EDGES=[0.0,0.45,0.55,0.65,0.80,1.0]
SET_LABELS=['P_lt45','P_45_55','P_55_65','P_65_80','P_ge80']
def set_band(meanp):
    return pd.cut(meanp, bins=SET_EDGES, labels=SET_LABELS, right=False).astype(str)
LEG_BANDS=[('L20_35',0.20,0.35),('L35_50',0.35,0.50),('L50_65',0.50,0.65),('L65_80',0.65,0.80),('L80_92',0.80,0.92)]
def leg_band(p):
    out=np.full(len(p),'',dtype=object)
    for name,lo,hi in LEG_BANDS:
        out[(p>=lo)&(p<hi)]=name
    return out

def make_meta(df, first_positions, extra=None):
    f=df.iloc[first_positions].reset_index(drop=True)
    m={
        'season':f['season'].to_numpy(), 'sport':f['sport'].to_numpy(),
        'date':f['date'].to_numpy(), 'gid0':f['gid'].to_numpy(),
    }
    if extra:
        for k,v in extra.items(): m[k]=v
    return m

def summary(name, S):
    p=S['p']; a=S['a']; y=S['y']
    if len(p)==0:
        print(name,'EMPTY'); return
    prodp=p.prod(axis=1); proda=a.prod(axis=1); allhit=y.prod(axis=1)
    lift=allhit.mean()/prodp.mean() if prodp.mean()>0 else np.nan
    pairs=[]
    for i,j in [(0,1),(0,2),(1,2)]:
        both=(y[:,i]*y[:,j]).mean(); pred=(p[:,i]*p[:,j]).mean(); pairs.append(both/pred if pred>0 else np.nan)
    print(f'{name}: n={len(p)} seasons={dict(pd.Series(S["season"]).value_counts().sort_index().items())} '
          f'mean_fair={p.mean():.3f} mean_ask={a.mean():.3f} ask/fair={proda.mean()/prodp.mean():.3f} '
          f'allhit={allhit.mean():.3f} indep={prodp.mean():.3f} lift={lift:.3f} pair_lifts={[round(float(x),3) for x in pairs]} '
          f'exact2={((y.sum(axis=1)==2)).mean():.3f}')
    if 'side_pattern' in S:
        df=pd.DataFrame({'sp':S['side_pattern'],'prod':prodp,'allhit':allhit,'y2':(y.sum(axis=1)==2)})
        g=df.groupby('sp').agg(n=('prod','size'),indep=('prod','mean'),allhit=('allhit','mean'),exact2=('y2','mean'))
        g['lift']=g.allhit/g.indep
        print(g.sort_values('lift').to_string(float_format=lambda x:f'{x:.3f}'))
    if 'price_band' in S:
        df=pd.DataFrame({'b':S['price_band'],'prod':prodp,'allhit':allhit,'y2':(y.sum(axis=1)==2)})
        g=df.groupby('b').agg(n=('prod','size'),indep=('prod','mean'),allhit=('allhit','mean'),exact2=('y2','mean'))
        g['lift']=g.allhit/g.indep
        print('  by band:', {k:(int(v['n']),round(float(v['lift']),3)) for k,v in g.iterrows()})

# ---- 1 NCAAB same-game cross-market ----
nc=d[d.sport=='NCAAB'].copy()
def mk_market(m):
    t=nc[nc.market==m][['season','date','gid','side','p','a','y','player_key','line']].copy()
    return t.rename(columns={c:f'{c}_{m}' if c not in ('season','date','gid') else c for c in t.columns})
ml=mk_market('moneyline'); sp=mk_market('spread'); tot=mk_market('total')
t=ml.merge(sp,on=['season','date','gid']).merge(tot,on=['season','date','gid'])
N=len(t)
p=np.stack([t.p_moneyline,t.p_spread,t.p_total],1).astype(float)
a=np.stack([t.a_moneyline,t.a_spread,t.a_total],1).astype(float)
y=np.stack([t.y_moneyline,t.y_spread,t.y_total],1).astype(int)
yp=(t.side_moneyline.str[0]+t.side_spread.str[0]+t.side_total.str[0]).to_numpy()
S={'p':p,'a':a,'y':y,'season':t.season.to_numpy(),'sport':'NCAAB','date':t.date.to_numpy(),'gid0':t.gid.to_numpy(),
   'family':'ng_same_game_markets','side_pattern':yp,'price_band':set_band(p.mean(1)).to_numpy()}
summary('NCAAB same_game_markets',S)

# ---- 2 NBA same-player cross-market ----
nba=d[d.sport=='NBA'].copy()
prio={'pts':0,'reb':1,'ast':2,'tpm':3}
nba['pr']=nba.market.map(prio)
# verify one row per player-game-market-side
print('NBA dup player market side', int((nba.groupby(['season','date','gid','player_key','market','side']).size()>1).sum()))
pg=nba[['season','date','gid','player_key','market','pr']].drop_duplicates()
pg=pg.sort_values(['season','date','gid','player_key','pr','market'])
pg['rk']=pg.groupby(['season','date','gid','player_key'], observed=True).cumcount()+1
sel=pg[pg.rk<=3]
m=nba.merge(sel[['season','date','gid','player_key','market','rk']], on=['season','date','gid','player_key','market'], how='inner')
parts=[]
for r in [1,2,3]:
    q=m[m.rk==r][['season','date','gid','player_key','side','p','a','y','market']].rename(columns={c:f'{c}_{r}' for c in ['side','p','a','y','market']})
    parts.append(q)
q=parts[0].merge(parts[1],on=['season','date','gid','player_key']).merge(parts[2],on=['season','date','gid','player_key'])
p=np.stack([q.p_1,q.p_2,q.p_3],1).astype(float); a=np.stack([q.a_1,q.a_2,q.a_3],1).astype(float); y=np.stack([q.y_1,q.y_2,q.y_3],1).astype(int)
yp=(q.side_1.str[0]+q.side_2.str[0]+q.side_3.str[0]).to_numpy()
combo=(q.market_1+'+'+q.market_2+'+'+q.market_3).to_numpy()
S2={'p':p,'a':a,'y':y,'season':q.season.to_numpy(),'sport':'NBA','date':q.date.to_numpy(),'gid0':q.gid.to_numpy(),
    'family':'nba_same_player_multi','side_pattern':yp,'price_band':set_band(p.mean(1)).to_numpy(),'market_combo':combo}
summary('NBA same_player_multi',S2)
print('NBA market combos', pd.Series(combo).value_counts().to_dict())

# ---- 3 same-game diff players ----
def diff_sets(df, sp):
    # df is sport-specific base; each row a side-leg; group by date/gid/market/side
    keys=['season','date','gid','market','side']
    # verify uniqueness per player-market-side-game; if duplicates drop by sorted p/player
    # sort by p then player_key so chunks are price-homogeneous
    x=df.sort_values(keys+['p','player_key','line']).copy()
    x['pos']=x.groupby(keys, observed=True).cumcount()
    x['chunk']=x['pos']//3
    x['cpos']=x['pos']%3
    x['csize']=x.groupby(keys+['chunk'], observed=True)['p'].transform('size')
    x=x[x.csize==3].copy()
    x['set_id']=x.groupby(keys+['chunk'], observed=True).ngroup()
    x=x.sort_values(['set_id','cpos'])
    n=len(x)//3
    p=x['p'].to_numpy().reshape(n,3); a=x['a'].to_numpy().reshape(n,3); y=x['y'].to_numpy().reshape(n,3).astype(int)
    f=x.iloc[0::3].reset_index(drop=True)
    return {'p':p,'a':a,'y':y,'season':f.season.to_numpy(),'sport':sp,'date':f.date.to_numpy(),'gid0':f.gid.to_numpy(),
            'family':f'{sp.lower()}_same_game_diff_players','side_pattern':(f.side.str[0]*3).to_numpy(),
            'price_band':set_band(p.mean(1)).to_numpy(),'market':f.market.to_numpy()}

for sp in ['NBA','NFL','NHL']:
    Sx=diff_sets(d[d.sport==sp].copy(), sp)
    summary(f'{sp} same_game_diff_players',Sx)

# ---- 4 cross-game same-date ----
def cross_sets(df, sp):
    x=df.copy()
    x['legb']=leg_band(x.p.to_numpy())
    x=x[x.legb!='']
    keys=['season','date','market','side','legb']
    # one leg per game per group: sort by p/player_key
    x=x.sort_values(keys+['gid','p','player_key','line'])
    x=x.drop_duplicates(keys+['gid'], keep='first').copy()
    x=x.sort_values(keys+['gid'])
    x['pos']=x.groupby(keys, observed=True).cumcount()
    x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
    x['csize']=x.groupby(keys+['chunk'], observed=True)['p'].transform('size')
    x=x[x.csize==3].copy()
    x['set_id']=x.groupby(keys+['chunk'], observed=True).ngroup()
    x=x.sort_values(['set_id','cpos'])
    n=len(x)//3
    p=x['p'].to_numpy().reshape(n,3); a=x['a'].to_numpy().reshape(n,3); y=x['y'].to_numpy().reshape(n,3).astype(int)
    f=x.iloc[0::3].reset_index(drop=True)
    return {'p':p,'a':a,'y':y,'season':f.season.to_numpy(),'sport':sp,'date':f.date.to_numpy(),'gid0':f.gid.to_numpy(),
            'family':f'{sp.lower()}_cross_game','side_pattern':(f.side.str[0]*3).to_numpy(),
            'price_band':set_band(p.mean(1)).to_numpy(),'market':f.market.to_numpy(),'leg_band':f.legb.to_numpy()}

for sp in ['NBA','NFL','NCAAB']:
    Sx=cross_sets(d[d.sport==sp].copy(), sp)
    summary(f'{sp} cross_game',Sx)
