import os,time,itertools
import numpy as np, pandas as pd
T0=time.time()
def log(*a): print(f'[{time.time()-T0:6.1f}s]',*a,flush=True)
P='research/freebuff_runs/xres042_work/inputs/panel_entries.parquet'
cols=['ticker','side','gid','slate_et','sport','series','market_type','line','model_p','horizon_min','ask','bid','mid','hit','minutes_to_tip','ts_entry']
df=pd.read_parquet(P,columns=cols)
h=df[df.horizon_min==60].copy()
# paired tickers only
cnt=h.groupby('ticker').size()
paired=cnt[cnt==2].index
h=h[h.ticker.isin(paired)].copy()
for c in ['ticker','side','gid','slate_et','sport','series','market_type']: h[c]=h[c].astype(str)
h['p']=h['mid'].astype(float); h['a']=h['ask'].astype(float); h['y']=h['hit'].astype(int)
h=h[(h.p>0)&(h.p<1)&(h.a>0)&(h.a<1)&np.isfinite(h.p)&np.isfinite(h.a)].reset_index(drop=True)
log('paired rows',len(h),'contracts',h.ticker.nunique())
# ensure each ticker has yes/no and hit complement
chk=h.groupby('ticker').agg(ns=('side','nunique'),nh=('hit','sum'))
print('ticker side/hit checks', chk.ns.value_counts().to_dict(), chk.nh.value_counts().to_dict())

SET_EDGES=[0.0,0.45,0.55,0.65,0.80,1.0]; SET_LABELS=['P_lt45','P_45_55','P_55_65','P_65_80','P_ge80']
def set_band(meanp): return pd.cut(meanp,bins=SET_EDGES,labels=SET_LABELS,right=False).astype(str)
LEG_BANDS=[('L20_35',0.20,0.35),('L35_50',0.35,0.50),('L50_65',0.50,0.65),('L65_80',0.65,0.80),('L80_92',0.80,0.92)]
def leg_band(p):
    out=np.full(len(p),'',dtype=object)
    for name,lo,hi in LEG_BANDS: out[(p>=lo)&(p<hi)]=name
    return out
def summary(name,S):
    p=S['p']; a=S['a']; y=S['y']
    if len(p)==0: print(name,'EMPTY'); return
    prodp=p.prod(1); proda=a.prod(1); allhit=y.prod(1)
    lift=allhit.mean()/prodp.mean() if prodp.mean()>0 else np.nan
    pairs=[]
    for i,j in [(0,1),(0,2),(1,2)]:
        b=(y[:,i]*y[:,j]).mean(); pr=(p[:,i]*p[:,j]).mean(); pairs.append(b/pr if pr>0 else np.nan)
    print(f'{name}: n={len(p)} dates={len(set(S["date"]))} games={len(set(S["gid0"]))} mean_mid={p.mean():.3f} mean_ask={a.mean():.3f} ask/mid={proda.mean()/prodp.mean():.3f} allhit={allhit.mean():.3f} indep={prodp.mean():.3f} lift={lift:.3f} pair_lifts={[round(float(x),3) for x in pairs]} exact2={((y.sum(1)==2)).mean():.3f}')
    if 'side_pattern' in S:
        d=pd.DataFrame({'sp':S['side_pattern'],'prod':prodp,'allhit':allhit,'y2':(y.sum(1)==2)})
        g=d.groupby('sp').agg(n=('prod','size'),indep=('prod','mean'),allhit=('allhit','mean'),exact2=('y2','mean')); g['lift']=g.allhit/g.indep
        if len(g)<=12: print(g.sort_values('lift').to_string(float_format=lambda x:f'{x:.3f}'))
        else: print(' patterns',len(g))
    if 'price_band' in S:
        d=pd.DataFrame({'b':S['price_band'],'prod':prodp,'allhit':allhit})
        g=d.groupby('b').agg(n=('prod','size'),indep=('prod','mean'),allhit=('allhit','mean')); g['lift']=g.allhit/g.indep
        print('  by band:',{k:(int(v['n']),round(float(v['lift']),3)) for k,v in g.iterrows()})

# F3 NBA same-player multi-market
nba=h[h.sport=='NBA'].copy()
nba['ptok']=nba.ticker.str.split('-').str[-2]
# contract-level table (ticker-level) one row per ticker with both sides; choose ticker per player-game-series with mid closest 0.5
# Need yes/no rows merged; build contract table with yes and no rows side by side
def contract_pair_table(dfx):
    # dfx has exactly yes/no per ticker
    y=dfx[dfx.side=='yes'].set_index('ticker')
    n=dfx[dfx.side=='no'].set_index('ticker')
    common=y.index.intersection(n.index)
    c=pd.DataFrame(index=common)
    for col in ['gid','slate_et','sport','series','market_type','line','ptok','p','a','y','bid','ask','mid']:
        if col in y.columns:
            c[col+'_yes']=y.loc[common,col]
            c[col+'_no']=n.loc[common,col]
    c=c.reset_index()
    return c
# for NBA, use ticker-level ticker rows with side; easier select tickers per band then merge sides
# Choose main ticker per (slate_et,gid,series,ptok): mid of yes row closest to 0.5
ny=nba[nba.side=='yes'][['ticker','gid','slate_et','sport','series','line','ptok','p','a','y','mid']].copy()
ny['dist']=np.abs(ny.p-0.5)
ny=ny.sort_values(['slate_et','gid','series','ptok','dist','ticker'])
main=ny.drop_duplicates(['slate_et','gid','series','ptok'],keep='first')
# select top3 series by priority per player-game; series mapping KXNBAPTS etc
prio={'KXNBAPTS':0,'KXNBAREB':1,'KXNBAAST':2,'KXNBA3PT':3}
main['pr']=main.series.map(prio)
main['rk']=main.sort_values(['slate_et','gid','ptok','pr']).groupby(['slate_et','gid','ptok']).cumcount()+1
sel=main[main.rk<=3]
# merge with both side rows
m=nba.merge(sel[['ticker','rk']],on='ticker',how='inner')
# each ticker has 2 rows; pivot sides per rk
parts=[]
for r in [1,2,3]:
    q=m[m.rk==r][['slate_et','gid','series','ptok','side','p','a','y']].rename(columns={c:f'{c}_{r}' for c in ['series','side','p','a','y']})
    parts.append(q)
q=parts[0].merge(parts[1],on=['slate_et','gid','ptok']).merge(parts[2],on=['slate_et','gid','ptok'])
p=np.stack([q.p_1,q.p_2,q.p_3],1).astype(float); a=np.stack([q.a_1,q.a_2,q.a_3],1).astype(float); y=np.stack([q.y_1,q.y_2,q.y_3],1).astype(int)
yp=(q.side_1.str[0]+q.side_2.str[0]+q.side_3.str[0]).to_numpy()
S={'p':p,'a':a,'y':y,'season':'2026-27-F3','sport':'NBA','date':q.slate_et.astype(str).to_numpy(),'gid0':q.gid.astype(str).to_numpy(),
   'family':'nba_same_player_multi','side_pattern':yp,'price_band':set_band(p.mean(1)).to_numpy()}
summary('F3 NBA same_player_multi',S)
print('F3 NBA market combos', pd.Series(q.series_1+'+'+q.series_2+'+'+q.series_3).value_counts().to_dict())
print('F3 NBA bands', pd.Series(set_band(p.mean(1))).value_counts().to_dict())

# F3 same-game diff players NBA/NHL
def f3_diff(sp):
    x=h[(h.sport==sp)].copy()
    x['ptok']=x.ticker.str.split('-').str[-2]
    x['legb']=leg_band(x.p.to_numpy())
    x=x[x.legb!='']
    keys=['slate_et','gid','series','side','legb']
    # sort and dedupe one ticker per player per keys (first by mid/player)
    x=x.sort_values(keys+['ptok','p','ticker','side'])
    x=x.drop_duplicates(keys+['ptok'],keep='first')
    x=x.sort_values(keys+['p','ptok'])
    x['pos']=x.groupby(keys,observed=True).cumcount()
    x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
    x['csize']=x.groupby(keys+['chunk'],observed=True)['p'].transform('size')
    x=x[x.csize==3].copy()
    x['set_id']=x.groupby(keys+['chunk'],observed=True).ngroup()
    x=x.sort_values(['set_id','cpos'])
    n=len(x)//3
    p=x['p'].to_numpy().reshape(n,3); a=x['a'].to_numpy().reshape(n,3); y=x['y'].to_numpy().reshape(n,3).astype(int)
    f=x.iloc[0::3].reset_index(drop=True)
    S={'p':p,'a':a,'y':y,'season':'2026-27-F3','sport':sp,'date':f.slate_et.astype(str).to_numpy(),'gid0':f.gid.astype(str).to_numpy(),
       'family':f'{sp.lower()}_same_game_diff_players','side_pattern':(f.side.str[0]*3).to_numpy(),
       'price_band':set_band(p.mean(1)).to_numpy(),'series':f.series.to_numpy()}
    summary(f'F3 {sp} same_game_diff_players',S)
    return S
for sp in ['NBA','NHL']: f3_diff(sp)

# F3 cross-game
def f3_cross(sp):
    x=h[h.sport==sp].copy(); x['legb']=leg_band(x.p.to_numpy()); x=x[x.legb!='']
    keys=['slate_et','series','side','legb']
    x=x.sort_values(keys+['gid','p','ticker','side'])
    x=x.drop_duplicates(keys+['gid'],keep='first').copy()
    x=x.sort_values(keys+['gid'])
    x['pos']=x.groupby(keys,observed=True).cumcount(); x['chunk']=x['pos']//3; x['cpos']=x['pos']%3
    x['csize']=x.groupby(keys+['chunk'],observed=True)['p'].transform('size')
    x=x[x.csize==3].copy()
    x['set_id']=x.groupby(keys+['chunk'],observed=True).ngroup()
    x=x.sort_values(['set_id','cpos'])
    n=len(x)//3
    p=x['p'].to_numpy().reshape(n,3); a=x['a'].to_numpy().reshape(n,3); y=x['y'].to_numpy().reshape(n,3).astype(int)
    f=x.iloc[0::3].reset_index(drop=True)
    S={'p':p,'a':a,'y':y,'season':'2026-27-F3','sport':sp,'date':f.slate_et.astype(str).to_numpy(),'gid0':f.gid.astype(str).to_numpy(),
       'family':f'{sp.lower()}_cross_game','side_pattern':(f.side.str[0]*3).to_numpy(),
       'price_band':set_band(p.mean(1)).to_numpy(),'series':f.series.to_numpy()}
    summary(f'F3 {sp} cross_game',S)
    return S
for sp in ['NBA','NHL','NCAAB']: f3_cross(sp)
