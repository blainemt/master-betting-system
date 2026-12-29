# Scout 209: read-only. Which sportsbook's own prop line+price gives the best-calibrated NBA alt-floor p?
# Same legs for every book: threshold chosen from modal consensus NB p in [0.80,0.95); each book's mu solved from ITS line and no-vig price.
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
mod=Q[Q.modal].groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
mod['r']=[rfor(m,l) for m,l in zip(mod.market,mod.line)]; mod['mu']=solve(mod.line.values,mod.p.values,mod.r.values)
rows=[]
for o in range(0,15):
    t=mod.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1)[key+['season','thr','pm','r','actual']]
L['y']=(L.actual>=L.thr).astype(int)
B=Q[key+['book','line','p_over_nv']].merge(L,on=key)
B['mu_b']=solve(B.line.values,B.p_over_nv.values,B.r.values); B['pb']=sf(B.thr.values,B.mu_b.values,B.r.values)
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
print('legs',len(L),'book-leg rows',len(B))
for per,x in [('2023-24',B[B.season<=2024]),('2025',B[B.season>=2025]),('all',B)]:
    print(f'\n== {per}: per book on its legs; gap=hit-p (pp); dBrier = book Brier minus consensus Brier on same legs (x1e-4, negative = book better); off = share of legs where book line != modal')
    out=[]
    for bk,z in x.groupby('book'):
        if len(z)<1500: continue
        a=cl(z,z.y-z.pb); c=cl(z,z.y-z.pm)
        d=((z.y-z.pb)**2-(z.y-z.pm)**2); gg=z.assign(d=d).groupby('gid').d.mean()
        out.append((1e4*d.mean(),bk,len(z),100*a[0],100*a[1],100*c[0],1e4*gg.std()/np.sqrt(len(gg))))
    for db,bk,n,g,se,gc,dse in sorted(out): print(f'{bk:15s} n={n:6d} book gap={g:+.2f} se={se:.2f} | consensus gap same legs={gc:+.2f} | dBrier={db:+.2f} (se~{dse:.2f})')
