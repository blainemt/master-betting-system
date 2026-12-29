#!/usr/bin/env python3
"""Round 035 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, json, collections
from pathlib import Path
from scipy.optimize import minimize
from scipy.stats import norm
H=Path(__file__).resolve().parent; G=H.parent; MB=Path('/workspace/master-betting')
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lpx']=np.log(d.px); d['lq']=np.log(d.q); d['lM']=np.log(d.M)
NB=2000; L=[]; J={}
C=np.log(0.001)
cols=['n','maxgame','hasNHL','pairs','lq']
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in cols]); y=d.lpx.values
cens=(d.px<=0.001001).values
def tobit(X,y,cens):
    k=X.shape[1]
    def nll(th):
        b=th[:k]; s=np.exp(th[k]); mu=X@b
        ll=np.where(cens, norm.logcdf((C-mu)/s), norm.logpdf((y-mu)/s)-np.log(s))
        return -ll.sum()
    b0=np.linalg.lstsq(X[~cens],y[~cens],rcond=None)[0]; th0=np.r_[b0,np.log(np.std(y[~cens]-X[~cens]@b0))]
    r=minimize(nll,th0,method='Nelder-Mead',options=dict(maxiter=20000,xatol=1e-7,fatol=1e-9))
    r=minimize(nll,r.x,method='BFGS')
    return r.x[:k],np.exp(r.x[k]),r.success
bc,sig,ok=tobit(X,y,cens)
dates=np.array(sorted(d.date.unique())); rng=np.random.default_rng(3535); byd={k:np.flatnonzero(d.date.values==k) for k in dates}
B=[]
for _ in range(400):
    ii=np.concatenate([byd[k] for k in rng.choice(dates,len(dates))])
    try:
        bb,ss,okk=tobit(X[ii],y[ii],cens[ii])
        if okk or np.isfinite(bb).all(): B.append(np.r_[bb,ss])
    except Exception: pass
B=np.array(B); lo=np.percentile(B,2.5,0); hi=np.percentile(B,97.5,0)
L.append(f'Fills {len(d)}; censored (px <= 0.001) {int(cens.sum())}; Tobit converged {ok}; bootstrap fits {len(B)}')
L.append('## Censored (Tobit) model of ln(fill price): latent ln px* = a + legs + maxgame + hasNHL + pairs + ln(q)')
for c_,bb,l_,h_ in zip(['const']+cols+['sigma'],np.r_[bc,sig],lo,hi): L.append(f'  {c_:8s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
iq=cols.index('lq')+1
L.append(f'ln(q) coefficient {bc[iq]:+.3f} [{lo[iq]:+.3f}, {hi[iq]:+.3f}] (1 = markup independent of price level)')
J['tobit']=dict(b=list(map(float,bc)),sigma=float(sig),lo=list(map(float,lo)),hi=list(map(float,hi)))
# mechanical-floor model: round-032 form on unfloored fills
unf=~cens
Xu=np.column_stack([np.ones(unf.sum()),d.n[unf],d.maxgame[unf],d.hasNHL[unf],d.pairs[unf]]); bu=np.linalg.lstsq(Xu,d.lM[unf],rcond=None)[0]
Bu=[]
for _ in range(NB):
    ii=np.concatenate([byd[k] for k in rng.choice(dates,len(dates))]); ii=ii[unf[ii]]
    Xb=np.column_stack([np.ones(len(ii)),d.n.values[ii],d.maxgame.values[ii],d.hasNHL.values[ii],d.pairs.values[ii]]); Bu.append(np.linalg.lstsq(Xb,d.lM.values[ii],rcond=None)[0])
Bu=np.array(Bu)
L.append(f'## M_base: round-032 form OLS on unfloored fills (px > 0.001, n {int(unf.sum())})')
for c_,bb,l_,h_ in zip(['const','legs','maxgame','hasNHL','pairs'],bu,np.percentile(Bu,2.5,0),np.percentile(Bu,97.5,0)): L.append(f'  {c_:8s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
J['mbase']=list(map(float,bu))
# round-032 all fills and round-034 FD fit
Xa=np.column_stack([np.ones(len(d)),d.n,d.maxgame,d.hasNHL,d.pairs]); b32=np.linalg.lstsq(Xa,d.lM,rcond=None)[0]
d['FD']=np.maximum(0,-np.log(d.q/0.001)); Xf=np.column_stack([Xa,d.FD]); b34=np.linalg.lstsq(Xf,d.lM,rcond=None)[0]
# implied maker markup below floor: compare observed vs models for censored fills
cf=d[cens]
mb=np.exp(bu[0]+bu[1]*cf.n+bu[2]*cf.maxgame+bu[3]*cf.hasNHL+bu[4]*cf.pairs)
L.append(f'Censored fills (n {len(cf)}): median observed M {cf.M.median():.2f}; median M_base (unfloored fit) {np.median(mb):.2f}; median mechanical floor 0.001/q {np.median(0.001/cf.q):.2f}; median px {cf.px.median():.4f}; median q {cf.q.median():.5f}')
# ---------- artifact audit
rows=[json.loads(l) for l in open(MB/'data/real_kalshi_combos.jsonl') if l.strip()]
low=d[d.px<0.00099]; by=collections.defaultdict(list)
for r in rows:
    k=r.get('ticker') or r.get('market_ticker') or r.get('mve')
    if k in set(low.k): by[k].append(r)
L.append(f'## Audit: {len(low)} fills with px < $0.001')
aud=[]
for _,x in low.sort_values('date').iterrows():
    r0=next((r for r in by[x.k] if r.get('cost') is not None and r.get('contracts')),None)
    yp=r0.get('yes_price') if r0 else None; cost=r0.get('cost') if r0 else None; ct=r0.get('contracts') if r0 else None; fe=r0.get('fees') if r0 else None
    frac=(abs(float(ct)-round(float(ct)))>1e-6) if ct else None
    aud.append(dict(date=x.date,k=x.k[-10:],px=round(x.px,5),q=round(x.q,5),yes_price=yp,cost=cost,contracts=ct,fees=fe,frac=frac,cost_over_ct=round(cost/ct,6) if cost and ct else None,mode=r0.get('mode') if r0 else None,src=r0.get('source') if r0 else None))
A=pd.DataFrame(aud); L.append(A.to_string(index=False))
L.append(f'fractional contracts: {int(A.frac.fillna(False).sum())}/{len(A)}; cost/contracts == px: {int(np.isclose(A.cost_over_ct.astype(float),A.px,atol=2e-5).sum())}/{len(A)}; fees recorded separately: {int(A.fees.notna().sum())}/{len(A)}; dates {A.date.value_counts().to_dict()}')
# all fills: distribution of px near floor
L.append(f'px values in (0.001, 0.0011]: {int(((d.px>0.001001)&(d.px<=0.0011)).sum())}; px == 0.001: {int(np.isclose(d.px,0.001,atol=1e-6).sum())}')
# ---------- re-price
t=pd.read_csv(G/'round_031'/'tickets.csv')
def price(s,kind):
    q=np.exp(-s.lask.values); n=s.legs.values; mg=s.maxgame.values; pr=s.npairs.values
    if kind=='R032': M=np.exp(b32[0]+b32[1]*n+b32[2]*mg+b32[3]+b32[4]*pr); p=q*M
    elif kind=='R034': FD=np.maximum(0,-np.log(q/0.001)); M=np.exp(b34[0]+b34[1]*n+b34[2]*mg+b34[3]+b34[4]*pr+b34[5]*FD); p=q*M
    elif kind=='MECH': M=np.exp(bu[0]+bu[1]*n+bu[2]*mg+bu[3]+bu[4]*pr); p=q*M
    elif kind=='CENS': M=np.exp(bc[0]+bc[1]*n+bc[2]*mg+bc[3]+bc[4]*pr+(bc[iq]-1)*np.log(q)); p=q*M
    p=np.maximum(p,0.001); return np.minimum(1/p,1000.0),p,M
L.append('## Re-pricing (price floored at $0.001; R_adj, date-clustered CI)')
for arm in ['G2@250','G2@500','G2@1000','G3@1000']:
    s=t[t.arm==arm].copy(); dts=np.array(sorted(s.date.unique())); I=np.random.default_rng(3536).integers(0,len(dts),(NB,len(dts)))
    row=[]
    for kd in ['R032','R034','MECH','CENS']:
        pay,p,M=price(s,kd); imp=1/pay
        a=pd.DataFrame({'date':s.date.values,'hit':s.hit.values,'imp':imp}).groupby('date')[['hit','imp']].sum().reindex(dts).fillna(0).values
        Sm=a[I].sum(1); r=Sm[:,0]/Sm[:,1]
        row.append(f'{kd} {s.hit.sum()/imp.sum():.2f} [{np.percentile(r,2.5):.2f}, {np.percentile(r,97.5):.2f}] (med maker M {np.median(M):.2f}, med payout {np.median(pay):.0f}, pinned {float((p<=0.0010001).mean()):.2f})')
        J.setdefault('reprice',{})[f'{arm}|{kd}']=dict(R=float(s.hit.sum()/imp.sum()),ci=[float(np.percentile(r,2.5)),float(np.percentile(r,97.5))])
    L.append(f'{arm} (n {len(s)}): '+' || '.join(row))
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
