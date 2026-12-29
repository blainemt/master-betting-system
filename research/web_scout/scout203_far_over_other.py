# Scout 203: read-only. Extend #202 to NBA rebounds/assists/threes: does the single far-over tail-cal shift misfit low-line vs high-line players?
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
Q=pd.read_pickle('data/engine/quotes_nba.pkl')
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
TC=json.load(open('data/engine/kalshi_tail_correction.json'))['bins']
CUT={'player_rebounds':5,'player_assists':4,'player_threes':2}
def nsf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(k),0.01); hi=np.full(len(k),80.0)
    for _ in range(45):
        m=(lo+hi)/2; up=nsf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def cl(x):
    gg=x.groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
for mk,cut in CUT.items():
    q=Q[(Q.market==mk)&Q.modal]
    d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy(); d['g']=np.where(d.line<cut,'low','high')
    art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith(f'nba|PROP:{mk}|')}
    d['r']=d.line.map(lambda l: art.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); d=d[d.r.notna()]
    sh={(b['min_sd'],b['max_sd']):b['shift'] for b in TC if b['league']=='nba' and b['market']==mk}
    print(f'##### {mk} cut<{cut} shifts',{k:round(v,4) for k,v in sh.items()})
    for season in [2023,2024,2025]:
        x0=d[d.season==season]; mu=solve(x0.line.values,x0.p.values,x0.r.values); sd=np.sqrt(mu+mu**2/x0.r.values); out=[]
        for off in range(1,10):
            t=x0.assign(mu=mu,sd=sd); t['thr']=np.floor(t.line)+1+off; t['dist']=(t.thr-t.line)/t.sd; t=t[(t.dist>=0.5)&(t.dist<1.5)]
            t['pp']=nsf(t.thr.values,t.mu.values,t.r.values); t['ptc']=t.pp+np.where(t.dist<1.0,sh.get((0.5,1.0),0),sh.get((1.0,1.5),0)); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
        a=pd.concat(out); a=a[a.pp>0.01]; s=[]
        for g,x in a.groupby('g'):
            g1=cl(x.assign(e=x.y-x.pp)); g2=cl(x.assign(e=x.y-x.ptc))
            s.append(f'{g} n={len(x)} p={x.pp.mean():.3f} hit={x.y.mean():.3f} plain {100*g1[0]:+.2f} (se {100*g1[1]:.2f}) tc {100*g2[0]:+.2f}')
        print(season,' | '.join(s))
