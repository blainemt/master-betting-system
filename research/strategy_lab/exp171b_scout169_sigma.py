"""Exp 171 part B: scout-169 sigma(games played). Prereg exp171b_PREREG_scout169_sigma_by_games.md. Paper/offline, read-only."""
import json, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize
R='/workspace/master-betting'; B=4000; SEED=1712
f=pd.read_parquet(f'{R}/data/cbb/features.parquet'); c=pd.read_parquet(f'{R}/data/cbb/closing_lines.parquet')[['game_id','home_spread']]
d=f[(f.final==True)].merge(c,on='game_id',how='inner'); d=d[d.margin.notna()&d.home_spread.notna()&d.min_games.notna()].copy()
d['cm']=-d.home_spread; d['e']=d.margin-d.cm; d['y']=(d.margin>0).astype(float); d['g']=d.min_games.astype(float)
d['day']=pd.to_datetime(d.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
d=d[(d.season<2027)|(d.day<='2026-11-30')]
def fit(tr):
    s0=float(np.sqrt((tr.e**2).mean()))
    nll=lambda th: -norm.logpdf(tr.e, 0, np.maximum(th[0]+th[1]/(tr.g+1),1.0)).sum()
    o=minimize(nll,[11.0,0.0],method='Nelder-Mead',options=dict(xatol=1e-6,fatol=1e-6,maxiter=4000)); return s0,o.x
def ll(p,y): p=np.clip(p,1e-9,1-1e-9); return -(y*np.log(p)+(1-y)*np.log(1-p))
def evaluate(tr,te,seed):
    s0,(a,b)=fit(tr); sg=np.maximum(a+b/(te.g+1),1.0)
    pF=norm.cdf(te.cm/s0); pS=norm.cdf(te.cm/sg)
    t=te.assign(dl=ll(pF,te.y)-ll(pS,te.y), dn=-norm.logpdf(te.e,0,s0)+norm.logpdf(te.e,0,sg), pF=pF, pS=pS)
    by=t.groupby('day').agg(s=('dl','sum'),n=('dl','size')); ix=np.random.default_rng(seed).integers(0,len(by),(B,len(by)))
    bs=by.s.values[ix].sum(1)/by.n.values[ix].sum(1)
    rel={}
    for nm,col in [('FIXED','pF'),('STAGE','pS')]:
        pf=np.where(t[col]>=.5,t[col],1-t[col]); w=np.where(t[col]>=.5,t.y,1-t.y); k=pf>=.8
        st=pd.cut(t.g,[-1,2,4,8,99],labels=['0-2','3-4','5-8','9+'])
        rows={}
        for s in ['0-2','3-4','5-8','9+']:
            m=k&(st==s).values; n=int(m.sum())
            if n==0: rows[s]=dict(n=0); continue
            ph=w[m].mean(); z=1.96; den=1+z*z/n; ctr=(ph+z*z/(2*n))/den; hw=z*np.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/den
            rows[s]=dict(n=n,pred=round(float(pf[m].mean()),4),obs=round(float(ph),4),wilson=[round(ctr-hw,4),round(ctr+hw,4)])
        rel[nm]=rows
    return dict(sigma0=round(s0,3),a=round(float(a),3),b=round(float(b),3),n_test=int(len(t)),games=int(len(t)),days=int(t.day.nunique()),
      date_min=t.day.min(),date_max=t.day.max(),g_test_mean=round(float(t.g.mean()),2),
      ll_fixed=round(float(ll(pF,te.y).mean()),5),ll_stage=round(float(ll(pS,te.y).mean()),5),dLL=round(float(t.dl.mean()),5),
      dLL_ci=[round(float(np.percentile(bs,2.5)),5),round(float(np.percentile(bs,97.5)),5)],dNLL_density=round(float(t.dn.mean()),5),reliability_p80=rel)
out={'prereg_sha':open('exp171b_PREREG_SHA256.txt').read().split()[0]}
out['holdout_2027']=evaluate(d[d.season.isin([2024,2025,2026])],d[d.season==2027],SEED)
out['secondary_2026']=evaluate(d[d.season.isin([2024,2025])],d[d.season==2026],SEED+1)
# descriptive sd of e by stage (fit seasons and holdout)
st=pd.cut(d.g,[-1,2,4,8,12,16,99],labels=['0-2','3-4','5-8','9-12','13-16','17+'])
out['sd_by_stage']={str(s):{int(k):dict(n=int(len(v)),sd=round(float(np.sqrt((v.e**2).mean())),2)) for k,v in gg.groupby('season')} for s,gg in d.groupby(st,observed=True)}
h=out['holdout_2027']; s2=out['secondary_2026']
fixed_safe=all(r.get('n',0)==0 or r['obs']>=r['pred'] for r in h['reliability_p80']['FIXED'].values())
out['verdict']='PASS' if (h['dLL_ci'][0]>0 and s2['dLL']>0) else 'FAIL'
out['fixed_sd_safe_for_80_gate_holdout']=fixed_safe
json.dump(out,open('exp171b_scout169_results.json','w'),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
