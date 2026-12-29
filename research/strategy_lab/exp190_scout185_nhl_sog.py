# Exp 190: scout-185 chronological OOS test. Fit haircut on seasons 2023-2025 (season = start year), score 2026-27 (Oct 7-20 2026). Read-only; paper.
import json, numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.optimize import brentq
rng=np.random.default_rng(190)
q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=q[q.modal]
r=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']['nhl|PROP:player_shots_on_goal|0:10']['dispersion']
sf=lambda k,mu: nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
d=q[q.market=='player_shots_on_goal'].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
def smu(l,p):
    k=int(np.floor(l))+1
    try: return brentq(lambda m: sf(k,m)-p,0.01,40)
    except ValueError: return np.nan
d['mu']=[smu(l,p) for l,p in zip(d.line,d.p)]; d=d.dropna(subset=['mu'])
out=[]
for off in range(4):
    t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t[t.pm>=0.80])
a=pd.concat(out); a['band']=pd.cut(a.pm,[0.8,0.9,1.0],right=False,labels=['0.80-0.90','0.90+'])
fit=a[a.season<=2025]; te=a[a.season==2026].copy()
def cboot(g,B=4000):
    # game-clustered bootstrap of mean(y-p)
    gs=g.groupby('gid').agg(n=('y','size'),s=('y',lambda x:0)).index
    sy=g.groupby('gid').apply(lambda x:(x.y-x.pm).sum()); nn=g.groupby('gid').size()
    sy=sy.values; nn=nn.values; G=len(sy); idx=rng.integers(0,G,(B,G))
    m=sy[idx].sum(1)/nn[idx].sum(1); return np.percentile(m,[2.5,97.5])
res={'r':r,'n_fit_games':int(fit.gid.nunique()),'n_test_games':int(te.gid.nunique())}
print('r',r,'fit games',res['n_fit_games'],'test games',res['n_test_games'],'test dates 2026-10-07..2026-10-20')
for name,g in [('fit 2023-25',fit),('test 2026',te)]:
    for b,x in g.groupby('band',observed=True):
        gap=(x.y-x.pm).mean(); lo,hi=cboot(x)
        print(f'{name} band {b}: n {len(x)} games {x.gid.nunique()} p {x.pm.mean():.4f} hit {x.y.mean():.4f} gap {gap*100:+.2f}pp CI[{lo*100:+.2f},{hi*100:+.2f}]')
        res[f'{name}|{b}']=dict(n=len(x),games=int(x.gid.nunique()),p=x.pm.mean(),hit=x.y.mean(),gap=gap,ci=[lo,hi])
# fitted haircut per band from 2023-25
hc={b:(x.y-x.pm).mean() for b,x in fit.groupby('band',observed=True)}; print('fitted haircut',hc)
te['p2']=te.pm+te.band.map(hc).astype(float); te['p_scout']=np.where(te.band=='0.80-0.90',te.pm-0.02,te.pm)
ll=lambda p,y:-(y*np.log(np.clip(p,1e-6,1))+(1-y)*np.log(np.clip(1-p,1e-6,1)))
for nm,col in [('raw','pm'),('fitted haircut','p2'),('scout -2pp on .80-.90','p_scout')]:
    L=ll(te[col],te.y); print(f'{nm}: test log loss {L.mean():.5f} Brier {((te.y-te[col])**2).mean():.5f}  mean p {te[col].mean():.4f} hit {te.y.mean():.4f}')
# paired logloss diff vs raw, clustered
for col in ['p2','p_scout']:
    dl=(ll(te.pm,te.y)-ll(te[col],te.y)); s=dl.groupby(te.gid).sum().values; n=te.groupby('gid').size().values; idx=rng.integers(0,len(s),(4000,len(s)))
    m=s[idx].sum(1)/n[idx].sum(1); print(f'logloss gain {col} vs raw: {dl.mean():+.5f} CI[{np.percentile(m,2.5):+.5f},{np.percentile(m,97.5):+.5f}] (positive = haircut better)')
# 2026 gap for p>=0.80 pooled
x=te; print('test pooled p>=.80 gap',round((x.y-x.pm).mean()*100,2),'CI',[round(v*100,2) for v in cboot(x)])
# per-season gaps pooled p>=.8
for s,x in a.groupby('season'): print('season',s,'n',len(x),'games',x.gid.nunique(),'gap',round((x.y-x.pm).mean()*100,2))
