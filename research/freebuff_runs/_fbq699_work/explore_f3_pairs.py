import duckdb, pandas as pd, numpy as np, json, time
from itertools import combinations
t0=time.time()
con=duckdb.connect()
res={}
for line in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(line)
    except: continue
    if r.get('ticker') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
rd=pd.DataFrame({'ticker':list(res),'result':list(res.values())}); con.register('res',rd)
q="""
WITH base AS (
 SELECT t.*, r.result, timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
 FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=True) t
 JOIN res r USING(ticker)
 WHERE t.side='yes' AND t.pregame AND t.ask_valid
   AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
   AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
   AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
   AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d') NOT IN ('11-28','11-29')
),
snap AS (
 SELECT game_key, snapshot_id, row_number() OVER (PARTITION BY game_key ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
 FROM base
)
SELECT b.ticker, b.game_key, b.slate_date, upper(b.sport) sport, b.series, b.market_type, b.player, b.team,
 b.line, b.ask, (b.bid+b.ask)/2 mid, b.model_p, (b.result='yes')::int hit
FROM base b JOIN snap s ON b.game_key=s.game_key AND b.snapshot_id=s.snapshot_id AND s.rn=1
"""
df=con.execute(q).fetchdf()
df['slate_date']=df['slate_date'].astype(str)
print('legs',len(df),'dates',df.slate_date.nunique())
print('null line',df.line.isna().mean(),'null team',df.team.isna().mean(),'null player',df.player.isna().mean())
# inspect ladder rows sample
print(df[df.market_type=='spread'].groupby(['sport','game_key','team']).size().value_counts().head(10))
print(df[df.market_type=='spread'].head(5).to_dict('records'))

def make_pairs(df, max_other=120, seed=107):
    rng=np.random.default_rng(seed)
    rows=[]
    for key, g in df.groupby('game_key', sort=False):
        n=len(g)
        if n<2: continue
        g=g.reset_index(drop=True)
        pairs=[]; seen=set()
        # all same-player pairs (cross market) and same player+market ladder pairs
        for pj, pg in g[g.player.notna()].groupby('player', sort=False):
            iis=pg.index.to_numpy()
            if len(iis)>1:
                for a,b in combinations(range(len(iis)),2):
                    ia,ib=int(iis[a]),int(iis[b])
                    pairs.append((ia,ib,1)); seen.add((ia,ib))
        # same team/market ladders (alt lines): all pairs up to 20 per group
        for (tm,mt), pg in g[g.team.notna()].groupby(['team','market_type'], sort=False):
            iis=pg.index.to_numpy()
            if 1<len(iis)<=12:
                for a,b in combinations(range(len(iis)),2):
                    ia,ib=int(iis[a]),int(iis[b])
                    if ia>ib: ia,ib=ib,ia
                    if (ia,ib) in seen: continue
                    pairs.append((ia,ib,2)); seen.add((ia,ib))
        # random others
        nsamp=min(max_other, n*(n-1)//2); got=0; tries=0
        while got<nsamp and tries<nsamp*10:
            tries+=1
            a,b=rng.choice(n,2,replace=False)
            if a>b: a,b=int(b),int(a)
            else: a,b=int(a),int(b)
            if (a,b) in seen: continue
            seen.add((a,b)); pairs.append((a,b,0)); got+=1
        for ia,ib,kind in pairs:
            ra=g.iloc[ia]; rb=g.iloc[ib]
            same_player = (kind==1) or (pd.notna(ra.player) and ra.player==rb.player)
            same_market = ra.market_type==rb.market_type
            same_entity = (kind==2) or (pd.notna(ra.team) and ra.team==rb.team)
            if same_player and not same_market: pt='SAME_PLAYER_CROSS_MARKET'
            elif same_player and same_market: pt='SAME_PLAYER_LADDER'
            elif same_entity and same_market: pt='SAME_ENTITY_LADDER'
            elif same_market: pt='SAME_GAME_SAME_MARKET'
            else: pt='SAME_GAME_CROSS_MARKET'
            rows.append(dict(tickerA=ra.ticker,tickerB=rb.ticker,slate_date=ra.slate_date,gid=key,sport=ra.sport,
                pair_type=pt,pA=float(ra['mid']),pB=float(rb['mid']),mpsA=float(ra['model_p']),mpsB=float(rb['model_p']),
                hA=int(ra.hit),hB=int(rb.hit)))
    return pd.DataFrame(rows)

parts=[]
for sp, cap in [('NBA',120),('NHL',80),('NCAAB',40)]:
    sub=df[df.sport==sp]
    pp=make_pairs(sub, max_other=cap, seed=699+len(sp))
    parts.append(pp); print(sp,len(sub),'-> pairs',len(pp), pp.pair_type.value_counts().to_dict() if len(pp) else {})
fp=pd.concat(parts,ignore_index=True)
fp['y']=fp.hA*fp.hB; fp['p_prod']=fp.pA*fp.pB
print('F3 pairs total',len(fp),'dates',fp.slate_date.nunique())
print(fp.groupby(['pair_type']).agg(n=('y','size'), p=('p_prod','mean'), y=('y','mean')).to_string())

def fit_rho(train):
    out={}
    for pt,g in train.groupby('pair_type'):
        if len(g)<100: continue
        pa=g.hA.mean(); pb=g.hB.mean(); y=g.y.mean()
        den=np.sqrt(max(pa*(1-pa)*pb*(1-pb),1e-9))
        out[pt]=float(np.clip((y-pa*pb)/den,-0.95,0.95))
    pa=train.hA.mean(); pb=train.hB.mean(); y=train.y.mean()
    out['__global__']=float(np.clip((y-pa*pb)/np.sqrt(max(pa*(1-pa)*pb*(1-pb),1e-9)),-0.95,0.95))
    return out

dates=sorted(fp.slate_date.unique())
preds=[]; rhos=[]
for i,d in enumerate(dates):
    tr=fp[fp.slate_date<d]; te=fp[fp.slate_date==d]
    if len(tr)<500: continue
    rho=fit_rho(tr)
    r=te.pair_type.map(rho).fillna(rho['__global__']).to_numpy()
    p=np.clip(te.pA.to_numpy()*te.pB.to_numpy()+r*np.sqrt(te.pA.to_numpy()*(1-te.pA.to_numpy())*te.pB.to_numpy()*(1-te.pB.to_numpy())),0.005,0.995)
    t=te.copy(); t['adj']=p; t['base']=np.clip(t.p_prod.to_numpy(),0.005,0.995)
    preds.append(t); rhos.append({'date':d,'rho':rho,'n':len(te)})
pf=pd.concat(preds,ignore_index=True)
y=pf.y.to_numpy(); base=pf.base.to_numpy(); adj=pf.adj.to_numpy()
ll=lambda q,y: -np.mean(y*np.log(q)+(1-y)*np.log(1-q))
print('F3 OOS dates',pf.slate_date.nunique(),'n',len(pf))
print('base brier',np.mean((base-y)**2),'adj brier',np.mean((adj-y)**2),'dBrier',np.mean((adj-y)**2)-np.mean((base-y)**2),'dLL',ll(adj,y)-ll(base,y))
print(pf.groupby('pair_type').apply(lambda g: pd.Series({'n':len(g),'base_b':((g.base-g.y)**2).mean(),'adj_b':((g.adj-g.y)**2).mean(),'y':g.y.mean(),'prod':g.p_prod.mean()}), include_groups=False).to_string())
print('rho by date sample',[(r['date'], {k:round(v,3) for k,v in r['rho'].items()}) for r in rhos[:3]])
print('elapsed',time.time()-t0)
pf.to_parquet('research/freebuff_runs/_fbq699_work/f3_pairs.parquet', index=False)
