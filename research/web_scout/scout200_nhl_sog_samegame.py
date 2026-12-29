# Scout 200: read-only. NHL SOG alt floors (artifact NB r) at p>=0.80: are same-game legs correlated? Joint hit vs product of individual hits, and residual correlation, by season. Also same-night (date) clustering.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
Q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=Q[Q.modal&(Q.market=='player_shots_on_goal')]
d=q.groupby(['gid','pid']).agg(season=('season','first'),date=('date','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']; r=P['nhl|PROP:player_shots_on_goal|0:10']['dispersion']
def sf(k,mu): return nbinom.sf(k-1,r,r/(r+mu))
k=np.floor(d.line.values)+1; lo=np.full(len(d),0.01); hi=np.full(len(d),20.0)
for _ in range(50):
    m=(lo+hi)/2; up=sf(k,m)<d.p.values; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
d['mu']=(lo+hi)/2
# one leg per player-game: the highest floor with pm in [0.80,0.95)
rows=[]
for off in range(0,5):
    t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(['gid','pid']).tail(1)
L['y']=(L.actual>=L.thr).astype(int); L['res']=L.y-L.pm
print('legs per season'); print(L.groupby('season').agg(n=('y','size'),p=('pm','mean'),hit=('y','mean')).round(4).to_string())
def pairs(L,key):
    out=[]
    for s,x in L.groupby('season'):
        jp=[];pp=[];rr=[];n=0
        for g,z in x.groupby(key):
            if len(z)<2: continue
            y=z.y.values; pm=z.pm.values; e=z.res.values
            for i in range(len(z)):
                for j in range(i+1,len(z)):
                    jp.append(y[i]*y[j]); pp.append(pm[i]*pm[j]); rr.append(e[i]*e[j])
        jp=np.array(jp); pp=np.array(pp); rr=np.array(rr)
        # independence benchmark using actual hits: product of marginal hit rates of the legs in pairs
        out.append(dict(season=s,pairs=len(jp),joint_hit=round(jp.mean(),4),model_prod=round(pp.mean(),4),gap_pp=round(100*(jp.mean()-pp.mean()),2),mean_res_product=round(rr.mean(),5)))
    return pd.DataFrame(out)
print('== same game pairs'); print(pairs(L,'gid').to_string(index=False))
print('== same night, different game pairs'); 
L2=L.copy(); res=[]
for s,x in L2.groupby('season'):
    rr=[];jp=[];pp=[]
    for dt,z in x.groupby('date'):
        if z.gid.nunique()<2: continue
        e=z.res.values; g=z.gid.values; y=z.y.values; pm=z.pm.values
        for i in range(len(z)):
            for j in range(i+1,len(z)):
                if g[i]!=g[j]: rr.append(e[i]*e[j]); jp.append(y[i]*y[j]); pp.append(pm[i]*pm[j])
    res.append(dict(season=s,pairs=len(rr),joint_hit=round(np.mean(jp),4),model_prod=round(np.mean(pp),4),gap_pp=round(100*(np.mean(jp)-np.mean(pp)),2),mean_res_product=round(np.mean(rr),5)))
print(pd.DataFrame(res).to_string(index=False))
# residual variance benchmark for scale
print('mean res^2 by season', L.groupby('season').res.apply(lambda e:(e**2).mean()).round(4).to_dict())
# game-level: 2-leg same-game parlay hit vs model product, with game-bootstrap CI pooled 2025-26
x=L[L.season>=2025]; G=[z for _,z in x.groupby('gid') if len(z)>=2]
def stat(Gs):
    a=[];b=[]
    for z in Gs:
        y=z.y.values; pm=z.pm.values
        for i in range(len(z)):
            for j in range(i+1,len(z)): a.append(y[i]*y[j]); b.append(pm[i]*pm[j])
    return np.mean(a)-np.mean(b), np.mean(a)-np.mean([1]) if False else None
rng=np.random.default_rng(0); base=stat(G)[0]; bs=[stat([G[i] for i in rng.integers(0,len(G),len(G))])[0] for _ in range(300)]
print('2025-26 same-game pair gap (joint - model product): %.4f, 90%% CI [%.4f, %.4f], games=%d'%(base,np.percentile(bs,5),np.percentile(bs,95),len(G)))
# compare: gap of single legs (marginal) so pair gap expected under independence ~ 2*p*gap
m=x.res.mean(); pbar=x.pm.mean(); print('2025-26 single-leg gap %.4f; independence-implied pair gap ~ %.4f'%(m, 2*pbar*m+m*m))
