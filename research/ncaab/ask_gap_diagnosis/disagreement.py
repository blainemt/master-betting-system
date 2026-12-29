#!/usr/bin/env python3
"""NS-5: does model-minus-market disagreement predict market residuals? Paper only."""
import pandas as pd, numpy as np, json
from pathlib import Path
from scipy.special import logit
HERE = Path(__file__).resolve().parent
fr = pd.read_parquet(HERE / 'fresh_contracts.parquet')
L = lambda p: logit(np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4))
fr['dis'] = L(fr.p_model) - L(fr.mid)
fr['mkt_resid'] = fr.outcome - fr.mid
out = {}
for m in ['GAME', 'SPREAD', 'TOTAL', 'FULLGAME_3', '1H', '1HSPREAD', '1HTOTAL', 'TEAMTOTAL']:
    d = (fr[fr.market.isin(['GAME', 'SPREAD', 'TOTAL'])] if m == 'FULLGAME_3' else fr[fr.market == m]).copy()
    sl = lambda x: np.cov(x.dis, x.mkt_resid, ddof=0)[0, 1] / np.var(x.dis)
    obs = sl(d); games = d.game_id.unique(); grp = dict(tuple(d.groupby('game_id'))); rng = np.random.default_rng(20261223); bs = []
    for _ in range(1000):
        pick = rng.choice(games, len(games)); bs.append(sl(pd.concat([grp[g] for g in pick])))
    q = d.dis.abs().quantile(.8)
    big = d[d.dis.abs() >= q]
    r = dict(n=int(len(d)), games=int(d.game_id.nunique()), slope=round(float(obs), 3),
             ci=[round(float(np.quantile(bs, .025)), 3), round(float(np.quantile(bs, .975)), 3)],
             big_disagree_n=int(len(big)), big_brier_model=round(float(((big.p_model - big.outcome) ** 2).mean()), 4),
             big_brier_mid=round(float(((big.mid - big.outcome) ** 2).mean()), 4),
             corr_model_mid=round(float(np.corrcoef(L(d.p_model), L(d.mid))[0, 1]), 3))
    out[m] = r; print(m, r, flush=True)
json.dump(out, open(HERE / 'results_disagreement.json', 'w'), indent=1)
