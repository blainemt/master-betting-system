# Scout 186: read-only. Is #183's role-player overconfidence just the tail-distance effect tailcal already keys on? Condition on distance in sd (edge_lab/tail_cal.py definition: (strike - main)/sd, sd = sqrt(mu + mu^2/r)).
import json, math, pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
pts={k:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rb(line):
    lo=int(line//10*10); return pts.get(f'nba|PROP:player_points|{lo}:{lo+10}')
out=[]
for ss in (2025,):
    te=d[d.season==ss].copy(); te['r']=te.line.map(rb); te=te[te.r.notna()]
    te['mu']=[solve_mu(l,p,r) for l,p,r in zip(te.line,te.p,te.r)]; te=te[te.mu.notna()]
    te['sd']=np.sqrt(te.mu+te.mu**2/te.r)
    for off in range(1,13):
        t=te.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['strike']=t.thr-0.5
        t['dist']=(t.strike-t.line)/t.sd; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
a=pd.concat(out); a=a[a.pm>=0.80]
a['db']=pd.cut(a.dist,[-9,-2.5,-2.0,-1.5,-1.0,0],right=False); a['lb']=np.where(a.line<15,'main<15','main>=15')
t=a.groupby(['db','lb'],observed=True).agg(n=('y','size'),games=('gid','nunique'),players=('pid','nunique'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4)
print('2025 holdout, points alts p>=0.80, saved artifact NB, by sd distance x main-line group'); print(t.to_string())
# game-clustered se of overall gap difference within distance (pooled, distance-weighted)
rng=np.random.default_rng(0); gids=a.gid.unique(); G={k:v for k,v in a.groupby('gid')}
def stat(x):
    x=x.assign(res=x.y-x.pm); m=x.groupby(['db','lb'],observed=True).res.mean().unstack(); w=x.groupby('db',observed=True).size()
    dd=(m['main<15']-m['main>=15']).dropna(); w=w.loc[dd.index]; return float((dd*w).sum()/w.sum())
est=stat(a); bs=[stat(pd.concat([G[g] for g in rng.choice(gids,len(gids))])) for _ in range(200)]
print('distance-adjusted gap, main<15 minus main>=15:', round(est,4), 'game-cluster bootstrap se', round(float(np.std(bs)),4))
