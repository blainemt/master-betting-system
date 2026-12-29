# Step 1: reproduction gate (fit 2023-24, score 2025) and frozen 2023-25 fits. No 2026 data touched.
import sys,json; sys.path.insert(0,'.')
import numpy as np,pandas as pd
sys.path.insert(0,'research/model_continuous/nfl_alt_dispersion_2026-12-04')
from lib import *
T=load_train(); out={'gate':{}, 'final':{}}
def legs(te,mk,sfun,ok):
    t=te[ok].copy(); rows=[]
    ps={}
    for off in OFFS[mk]:
        thr=np.floor(t.line.values)+1-off; m=thr>=1
        pm=sfun(np.maximum(thr,1)); rows.append(pd.DataFrame(dict(gid=t.gid.values,pid=t.pid.values,line=t.line.values,off=off,thr=thr,pm=pm,y=(t.actual.values>=thr).astype(int)))[m])
    a=pd.concat(rows); return a[(a.pm>=.70)&(a.pm<.999)]
def gapt(a):
    h=a[a.pm>=.8]; 
    gg=h.assign(e=h.y-h.pm).groupby('gid').agg(e=('e','sum'),n=('e','size'))
    gap=gg.e.sum()/gg.n.sum();G=len(gg);se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1))
    return dict(n=len(h),games=G,p=round(h.pm.mean(),4),hit=round(h.y.mean(),4),gap=round(gap,4),se=round(se,4))
def bands(a):
    r={}
    for lo,hi in [(.8,.85),(.85,.9),(.9,.95),(.95,1.0)]:
        h=a[(a.pm>=lo)&(a.pm<hi)]
        if len(h): r[f'{lo}-{hi}']=round(float((h.y-h.pm).mean()),4)
    return r
for mk,d in T.items():
    F24=fit_all(d,mk,[2023,2024]); te=d[d.season==2025]
    g={'fit2324':F24}
    arms=['NB_POOL']+([] if mk=='player_receptions' else ['NB_BUCK','GAMMA','LOGN'])
    ll={}
    for arm in arms:
        sfun,ok=price(te,mk,F24,arm); a=legs(te,mk,sfun,ok)
        g[arm]=dict(pooled_gap=gapt(a),bands=bands(a),logloss=float(-np.mean(np.where(a.y==1,np.log(a.pm),np.log(1-a.pm)))),n_all=len(a))
        ll[arm]=g[arm]['logloss']
        if arm=='NB_BUCK':
            sf2=lambda thr,s=sfun: np.clip(s(thr)-.03,0,1)
    if mk!='player_receptions':
        g['skew_choice']='GAMMA' if ll['GAMMA']<ll['LOGN'] else 'LOGN'
    out['gate'][mk]=g
    Ff=fit_all(d,mk,[2023,2024,2025]);
    if mk!='player_receptions': Ff['skew_choice']=g['skew_choice']
    out['final'][mk]=Ff
json.dump(out,open('research/model_continuous/nfl_alt_dispersion_2026-12-04/fits.json','w'),indent=1,default=float)
for mk in T:
    g=out['gate'][mk]; print(mk,'r2324',round(g['fit2324']['nb_pool'],2),g['fit2324'].get('nb_bucket'),'gamma',g['fit2324'].get('gamma_a'),'logn',g['fit2324'].get('logn_s'),'choice',g.get('skew_choice'))
    for arm in ['NB_POOL','NB_BUCK','GAMMA','LOGN']:
        if arm in g: print('  ',arm,g[arm]['pooled_gap'],g[arm]['bands'],round(g[arm]['logloss'],4))
    print('  FINAL',{k:v for k,v in out['final'][mk].items()})
