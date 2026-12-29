#!/usr/bin/env python3
"""Round 033 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, json
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
d=pd.read_csv(H/'fills_sides.csv'); d['lM']=np.log(d.M)
# secondary: max NO / YES legs in any one game -- recompute from legs
import json as js, collections
rows=[js.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl') if l.strip()]
def num(x):
    try: x=float(x); return x if np.isfinite(x) else None
    except Exception: return None
by=collections.defaultdict(list)
for r in rows:
    k=r.get('ticker') or r.get('market_ticker') or r.get('mve')
    if k and str(k).startswith('KXMVE'): by[k].append(r)
sec={}
for k in d.k:
    for r in by[k]:
        L=r.get('legs')
        if not isinstance(L,list) or not L: continue
        ids=[];ok=True
        for l in L:
            if not isinstance(l,dict): ok=False; break
            a=None
            for key in ('side_ask','ask_at_place','ask','live_ask','yes_ask'):
                v=num(l.get(key))
                if v is not None and v>0: a=v; break
            t=l.get('market_ticker') or l.get('ticker') or (l.get('leg') or '').rsplit(':',1)[0]
            sd=l.get('side') or ((l.get('leg') or '').rsplit(':',1)[-1] if l.get('leg') else None)
            if a is None or not t: ok=False; break
            ids.append((t,str(sd).lower()))
        if not ok: continue
        gn=collections.Counter(t.split('-')[1] for t,s in ids if s=='no'); gy=collections.Counter(t.split('-')[1] for t,s in ids if s=='yes')
        sec[k]=(max(gn.values()) if gn else 0, max(gy.values()) if gy else 0); break
d['maxNO_any']=d.k.map(lambda k:sec[k][0]); d['maxYES_any']=d.k.map(lambda k:sec[k][1])
NB=2000; L=[]; J={}
dates=np.array(sorted(d.date.unique())); rng=np.random.default_rng(3333); byd={k:np.flatnonzero(d.date.values==k) for k in dates}
def fit(cols):
    X=np.column_stack([np.ones(len(d))]+[d[c].values for c in cols]); b=np.linalg.lstsq(X,d.lM,rcond=None)[0]; B=[]
    for _ in range(NB):
        ii=np.concatenate([byd[k] for k in rng.choice(dates,len(dates))])
        B.append(np.linalg.lstsq(X[ii],d.lM.values[ii],rcond=None)[0])
    B=np.array(B); return b,np.percentile(B,2.5,0),np.percentile(B,97.5,0),B
L.append(f'Fills {len(d)}; most-loaded game all NO {int((d.maxg_no==d.maxgame).sum())}, all YES {int((d.maxg_yes==d.maxgame).sum())}, mixed {int(((d.maxg_no>0)&(d.maxg_yes>0)).sum())}; max NO in most-loaded game {d.maxg_no.max()}, max YES {d.maxg_yes.max()}')
F={}
for nm,cols in [('F0',['n','maxgame','hasNHL','pairs']),('F1',['n','maxg_no','maxg_yes','hasNHL','pairs']),('F2',['n','maxNO_any','maxYES_any','hasNHL','pairs'])]:
    b,lo,hi,B=fit(cols); F[nm]=(b,lo,hi,B,cols)
    L.append(f'## {nm}: log M ~ 1 + '+' + '.join(cols))
    for c_,bb,l_,h_ in zip(['const']+cols,b,lo,hi): L.append(f'  {c_:10s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
b,lo,hi,B,cols=F['F1']; i_no=1+cols.index('maxg_no'); i_yes=1+cols.index('maxg_yes')
diff=B[:,i_no]-B[:,i_yes]; dl,dh=np.percentile(diff,[2.5,97.5])
SIDE=not (dl<=0<=dh)
f0=F['F0']; mg0=f0[0][2]
L.append(f'maxg_no − maxg_yes = {b[i_no]-b[i_yes]:+.4f} [{dl:+.4f}, {dh:+.4f}] -> {"SIDE DIFFERS" if SIDE else "NO SIDE DIFFERENCE"}')
L.append(f'F0 maxgame {mg0:+.4f}; F1 maxg_no {b[i_no]:+.4f} [{lo[i_no]:+.4f}, {hi[i_no]:+.4f}]')
J['fits']={nm:dict(cols=F[nm][4],b=list(map(float,F[nm][0])),lo=list(map(float,F[nm][1])),hi=list(map(float,F[nm][2]))) for nm in F}
J['side']=dict(diff=float(b[i_no]-b[i_yes]),ci=[float(dl),float(dh)],differs=SIDE)
# descriptive: geo M by side composition of most-loaded game, concentrated fills
d['comp']=np.where((d.maxg_no>0)&(d.maxg_yes>0),'mixed',np.where(d.maxg_no==d.maxgame,'allNO','allYES'))
for (bn,cp),g in d[d.maxgame>=5].groupby([pd.cut(d.maxgame,[4,9,99],labels=['5-9','10+']),  'comp'],observed=True):
    L.append(f'  maxgame {bn} {cp}: n {len(g)} geoM {np.exp(g.lM.mean()):.2f} median legs {g.n.median():.0f} median pairs {g.pairs.median():.0f}')
# re-price
t=pd.read_csv(G/'round_031'/'tickets.csv')
def price(s,kind):
    if kind=='r021': M=np.exp(0.143+0.0097*s.legs)
    elif kind=='r025': M=np.exp(0.099+0.0063*s.legs+0.0156*s.maxgame+0.098)
    elif kind=='r032': bb=f0[0]; M=np.exp(bb[0]+bb[1]*s.legs+bb[2]*s.maxgame+bb[3]+bb[4]*s.npairs)
    elif kind=='F1': M=np.exp(b[0]+b[1]*s.legs+b[i_no]*s.maxgame+b[4]+b[5]*s.npairs)
    elif kind=='F1 no lo': M=np.exp(b[0]+b[1]*s.legs+lo[i_no]*s.maxgame+b[4]+b[5]*s.npairs)
    elif kind=='F1 no hi': M=np.exp(b[0]+b[1]*s.legs+hi[i_no]*s.maxgame+b[4]+b[5]*s.npairs)
    return np.minimum(np.exp(s.lask)/M,1000.0), M
L.append('## Re-pricing (R_adj, date-clustered CI)')
KINDS=['r021','r025','r032','F1','F1 no lo','F1 no hi']
P={}
for arm in ['G2@250','G2@500','G2@1000','G3@1000']:
    s=t[t.arm==arm].copy(); dts=np.array(sorted(s.date.unique())); I=np.random.default_rng(3334).integers(0,len(dts),(NB,len(dts)))
    row=[]
    for kd in KINDS:
        pay,M=price(s,kd); P[(arm,kd)]=pay; imp=1/pay
        a=pd.DataFrame({'date':s.date,'hit':s.hit,'imp':imp}).groupby('date')[['hit','imp']].sum().reindex(dts).fillna(0).values
        Sm=a[I].sum(1); r=Sm[:,0]/Sm[:,1]
        row.append(f'{kd} {s.hit.sum()/imp.sum():.2f} [{np.percentile(r,2.5):.2f}, {np.percentile(r,97.5):.2f}] (med M {np.median(M):.2f})')
        J.setdefault('reprice',{})[f'{arm}|{kd}']=dict(R=float(s.hit.sum()/imp.sum()),ci=[float(np.percentile(r,2.5)),float(np.percentile(r,97.5))],medM=float(np.median(M)))
    L.append(f'{arm} (n {len(s)}): '+' || '.join(row))
L.append('## G3@1000x − G2@500x paired $1 P&L under each markup (round 031 seed 31)')
a_=t[t.arm=='G3@1000'].set_index(['date','draw']); n_=t[t.arm=='G2@500'].set_index(['date','draw'])
dts=np.array(sorted(t.date.unique())); I=np.random.default_rng(3335).integers(0,len(dts),(NB,len(dts)))
for kd in ['r021','r025','r032','F1']:
    pa=pd.Series(np.asarray(P[('G3@1000',kd)]),index=t[t.arm=='G3@1000'].set_index(['date','draw']).index); pn=pd.Series(np.asarray(P[('G2@500',kd)]),index=n_.index)
    wa=pd.DataFrame({'pnl':a_.hit*pa-1}); wn=pd.DataFrame({'pnl':n_.hit*pn-1})
    for lab,how in [('both built','inner'),('per attempt','outer')]:
        w=wa.join(wn,lsuffix='_q',rsuffix='_n',how=how).fillna(-0.0)
        if how=='outer': w=w.fillna(0.0)
        w=w.reset_index(); w['dd']=w.pnl_q.fillna(0)-w.pnl_n.fillna(0)
        aa=w.groupby('date').dd.sum().reindex(dts).fillna(0).values; c=w.groupby('date').size().reindex(dts).fillna(0).values
        Sm=aa[I].sum(1)/np.maximum(c[I].sum(1),1)
        L.append(f'  {kd} [{lab}]: n {len(w)} diff {w.dd.mean():+.2f} [{np.percentile(Sm,2.5):+.2f}, {np.percentile(Sm,97.5):+.2f}]')
        J.setdefault('cmp',{})[f'{kd}|{lab}']=dict(diff=float(w.dd.mean()),ci=[float(np.percentile(Sm,2.5)),float(np.percentile(Sm,97.5))])
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
