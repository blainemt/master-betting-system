#!/usr/bin/env python3
"""Quick numeric peek at D_late regimes and policy PnL to guide the full study."""
import numpy as np, pandas as pd
e=pd.read_parquet('/workspace/master-betting/research/freebuff_runs/slq053_work/entries.parquet')
for dec in ['D_late','D_mid','D_trigger','D_final']:
    z=e[e.decision==dec]
    print('===',dec,'n',len(z),'dates',z.sd.nunique(),'has_future',z.has_future.mean().round(3))
    for r in ['R1_always_tight','R2_compressed','R3a_widened_from_tight','R3b_always_wide']:
        s=z[z.regime==r]
        if len(s)==0: continue
        fill=s.fill_bid==1; nf=fill.sum()
        roi=s.pnl_p1[fill].sum()/s.capital_p1[fill].sum() if nf else np.nan
        as_=s.hit[fill].mean()-s.hit.mean() if nf else np.nan
        print(f'  {r:24s} n={len(s):6d} fill={s.fill_bid.mean():.3f} AS={as_:+.4f} roi_fill={roi:+.4f} p0={s.pnl_p0.sum()/s.capital_p0.sum():+.4f} p3={s.pnl_p3.sum()/s.capital_p3.sum():+.4f}')

print('\n=== D_late tight<=2c policies ===')
z=e[(e.decision=='D_late')&(e.is_tight==1)].copy()
for pol in ['P0','P1','P2','P3']:
    pnl=z['pnl_'+pol.lower()].sum(); cap=z['capital_'+pol.lower()].sum(); dep=z['deployed_'+pol.lower()].sum()
    ppl_by=z.groupby('sd')['pnl_'+pol.lower()].sum()/z.groupby('sd').size()
    sh=ppl_by.mean()/ppl_by.std()*np.sqrt(252) if ppl_by.std()>0 else np.nan
    print(f'{pol}: n={len(z)} roi={pnl/cap:+.5f} pnl_per_cand={pnl/len(z):+.5f} deploy={dep/len(z):.3f} daily_sharpe={sh:.2f}')
print('unfilled slippage (P3):', z[z.fill_bid==0].slippage_c.describe().round(2).to_dict())
print('y filled P1 vs unfilled:', z.hit[z.fill_bid==1].mean(), z.hit[z.fill_bid==0].mean())
