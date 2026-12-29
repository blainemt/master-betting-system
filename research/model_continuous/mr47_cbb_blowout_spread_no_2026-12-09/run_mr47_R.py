#!/usr/bin/env python3
"""MR-47 part R (real placed legs + cross-game clustering). Follows PREREG.md."""
import json, re, math, collections
import numpy as np, pandas as pd
ROOT='/workspace/master-betting'; MY=ROOT+'/research/model_continuous/mr47_cbb_blowout_spread_no_2026-12-09'
SEED=20261203; B=2000; OUT={}
Xmap={}; leg_rows=[]; tickets={}
rx=re.compile(r'wins by over ([0-9.]+)')
for l in open(ROOT+'/data/real_kalshi_combos.jsonl'):
    if 'KXNCAAMBSPREAD' not in l: continue
    try: j=json.loads(l)
    except Exception: continue
    for lg in (j.get('legs') or []):
        if isinstance(lg,dict) and 'KXNCAAMBSPREAD' in str(lg.get('ticker','')) :
            m=rx.search(lg.get('leg','') or '')
            if m: Xmap[lg['ticker']]=float(m.group(1))
    if j.get('row_type')=='leg_grades' and not j.get('is_correction'):
        for lg in j['legs']:
            if lg.get('series')=='KXNCAAMBSPREAD' and lg.get('side')=='no' and lg.get('outcome') in ('hit','miss'):
                leg_rows.append(dict(tag=j.get('tag'),ref=j.get('ref_id'),t=lg['market_ticker'],ask=lg.get('side_ask'),p_cal=lg.get('p_cal'),y=1.0 if lg['outcome']=='hit' else 0.0,val=lg.get('expiration_value')))
# tracker thresholds as fallback
for l in open(ROOT+'/research/forward_tracker/log.jsonl'):
    if '"spread"' in l and 'ncaab' in l:
        j=json.loads(l)
        if j['market']=='spread' and j['ticker'] not in Xmap: Xmap[j['ticker']]=float(j['threshold'])
R=pd.DataFrame(leg_rows); R['X']=R.t.map(Xmap); R['ev']=R.t.str.rsplit('-',n=1).str[0]
# dedupe grade rows (corrections may duplicate): keep unique (ref,t)
R=R.drop_duplicates(['ref','t'])
OUT['placed_spread_NO']=dict(n_leg_instances=len(R),n_unique_markets=int(R.t.nunique()),n_tickets=int(R.ref.nunique()),X_known=int(R.X.notna().sum()))
def roi(df):
    fee=0.07*df.ask*(1-df.ask); return (df.y-df.ask-fee)
def cluster_ci(df,col):
    gm=df.groupby('ev')[col].mean().values
    r=np.random.default_rng(SEED); idx=r.integers(0,len(gm),(B,len(gm))); m=gm[idx].mean(1)
    return [round(float(gm.mean()),4),round(float(np.percentile(m,2.5)),4),round(float(np.percentile(m,97.5)),4)]
for lab,cond in (('X>=39.5',R.X>=39.5),('X<39.5',R.X<39.5),('all',R.X.notna())):
    D=R[cond&R.ask.notna()].copy(); D['roi']=roi(D); D['short_pcal']=D.p_cal-D.y; D['short_ask']=D.ask-D.y
    o=dict(n_legs=len(D),n_markets=int(D.t.nunique()),n_games=int(D.ev.nunique()),hit=round(float(D.y.mean()),4) if len(D) else None,misses=int((D.y==0).sum()))
    if len(D)>=5: o['roi_at_ask']=cluster_ci(D,'roi'); o['pcal_minus_hit']=cluster_ci(D.dropna(subset=['p_cal']),'short_pcal'); o['ask_minus_hit']=cluster_ci(D,'short_ask')
    # unique-market version
    U=D.drop_duplicates('t')
    if len(U)>=5: o['unique_market_hit']=round(float(U.y.mean()),4); o['unique_markets_misses']=int((U.y==0).sum())
    OUT['placed_'+lab]=o
big=R[R.X>=39.5]
cnt=big.groupby('ref').size(); OUT['tickets_with_40p_legs']=dict(n=int(len(cnt)),dist={int(k):int(v) for k,v in cnt.value_counts().sort_index().items()})
multi=cnt[cnt>=2].index
mt=[]
for ref in multi:
    sub=big[big.ref==ref]; mt.append(dict(ref=ref,n=len(sub),n_games=int(sub.ev.nunique()),misses=int((sub.y==0).sum())))
OUT['tickets_with_2plus_40p_legs']=mt
# how many 40+ legs per ticket were in the same game vs different games
OUT['tickets_40p_misses']=int((big.groupby('ref').y.min()==0).sum())
# history: cross-game same-day co-failure of 39.5 rung (M>=40) among S>=25 games
cl=pd.read_parquet(ROOT+'/data/cbb/closing_lines.parquet')[['game_id','home_spread']].groupby('game_id',as_index=False).median()
g=pd.read_parquet(ROOT+'/data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl,on='game_id').dropna(subset=['home_spread','home_score','away_score']); d=d[d.home_spread!=0].copy()
d['S']=d.home_spread.abs(); d['M']=np.where(d.home_spread<0,d.home_score-d.away_score,d.away_score-d.home_score)
H=d[d.S>=25].copy(); H['f']=(H.M>=40).astype(int)
rng=np.random.default_rng(SEED); res={}
tot_obs=0; tot_null=np.zeros(B)
for s,dd in H.groupby('season'):
    days=dd.game_day.values; f=dd.f.values
    def pairs(ff):
        k=pd.Series(ff).groupby(days).sum().values; return float((k*(k-1)/2).sum())
    obs=pairs(f); null=np.array([pairs(rng.permutation(f)) for _ in range(B)])
    res[int(s)]=dict(n_games=len(dd),n_fail=int(f.sum()),obs_samday_failpairs=obs,null_mean=round(float(null.mean()),2),p_one_sided=round(float((null>=obs).mean()),3))
    tot_obs+=obs; tot_null+=null
res['pooled']=dict(obs=tot_obs,null_mean=round(float(tot_null.mean()),2),p_one_sided=round(float((tot_null>=tot_obs).mean()),3))
OUT['cross_game_cofail_hist']=res
json.dump(OUT,open(MY+'/results_R.json','w'),indent=1,default=str)
print(json.dumps(OUT,default=str,indent=0)[:3500])
