# Scout 183c: read-only. Use the SAVED kalshi_alt dispersion artifact (10-unit main-line buckets, fit 2023-24) on 2025 near-close lines from quotes_nba.pkl.
import json, pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
pts={k:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}; print('artifact points buckets',{k.split('|')[-1]:round(v,2) for k,v in pts.items()})
tal=json.load(open('models/lab/artifacts/kalshi_alt_tailcal.json')); print('tailcal keys (not applied here):',list(tal.keys())[:8])
def rb(line):
    lo=int(line//10*10); return pts.get(f'nba|PROP:player_points|{lo}:{lo+10}')
te=d[d.season==2025].copy(); te['r']=te.line.map(rb); te=te[te.r.notna()]
te['mu']=[solve_mu(l,p,r) for l,p,r in zip(te.line,te.p,te.r)]; te=te[te.mu.notna()]
out=[]
for off in range(3,11):
    t=te.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]
    t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t[t.pm>=0.80])
a=pd.concat(out); a['lineb']=pd.cut(a.line,[0,10,15,20,25,99],right=False)
print('2025 holdout, alt legs offsets 3-10 priced >=0.80 by artifact NB (no tailcal):')
print(a.groupby('lineb',observed=True).agg(n=('y','size'),games=('gid','nunique'),players=('pid','nunique'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string())
a['pb']=pd.cut(a.pm,[0.8,0.85,0.9,0.95,1.0],right=False)
print(a.groupby('pb',observed=True).agg(n=('y','size'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string())
