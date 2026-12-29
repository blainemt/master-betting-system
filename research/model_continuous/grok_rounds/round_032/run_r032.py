#!/usr/bin/env python3
"""Round 032 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, json
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
d=pd.read_csv(H/'fills_struct.csv'); d['lM']=np.log(d.M); d['pairshare']=d.pairs/d.n
NB=2000; L=[]; J={}
dates=np.array(sorted(d.date.unique())); rng=np.random.default_rng(3232)
byd={k:np.flatnonzero(d.date.values==k) for k in dates}
def fit(cols,sub=None):
    idx=np.arange(len(d)) if sub is None else np.flatnonzero(sub)
    X=np.column_stack([np.ones(len(idx))]+[d[c].values[idx] for c in cols]); y=d.lM.values[idx]
    b=np.linalg.lstsq(X,y,rcond=None)[0]
    pos={v:i for i,v in enumerate(np.arange(len(d)))}
    B=[]
    for _ in range(NB):
        ii=np.concatenate([byd[k] for k in rng.choice(dates,len(dates))])
        if sub is not None: ii=ii[sub[ii]]
        Xb=np.column_stack([np.ones(len(ii))]+[d[c].values[ii] for c in cols])
        try: B.append(np.linalg.lstsq(Xb,d.lM.values[ii],rcond=None)[0])
        except Exception: pass
    B=np.array(B); return b,np.percentile(B,2.5,0),np.percentile(B,97.5,0),B
L.append(f'Fills {len(d)} on {len(dates)} dates; geo-mean M {np.exp(d.lM.mean()):.3f}')
L.append(f'Fills with >=1 repeated player: {int((d.pairs>0).sum())}/{len(d)}; excess legs {int(d.pairs.sum())}; pairs among fills with pairs: median {d[d.pairs>0].pairs.median():.0f}, max {d.pairs.max()}; fills with pairs/legs >= 0.25: {int((d.pairshare>=.25).sum())}')
L.append(f'Fills with NHL PTS+AST same-player pair: {int((d.nhlpairs>0).sum())}; NHL legs in fills median {d.nNHL.median():.0f}; max legs from one game: median {d.maxgame.median():.0f}, max {d.maxgame.max()}, >=25: {int((d.maxgame>=25).sum())}, >=20: {int((d.maxgame>=20).sum())}')
L.append(f'corr(pairs,maxgame) {d[["pairs","maxgame"]].corr().iloc[0,1]:.3f}; corr(pairs,legs) {d[["pairs","n"]].corr().iloc[0,1]:.3f}')
b0,lo0,hi0,_=fit(['n','maxgame','hasNHL'])
L.append('## Round-025 form refit: log M ~ 1 + legs + maxgame + hasNHL')
for nm,bb,l_,h_ in zip(['const','legs','maxgame','hasNHL'],b0,lo0,hi0): L.append(f'  {nm:8s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
fits={}
for nm,cols in [('pairs',['n','maxgame','hasNHL','pairs']),('pairshare',['n','maxgame','hasNHL','pairshare'])]:
    b,lo,hi,B=fit(cols); fits[nm]=(b,lo,hi)
    L.append(f'## Fit with {nm}: log M ~ 1 + legs + maxgame + hasNHL + {nm}')
    for c_,bb,l_,h_ in zip(['const']+cols,b,lo,hi): L.append(f'  {c_:9s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
b,lo,hi=fits['pairs']
e=b[-1]; call='MATTERS' if lo[-1]>0 else ('CHEAPER' if hi[-1]<0 else 'NO CLEAR EFFECT')
J['pairs_coef']=dict(e=float(e),ci=[float(lo[-1]),float(hi[-1])],call=call,per10=float(np.exp(10*e)))
L.append(f'pairs coefficient {e:+.4f} [{lo[-1]:+.4f}, {hi[-1]:+.4f}] per excess leg -> x{np.exp(10*e):.3f} [x{np.exp(10*lo[-1]):.3f}, x{np.exp(10*hi[-1]):.3f}] per 10 pairs -> {call}')
bs=fits['pairshare']; L.append(f'pairshare coefficient {bs[0][-1]:+.4f} [{bs[1][-1]:+.4f}, {bs[2][-1]:+.4f}]')
# NHL-only fills
sub=(d.hasNHL==1).values
bN,loN,hiN,_=fit(['n','maxgame','pairs'],sub)
L.append(f'## NHL-containing fills only (n {int(sub.sum())}, with pairs {int(((d.pairs>0)&(d.hasNHL==1)).sum())})')
for c_,bb,l_,h_ in zip(['const','legs','maxgame','pairs'],bN,loN,hiN): L.append(f'  {c_:9s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
# descriptive
L.append('## Median M / geo-mean M, fills with pairs vs without, by maxgame band')
d['band']=pd.cut(d.maxgame,[0,9,19,99],labels=['<10','10-19','20+'])
for bn,g in list(d.groupby('band',observed=True))+[('all',d)]:
    a=g[g.pairs>0]; o=g[g.pairs==0]
    L.append(f'  {bn:5s}: with pairs n {len(a)} geoM {np.exp(a.lM.mean()) if len(a) else float("nan"):.2f} | without n {len(o)} geoM {np.exp(o.lM.mean()) if len(o) else float("nan"):.2f}')
# ---------- re-price
def reprice(t,label,pairs_col='npairs'):
    out=[]
    cands=[('r021',np.exp(0.143+0.0097*t.legs)),('r025conc',np.exp(0.099+0.0063*t.legs+0.0156*t.maxgame+0.098))]
    for nm,ee in [('pairs point',e),('pairs CI lo',lo[-1]),('pairs CI hi',hi[-1])]:
        cands.append((nm,np.exp(b[0]+b[1]*t.legs+b[2]*t.maxgame+b[3]*1+ee*t[pairs_col])))
    res=[]
    dts=np.array(sorted(t.date.unique())); I=np.random.default_rng(3233).integers(0,len(dts),(NB,len(dts)))
    for nm,M in cands:
        pay=np.minimum(np.exp(t.lask)/M,1000.0); imp=1/pay
        a=pd.DataFrame({'date':t.date,'hit':t.hit,'imp':imp}).groupby('date')[['hit','imp']].sum().reindex(dts).fillna(0).values
        Sm=a[I].sum(1); r=Sm[:,0]/Sm[:,1]
        res.append(f'{nm} {t.hit.sum()/imp.sum():.2f} [{np.percentile(r,2.5):.2f}, {np.percentile(r,97.5):.2f}] (median M {np.median(M):.2f}, median payout {np.median(pay):.0f})')
        J.setdefault('reprice',{})[f'{label}|{nm}']=dict(R=float(t.hit.sum()/imp.sum()),ci=[float(np.percentile(r,2.5)),float(np.percentile(r,97.5))],medM=float(np.median(M)))
    return res
L.append('## Re-pricing paper stacks (R_adj = hits / sum 1/payout, date-clustered CI)')
t30=pd.read_csv(G/'round_030'/'tickets.csv'); t31=pd.read_csv(G/'round_031'/'tickets.csv')
L.append(f'ticket pairs (players with PTS+AST legs) means: '+' | '.join(f'{a_} {s.npairs.mean():.1f} (range {s.npairs.min()}-{s.npairs.max()})' for a_,s in t31.groupby('arm')))
for band in (250,500,1000):
    s=t31[t31.arm==f'G2@{band}']
    L.append(f'2-game NHL G2 {band}x (round 031 seed 31, n {len(s)}, pairs mean {s.npairs.mean():.1f}): '+' || '.join(reprice(s,f'G2@{band}')))
s=t31[t31.arm=='G3@1000']
L.append(f'3-game G3 1000x (round 031 seed 31, n {len(s)}, pairs mean {s.npairs.mean():.1f}): '+' || '.join(reprice(s,'G3@1000')))
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
