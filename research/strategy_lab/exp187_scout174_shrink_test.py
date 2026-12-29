# Exp 187 (Strategy Lab): scout-174 book-outlier shrink. p_s = loo + lam*(p_book - loo). Fit lam on train seasons, score holdout.
# Paper-only, read-only. Exploratory (counted 0). Holdout: NHL 2026 season (Oct 7-20 2026). NBA/NFL have no 2026-27 quotes -> substitute holdout 2025 (fit 2023-24), labeled.
import pandas as pd, numpy as np, json
R='/workspace/master-betting'
def pw(a,b):
    lo=np.full(len(a),0.5); hi=np.full(len(a),3.0)
    for _ in range(50):
        m=(lo+hi)/2; f=a**m+b**m-1; lo=np.where(f>0,m,lo); hi=np.where(f>0,hi,m)
    return a**((lo+hi)/2)
eps=1e-4
ll=lambda p,y: -(y*np.log(np.clip(p,eps,1-eps))+(1-y)*np.log(np.clip(1-p,eps,1-eps)))
def load(sp):
    q=pd.read_pickle(f'{R}/data/engine/quotes_{sp}.pkl')
    q=q[q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
    q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
    k=['market','pid','gid','line']; g=q.groupby(k)
    q['nb']=g.book.transform('nunique'); q=q[q.nb>=3].copy(); g=q.groupby(k)
    q['loo']=(g.p.transform('sum')-q.p)/(q.nb-1); q['dev']=q.p-q.loo
    return q
def boot(d,gid,B=2000,seed=1):
    # d: per-row loss diff; cluster by gid; returns mean, CI
    s=pd.DataFrame({'d':d,'g':gid}).groupby('g').d.agg(['sum','size']); rng=np.random.default_rng(seed)
    S=s['sum'].values; N=s['size'].values; n=len(S); out=[]
    for _ in range(B):
        i=rng.integers(0,n,n); out.append(S[i].sum()/N[i].sum())
    return S.sum()/N.sum(), np.percentile(out,[2.5,97.5]), n
lams=np.round(np.arange(0,1.0001,0.1),2)
res={}
cfg={'nhl':(lambda s:s<=2025, lambda s:s==2026, 0.4,'2026-27 (Oct 7-20 2026)'),
     'nba':(lambda s:s<=2024, lambda s:s==2025, 0.2,'SUBSTITUTE 2025-26 (no 2026-27 NBA quotes; last 2026-04-12)'),
     'nfl':(lambda s:s<=2024, lambda s:s==2025, 0.4,'SUBSTITUTE 2025 (no 2026-27 NFL quotes; last 2026-01-04)')}
for sp,(trf,hof,lam0,lab) in cfg.items():
    q=load(sp); tr=q[trf(q.season)]; ho=q[hof(q.season)]
    print(f'\n=== {sp.upper()} holdout={lab}; train rows {len(tr)}, holdout rows {len(ho)}, holdout games {ho.gid.nunique()}')
    r={'holdout':lab,'n_train':len(tr),'n_ho':len(ho),'games_ho':int(ho.gid.nunique())}
    for th in [0.03,0.05]:
        t=tr[tr.dev.abs()>=th]; h=ho[ho.dev.abs()>=th]
        if len(t)==0 or len(h)<50: print(f' |dev|>={th}: train {len(t)} holdout {len(h)} too few'); r[f'dev{th}']='too few'; continue
        trl=[ll(t.loo+l*t.dev,t.y).mean() for l in lams]; lfit=float(lams[int(np.argmin(trl))])
        print(f' |dev|>={th}: train n={len(t)} best lam={lfit} (train ll by lam {dict(zip(lams.tolist(),np.round(trl,5)))})')
        row={'train_n':len(t),'ho_n':len(h),'lam_fit':lfit}
        for nm,l in [('prespec',lam0),('fit',lfit)]:
            d=ll(h.loo+l*h.dev,h.y).values-ll(h.p,h.y).values
            m,ci,ng=boot(d,h.gid.values)
            print(f'   holdout n={len(h)} games={ng} lam={l} ({nm}): dLL(shrunk-raw)x1000={1000*m:.3f} CI[{1000*ci[0]:.3f},{1000*ci[1]:.3f}] (negative=shrink better)')
            row[nm]=dict(lam=l,d_x1000=1000*m,ci=[1000*ci[0],1000*ci[1]],games=ng)
        # full shrink (lam=0, pure consensus)
        d=ll(h.loo,h.y).values-ll(h.p,h.y).values; m,ci,ng=boot(d,h.gid.values)
        print(f'   lam=0 (pure consensus): dLL x1000={1000*m:.3f} CI[{1000*ci[0]:.3f},{1000*ci[1]:.3f}]'); row['lam0']=dict(d_x1000=1000*m,ci=[1000*ci[0],1000*ci[1]])
        r[f'dev{th}']=row
    res[sp]=r
json.dump(res,open(f'{R}/research/strategy_lab/exp187_scout174_results.json','w'),indent=1,default=str)
