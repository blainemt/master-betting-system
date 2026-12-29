#!/usr/bin/env python3
"""Round 042 scoring across markups. See PREREG.md."""
import numpy as np, pandas as pd, json
from pathlib import Path
H=Path(__file__).resolve().parent; NB=2000; L=[]; J={}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
MKS=['FIT','ZERO','CORR','CORRH']; T={m:pd.read_csv(H/f'tickets_{m}.csv') for m in MKS}
S={m:pd.read_csv(H/f'seed_tickets_{m}.csv') for m in MKS}; FE={m:pd.read_csv(H/f'feas_{m}.csv') for m in MKS}
JOBS=[('G2',50),('G2',100),('G2',250),('G3',500),('G3',1000)]
def paired(t,b,band):
    s=t[(t.build==b)&(t.band==band)]
    x=s[s.arm=='CAP'].set_index(['date','draw'])[['pnl','hit','legs','npairs']]; y=s[s.arm=='BASE'].set_index(['date','draw'])[['pnl','hit','legs','npairs']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def dboot(w,seed=4239):
    dm=w.groupby('date').d.mean(); v=dm.values; I=np.random.default_rng(seed).integers(0,len(v),(NB,len(v))); bm=v[I].mean(1)
    return float(v.mean()),pct(bm,2.5),pct(bm,97.5),dm
def tboot(w,seed=4238):
    dates=np.array(sorted(w.date.unique())); I=np.random.default_rng(seed).integers(0,len(dates),(NB,len(dates)))
    a=w.groupby('date').d.sum().reindex(dates).values; c=w.groupby('date').size().reindex(dates).values
    Sm=a[I].sum(1)/c[I].sum(1); return float(w.d.mean()),pct(Sm,2.5),pct(Sm,97.5)
def rstat(s):
    dates=np.array(sorted(s.date.unique())); I=np.random.default_rng(4237).integers(0,len(dates),(NB,len(dates)))
    a=s.groupby('date')[['hit','imp']].sum().reindex(dates).values; Sm=a[I].sum(1); r=Sm[:,0]/Sm[:,1]
    return a[:,0].sum()/a[:,1].sum(),pct(r,2.5),pct(r,97.5)
L.append('## Arms per markup (seed 42)')
L.append('| markup | shape | arm | built | tickets | legs | pairs | hit rate (hits, dates) | median pay | R_adj [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|---|')
for m in MKS:
    for b,band in JOBS:
        for arm in ('BASE','CAP'):
            s=T[m][(T[m].build==b)&(T[m].band==band)&(T[m].arm==arm)]; f=FE[m]; br=float(f[(f.build==b)&(f.band==band)&(f.arm==arm)].built.mean())
            R,lo,hi=rstat(s); J.setdefault('arms',{})[f'{m}|{b}{band}|{arm}']=dict(built=br,n=len(s),hit=float(s.hit.mean()),R=float(R),ci=[lo,hi])
            L.append(f'| {m} | {b} {band}x | {arm} | {br:.2f} | {len(s)} | {s.legs.mean():.1f} | {s.npairs.mean():.1f} | {s.hit.mean():.4f} ({int(s.hit.sum())}, {s[s.hit==1].date.nunique()}) | {s.pay.median():.0f} | {R:.2f} [{lo:.2f}, {hi:.2f}] |')
L.append('## CAP − BASE, $1 P&L, both built (date-equal primary; ticket-weighted shown)')
res={}
for b,band in JOBS:
    for m in MKS:
        w=paired(T[m],b,band)
        if len(w)==0:
            res[(b,band,m)]=dict(diff=float('nan'),ci=[float('nan')]*2,empty=True); J.setdefault('cmp',{})[f'{b}{band}|{m}']=dict(n=0)
            nb=int(((T[m].build==b)&(T[m].band==band)&(T[m].arm=='BASE')).sum()); npr=int(((T[m].build==b)&(T[m].band==band)&(T[m].arm=='PAIR')).sum())
            L.append(f'{b} {band}x [{m}]: no matched tickets (BASE built {nb}, PAIR built {npr}) EMPTY'); continue
        mm,lo,hi,dm=dboot(w); tm,tl,th=tboot(w)
        hd=len(set(w[w.hit_a==1].date)|set(w[w.hit_b==1].date))
        lo_=[float(dm.drop(x).mean()) for x in dm.index]; topd=dm.idxmax() if mm>=0 else dm.idxmin(); topsh=float(dm[topd]/dm.sum()) if dm.sum()!=0 else float('nan')
        empty=len(w)<500 or hd<3
        seeds=''
        if m in S:
            sd=[float(paired(S[m][S[m].seed==k],b,band).groupby('date').d.mean().mean()) for k in range(4201,4206)]
            seeds=' seeds '+' '.join(f'{v:+.2f}' for v in sd)+(' SIGN-STABLE' if sum(np.sign(v)==np.sign(mm) for v in sd)>=4 else ' UNSTABLE')
        res[(b,band,m)]=dict(diff=mm,ci=[lo,hi],empty=empty)
        J.setdefault('cmp',{})[f'{b}{band}|{m}']=dict(n=len(w),dates=len(dm),diff=mm,ci=[lo,hi],tw=[tm,tl,th],hitdates=hd,loso=[min(lo_),max(lo_)],top=[str(topd),topsh],dlegs=float((w.legs_a-w.legs_b).mean()),dpairs=float((w.npairs_a-w.npairs_b).mean()),seeds=seeds)
        L.append(f'{b} {band}x [{m}]: n {len(w)} on {len(dm)} dates; date-equal {mm:+.3f} [{lo:+.3f}, {hi:+.3f}]; ticket-weighted {tm:+.3f} [{tl:+.3f}, {th:+.3f}]; hit dates {hd}{" EMPTY" if empty else ""}; LOSO [{min(lo_):+.3f}, {max(lo_):+.3f}]; top {topd} {topsh:.2f}; Δlegs {(w.legs_a-w.legs_b).mean():+.1f}, Δpairs {(w.npairs_a-w.npairs_b).mean():+.1f};{seeds}')
    f=res[(b,band,'FIT')]; z=res[(b,band,'ZERO')]
    if f['empty'] or z['empty']: call='EMPTY'
    elif f['ci'][0]>0 and z['ci'][0]>0: call='SUPPORTED (both markups)'
    elif f['ci'][1]<0 and z['ci'][1]<0: call='REFUTED (both markups)'
    else:
        fails=[m for m,x in (('FIT',f),('ZERO',z)) if not x['ci'][0]>0]; call=f'NOT SUPPORTED (fails under {", ".join(fails)})'
    if call.startswith('SUPPORTED'):
        rob=True
        for m in ('CORRH','CORR'):
            x=res[(b,band,m)]; f=FE[m]; bb=float(f[(f.build==b)&(f.band==band)&(f.arm=='BASE')].built.mean())
            capR=J['arms'][f'{m}|{b}{band}|CAP']
            ok=(not x['empty'] and x['ci'][0]>0) or (bb<0.10 and capR['n']>0 and capR['ci'][0]>1)
            rob=rob and ok
        if rob: call+=' + ROBUST'
    J.setdefault('calls',{})[f'{b}{band}']=call
    L.append(f'   => PRIMARY {b} {band}x call: {call}')
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
