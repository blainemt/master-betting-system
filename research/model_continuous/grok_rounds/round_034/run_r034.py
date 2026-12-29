#!/usr/bin/env python3
"""Round 034 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, json
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['lM']=np.log(d.M); d['q']=d['prod']
d['FD']=np.maximum(0,-np.log(d.q/0.001)); d['near']=(d.q<0.002).astype(float)
NB=2000; L=[]; J={}
dates=np.array(sorted(d.date.unique())); rng=np.random.default_rng(3434); byd={k:np.flatnonzero(d.date.values==k) for k in dates}
def fit(cols,sub=None):
    idx=np.arange(len(d)) if sub is None else np.flatnonzero(sub)
    X=np.column_stack([np.ones(len(idx))]+[d[c].values[idx] for c in cols]); b=np.linalg.lstsq(X,d.lM.values[idx],rcond=None)[0]; B=[]
    for _ in range(NB):
        ii=np.concatenate([byd[k] for k in rng.choice(dates,len(dates))])
        if sub is not None: ii=ii[sub[ii]]
        if len(ii)<len(cols)+2: continue
        Xb=np.column_stack([np.ones(len(ii))]+[d[c].values[ii] for c in cols]); B.append(np.linalg.lstsq(Xb,d.lM.values[ii],rcond=None)[0])
    B=np.array(B); return b,np.percentile(B,2.5,0),np.percentile(B,97.5,0)
L.append(f'Fills {len(d)}; implied q < 0.001: {int((d.q<0.001).sum())}, q < 0.002: {int((d.q<0.002).sum())}; px <= 0.001: {int((d.px<=0.001001).sum())}, px < 0.001: {int((d.px<0.00099).sum())}; corr(FD, legs) {d[["FD","n"]].corr().iloc[0,1]:.2f}, corr(FD, maxgame) {d[["FD","maxgame"]].corr().iloc[0,1]:.2f}')
fl=d[d.q<0.001]; L.append(f'Mechanical: of {len(fl)} fills with q < 0.001, {int((fl.px>=0.000999).sum())} priced at/above 0.001; share with M >= 0.001/q: {float((fl.M>=0.001/fl.q-1e-9).mean()):.2f}')
F={}
for nm,cols,sub in [('F032',['n','maxgame','hasNHL','pairs'],None),('F034',['n','maxgame','hasNHL','pairs','FD'],None),('Fnear',['n','maxgame','hasNHL','pairs','near'],None),('Fq005',['n','maxgame','hasNHL','pairs','FD'],(d.q<0.005).values)]:
    b,lo,hi=fit(cols,sub); F[nm]=(b,lo,hi,cols)
    L.append(f'## {nm}: log M ~ 1 + '+' + '.join(cols)+(f' (fills q<0.005, n {int(sub.sum())})' if sub is not None else ''))
    for c_,bb,l_,h_ in zip(['const']+cols,b,lo,hi): L.append(f'  {c_:8s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
b,lo,hi,cols=F['F034']; iF=cols.index('FD')+1
call='FLOOR EFFECT' if lo[iF]>0 else ('LOWER NEAR FLOOR' if hi[iF]<0 else 'NO CLEAR FLOOR EFFECT')
L.append(f'FD coefficient {b[iF]:+.4f} [{lo[iF]:+.4f}, {hi[iF]:+.4f}] -> {call}; at FD = ln(2) (q = 0.0005) markup x{np.exp(b[iF]*np.log(2)):.3f}')
J['fits']={nm:dict(cols=F[nm][3],b=list(map(float,F[nm][0])),lo=list(map(float,F[nm][1])),hi=list(map(float,F[nm][2]))) for nm in F}; J['call']=call
# ---------- re-price
t=pd.read_csv(G/'round_031'/'tickets.csv')
b0=F['F032'][0]
def price(s,kind):
    q=np.exp(-s.lask.values)
    if kind=='r032': lM=b0[0]+b0[1]*s.legs+b0[2]*s.maxgame+b0[3]+b0[4]*s.npairs
    else:
        ee={'F034':b[iF],'F034 lo':lo[iF],'F034 hi':hi[iF]}[kind]
        FD=np.maximum(0,-np.log(q/0.001)); lM=b[0]+b[1]*s.legs.values+b[2]*s.maxgame.values+b[3]+b[4]*s.npairs.values+ee*FD
    p=np.maximum(q*np.exp(lM),0.001); return np.minimum(1/p,1000.0), p, np.exp(lM)
L.append('## Re-pricing (price floored at $0.001; R_adj, date-clustered CI)')
P={}
for arm in ['G2@250','G2@500','G2@1000','G3@1000']:
    s=t[t.arm==arm].copy(); dts=np.array(sorted(s.date.unique())); I=np.random.default_rng(3435).integers(0,len(dts),(NB,len(dts)))
    row=[]
    for kd in ['r032','F034','F034 lo','F034 hi']:
        pay,p,M=price(s,kd); P[(arm,kd)]=pay; imp=1/pay
        a=pd.DataFrame({'date':s.date.values,'hit':s.hit.values,'imp':imp}).groupby('date')[['hit','imp']].sum().reindex(dts).fillna(0).values
        Sm=a[I].sum(1); r=Sm[:,0]/Sm[:,1]
        row.append(f'{kd} {s.hit.sum()/imp.sum():.2f} [{np.percentile(r,2.5):.2f}, {np.percentile(r,97.5):.2f}] (med M {np.median(M):.2f}, med payout {np.median(pay):.0f}, pinned at floor {float((p<=0.0010001).mean()):.2f})')
        J.setdefault('reprice',{})[f'{arm}|{kd}']=dict(R=float(s.hit.sum()/imp.sum()),ci=[float(np.percentile(r,2.5)),float(np.percentile(r,97.5))],medM=float(np.median(M)),pinned=float((p<=0.0010001).mean()))
    L.append(f'{arm} (n {len(s)}, median implied {np.median(np.exp(-s.lask)):.5f}): '+' || '.join(row))
L.append('## G3@1000x − G2@500x paired $1 P&L (round 031 seed 31)')
a_=t[t.arm=='G3@1000'].set_index(['date','draw']); n_=t[t.arm=='G2@500'].set_index(['date','draw'])
dts=np.array(sorted(t.date.unique())); I=np.random.default_rng(3436).integers(0,len(dts),(NB,len(dts)))
for kd in ['r032','F034']:
    pa=pd.Series(np.asarray(P[('G3@1000',kd)]),index=a_.index); pn=pd.Series(np.asarray(P[('G2@500',kd)]),index=n_.index)
    wa=pd.DataFrame({'pnl':a_.hit*pa-1}); wn=pd.DataFrame({'pnl':n_.hit*pn-1})
    for lab,how in [('both built','inner'),('per attempt','outer')]:
        w=wa.join(wn,lsuffix='_q',rsuffix='_n',how=how).fillna(0.0).reset_index(); w['dd']=w.pnl_q-w.pnl_n
        aa=w.groupby('date').dd.sum().reindex(dts).fillna(0).values; c=w.groupby('date').size().reindex(dts).fillna(0).values
        Sm=aa[I].sum(1)/np.maximum(c[I].sum(1),1)
        L.append(f'  {kd} [{lab}]: n {len(w)} diff {w.dd.mean():+.2f} [{np.percentile(Sm,2.5):+.2f}, {np.percentile(Sm,97.5):+.2f}]')
        J.setdefault('cmp',{})[f'{kd}|{lab}']=dict(diff=float(w.dd.mean()),ci=[float(np.percentile(Sm,2.5)),float(np.percentile(Sm,97.5))])
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
