# Scout 187b: read-only. Platt recalibration of artifact-NB alt p, keyed on main-line group (<15 vs >=15), fit 2023-24, scored 2025.
import json, pandas as pd, numpy as np
from scipy.optimize import minimize
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
def legs(df):
    t0=df.copy(); t0['r']=t0.line.map(rart); t0=t0[t0.r.notna()]; t0['mu']=[solve_mu(l,p,r) for l,p,r in zip(t0.line,t0.p,t0.r)]; t0=t0[t0.mu.notna()]
    out=[]
    for off in range(1,13):
        t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); a=a[(a.pm>0.5)&(a.pm<0.999)].copy(); a['g']=np.where(a.line<15,'role','star'); a['z']=np.log(a.pm/(1-a.pm)); return a
tr=legs(d[d.season<=2024]); te=legs(d[d.season==2025])
def fit(x):
    f=lambda w: -np.mean(x.y*(-np.logaddexp(0,-(w[0]+w[1]*x.z)))+(1-x.y)*(-np.logaddexp(0,(w[0]+w[1]*x.z))))
    return minimize(f,[0,1]).x
W={g:fit(tr[tr.g==g]) for g in ['role','star']}; Wall=fit(tr)
print('Platt (a,b) fit 2023-24:',{g:np.round(w,3).tolist() for g,w in W.items()},'pooled',np.round(Wall,3).tolist())
te['p_grp']=[1/(1+np.exp(-(W[g][0]+W[g][1]*z))) for g,z in zip(te.g,te.z)]
te['p_pool']=1/(1+np.exp(-(Wall[0]+Wall[1]*te.z)))
for col in ['pm','p_pool','p_grp']:
    h=te[te[col]>=0.80]
    tab=h.groupby('g').apply(lambda x: pd.Series(dict(n=len(x),p=round(x[col].mean(),4),hit=round(x.y.mean(),4),gap=round(x.y.mean()-x[col].mean(),4))))
    print(f'\n== {col}: Brier(all p>0.5 alts) {((te[col]-te.y)**2).mean():.5f}; legs >=0.80 n {len(h)} hit {h.y.mean():.4f}'); print(tab.to_string())
    hb=h.copy(); hb['pb']=pd.cut(hb[col],[0.8,0.85,0.9,0.95,1],right=False)
    print(hb.groupby('pb',observed=True).apply(lambda x: pd.Series(dict(n=len(x),gap=round(x.y.mean()-x[col].mean(),4)))).to_string())
