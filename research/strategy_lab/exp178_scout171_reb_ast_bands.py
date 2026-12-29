# Exp 178: scout-171 reb/ast floor bands on 2026-27 holdout. Read-only.
import json, os, numpy as np, pandas as pd
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression
OUT='research/strategy_lab'; C='/workspace/strategy_lab_cache/exp175_espn_nba'
rows=[]
for f in sorted(os.listdir(C)):
    if not f.startswith('sum_'): continue
    d=json.load(open(f'{C}/{f}')); gid=int(f[4:-5])
    comp=d['header']['competitions'][0]; date=comp['date'][:10]
    sc=[int(c.get('score',0) or 0) for c in comp['competitors']]; am=abs(sc[0]-sc[1])
    if not comp['status']['type'].get('completed'): continue
    for tm in d['boxscore'].get('players',[]):
        for st in tm['statistics']:
            keys=st['keys']
            for a in st['athletes']:
                s=a.get('stats') or []
                r=dict(gid=gid,pid=int(a['athlete']['id']),date=date,starter=int(bool(a.get('starter'))),dnp=int(bool(a.get('didNotPlay')) or not s),am=am,season=2026)
                if not r['dnp']:
                    kv=dict(zip(keys,s))
                    try:
                        r.update({'min':float(kv['minutes'] or 0),'pts':float(kv['points']),'reb':float(kv['rebounds']),'ast':float(kv['assists'])})
                        if r['min']==0: r['dnp']=1
                    except ValueError: r['dnp']=1
                rows.append(r)
new=pd.DataFrame(rows).drop_duplicates(['gid','pid'])
# ESPN header date is UTC; shift late games: use scoreboard local date instead
dmap={}
for f in os.listdir(C):
    if f.startswith('sb_'):
        for e in json.load(open(f'{C}/{f}')).get('events',[]): dmap[int(e['id'])]=f'{f[3:7]}-{f[7:9]}-{f[9:11]}'
new['date']=new.gid.map(dmap).fillna(new.date)
old=pd.read_pickle('data/nba_factors/player_features.pkl'); old=old[old.season<2026].copy()
old['am']=old.margin.abs(); old['date']=old.date.astype(str); old['pid']=old.pid.astype(str).astype(int); old['gid']=old.gid.astype(str).astype(int)
cols=['gid','pid','date','starter','dnp','am','season','min','pts','reb','ast']
df=pd.concat([old[cols],new[cols]]).sort_values(['pid','date','gid']).reset_index(drop=True)
g=df[df.dnp==0].copy(); g['min_ewm10']=g.groupby('pid')['min'].transform(lambda s: s.shift(1).ewm(halflife=5).mean())
p=g[(g.starter==1)&(g['min']>0)&g.min_ewm10.notna()].copy().sort_values(['pid','date'])
for c in ('pts','reb','ast'): p[c+'_prior']=p.groupby('pid')[c].transform(lambda s: s.shift(1).expanding(min_periods=10).mean())
b=p[p.min_ewm10>=28].copy()
print('rows by season', b.groupby('season').size().to_dict(), '2026 dates', b[b.season==2026].date.nunique())
def wilson(k,n,z=1.96):
    if n==0: return (np.nan,np.nan,np.nan)
    ph=k/n; den=1+z*z/n; c=(ph+z*z/(2*n))/den; h=z*np.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/den; return ph,c-h,c+h
safe=[('reb',4,6,8),('reb',6,8,10),('reb',6,10,12),('reb',8,12,99),('ast',3,5,7),('ast',4,7,9),('ast',6,9,99)]
nots=[('reb',8,10,12),('reb',10,12,99),('ast',4,5,7),('ast',6,7,9),('ast',8,9,99)]
res={'safe':{},'not80':{}}
h=b[b.season==2026]; t=b[b.season<2026]
for lab,L in (('safe',safe),('not80',nots)):
    for st,k,lo,hi in L:
        q=h[(h[st+'_prior']>=lo)&(h[st+'_prior']<hi)]; qt=t[(t[st+'_prior']>=lo)&(t[st+'_prior']<hi)]
        ph,l,u=wilson(int((q[st]>=k).sum()),len(q)); big=q.am>=15
        res[lab][f'{st}>={k}|{lo}-{hi}']=dict(n=len(q),rate=round(ph,3),wilson=[round(l,3),round(u,3)],scout_2023_25=round(float((qt[st]>=k).mean()),3),blowout_rate=round(float((q[st][big]>=k).mean()),3) if big.sum() else None,n_blowout=int(big.sum()),
          kill=bool((u<0.80) or (ph<0.77 and len(q)>=200)) if lab=='safe' else None)
res['K1_kill']=any(v['kill'] for v in res['safe'].values())
# calibrator
tiers={'pts':[14,18,22,26,99],'reb':[4,6,8,10,12,99],'ast':[3,5,7,9,99]}
def ll(pp,y): pp=np.clip(pp,1e-6,1-1e-6); return -(y*np.log(pp)+(1-y)*np.log(1-pp))
hd=h.date.values
rng=np.random.default_rng(178)
cal={}
for st,ks in (('reb',[4,6,8,10]),('ast',[3,4,6,8]),('pts',[10,15])):
    tr=b[b.season.isin([2023,2024])&b[st+'_prior'].notna()]; va=b[(b.season==2025)&b[st+'_prior'].notna()]; ho=h[h[st+'_prior'].notna()]
    X=lambda d: np.c_[d[st+'_prior'],np.log(d[st+'_prior'].clip(lower=0.1)),d.min_ewm10]
    ud=np.unique(ho.date.values); idx={dd:np.where(ho.date.values==dd)[0] for dd in ud}
    B=[np.concatenate([idx[dd] for dd in rng.choice(ud,len(ud))]) for _ in range(2000)]
    t23=b[b.season<2026&b[st+'_prior'].notna()] if False else b[(b.season<2026)&b[st+'_prior'].notna()]
    tb=pd.cut(t23[st+'_prior'],tiers[st],right=False); hb=pd.cut(ho[st+'_prior'],tiers[st],right=False)
    for k in ks:
        m=LogisticRegression(C=1e4,max_iter=2000).fit(X(tr),(tr[st]>=k).astype(int))
        yv=(va[st]>=k).values.astype(float); yh=(ho[st]>=k).values.astype(float)
        pl=m.predict_proba(X(ho))[:,1]; pp=1-poisson.cdf(k-1,ho[st+'_prior'].values)
        rate=(t23[st]>=k).groupby(tb,observed=False).mean(); ptab=hb.map(rate).astype(float).fillna(float((t23[st]>=k).mean())).values
        out=dict(n=len(ho),val_ll_logit=round(float(ll(m.predict_proba(X(va))[:,1],yv).mean()),4),val_ll_pois=round(float(ll(1-poisson.cdf(k-1,va[st+'_prior'].values),yv).mean()),4))
        for nm,pr_ in (('logit',pl),('pois',pp),('table',ptab)):
            hi_=pr_>=0.80; out[nm]=dict(ll=round(float(ll(pr_,yh).mean()),4),n80=int(hi_.sum()),pred80=round(float(pr_[hi_].mean()),3) if hi_.sum() else None,real80=round(float(yh[hi_].mean()),3) if hi_.sum() else None)
        dlt=ll(pl,yh)-ll(pp,yh); dlt2=ll(pl,yh)-ll(ptab,yh)
        out['logit_minus_pois']=[round(float(dlt.mean()),4)]+[round(float(x),4) for x in np.percentile([dlt[i].mean() for i in B],[2.5,97.5])]
        out['logit_minus_table']=[round(float(dlt2.mean()),4)]+[round(float(x),4) for x in np.percentile([dlt2[i].mean() for i in B],[2.5,97.5])]
        cal[f'{st}>={k}']=out
res['calibrator']=cal
json.dump(res,open(OUT+'/exp178_scout171_results.json','w'),indent=1)
for lab in ('safe','not80'):
    for kk,v in res[lab].items(): print(lab,kk,v)
print('K1_kill',res['K1_kill'])
for kk,v in cal.items(): print(kk,v)
