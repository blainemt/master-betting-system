#!/usr/bin/env python3
"""T2 L31 payout bands, T3 50x-1000x real fills. Descriptive. Paper only."""
import json, collections
import numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting')
d=pd.read_csv(H.parent/'round_055'/'t3_fills.csv')
rows=[json.loads(l) for l in open(MB/'data/real_kalshi_combos.jsonl') if l.strip()]
def tk(r): return r.get('ticker') or r.get('market_ticker') or r.get('mve')
by=collections.defaultdict(list)
for r in rows: by[tk(r)].append(r)
def final_settle(k):
    s=[r for r in by[k] if r.get('event')=='settlement' and r.get('result') in ('yes','no','scalar')]
    if not s: return None
    return s[-1]['result'] in ('yes','scalar')
d['settled_final']=d.k.map(final_settle)
stake={}
for k,rs in by.items():
    for r in rs:
        for f in ('stake','total_cost'):
            try:
                v=float(r.get(f))
                if v>0: stake.setdefault(k,v); break
            except Exception: pass
d['stake']=d.k.map(stake)
e=d[~d.late].copy()
e['band']=pd.cut(e.mult,[0,5,10,50,100,1000,1e9],labels=['<=5x','5-10x','10-50x','50-100x','100-1000x','>1000x'])
rng=np.random.default_rng(56)
def bootR(s):
    if len(s)==0 or s.px.sum()==0: return (np.nan,np.nan)
    w=s.settled_final.astype(float).values; p=s.px.values
    I=rng.integers(0,len(s),(4000,len(s))); b=w[I].sum(1)/p[I].sum(1)
    return tuple(np.percentile(b,[2.5,97.5]))
L=['## T2 real fills by payout band (before Dec 15), settlement-only']
L.append(f"combos {len(e)}; settled_final known {e.settled_final.notna().sum()}; px known {e.px.notna().sum()}")
for b,s in e.groupby('band',observed=True):
    s=s[s.settled_final.notna()&s.px.notna()]
    lo,hi=bootR(s); w=int(s.settled_final.sum())
    held=s[~s.sold]; sold=s[s.sold]
    L.append(f"{b}: n {len(s)}, settled wins {w}, win rate {w/len(s):.3f}, mean fill price {s.px.mean():.4f}, R {w/s.px.sum():.2f} [{lo:.2f}, {hi:.2f}]; held {len(held)} wins {int(held.settled_final.sum())}; sold {len(sold)} later settled wins {int(sold.settled_final.sum())}; median legs {s.n.median()}, NO share {s.no_share.median():.2f}")
e['prof']=e.pnl>0
L.append('incl. sales (won or sold for profit): '+str(e.groupby('band',observed=True).prof.agg(['size','sum']).to_dict('index')))
L.append('## T3 target bands 50x-1000x and >1000x, real fills before Dec 15')
for lab,s in [('50x-1000x',e[(e.mult>=50)&(e.mult<=1000)]),('>1000x',e[e.mult>1000]),('<50x',e[e.mult<50])]:
    L.append(f"{lab}: n {len(s)}; settled-final wins {int(s.settled_final.fillna(False).sum())}; groups {s.group.value_counts().to_dict()}; stake sum {s.stake.sum():.2f}; pnl sum {s.pnl.sum():.2f}; median legs {s.n.median()}, games {s.games.median()}, NO share {s.no_share.median():.2f}, prop share {s.prop_share.median():.2f}; leagues {s.league.value_counts().to_dict()}")
sp=e[e.group=='sold_profit']
L.append('sold for profit:')
for _,r in sp.iterrows(): L.append(f"  {r.k[-10:]} {r.leg_date} mult {r.mult:.0f} legs {r.n} games {r.games} NO {r.no_share:.2f} league {r.league} stake {r.stake:.2f} pnl {r.pnl:.2f} later settled {'win' if r.settled_final else 'loss'}")
L.append('late recorded only:')
for _,r in d[d.late].iterrows(): L.append(f"  {r.k[-10:]} {r.group} mult {r.mult:.1f} legs {r.n} pnl {r.pnl:.2f}")
txt='\n'.join(L); print(txt); (H/'t2_t3.txt').write_text(txt+'\n')
