import duckdb, pandas as pd, numpy as np, json, time
from itertools import combinations
t0=time.time()
con=duckdb.connect()

def make_pairs(df, max_other=60, seed=699, same_player_all=True):
    rng=np.random.default_rng(seed)
    rows=[]
    df=df.reset_index(drop=True)
    for key, g in df.groupby('gid', sort=False):
        n=len(g)
        if n<2: continue
        g=g.reset_index(drop=True)
        pairs=[]
        if 'player_key_eff' in g.columns:
            for pj, pg in g.groupby('player_key_eff', sort=False):
                iis=pg.index.to_numpy()
                if len(iis)>1:
                    for a,b in combinations(range(len(iis)),2):
                        pairs.append((int(iis[a]),int(iis[b]),1))
        nsamp=min(max_other, n*(n-1)//2)
        seen=set((a,b) for a,b,_ in pairs)
        got=0; tries=0
        while got < nsamp and tries < nsamp*10:
            tries+=1
            a,b=rng.choice(n,2,replace=False)
            if a>b: a,b=b,a
            if (a,b) in seen: continue
            seen.add((a,b)); pairs.append((int(a),int(b),0)); got+=1
        for ia,ib,is_sp in pairs:
            ra=g.iloc[ia]; rb=g.iloc[ib]
            same_player = (is_sp==1) or (str(ra.get('player_key_eff',''))!='' and ra.get('player_key_eff')==rb.get('player_key_eff'))
            same_market = (ra.get('market')==rb.get('market'))
            if same_player and not same_market: pt='SAME_PLAYER_CROSS_MARKET'
            elif same_player and same_market: pt='SAME_PLAYER_LADDER'
            elif same_market: pt='SAME_GAME_SAME_MARKET'
            else: pt='SAME_GAME_CROSS_MARKET'
            rows.append(dict(
                season=ra.get('season'), date=str(ra.get('date')) if 'date' in ra else str(ra.get('slate_date')),
                gid=key, sport=ra.get('sport'), pair_type=pt,
                pA=float(ra['fair']) if 'fair' in ra else float(ra['mid']),
                pB=float(rb['fair']) if 'fair' in rb else float(rb['mid']),
                hA=int(ra['hit']), hB=int(rb['hit']),
            ))
    return pd.DataFrame(rows)

hist=con.sql("""SELECT sport, season, date, gid, player_key, market, fair, hit, price_source
FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')
WHERE price_source!='translated_main_fair' AND side='YES'""").fetchdf()
hist['player_key_eff']=hist['player_key'].fillna('').astype(str)
print('hist rows',len(hist))
parts=[]
for sp, cap in [('NBA',80),('NFL',60),('NHL',80),('NCAAB',25)]:
    sub=hist[hist.sport==sp]
    pp=make_pairs(sub, max_other=cap, seed=699+len(sp), same_player_all=True)
    parts.append(pp); print(sp,len(sub),'-> pairs',len(pp), pp.pair_type.value_counts().to_dict() if len(pp) else {})
hp=pd.concat(parts,ignore_index=True)
hp['y']=hp.hA*hp.hB
hp['p_prod']=hp.pA*hp.pB
print('hist pairs total',len(hp))
print(hp.groupby(['pair_type']).agg(n=('y','size'), p=('p_prod','mean'), y=('y','mean')).to_string())

def fit_rho(train):
    out={}
    for pt,g in train.groupby('pair_type'):
        if len(g)<200: continue
        pa=g.hA.mean(); pb=g.hB.mean(); y=g.y.mean()
        den=np.sqrt(max(pa*(1-pa)*pb*(1-pb),1e-9))
        out[pt]=float(np.clip((y-pa*pb)/den,-0.95,0.95))
    pa=train.hA.mean(); pb=train.hB.mean(); y=train.y.mean()
    out['__global__']=float(np.clip((y-pa*pb)/np.sqrt(max(pa*(1-pa)*pb*(1-pb),1e-9)),-0.95,0.95))
    return out

def eval_fold(train, test):
    rho=fit_rho(train)
    r=test.pair_type.map(rho).fillna(rho['__global__']).to_numpy()
    p=np.clip(test.pA.to_numpy()*test.pB.to_numpy() + r*np.sqrt(test.pA.to_numpy()*(1-test.pA.to_numpy())*test.pB.to_numpy()*(1-test.pB.to_numpy())),0.005,0.995)
    y=test.y.to_numpy()
    base=np.clip(test.p_prod.to_numpy(),0.005,0.995)
    bm=np.mean((base-y)**2); bmod=np.mean((p-y)**2)
    ll=lambda q: -np.mean(y*np.log(q)+(1-y)*np.log(1-q))
    print('fold n',len(test),'rho',{k:round(v,3) for k,v in rho.items()})
    print('  base brier',round(bm,6),'adj brier',round(bmod,6),'dBrier',round(bmod-bm,6),'dLL',round(ll(p)-ll(base),6))
    print('  by type:', test.assign(adj=p,base=base).groupby('pair_type').apply(lambda g: pd.Series({'n':len(g),'base_b':((g.base-g.y)**2).mean(),'adj_b':((g.adj-g.y)**2).mean(),'mean_y':g.y.mean(),'mean_prod':g.p_prod.mean()}), include_groups=False).to_string())
    return rho

print('\nHIST F1 (train 2023-24 -> test 2024-25)')
eval_fold(hp[hp.season=='2023-24'], hp[hp.season=='2024-25'])
print('\nHIST F2 (train 2023-24..2024-25 -> test 2025-26)')
eval_fold(hp[hp.season.isin(['2023-24','2024-25'])], hp[hp.season=='2025-26'])
print('elapsed',time.time()-t0)
