# Scout 208: read-only. NBA alt floors vs cross-book line disagreement at near-close (quotes_nba.pkl).
# Q1: is the modal-consensus floor p worse calibrated when off-modal books sit BELOW (or above) the modal line?
# Q2: does a mean fitted from ALL books' lines+prices (not modal only) give better-calibrated floor p (Brier/gap)?
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)].copy()
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def rfor(m,line):
    b=int(min(line//10,3 if m=='player_points' else 1 if m in('player_assists','player_rebounds') else 0))*10
    k=f'nba|PROP:{m}|{b}:{b+10}'; return P[k]['dispersion'] if k in P else P[f'nba|PROP:{m}|0:10']['dispersion']
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.01); hi=np.full(len(p),80.0)
    for _ in range(60):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
key=['gid','pid','market']
mod=Q[Q.modal].groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),psd=('p_over_nv','std'),nmb=('book','nunique')).reset_index()
mod['r']=[rfor(m,l) for m,l in zip(mod.market,mod.line)]; mod['mu_mod']=solve(mod.line.values,mod.p.values,mod.r.values)
# per-row mu using that row's own line and price, same r as modal line bucket
Q=Q.merge(mod[key+['line','r']].rename(columns={'line':'mline'}),on=key)
Q['mu_row']=solve(Q.line.values,Q.p_over_nv.values,Q.r.values)
agg=Q.groupby(key).agg(mu_all=('mu_row','mean'),).reset_index()
off=Q[~Q.modal]; lo=off[off.line<off.mline].groupby(key).book.nunique().rename('n_lo'); hi=off[off.line>off.mline].groupby(key).book.nunique().rename('n_hi')
d=mod.merge(agg[key+['mu_all']],on=key).merge(lo,on=key,how='left').merge(hi,on=key,how='left').fillna({'n_lo':0,'n_hi':0})
d['sk']=np.where((d.n_lo>0)&(d.n_hi==0),'off_below',np.where((d.n_hi>0)&(d.n_lo==0),'off_above',np.where(d.n_hi+d.n_lo>0,'both','none')))
print('player-game-markets',len(d)); print(d.sk.value_counts().to_dict())
print('mu_all - mu_mod by skew:', d.groupby('sk').apply(lambda x: round((x.mu_all-x.mu_mod).mean(),3)).to_dict())
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
rows=[]
for o in range(0,15):
    t=d.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu_mod.values,t.r.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy()
L['pa']=sf(L.thr.values,L.mu_all.values,L.r.values); L['y']=(L.actual>=L.thr).astype(int)
print('\n== alt floors, modal-p in [0.80,0.95), one per player-game-market; gap = hit - p (pp), game-clustered se')
for per,x in [('2023-24',L[L.season<=2024]),('2025',L[L.season>=2025]),('all',L)]:
    for sk in ['none','off_below','off_above','both']:
        z=x[x.sk==sk]
        if len(z)<100: continue
        a=cl(z,z.y-z.pm); b=cl(z,z.y-z.pa)
        print(f'{per:7s} {sk:9s} n={len(z):6d} hit={z.y.mean():.4f} modal p={z.pm.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f} | allbook p={z.pa.mean():.4f} gap={100*b[0]:+.2f} se={100*b[1]:.2f} | Brier modal-allbook={1e4*(((z.y-z.pm)**2).mean()-((z.y-z.pa)**2).mean()):+.2f}e-4')
print('\n== by market, all seasons, off_below vs none (modal gap pp)')
for mk in sorted(L.market.unique()):
    s=[]
    for sk in ['none','off_below','off_above']:
        z=L[(L.market==mk)&(L.sk==sk)]
        if len(z)>=100: a=cl(z,z.y-z.pm); s.append(f'{sk} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print(mk,' | '.join(s))
print('\n== price disagreement among modal books (sd of no-vig p), books>=4, modal gap pp')
z=L[L.nmb>=4].copy(); z['q']=pd.qcut(z.psd,4,labels=['q1 low','q2','q3','q4 high'])
for qq,x in z.groupby('q',observed=True):
    a=cl(x,x.y-x.pm); print(qq,f'n={len(x)} sd={x.psd.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')

print('\n== robustness: modal gap by p bin (controls for off_above having lower p), all seasons')
L['pb']=pd.cut(L.pm,[0.80,0.85,0.90,0.95],right=False)
for pb,x in L.groupby('pb',observed=True):
    s=[]
    for sk in ['none','off_below','off_above','both']:
        z=x[x.sk==sk]
        if len(z)>=100: a=cl(z,z.y-z.pm); s.append(f'{sk} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print(pb,' | '.join(s))
