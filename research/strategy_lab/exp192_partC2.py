"""Exp 192 Part C2 (POST-HOC, labelled; not in spec): what do the wide-spread >=.90 legs look like? Reuses exp192_partC.py leg rebuild by exec of its prefix. Read-only on chalk_capture data."""
import json, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'
src = open(f'{SD}/exp192_partC.py').read(); exec(compile(src[:src.index("OUT['reproduce']")], 'c_prefix', 'exec'))
OUT2 = {}
for sp in ('NBA', 'NHL'):
    X = H[H.sport == sp].copy(); W = X[X.spread > .05]; N = X[X.spread <= .02]; o = {}
    o['wide_share_of_legs'] = round(float(len(W) / len(X)), 3); o['wide_mean_ask_bid_hit'] = dict(ask=round(float(W.a.mean()), 4), bid=round(float(W.bid.mean()), 4), hit=round(float(W.y.mean()), 4), mid=round(float(((W.a + W.bid) / 2).mean()), 4)); o['tight_mean_ask_bid_hit'] = dict(ask=round(float(N.a.mean()), 4), bid=round(float(N.bid.mean()), 4), hit=round(float(N.y.mean()), 4))
    W = W.assign(bb=pd.cut(W.bid, [-0.01, .05, .2, .5, .8, 1.0]))
    o['wide_by_bid_band'] = {str(k): dict(n=int(len(g)), mean_ask=round(float(g.a.mean()), 3), mean_bid=round(float(g.bid.mean()), 3), hit=round(float(g.y.mean()), 3)) for k, g in W.groupby('bb', observed=True)}
    o['wide_by_side'] = {k: dict(n=int(len(g)), mean_bid=round(float(g.bid.mean()), 3), hit=round(float(g.y.mean()), 3)) for k, g in W.groupby('side')}
    o['wide_by_series'] = {k: dict(n=int(len(g)), mean_bid=round(float(g.bid.mean()), 3), hit=round(float(g.y.mean()), 3), yes_share=round(float((g.side == 'yes').mean()), 3)) for k, g in W.groupby('series')}
    o['wide_ask_size_median'] = float(W['size'].median()); o['tight_ask_size_median'] = float(N['size'].median())
    # does the hit rate track bid (mid) rather than ask on wide legs? mean(y - bid), mean(y - mid)
    o['wide_hit_minus_bid_pp'] = round(float((W.y - W.bid).mean() * 100), 2); o['wide_hit_minus_mid_pp'] = round(float((W.y - (W.a + W.bid) / 2).mean() * 100), 2)
    OUT2[sp] = o
json.dump(OUT2, open(f'{SD}/exp192_partC2_results.json', 'w'), indent=1, default=str)
for sp, o in OUT2.items():
    print('=====', sp)
    for k, v in o.items(): print(k, json.dumps(v)[:900])
