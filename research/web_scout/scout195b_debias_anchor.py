# Scout 195b: read-only. Mechanism test: the near-close main-line over is itself overpriced (#45). If kalshi_alt solves mu from that biased p,
# alt floors inherit the bias. De-bias the anchor (p_adj = p - b_group, b fit on 2023-24 main-line overs by role/star) and re-score 2025 alt floors.
import json, pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
d=d.copy(); d['g']=np.where(d.line<15,'role','star'); d['yo']=(d.actual>d.line).astype(int)
tr=d[d.season<=2024]; b={g:float((x.p-x.yo).mean()) for g,x in tr.groupby('g')}
print('main-line over bias (p - hit) fit 2023-24:',{k:round(v,4) for k,v in b.items()},'2025 check:',{g:round(float((x.p-x.yo).mean()),4) for g,x in d[d.season==2025].groupby('g')})
te=d[d.season==2025].copy(); te['r']=te.line.map(rart); te=te[te.r.notna()]
def legs(df,pcol):
    t0=df.copy(); t0['mu']=[solve_mu(l,p,r) for l,p,r in zip(t0.line,t0[pcol],t0.r)]; t0=t0[t0.mu.notna()]; out=[]
    for off in range(1,13):
        t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); return a[(a.pm>0.5)&(a.pm<0.999)]
te['p_adj']=te.p-te.g.map(b)
for col in ['p','p_adj']:
    a=legs(te,col); h=a[a.pm>=0.80]
    rows=[]
    for g,x in h.groupby('g'):
        gg=x.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z)))); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)); rows.append(dict(g=g,n=len(x),games=G,p=round(x.pm.mean(),4),hit=round(x.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    print(f'\n== anchor {col}: Brier all alts p>0.5 {((a.pm-a.y)**2).mean():.5f}; legs >=0.80 {len(h)}'); print(pd.DataFrame(rows).to_string(index=False))
