# Exp 181: scout-2026-12-03-181 own-scoring CV vs NBA points floor legs. Paper only, read-only.
# Usage: python3 exp181_scout181_cv_floor.py --train   (2023-25 only: fixes CV cut points + shrink weight w; no holdout touched)
#        python3 exp181_scout181_cv_floor.py --score   (2026-27 holdout scoring with the FIXED values from the prereg)
import json, os, sys, numpy as np, pandas as pd
from scipy.stats import nbinom, poisson, norm
OUT='research/strategy_lab'; C='/workspace/strategy_lab_cache/exp175_espn_nba'
MODE=sys.argv[1] if len(sys.argv)>1 else '--train'
TIERS=[14,18,22,26,99]; FLOORS=[10,15,20]
# ---------------- data loading (same as exp178) ----------------
rows=[]
for f in sorted(os.listdir(C)):
    if not f.startswith('sum_'): continue
    d=json.load(open(f'{C}/{f}')); gid=int(f[4:-5])
    comp=d['header']['competitions'][0]; date=comp['date'][:10]
    if not comp['status']['type'].get('completed'): continue
    for tm in d['boxscore'].get('players',[]):
        for st in tm['statistics']:
            keys=st['keys']
            for a in st['athletes']:
                s=a.get('stats') or []
                r=dict(gid=gid,pid=int(a['athlete']['id']),date=date,starter=int(bool(a.get('starter'))),dnp=int(bool(a.get('didNotPlay')) or not s),season=2026)
                if not r['dnp']:
                    kv=dict(zip(keys,s))
                    try:
                        r.update({'min':float(kv['minutes'] or 0),'pts':float(kv['points'])})
                        if r['min']==0: r['dnp']=1
                    except ValueError: r['dnp']=1
                rows.append(r)
new=pd.DataFrame(rows).drop_duplicates(['gid','pid'])
dmap={}
for f in os.listdir(C):
    if f.startswith('sb_'):
        for e in json.load(open(f'{C}/{f}')).get('events',[]): dmap[int(e['id'])]=f'{f[3:7]}-{f[7:9]}-{f[9:11]}'
new['date']=new.gid.map(dmap).fillna(new.date)
old=pd.read_pickle('data/nba_factors/player_features.pkl'); old=old[old.season<2026].copy()
old['date']=old.date.astype(str); old['pid']=old.pid.astype(str).astype(int); old['gid']=old.gid.astype(str).astype(int)
cols=['gid','pid','date','starter','dnp','season','min','pts']
df=pd.concat([old[cols],new[cols]]).sort_values(['pid','date','gid']).reset_index(drop=True)
# ---------------- universe (scout-181 definitions, features rebuilt identically for all seasons) ----------------
p=df[df.dnp==0].copy().sort_values(['pid','date','gid'])
gp=p.groupby('pid')
p['min_ewm10']=gp['min'].transform(lambda s: s.shift(1).ewm(halflife=5).mean())
p['n_prior']=gp.cumcount()                       # prior PLAYED games, cross-season
g=p.groupby(['pid','season'])
p['pmean']=g['pts'].transform(lambda s: s.shift(1).expanding().mean())
p['psd']=g['pts'].transform(lambda s: s.shift(1).expanding().std())
p['k']=g.cumcount()
s=p[(p.min_ewm10>=28)&(p.n_prior>=10)&p.pmean.notna()&(p.k>=8)].copy()
s['tier']=pd.cut(s.pmean,TIERS,right=False); s=s[s.tier.notna()].copy(); s['tier']=s.tier.astype(str)
s['cv']=s.psd/s.pmean
tr=s[s.season<2026].copy(); ho=s[s.season==2026].copy()
def ll(pp,y): pp=np.clip(pp,1e-6,1-1e-6); return -(y*np.log(pp)+(1-y)*np.log(1-pp))
def nb_sf(k,mu,var):
    var=np.maximum(var,mu+1e-6); n=mu**2/(var-mu); pr=mu/var
    return nbinom.sf(k-1,n,pr)
def fit_r(d):
    # single NB overdispersion r for pts (var = mu + mu^2/r), method of moments on residuals, as in the live single-parameter path
    e2=((d.pts-d.pmean)**2).mean(); mu=d.pmean; return float((mu**2).mean()/max(e2-mu.mean(),1e-6))
def p_variant(d,r,w):
    base_var=d.pmean+d.pmean**2/r; sd=w*d.psd+(1-w)*np.sqrt(base_var)
    return {k:nb_sf(k,d.pmean.values,(sd**2).values) for k in FLOORS}
if MODE=='--train':
    print('train n',len(tr),'players',tr.pid.nunique(),'by season',tr.groupby('season').size().to_dict())
    print('starter==1 share',round(tr.starter.mean(),3))
    cuts={t:[round(float(x),5) for x in tr[tr.tier==t].cv.quantile([1/3,2/3])] for t in sorted(tr.tier.unique())}
    print('CV_CUTS',json.dumps(cuts))
    r=fit_r(tr); print('NB_R',round(r,4))
    best=None
    for w in np.round(np.arange(0,1.01,0.1),2):
        pv=p_variant(tr,r,w); L=np.mean([ll(pv[k],(tr.pts>=k).values).mean() for k in (10,15)])
        B=np.mean([((pv[k]-(tr.pts>=k).values)**2).mean() for k in (10,15)])
        print(f' w={w} mean ll(10,15)={L:.5f} brier={B:.5f}')
        if best is None or L<best[1]: best=(float(w),L)
    print('W_OWN',best[0])
    # in-sample replication of scout gap with these cuts
    for k in (10,15):
        y=(tr.pts>=k).astype(int); res=y-y.groupby(tr.tier).transform('mean')
        lo=tr.cv<tr.tier.map(lambda t:cuts[t][0]); hi=tr.cv>=tr.tier.map(lambda t:cuts[t][1])
        print(f' train gap {k}+: {res[hi].mean()-res[lo].mean():.4f}')
    sys.exit()
# ---------------- holdout scoring ----------------
PR=json.load(open(OUT+'/exp181_fixed_params.json')); cuts=PR['cv_cuts']; r=PR['nb_r']; W=PR['w_own']
def terc(d): 
    c1=d.tier.map(lambda t:cuts[t][0]); c2=d.tier.map(lambda t:cuts[t][1])
    return np.where(d.cv<c1,'low',np.where(d.cv>=c2,'high','mid'))
rng=np.random.default_rng(181); NB=2000
def gap_boot(d,k):
    d=d.assign(y=(d.pts>=k).astype(int),cvq=terc(d))
    pids=d.pid.unique(); pidx={x:i for i,x in enumerate(pids)}
    cells=[(t,q) for t in sorted(d.tier.unique()) for q in ('low','mid','high')]
    N=np.zeros((len(pids),len(cells))); H=np.zeros_like(N)
    for (pid,t,q),gg in d.groupby(['pid','tier','cvq']):
        j=cells.index((t,q)); N[pidx[pid],j]=len(gg); H[pidx[pid],j]=gg.y.sum()
    tiers=sorted(d.tier.unique()); T=np.array([tiers.index(c[0]) for c in cells]); Q=np.array([c[1] for c in cells])
    def est(n,h):
        tn=np.array([n[T==i].sum() for i in range(len(tiers))]); th=np.array([h[T==i].sum() for i in range(len(tiers))])
        tm=np.where(tn>0,th/np.maximum(tn,1),0)[T]; res=h-n*tm
        f=lambda q: res[Q==q].sum()/max(n[Q==q].sum(),1)
        return f('high')-f('low')
    e=est(N.sum(0),H.sum(0)); bs=[]
    for _ in range(NB):
        wts=np.bincount(rng.integers(0,len(pids),len(pids)),minlength=len(pids)); bs.append(est(wts@N,wts@H))
    tab=d.groupby(['tier','cvq']).agg(n=('y','size'),hit=('y','mean'),cv=('cv','mean'),players=('pid','nunique')).round(3)
    return dict(gap=round(float(e),4),ci90=[round(float(x),4) for x in np.percentile(bs,[5,95])],boot_se=round(float(np.std(bs)),4),
                n_low=int((d.cvq=='low').sum()),n_mid=int((d.cvq=='mid').sum()),n_high=int((d.cvq=='high').sum()),
                table={f'{a}|{b}':v for (a,b),v in tab.to_dict('index').items()})
def cal(d):
    out={}; pids=d.pid.values; up=np.unique(pids); idx={x:np.where(pids==x)[0] for x in up}
    B=[np.concatenate([idx[x] for x in rng.choice(up,len(up))]) for _ in range(NB)]
    p0=p_variant(d,r,0.0); p1=p_variant(d,r,W)
    for k in FLOORS:
        y=(d.pts>=k).values.astype(float)
        l0=ll(p0[k],y); l1=ll(p1[k],y); b0=(p0[k]-y)**2; b1=(p1[k]-y)**2
        dl=l1-l0; db=b1-b0
        out[f'{k}+']=dict(n=len(y),hit=round(float(y.mean()),4),mean_p_base=round(float(p0[k].mean()),4),mean_p_cv=round(float(p1[k].mean()),4),
            ll_base=round(float(l0.mean()),5),ll_cv=round(float(l1.mean()),5),dll=round(float(dl.mean()),5),dll_ci90=[round(float(x),5) for x in np.percentile([dl[i].mean() for i in B],[5,95])],
            brier_base=round(float(b0.mean()),5),brier_cv=round(float(b1.mean()),5),dbrier=round(float(db.mean()),5),dbrier_ci90=[round(float(x),5) for x in np.percentile([db[i].mean() for i in B],[5,95])])
        hi=p0[k]>=0.80
        out[f'{k}+']['p80_base']=dict(n=int(hi.sum()),pred=round(float(p0[k][hi].mean()),4) if hi.sum() else None,real=round(float(y[hi].mean()),4) if hi.sum() else None)
        hi=p1[k]>=0.80
        out[f'{k}+']['p80_cv']=dict(n=int(hi.sum()),pred=round(float(p1[k][hi].mean()),4) if hi.sum() else None,real=round(float(y[hi].mean()),4) if hi.sum() else None)
    return out
res=dict(fixed=PR,holdout=dict(n=len(ho),players=int(ho.pid.nunique()),dates=[ho.date.min(),ho.date.max()],n_dates=int(ho.date.nunique()),games=int(ho.gid.nunique()),
         starter_share=round(float(ho.starter.mean()),3),by_tier=ho.tier.value_counts().sort_index().to_dict()),
         train_replication=dict(n=len(tr),players=int(tr.pid.nunique())))
res['primary']={f'{k}+':gap_boot(ho,k) for k in FLOORS}
hs=ho[ho.starter==1]; res['sens_starter1']=dict(n=len(hs),**{f'{k}+':{kk:v for kk,v in gap_boot(hs,k).items() if kk!='table'} for k in (10,15)})
res['calibration']=cal(ho)
g10=res['primary']['10+']
if len(ho)<3000: v='TOO THIN'
elif g10['gap']>-0.01: v='KILLED'
elif g10['ci90'][1]<0: v='SURVIVES'
else: v='NOT KILLED, CI includes 0 (inconclusive)'
res['verdict']=v
json.dump(res,open(OUT+'/exp181_scout181_results.json','w'),indent=1,default=str)
print(json.dumps(res,indent=1,default=str))
