# Scout 204: read-only. NHL SOG far-over rungs (0.5-1.5 sd above main) and NHL points 2+ rungs: calibration by line group vs existing tail-cal bins.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom, poisson
Q=pd.read_pickle('data/engine/quotes_nhl.pkl')
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
TC=json.load(open('data/engine/kalshi_tail_correction.json'))['bins']
print('nhl tail-cal bins:',[(b['market'],b['min_sd'],b['max_sd'],round(b['shift'],4)) for b in TC if b['league']=='nhl'])
def cl(x):
    gg=x.groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
for mk,cut in [('player_shots_on_goal',2.5),('player_points',1.0)]:
    r=P[f'nhl|PROP:{mk}|0:10']['dispersion']
    sf=(lambda k,mu: nbinom.sf(k-1,r,r/(r+mu))) if r<1e5 else (lambda k,mu: poisson.sf(k-1,mu))
    q=Q[(Q.market==mk)&Q.modal]
    d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy(); d['g']=np.where(d.line<cut,'low','high')
    k=np.floor(d.line.values)+1; lo=np.full(len(d),0.001); hi=np.full(len(d),20.0)
    for _ in range(50):
        m=(lo+hi)/2; up=sf(k,m)<d.p.values; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    d['mu']=(lo+hi)/2; d['sd']=np.sqrt(d.mu+(d.mu**2/r if r<1e5 else 0))
    sh={(b['min_sd'],b['max_sd']):b['shift'] for b in TC if b['league']=='nhl' and b['market']==mk}
    out=[]
    for off in range(1,6):
        t=d.copy(); t['thr']=np.floor(t.line)+1+off; t['dist']=(t.thr-t.line)/t.sd; t=t[(t.dist>=0.5)&(t.dist<1.5)]
        t['pp']=sf(t.thr.values,t.mu.values); t['ptc']=t.pp+np.where(t.dist<1.0,sh.get((0.5,1.0),0),sh.get((1.0,1.5),0)); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); a=a[a.pp>0.01]
    print(f'##### {mk} r={r:.1f} cut<{cut} shifts',{k:round(v,4) for k,v in sh.items()})
    for per,x0 in [('2023',a[a.season==2023]),('2024',a[a.season==2024]),('2025',a[a.season==2025]),('2026',a[a.season==2026])]:
        s=[]
        for g,x in x0.groupby('g'):
            g1=cl(x.assign(e=x.y-x.pp)); g2=cl(x.assign(e=x.y-x.ptc))
            s.append(f'{g} n={len(x)} p={x.pp.mean():.3f} hit={x.y.mean():.3f} plain {100*g1[0]:+.2f} (se {100*g1[1]:.2f}) tc {100*g2[0]:+.2f}')
        print(per,' | '.join(s))
