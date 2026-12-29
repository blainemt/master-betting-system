# Step 3: score frozen arms on the 2026 holdout. Bootstrap: game clusters, B=2000, seed 20261203.
import sys,json,warnings; sys.path.insert(0,'.'); warnings.filterwarnings('ignore')
sys.path.insert(0,'research/model_continuous/nfl_alt_dispersion_2026-12-04')
import numpy as np,pandas as pd
from lib import *
from engine import floor_cal
D='research/model_continuous/nfl_alt_dispersion_2026-12-04/'
FITS=json.load(open(D+'fits.json'))['final']
for mk in FITS:
    for k in ('nb_bucket','gamma_a','logn_s'):
        if k in FITS[mk]: FITS[mk][k]={int(a):b for a,b in FITS[mk][k].items()}
A0=pd.read_pickle(D+'holdout_anchors.pkl'); R0=pd.read_pickle(D+'holdout_rungs.pkl')
B=2000; SEED=20261203
MKS=['player_receptions','player_reception_yds','player_rush_yds']
ARMS={'player_receptions':['REC_NB','LIVE'],'player_reception_yds':['Y_POOL','Y_BUCK','Y_SKEW','Y_BUCK-3'],'player_rush_yds':['Y_POOL','Y_BUCK','Y_SKEW','Y_BUCK-3']}
FEE=lambda a: 0.07*a*(1-a)
def arm_sf(arm,mk,df):
    F=FITS[mk]
    if arm=='REC_NB': s,ok=price(df,mk,F,'NB_POOL'); return s,ok
    if arm=='Y_POOL': return price(df,mk,F,'NB_POOL')
    if arm in('Y_BUCK','Y_BUCK-3'):
        s,ok=price(df,mk,F,'NB_BUCK')
        return ((lambda t: np.clip(s(t)-.03,0,1)) if arm=='Y_BUCK-3' else s),ok
    if arm=='Y_SKEW': return price(df,mk,F,F['skew_choice'])
def live_p(k,mu):
    return np.array([ (floor_cal.probability('nfl','receptions',int(kk),float(m)) if (kk in (1,2,3) and np.isfinite(m)) else np.nan) for kk,m in zip(k,mu)],float)
def syn_legs(A,mk,arm):
    A=A[(A.market==mk)&A.actual.notna()].reset_index(drop=True); rows=[]
    if arm=='LIVE': ok=A.live_mu.notna().values; sfun=None
    else: sfun,ok=arm_sf(arm,mk,A)
    for off in OFFS[mk]:
        thr=np.floor(A.line.values)+1-off
        m=(thr>=1)&ok
        if arm=='LIVE': pm=live_p(thr,A.live_mu.values)
        else: pm=sfun(np.maximum(thr,1))
        d=pd.DataFrame(dict(gid=A.gid,pid=A.pnorm,line=A.line,off=off,thr=thr,pm=pm,y=(A.actual.values>=thr).astype(int),lb=bucket(A.line.values) if mk!='player_receptions' else np.digitize(A.line.values,[3.5,5.5])))[m]
        rows.append(d)
    a=pd.concat(rows); a=a[a.pm.notna()&(a.pm>=.70)&(a.pm<.999)]; return a
rng_cache={}
def boot_idx(G):
    if G not in rng_cache:
        rng=np.random.default_rng(SEED); rng_cache[G]=rng.integers(0,G,size=(B,G))
    return rng_cache[G]
def cluster_stat(df,num,den,keycol='gid'):
    g=df.groupby(keycol).agg(a=(num,'sum'),b=(den,'sum')); a=g.a.values;b=g.b.values; G=len(g)
    pt=a.sum()/b.sum() if b.sum()>0 else np.nan
    if G<2: return dict(pt=pt,lo=np.nan,hi=np.nan,p2=np.nan,pge=np.nan,ple=np.nan,G=G)
    idx=boot_idx(G); bs=a[idx].sum(1)/np.maximum(b[idx].sum(1),1e-12)
    lo,hi=np.percentile(bs,[2.5,97.5])
    ple=max((bs<=0).mean(),1/(B+1)); pge=max((bs>=0).mean(),1/(B+1))
    return dict(pt=float(pt),lo=float(lo),hi=float(hi),p2=float(min(1,2*min(ple,pge))),ple=float(ple),pge=float(pge),G=G)
def gapcell(a):
    h=a[a.pm>=.8].copy()
    if not len(h): return dict(n=0)
    h['e']=h.y-h.pm; h['one']=1.0; s=cluster_stat(h,'e','one')
    return dict(n=len(h),games=int(h.gid.nunique()),players=int(h.pid.nunique()),p=round(float(h.pm.mean()),4),hit=round(float(h.y.mean()),4),gap=round(s['pt'],4),lo=round(s['lo'],4),hi=round(s['hi'],4),p2=s['p2'])
def holm(ps):
    items=sorted([(p,k) for k,p in ps.items() if p is not None and np.isfinite(p)]); m=len(items); out={}; run=0
    for i,(p,k) in enumerate(items): run=max(run,min(1,(m-i)*p)); out[k]=run
    return out
def loss(a):
    p=a.pm.values;y=a.y.values
    return dict(n=len(a),brier=float(((p-y)**2).mean()),logloss=float(-np.mean(np.where(y==1,np.log(p),np.log(1-p)))))
RES={'F1':{},'bands':{},'dist':{},'lbucket':{},'loss':{},'sens':{},'matched_k123':{},'rungs':{},'F2':{}}
def variants():
    A=A0
    yield 'primary',A[A.asrc=='box']
    yield 'S-DNP',A[A.asrc.isin(['box','dnp0'])]
    yield 'S-2BOOK',A[(A.asrc=='box')&(A.n_books>=2)]
    yield 'S-LEAD90',A[(A.asrc=='box')&(A.lead_min<=90)]
legs_cache={}
for vname,A in variants():
    for mk in MKS:
        for arm in ARMS[mk]:
            a=syn_legs(A,mk,arm); legs_cache[(vname,mk,arm)]=a
            c=gapcell(a)
            if vname=='primary':
                RES['F1'][f'{mk}|{arm}']=c
                h=a[a.pm>=.8]
                RES['bands'][f'{mk}|{arm}']={f'{lo}-{hi}':gapcell(a[(a.pm>=lo)&(a.pm<hi)]) for lo,hi in [(.8,.85),(.85,.9),(.9,.95),(.95,1.0)]}
                RES['dist'][f'{mk}|{arm}']={int(o):gapcell(h[h.off==o]) for o in sorted(h.off.unique())}
                RES['lbucket'][f'{mk}|{arm}']={int(b):gapcell(h[h.lb==b]) for b in sorted(h.lb.unique())}
                RES['loss'][f'{mk}|{arm}']=loss(a)
                if arm=='LIVE':
                    ref=legs_cache[(vname,mk,'REC_NB')]; ref=ref[ref.thr.isin([1,2,3])]
                    RES['matched_k123']['REC_NB_on_k123']=gapcell(ref); RES['matched_k123']['LIVE']=c
                    RES['matched_k123']['loss_REC_NB_k123']=loss(ref); RES['matched_k123']['loss_LIVE']=loss(a)
            else:
                RES['sens'].setdefault(vname,{})[f'{mk}|{arm}']=c
hp={k:v['p2'] for k,v in RES['F1'].items() if v.get('n',0)>=1 and v.get('p2') is not None}
for k,h in holm(hp).items(): RES['F1'][k]['holm']=round(h,4)
# ---- rungs
Aprim=A0[A0.asrc=='box']; Ad=A0[A0.asrc.isin(['box','dnp0'])]
def rung_frames(Rr,Aa,box_only=False):
    R=Rr[Rr.actual.notna()].copy()
    if box_only: R=R[R.asrc=='box'].copy()
    R['y']=(R.actual>=R.thr).astype(int)
    key=['event_id','market','pnorm']
    R=R.merge(Aa[key+['line','p','n_books','lead_min']],on=key,how='left')
    return R
def rung_arm(R,mk,arm):
    d=R[R.market==mk].copy()
    if arm=='LIVE':
        d['pm']=live_p(d.thr.values,d.live_mu.values)
    else:
        d=d[d.line.notna()].copy(); sfun,ok=arm_sf(arm,mk,d.rename(columns={}))
        d['pm']=np.where(ok,sfun(np.maximum(d.thr.values,1)),np.nan)
    d=d[d.pm.notna()]; return d
def rung_stats(d,tag):
    out={}
    h=d[(d.pm>=.8)]
    out['n_pm80']=len(h); out['games']=int(h.gid.nunique()) if len(h) else 0
    if len(h):
        hh=h.assign(one=1.0,e=h.y-h.pm,ea=h.y-h.ask); 
        out['gap_pm']=cluster_stat(hh,'e','one'); out['hit_minus_ask']=cluster_stat(hh,'ea','one'); out['hit']=float(h.y.mean()); out['mean_p']=float(h.pm.mean()); out['mean_ask']=float(h.ask.mean())
    h2=d[(d.ask>=.8)]
    if len(h2):
        x=h2.assign(db=(h2.pm-h2.y)**2-(h2.ask-h2.y)**2,dl=-np.where(h2.y==1,np.log(h2.pm.clip(1e-6)),np.log((1-h2.pm).clip(1e-6)))+np.where(h2.y==1,np.log(h2.ask),np.log(1-h2.ask)),one=1.0)
        out['d_brier_vs_ask']=cluster_stat(x,'db','one'); out['d_logloss_vs_ask']=cluster_stat(x,'dl','one'); out['n_ask80']=len(h2)
    f=d[(np.minimum(d.pm,d.ask)>=.8)&(d.ask>=.825)]
    out['n_pass']=len(f); out['pass_games']=int(f.gid.nunique()) if len(f) else 0
    if len(f):
        f=f.assign(R=f.y-f.ask-FEE(f.ask),one=1.0)
        s=cluster_stat(f,'R','one'); s['roi']=cluster_stat(f,'R','ask'); s['hit']=float(f.y.mean()); s['mean_ask']=float(f.ask.mean()); s['mean_p']=float(f.pm.mean()); s['mean_R']=float(f.R.mean())
        # one-sided H0: R<=0 -> p = share of boot <=0
        s['p_one']=s['ple']; out['pass']=s
    return out
for vname,Aa in [('primary',Aprim),('S-DNP',Ad)]:
    R=rung_frames(R0,Aa,box_only=(vname=='primary')); RES['rungs'][vname]={}
    for mk in MKS:
        for arm in ARMS[mk]:
            RES['rungs'][vname][f'{mk}|{arm}']=rung_stats(rung_arm(R,mk,arm),vname)
    # ask-only baseline: any rung with ask in [.825,1)
    for mk in MKS:
        d=R[(R.market==mk)].copy(); d['pm']=d.ask
        d=d[(d.ask>=.825)&(d.ask<.99)]
        if len(d):
            d=d.assign(R=d.y-d.ask-FEE(d.ask),one=1.0,ea=d.y-d.ask)
            s=cluster_stat(d,'R','one'); s['hit']=float(d.y.mean());s['mean_ask']=float(d.ask.mean());s['n']=len(d);s['hit_minus_ask']=cluster_stat(d,'ea','one');s['games']=int(d.gid.nunique())
            RES['rungs'][vname][f'{mk}|ASK_ONLY']=s
fp={k:v['pass']['p_one'] for k,v in RES['rungs']['primary'].items() if v.get('n_pass',0)>=30 and 'pass' in v}
for k,h in holm(fp).items(): RES['rungs']['primary'][k]['pass']['holm']=round(h,4)
R=rung_frames(R0,Aprim,box_only=True); d=rung_arm(R,'player_receptions','LIVE'); d=d[d.line.notna()]
RES['rungs']['primary']['player_receptions|LIVE@anch']=rung_stats(d,'LIVE@anch')
RES['F2']['tested']=sorted(fp); RES['F2']['too_thin']=[k for k,v in RES['rungs']['primary'].items() if 'ASK_ONLY' not in k and v.get('n_pass',0)<30]
RES['paired_loss']={}
for vname in ['primary']:
    for mk in MKS:
        arms=ARMS[mk]; keys=None
        for arm in arms:
            a=legs_cache[(vname,mk,arm)]; k=set(zip(a.gid,a.pid,a.off)); keys=k if keys is None else keys&k
        for arm in arms:
            a=legs_cache[(vname,mk,arm)]; a=a[[kk in keys for kk in zip(a.gid,a.pid,a.off)]]
            RES['paired_loss'][f'{mk}|{arm}']=loss(a)
        RES['paired_loss'][f'{mk}|n_common']=len(keys)
RES['coverage']=dict(anchors_primary={mk:dict(n=int(((Aprim.market==mk)).sum()),games=int(Aprim[Aprim.market==mk].gid.nunique())) for mk in MKS},
  anchors_unmatched=A0.groupby(['market','asrc']).size().rename(lambda x:x).reset_index().values.tolist(),
  rungs_total=len(R0),rungs_games=int(R0.gid.nunique()),lead_med={mk:float(Aprim[Aprim.market==mk].lead_min.median()) for mk in MKS},
  n_books_share2=float((Aprim.n_books>=2).mean()),n_games_total_primary=int(Aprim.gid.nunique()))
json.dump(RES,open(D+'results.json','w'),indent=1,default=lambda o: float(o) if isinstance(o,(np.floating,np.integer)) else str(o))
print('done')
