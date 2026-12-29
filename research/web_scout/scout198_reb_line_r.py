# Scout 198: read-only. Rebounds alt floors: per-main-line NB r (fit 2023-24 by likelihood, mu solved to no-vig p) vs artifact single r (0-10) vs flat haircut. Scored 2025.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=Q[Q.modal&(Q.market=='player_rebounds')]
d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_rebounds|')}
print('artifact r',art)
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(k),0.01); hi=np.full(len(k),60.0)
    for _ in range(45):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def nll(lr,x):
    r=np.full(len(x),np.exp(lr)); mu=solve(x.line.values,x.p.values,r)
    return -np.log(np.maximum(nbinom.pmf(x.actual.values.astype(int),r,r/(r+mu)),1e-12)).mean()
d['lb']=d.line.clip(upper=10.5)
tr=d[d.season<=2024]; R={}
for lb,x in tr.groupby('lb'):
    if len(x)<150: continue
    res=minimize_scalar(nll,bounds=(np.log(0.5),np.log(500)),args=(x,),method='bounded'); R[lb]=float(np.exp(res.x))
print('per-line r (train n):',{k:(round(v,2),int((tr.lb==k).sum())) for k,v in R.items()})
te=d[d.season==2025].copy(); te=te[te.lb.isin(R)]
te['r_art']=te.line.map(lambda l: art.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); te['r_line']=te.lb.map(R); te=te[te.r_art.notna()]
print('test NLL art %.5f  per-line %.5f'%(np.mean([nll(np.log(r),x) for r,x in []]) if False else 0, 0))
for col in ['r_art','r_line']:
    tot=0
    for lb,x in te.groupby('lb'): tot+=nll(np.log(x[col].iloc[0]),x)*len(x)
    print(col,'test NLL %.5f'%(tot/len(te)))
def legs(col):
    x=te.copy(); x['mu']=solve(x.line.values,x.p.values,x[col].values); out=[]
    for off in range(1,7):
        t=x.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t[col].values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); return a[(a.pm>0.5)&(a.pm<0.999)]
def rep(a,name):
    h=a[a.pm>=0.80].assign(g=lambda z: np.where(z.line<5,'low','high')); rows=[]
    for g,x in h.groupby('g'):
        gg=x.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z)))); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)); rows.append(dict(g=g,n=len(x),games=G,p=round(x.pm.mean(),4),hit=round(x.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    hb=h.assign(pb=pd.cut(h.pm,[0.8,0.9,0.95,1],right=False)).groupby(['g','pb'],observed=True).apply(lambda x: round(x.y.mean()-x.pm.mean(),4))
    print(f'== 2025 {name}: Brier all alts p>0.5 {((a.pm-a.y)**2).mean():.5f} n={len(a)}'); print(pd.DataFrame(rows).to_string(index=False)); print(hb.to_string())
A=legs('r_art'); rep(A,'artifact r')
# flat haircut fit on 2023-24 legs under artifact r (low lines only), applied to 2025
tr2=d[d.season<=2024].copy(); tr2['r_art']=tr2.line.map(lambda l: art.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); tr2=tr2[tr2.r_art.notna()]
te_bak=te; te=tr2; At=legs('r_art'); te=te_bak
ht=At[(At.pm>=0.8)]; hc={g:float((x.y-x.pm).mean()) for g,x in ht.groupby(np.where(ht.line<5,'low','high'))}; print('train 2023-24 gap by group (haircut):',{k:round(v,4) for k,v in hc.items()})
Ah=A.copy(); Ah['pm']=Ah.pm+np.where(Ah.line<5,hc['low'],hc['high']); rep(Ah,'artifact r + train haircut')
rep(legs('r_line'),'per-line r')
