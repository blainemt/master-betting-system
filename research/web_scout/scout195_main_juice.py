# Scout 195: read-only. Does the main-line no-vig price (juiced over vs juiced under) change kalshi_alt NB alt-floor calibration for NBA points?
import json, pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
t0=d[d.season>=2024].copy(); t0['r']=t0.line.map(rart); t0=t0[t0.r.notna()]
t0['mu']=[solve_mu(l,p,r) for l,p,r in zip(t0.line,t0.p,t0.r)]; t0=t0[t0.mu.notna()]
out=[]
for off in range(1,13):
    t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
a=pd.concat(out); a=a[(a.pm>=0.80)&(a.pm<0.999)].copy()
a['g']=np.where(a.line<15,'role','star')
a['pmain']=pd.cut(a.p,[0,0.42,0.47,0.53,0.58,1],labels=['under_juiced<.42','.42-.47','.47-.53','.53-.58','over_juiced>.58'])
def tab(x,keys):
    rows=[]
    for k,gr in x.groupby(keys,observed=True):
        gg=gr.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z))))
        gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)) if G>1 else np.nan
        rows.append(dict(key=k,n=len(gr),games=G,players=gr.pid.nunique(),p=round(gr.pm.mean(),4),hit=round(gr.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    return pd.DataFrame(rows).to_string(index=False)
print('main-line p share (player-games)',t0[t0.season>=2024].assign(b=pd.cut(t0.p,[0,0.42,0.47,0.53,0.58,1])).b.value_counts(sort=False).to_dict())
print('\n== main-line no-vig over price x group'); print(tab(a,['pmain','g']))
print('\n== by season'); print(tab(a,['season','pmain']))
print('\n== main-line over itself (not alts) hit vs p by price bucket, 2024+2025')
m=t0.copy(); m['y']=(m.actual>m.line).astype(int); m['pmain']=pd.cut(m.p,[0,0.42,0.47,0.53,0.58,1]); m['pm']=m.p
print(tab(m,['pmain']))
