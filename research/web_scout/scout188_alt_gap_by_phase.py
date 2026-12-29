# Scout 188: read-only. Does the kalshi_alt NB alt-floor overconfidence (#183/#186) depend on time of season and on how many books post the main line?
# Saved artifact dispersion (fit 2023-24), real near-close modal lines (quotes_nba.pkl player_points), alts 1-12 pts below main, legs p>=0.80.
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
a['g']=np.where(a.line<15,'role','star'); m=pd.to_datetime(a.date).dt.month
a['phase']=np.select([m.isin([10,11]),m.isin([12,1])],['1_OctNov','2_DecJan'],'3_FebApr')
a['books']=np.where(a.nb>=6,'6+',np.where(a.nb>=4,'4-5','1-3'))
def tab(x,keys):
    rows=[]
    for k,gr in x.groupby(keys):
        gg=gr.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z))))
        gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)) if G>1 else np.nan
        rows.append(dict(key=k,n=len(gr),games=G,p=round(gr.pm.mean(),4),hit=round(gr.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    return pd.DataFrame(rows).to_string(index=False)
print('legs p>=0.80 by season',a.season.value_counts().sort_index().to_dict(),'date range',a.date.min(),a.date.max())
print('\n== season x phase'); print(tab(a,['season','phase']))
print('\n== season x phase x group (role main<15, star >=15)'); print(tab(a,['season','phase','g']))
print('\n== pooled 2024+2025 phase x group'); print(tab(a[a.season<=2025],['phase','g']))
print('\n== book count (books posting modal line) x group, 2024+2025'); print(tab(a[a.season<=2025],['books','g']))
print('\n== 2026-27 so far by group'); print(tab(a[a.season==2026],['g']))

print('\n== book count x group by season'); print(tab(a[a.season<=2025],['season','books','g']))
