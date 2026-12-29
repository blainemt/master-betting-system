# Scout 202: read-only. Interaction check: does the #196 dud-game mixture (mu re-solved to the main price) make far-over NBA points rungs (0.5-1.5 sd above main) MORE overconfident, double-counting with the existing tail-cal shift (kalshi_tail_correction.json: -4.0 pp / -3.5 pp)?
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=q[(q.market=='player_points')&(q.modal)]
d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy(); d['g']=np.where(d.line<15,'role','star')
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
d['r']=d.line.map(lambda l: art.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); d=d[d.r.notna()]
TC=json.load(open('data/engine/kalshi_tail_correction.json'))['bins']; sh={(b['min_sd'],b['max_sd']):b['shift'] for b in TC if b['league']=='nba' and b['market']=='player_points'}
print('tail-cal shifts nba points:',{k:round(v,4) for k,v in sh.items()})
def nsf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def msf(k,mu,r,dd,c): return (1-dd)*nsf(k,mu,r)+dd*nsf(k,c*mu,r)
def solve(line,p,r,dd,c):
    k=np.floor(line)+1; lo=np.full(len(k),0.05); hi=np.full(len(k),150.0)
    for _ in range(45):
        m=(lo+hi)/2; up=msf(k,m,r,dd,c)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
W={'role':(0.024,1e-6),'star':(0.012,0.215)}  # #196 fitted values (2023-24)
def cl(x):
    gg=x.groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1)), G
for season in [2023,2024,2025]:
    te=d[d.season==season]; out=[]
    for g,x in te.groupby('g'):
        dd,c=W[g]
        mu0=solve(x.line.values,x.p.values,x.r.values,0,1); mu1=solve(x.line.values,x.p.values,x.r.values,dd,c)
        sd=np.sqrt(mu0+mu0**2/x.r.values)
        for off in range(1,16):
            t=x.assign(mu0=mu0,mu1=mu1,sd=sd); t['thr']=np.floor(t.line)+1+off; t['dist']=(t.thr-t.line)/t.sd
            t=t[(t.dist>=0.5)&(t.dist<1.5)]
            t['p_plain']=nsf(t.thr.values,t.mu0.values,t.r.values); t['p_mix']=msf(t.thr.values,t.mu1.values,t.r.values,dd,c)
            t['p_tc']=t.p_plain+np.where(t.dist<1.0,sh[(0.5,1.0)],sh[(1.0,1.5)]); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); a=a[(a.p_plain>0.01)]
    print(f'== season {season} far-over rungs 0.5-1.5 sd above main (n={len(a)}, games={a.gid.nunique()})')
    for g,x in a.groupby('g'):
        s=[]
        for col in ['p_plain','p_mix','p_tc']:
            gap,se,G=cl(x.assign(e=x.y-x[col])); s.append(f'{col} p={x[col].mean():.4f} gap={100*gap:+.2f}pp se={100*se:.2f}  Brier={((x[col]-x.y)**2).mean():.5f}')
        print(f' {g} n={len(x)} hit={x.y.mean():.4f} | '+' | '.join(s))
    # mixture plus a re-fit shift: what shift would the mixture need?
