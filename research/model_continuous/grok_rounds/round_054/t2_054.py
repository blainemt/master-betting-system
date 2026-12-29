#!/usr/bin/env python3
import numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
d=pd.read_csv(G/'round_017'/'rows_exposed.csv')
d=d[d.series.isin(['KXNBAPTS','KXNBA3PT'])&(d.date<='2026-12-14')].drop_duplicates('ticker')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)].copy(); d['e']=d.y-d.no_ask
def ci(g):
    gs=[x.e.values for _,x in g.groupby('gid')]
    if len(gs)<2: return np.nan,np.nan
    rng=np.random.default_rng(54); bs=[]
    for _ in range(2000):
        idx=rng.integers(0,len(gs),len(gs)); bs.append(np.concatenate([gs[i] for i in idx]).mean())
    return np.percentile(bs,2.5)*100,np.percentile(bs,97.5)*100
L=['## T2 NBA NO ask .80-.97, hit - ask (pp), game-clustered CI']
L.append('win column: '+str(d.win.value_counts().to_dict()))
d['agebin']=pd.cut(d.age_h,[-1,0.5,2,4,100],labels=['<=0.5h','0.5-2h','2-4h','>4h'])
for s in ['KXNBAPTS','KXNBA3PT','both']:
    x=d if s=='both' else d[d.series==s]
    for b,g in x.groupby('agebin',observed=True):
        lo,hi=ci(g); a=g[g.date<='2026-11-17']; c=g[g.date>'2026-11-17']
        L.append(f"{s} age {b}: n {len(g)}, games {g.gid.nunique()}, hit {g.y.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {g.e.mean()*100:+.2f} [{lo:+.2f}, {hi:+.2f}]; halves {a.e.mean()*100:+.2f} / {c.e.mean()*100:+.2f}")
t=d[d.series=='KXNBA3PT'].copy(); t['rung']=np.where(t.k>=6,'6+',t.k.astype(int).astype(str))
for b,g in t.groupby('rung'):
    lo,hi=ci(g); a=g[g.date<='2026-11-17']; c=g[g.date>'2026-11-17']
    L.append(f"threes rung {b}: n {len(g)}, games {g.gid.nunique()}, hit {g.y.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {g.e.mean()*100:+.2f} [{lo:+.2f}, {hi:+.2f}]; halves {a.e.mean()*100:+.2f} / {c.e.mean()*100:+.2f}")
p=d[d.series=='KXNBAPTS'].copy(); p['rung']=pd.cut(p.k,[0,15,20,25,30,100],labels=['<=15','16-20','21-25','26-30','31+'])
for b,g in p.groupby('rung',observed=True):
    lo,hi=ci(g); a=g[g.date<='2026-11-17']; c=g[g.date>'2026-11-17']
    L.append(f"points rung {b}: n {len(g)}, games {g.gid.nunique()}, hit {g.y.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {g.e.mean()*100:+.2f} [{lo:+.2f}, {hi:+.2f}]; halves {a.e.mean()*100:+.2f} / {c.e.mean()*100:+.2f}")
# threes rung x age
for (b,ab),g in t[t.k>=3].groupby(['rung','agebin'],observed=True):
    if len(g)>=50: L.append(f"threes {b} x age {ab}: n {len(g)}, diff {g.e.mean()*100:+.2f}")
txt='\n'.join(L); print(txt); (H/'t2.txt').write_text(txt+'\n')
