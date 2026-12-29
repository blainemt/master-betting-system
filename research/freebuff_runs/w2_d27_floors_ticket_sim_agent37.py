#!/usr/bin/env python3
"""Agent37 ticket simulation for W2-D27 floors: 3/5/8/12-leg cross-game tickets,
real Kalshi fees + empirical RFQ haircuts. Reads AGENT37_INPUT_DIR/ticket_pools.csv."""
import json, math, os
from pathlib import Path
import numpy as np, pandas as pd

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
SEED = 20261227
B = int(os.environ.get('TICKET_B', '1000'))
LEG_COUNTS = [3, 5, 8, 12]
HC = {3: 0.10, 5: 0.20, 8: 0.3224, 12: 0.1727}
HC_ALT = {3: 0.10, 5: 0.20, 8: 0.3224, 12: 0.1727}

def fee_combo(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100.0

def cluster_t(x, g):
    x = np.asarray(x, float); g = np.asarray(g); n = len(x)
    if n < 2:
        return float('nan'), 1
    m = x.mean(); df = pd.DataFrame({'x': x, 'g': g}); S = df.groupby('g')['x'].agg(['sum', 'count']); G = len(S)
    if G < 2:
        return float('nan'), G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else float('nan')), G

def simulate(pool_df, k, hc):
    rng = np.random.default_rng(SEED + 1000 * k + len(pool_df))
    games = {}
    for g, sub in pool_df.groupby('game_key'):
        games[g] = [(float(a), float(h), str(d), str(e)) for a, h, d, e in zip(sub['ask'], sub['hit'], sub['slate_date'], sub['entity'])]
    gkeys = list(games.keys())
    G = len(gkeys)
    if G < k:
        return None
    prod_asks = []; wins = []; dates = []
    attempts = 0
    while len(prod_asks) < B and attempts < B * 60:
        attempts += 1
        idx = rng.choice(G, size=k, replace=False)
        ok = True; pa = 1.0; win = 1.0; dt = ''; ents = set()
        for gi in idx:
            lst = games[gkeys[gi]]
            a, h, d, e = lst[int(rng.integers(0, len(lst)))]
            if e in ents:
                ok = False; break
            ents.add(e); pa *= a; win *= h
            if d > dt: dt = d
        if not ok:
            continue
        prod_asks.append(pa); wins.append(1.0 if win >= 0.5 else 0.0); dates.append(dt)
    if len(prod_asks) < 30:
        return None
    pa = np.array(prod_asks); w = np.array(wins)
    fee = fee_combo(pa)
    pnl0 = w * (1 - pa - fee) + (1 - w) * (-pa - fee)
    pnl_hc = w * ((1 - hc) - pa - fee) + (1 - w) * (-pa - fee)
    pnl_alt = w * ((1 - HC_ALT[k]) - pa - fee) + (1 - w) * (-pa - fee)
    t_hc, Gc = cluster_t(pnl_hc, dates)
    t0, _ = cluster_t(pnl0, dates)
    se_ticket = float(pnl_hc.std(ddof=1) / math.sqrt(len(pnl_hc)))
    return {
        'k': k, 'n_tickets': int(len(pa)), 'avg_prod_ask': float(pa.mean()),
        'ticket_hit_rate': float(w.mean()), 'avg_fee_combo': float(fee.mean()),
        'roi_no_haircut': float(pnl0.mean()), 'roi_haircut': float(pnl_hc.mean()),
        'roi_haircut_exp335': float(pnl_alt.mean()),
        'ticket_t_haircut': float(pnl_hc.mean() / se_ticket) if se_ticket > 0 else None,
        'cluster_t_haircut': float(t_hc) if t_hc == t_hc else None,
        'cluster_t_no_haircut': float(t0) if t0 == t0 else None,
        'n_date_clusters': int(Gc), 'haircut': float(hc),
        'n_games_pool': int(G),
    }

def main():
    cand = IN / 'ticket_pools.csv'
    if not cand.exists():
        cand = sorted(IN.glob('*ticket_pools*.csv'))[0]
    df = pd.read_csv(cand)
    results = {}
    for pool in sorted(df.pool.unique()):
        for split in ['test', 'all']:
            sub = df[(df.pool == pool) & (df.split == split)].drop_duplicates(subset=['ticker'])
            if len(sub) == 0:
                continue
            key = f'{pool}|{split}'
            rows = []
            for k in LEG_COUNTS:
                r = simulate(sub, k, HC[k])
                if r is not None:
                    r['pool'] = pool; r['split'] = split
                    rows.append(r)
            results[key] = rows
    out = {'seed': SEED, 'B': B, 'leg_counts': LEG_COUNTS, 'haircut_table': HC,
           'haircut_table_alt_exp335': HC_ALT, 'results': results}
    (OUT / 'ticket_sim_results.json').write_text(json.dumps(out, indent=1))
    print('wrote ticket_sim_results.json configs', len(results))

if __name__ == '__main__':
    main()
