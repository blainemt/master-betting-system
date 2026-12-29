"""NHL R2b (PREREG_NHL_R2.md Addendum A2): granular shot-rate features, X2/M2, BH q=.10,
gap buckets, 80-95% bands, SOG alt-strike tail reliability. Run once:
    python3 -m models.nhl_r2.r2b
Writes research/projection/RESULTS_NHL_R2B.md section + data/iteration/nhl_r2b.json."""
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
import json, time, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import nbinom, poisson
from sklearn.linear_model import LogisticRegression
from models.projection_v4.panels import ROOT, MARKETS
from models.projection_v4.metrics import probability, loss, bh
from .features import load_inputs, build
from .granular import all_game_stats, prior_features, R2B_COLS
from .run import joined, xgb, scored

SEED=20261021
TESTS=('X2','M2')


def game_ci(gids,values,reps=2000,seed=SEED):
    v=pd.Series(np.asarray(values,float)).groupby(np.asarray(gids)).agg(['sum','count'])
    if len(v)<2:return None
    rng=np.random.default_rng(seed);s=v['sum'].to_numpy();c=v['count'].to_numpy();k=len(v)
    idx=rng.integers(0,k,(reps,k));est=s[idx].sum(1)/c[idx].sum(1)
    return [float(np.quantile(est,.025)),float(np.quantile(est,.975))]


def fit_predict(d,cols,stat,name):
    d['mu_'+name]=np.nan
    for fold in sorted(d.fold.unique()):
        tr=(d.date<fold)&d['asof'].notna();va=d.fold.eq(fold)&d['asof'].notna()
        if tr.sum()<500 or not va.any():continue
        m=xgb();m.fit(d.loc[tr,cols].fillna(0).to_numpy(float),d.loc[tr,stat].to_numpy(float))
        d.loc[va,'mu_'+name]=m.predict(d.loc[va,cols].fillna(0).to_numpy(float))
    d['alpha_'+name]=np.nan
    for fold in sorted(d.fold.unique()):
        tr=d.date.lt(fold)&d['mu_'+name].notna();mu=d.loc[tr,'mu_'+name].to_numpy();y=d.loc[tr,stat].to_numpy()
        d.loc[d.fold.eq(fold),'alpha_'+name]=max(0.,float(np.sum((y-mu)**2-mu)/max(np.sum(mu*mu),1))) if len(mu)>=100 else .1
    return d


def blend(z,src,out):
    z[out]=z.market_p
    mu=z['mu_'+src].to_numpy();a=z['alpha_'+src].to_numpy();sig=np.sqrt(mu+a*mu*mu)
    xx=np.column_stack([logit(z.market_p.clip(1e-6,1-1e-6)),np.clip((mu-z.line)/np.maximum(sig,.1),-10,10)])
    for fold in sorted(z.fold.unique()):
        tr=z.date.lt(fold);va=z.fold.eq(fold)
        if tr.sum()>=200 and z.loc[tr,'y'].nunique()==2:
            z.loc[va,out]=LogisticRegression(C=1.,max_iter=300).fit(xx[tr],z.loc[tr,'y']).predict_proba(xx[va])[:,1]
    return z


def side_table(v,c):
    """Chosen side = model's side vs market. Returns gap buckets and high-confidence bands."""
    p=v[c].to_numpy();m=v.market_p.to_numpy();y=v.y.to_numpy().astype(float)
    over=p>=m;ps=np.where(over,p,1-p);ms=np.where(over,m,1-m);hit=np.where(over,y,1-y);gap=ps-ms
    out={'gap':[],'band':[]}
    for lo,hi in [(.03,.05),(.05,.10),(.10,.15),(.15,1.)]:
        ix=(gap>=lo)&(gap<hi)
        if ix.sum()==0:out['gap'].append(dict(lo=lo,hi=hi,n=0));continue
        diff=hit[ix]-ms[ix]
        out['gap'].append(dict(lo=lo,hi=hi,n=int(ix.sum()),model_p=float(ps[ix].mean()),market_p=float(ms[ix].mean()),hit=float(hit[ix].mean()),hit_minus_mkt=float(diff.mean()),ci=game_ci(v.gid.to_numpy()[ix],diff)))
    pmax=np.maximum(p,1-p);hmax=np.where(p>=.5,y,1-y);mmax=np.where(p>=.5,m,1-m)
    for lo,hi in [(.80,.85),(.85,.90),(.90,.95),(.95,1.01)]:
        ix=(pmax>=lo)&(pmax<hi)
        if ix.sum()==0:out['band'].append(dict(lo=lo,hi=hi,n=0));continue
        out['band'].append(dict(lo=lo,hi=hi,n=int(ix.sum()),model_p=float(pmax[ix].mean()),market_p=float(mmax[ix].mean()),hit=float(hmax[ix].mean()),ci=game_ci(v.gid.to_numpy()[ix],hmax[ix])))
    return out


def tails(f,name,blocks=('confirmatory','holdout')):
    """P(SOG>=k) reliability, k=1..7, all predicted player-games (no prices)."""
    res={}
    for b in blocks:
        v=f[f.block.eq(b)&f['mu_'+name].notna()]
        if v.empty:continue
        mu=v['mu_'+name].to_numpy();a=float(np.nanmedian(v['alpha_'+name]));y=v.sog.to_numpy()
        P=[];Y=[];G=[]
        for k in range(1,8):
            dist=poisson(mu) if a<=1e-8 else nbinom(1/a,1/(1+a*mu))
            P.append(dist.sf(k-1));Y.append((y>=k).astype(float));G.append(v.gid.to_numpy())
        P=np.concatenate(P);Y=np.concatenate(Y);G=np.concatenate(G)
        rows=[]
        for lo,hi in [(0,.02),(.02,.05),(.05,.1),(.1,.2),(.2,.3),(.3,.4),(.4,.5),(.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,.95),(.95,.98),(.98,1.01)]:
            ix=(P>=lo)&(P<hi)
            if ix.sum():rows.append(dict(lo=lo,hi=hi,n=int(ix.sum()),pred=float(P[ix].mean()),obs=float(Y[ix].mean()),ci=game_ci(G[ix],Y[ix],reps=1000)))
        res[b]=rows
    return res


def evaluate():
    t0=time.monotonic()
    panel,games=load_inputs(False);d,cols=build(panel,games)
    print('built',len(d),flush=True)
    G=all_game_stats(d.gid.astype(str).unique())
    d=prior_features(d,G);cols2=cols+R2B_COLS
    cov={c:float(d[c].notna().mean()) for c in R2B_COLS}
    lines,coverage=joined(False);out={'coverage':coverage,'feature_coverage':cov,'markets':{}}
    for market,stat in MARKETS['nhl'].items():
        f=d.copy();f=fit_predict(f,cols,stat,'X1');f=fit_predict(f,cols2,stat,'X2')
        print(market,'fitted',flush=True)
        good=f.dropna(subset=['mu_X1','mu_X2'])
        z=lines[lines.market.eq(market)].drop(columns=['date']).merge(good,on=['gid','pid'],validate='many_to_one')
        for c in ('X1','X2'):
            z[c]=np.nan
            for fold in z.fold.unique():
                ix=z.fold.eq(fold);z.loc[ix,c]=probability(z.loc[ix,'mu_'+c],z.loc[ix,'line'],float(z.loc[ix,'alpha_'+c].iloc[0]))
        z=blend(z,'X1','M1');z=blend(z,'X2','M2')
        r={'blocks':{},'calibration':{},'alt_strikes':{}}
        for b in ('training','selection','confirmatory','holdout'):
            v=z[z.block.eq(b)]
            r['blocks'][b]={c:scored(v,c) for c in ('X1','M1','X2','M2')}
            if b in ('confirmatory','holdout'):
                for c in ('X1','M1','X2','M2'):
                    diff=loss(v.y,v.market_p)-loss(v.y,v[c]);r['blocks'][b][c]['game_ci95']=game_ci(v.gid.to_numpy(),diff)
                r['calibration'][b]={c:side_table(v,c) for c in ('X2','M2','M1')}
                alt=v[~v.modal];r['alt_strikes'][b]={c:scored(alt.assign(modal=True),c) for c in ('X2','M2')} if len(alt) else {}
        if stat=='sog':r['tails']={c:tails(f,c) for c in ('X1','X2')}
        # assists: descriptive deviance only (no historical lines)
        out['markets'][market]=r
    # descriptive assists model check (no market)
    tests=[(m,c,out['markets'][m]['blocks']['confirmatory'][c]) for m in MARKETS['nhl'] for c in TESTS]
    for (m,c,s),q in zip(tests,bh([s.get('p_value',1.) for _,_,s in tests])):
        h=out['markets'][m]['blocks']['holdout'][c]
        s['q_value']=q
        s['go']=bool(s.get('ci95') and s['ci95'][0]>0 and q<.10 and s.get('bets',0)>=200 and s.get('roi_ci95') and s['roi_ci95'][0]>0 and (h.get('row_weighted_lift') or 0)>0 and (h.get('roi') or 0)>0)
    out['elapsed']=time.monotonic()-t0
    out['code_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))}
    out['prereg_sha256']=hashlib.sha256((ROOT/'research/projection/PREREG_NHL_R2.md').read_bytes()).hexdigest()
    return out


def main():
    out=evaluate()
    (ROOT/'data/iteration/nhl_r2b.json').write_text(json.dumps(out,indent=1,default=float))
    print(json.dumps({m:{b:{c:(s.get('row_weighted_lift'),s.get('roi'),s.get('bets'),s.get('q_value'),s.get('go')) for c,s in v['blocks'][b].items()} for b in ('confirmatory','holdout')} for m,v in out['markets'].items()},indent=1,default=str))

if __name__=='__main__':main()
