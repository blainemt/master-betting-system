#!/usr/bin/env python3
"""W4-D27 Agent37 ticket simulation.
Inputs (AGENT37_INPUT_DIR): ticket_pools.csv, bucket_corr.csv
Outputs (AGENT37_OUTPUT_DIR): ticket_sim_results.json

Tickets are same-ET-slate-date, one leg per game and one per player/entity.
Random cross-game construction is compared with a negatively correlated variant that
greedily picks later legs from buckets with minimum mean training-date residual correlation.
Exact Kalshi taker combo fee: fee = ceil(0.07 * A * (1-A) * 100)/100 per contract.
Haircut convention (same as FBQ-WIN85): win pays (1-h) per $1-payout contract, cost = A + fee.
ROI is on fixed $2.50 ticket stake: roi(h) = win*(1-h)/(A+fee) - 1.
"""
import json, math, os
from pathlib import Path
import numpy as np, pandas as pd

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
SEED = 20261227
B = int(os.environ.get('TICKET_B', '2000'))
LEG_COUNTS = [1, 2, 3, 5, 8, 12, 16, 20]

# Empirical RFQ haircut curve from DISC-002 test-bin median fill/fair (all-in, fee included):
# 2-19 legs median fill_fair=0.8616319725204 -> h=0.1383680274796
# 20-29 legs median fill_fair=0.5800750885249855 -> h=0.4199249114750145
HC_DISC = {1: 0.0, 2: 0.1383680274796, 3: 0.1383680274796, 5: 0.1383680274796,
           8: 0.1383680274796, 12: 0.1383680274796, 16: 0.1383680274796,
           20: 0.4199249114750145}
# DISC-002 pre-fee sensitivity (2-19 prefee 0.9213021720368104 -> h=0.0786978279631896;
# 20-29 prefee 0.6202492028604034 -> h=0.3797507971395966)
HC_DISC_PREFEE = {1: 0.0, 2: 0.0786978279631896, 3: 0.0786978279631896, 5: 0.0786978279631896,
                  8: 0.0786978279631896, 12: 0.0786978279631896, 16: 0.0786978279631896,
                  20: 0.3797507971395966}
# FBQ-WIN85 / FBQ-836 table (secondary sensitivity); 20 uses FBQ-820 18-24 bucket 0.40
HC_BASE = {1: 0.0, 2: 0.05, 3: 0.10, 5: 0.20, 8: 0.3224, 12: 0.1727, 16: 0.2838, 20: 0.40}

def fee_combo(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1 - a) * 100 - 1e-12) / 100.0

def cluster_t(x, groups):
    x = np.asarray(x, float); g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return np.nan, 0
    m = x.mean()
    d = pd.DataFrame({'x': x, 'g': g})
    S = d.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2:
        return np.nan, G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else np.nan), G

def max_drawdown(pnl_dollars, dates):
    if len(pnl_dollars) == 0:
        return 0.0, 0.0
    order = np.argsort(np.asarray(dates), kind='stable')
    cum = np.cumsum(np.asarray(pnl_dollars)[order])
    peaks = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    dd = peaks - cum
    return float(dd.max()), float(cum[-1])

def prep_pool(sub):
    """Return dict slate_date -> date payload."""
    sub = sub.dropna(subset=['ask', 'hit'])
    sub = sub[(sub['ask'] > 0) & (sub['ask'] <= 1)].copy()
    out = {}
    for d, g in sub.groupby('slate_date'):
        g = g.reset_index(drop=True)
        g['game_id'] = pd.factorize(g['game_key'].astype(str))[0]
        g['ent_id'] = pd.factorize(g['entity'].astype(str))[0]
        games = []
        for gid, gg in g.groupby('game_id'):
            games.append(dict(
                asks=gg['ask'].to_numpy(float),
                hits=gg['hit'].to_numpy(int),
                ents=gg['ent_id'].to_numpy(int),
                bids=gg['bucket'].map(bidx).fillna(-1).astype(int).to_numpy(),
                tickers=gg['ticker'].astype(str).to_numpy(),
                sport=gg['sport'].astype(str).to_numpy(),
                series=gg['series'].astype(str).to_numpy(),
            ))
        out[d] = dict(
            games=games, n_games=len(games),
            n_ents=int(g['ent_id'].nunique()),
            g_idx=g['game_id'].to_numpy(int),
            ent_idx=g['ent_id'].to_numpy(int),
            b_idx=g['bucket'].map(bidx).fillna(-1).astype(int).to_numpy(),
            asks=g['ask'].to_numpy(float),
            hits=g['hit'].to_numpy(int),
            game_keys=g['game_key'].astype(str).to_numpy(),
        )
    return out

def sample_random(payload, k, rng):
    dates = list(payload.keys())
    eligible = [d for d in dates if payload[d]['n_games'] >= k and payload[d]['n_ents'] >= k]
    if not eligible:
        return None
    out = []
    attempts = 0
    while len(out) < B and attempts < B * 80:
        attempts += 1
        d = eligible[int(rng.integers(len(eligible)))]
        pg = payload[d]
        gsel = rng.choice(pg['n_games'], size=k, replace=False)
        pa = 1.0; win = 1; ents = []; gks = []
        ok = True
        for gi in gsel:
            g = pg['games'][int(gi)]
            j = int(rng.integers(len(g['asks'])))
            e = int(g['ents'][j])
            if e in ents:
                # try another leg in this game
                tried = 0
                while e in ents and tried < len(g['asks']):
                    j = (j + 1) % len(g['asks']); e = int(g['ents'][j]); tried += 1
                if e in ents:
                    ok = False; break
            ents.append(e)
            pa *= float(g['asks'][j])
            win *= int(g['hits'][j])
            gks.append(float(gi))
        if ok:
            out.append((d, pa, win, int(gsel[0])))
    if len(out) < max(30, int(0.5 * B)):
        return None
    return out

def sample_negcorr(payload, k, rng):
    if k == 1:
        return sample_random(payload, k, rng)
    dates = list(payload.keys())
    eligible = [d for d in dates if payload[d]['n_games'] >= k and payload[d]['n_ents'] >= k]
    if not eligible:
        return None
    out = []
    attempts = 0
    while len(out) < B and attempts < B * 80:
        attempts += 1
        d = eligible[int(rng.integers(len(eligible)))]
        pg = payload[d]
        n = len(pg['asks'])
        avail = np.ones(n, dtype=bool)
        sel_b = []
        sel_ent = set()
        sel_g = set()
        pa = 1.0; win = 1
        # first leg random
        j = int(rng.integers(n))
        ok = True
        for step in range(k):
            if step == 0:
                jj = j
            else:
                cand = np.where(avail)[0]
                if len(cand) == 0:
                    ok = False; break
                cb = pg['b_idx'][cand]
                # mean correlation with selected buckets; missing bucket (-1) -> 0
                sc = np.zeros(len(cand))
                for sb in sel_b:
                    sc += np.where((cb >= 0) & (sb >= 0), corr_mat[np.clip(cb, 0, len(corr_mat) - 1), sb], 0.0)
                sc = sc / max(len(sel_b), 1)
                sc = sc + rng.random(len(cand)) * 1e-6
                jj = int(cand[int(np.argmin(sc))])
            g = int(pg['g_idx'][jj]); e = int(pg['ent_idx'][jj]); b = int(pg['b_idx'][jj])
            pa *= float(pg['asks'][jj]); win *= int(pg['hits'][jj])
            sel_b.append(b); sel_ent.add(e); sel_g.add(g)
            avail[pg['g_idx'] == g] = False
            avail[pg['ent_idx'] == e] = False
        if ok:
            out.append((d, pa, win, int(pg['g_idx'][j])))
    if len(out) < max(30, int(0.5 * B)):
        return None
    return out

def summarize(tickets, k, pool, construction, base_pool):
    if tickets is None or len(tickets) < 1:
        return None
    dates = np.array([t[0] for t in tickets])
    pa = np.array([t[1] for t in tickets], float)
    win = np.array([t[2] for t in tickets], float)
    anchor = np.array([t[3] for t in tickets], float)
    fee = fee_combo(pa)
    cost = pa + fee
    hc_d = HC_DISC[k]; hc_dp = HC_DISC_PREFEE[k]; hc_b = HC_BASE[k]
    roi0 = win / cost - 1.0
    roi_d = win * (1 - hc_d) / cost - 1.0
    roi_dp = win * (1 - hc_dp) / cost - 1.0
    roi_b = win * (1 - hc_b) / cost - 1.0
    pnl_d = 2.50 * roi_d
    pnl_b = 2.50 * roi_b
    dd_d, final_d = max_drawdown(pnl_d, dates)
    dd_b, final_b = max_drawdown(pnl_b, dates)
    t_d, G_d = cluster_t(roi_d, dates)
    t_d_anchor, G_anchor = cluster_t(roi_d, anchor)
    t0, _ = cluster_t(roi0, dates)
    tb, _ = cluster_t(roi_b, dates)
    # break-even RFQ haircut on fixed $2.50 stake: (1-h)*mean(win/cost)-1=0
    m = float((win / cost).mean())
    h_be = float(1.0 - 1.0 / m) if m > 0 else None
    staked = 2.50 * len(pa)
    return {
        'pool': pool, 'base_pool': base_pool, 'construction': construction, 'split': 'test',
        'k': int(k), 'n_tickets': int(len(pa)), 'n_date_clusters': int(G_d),
        'n_dates_pool': int(len(set(dates))), 'n_anchor_game_clusters': int(G_anchor),
        'avg_prod_ask': float(pa.mean()), 'avg_fee_combo': float(fee.mean()),
        'avg_cost_per_contract': float(cost.mean()),
        'ticket_hit_rate': float(win.mean()),
        'roi_no_haircut': float(roi0.mean()),
        'roi_disc002': float(roi_d.mean()),
        'roi_disc002_prefee': float(roi_dp.mean()),
        'roi_base_curve': float(roi_b.mean()),
        'haircut_disc002': float(hc_d), 'haircut_base_curve': float(hc_b),
        'pnl_dollars_per_ticket_disc002': float(pnl_d.mean()),
        'total_pnl_dollars_disc002': float(pnl_d.sum()),
        'staked_dollars': float(staked),
        'max_drawdown_dollars_disc002': float(dd_d),
        'max_drawdown_pct_staked_disc002': float(dd_d / staked) if staked > 0 else None,
        'final_cum_pnl_dollars_disc002': float(final_d),
        'pnl_dollars_per_ticket_base': float(pnl_b.mean()),
        'total_pnl_dollars_base': float(pnl_b.sum()),
        'max_drawdown_dollars_base': float(dd_b),
        'break_even_haircut': h_be,
        'cluster_t_date_disc002': float(t_d) if t_d == t_d else None,
        'cluster_t_anchor_game_disc002': float(t_d_anchor) if t_d_anchor == t_d_anchor else None,
        'cluster_t_date_no_haircut': float(t0) if t0 == t0 else None,
        'cluster_t_date_base_curve': float(tb) if tb == tb else None,
    }

def main():
    pools = pd.read_csv(IN / 'ticket_pools.csv')
    corr_df = pd.read_csv(IN / 'bucket_corr.csv', index_col=0)
    global bidx, corr_mat
    bidx = {b: i for i, b in enumerate(corr_df.columns)}
    corr_mat = corr_df.to_numpy(float)
    print('pools', pools['pool'].nunique(), 'rows', len(pools), 'B', B, 'buckets', corr_mat.shape)
    results = {}
    for pool in sorted(pools['pool'].unique()):
        sub = pools[pools['pool'] == pool].copy()
        construction = str(sub['construction'].iloc[0]) if 'construction' in sub.columns else 'random'
        base_pool = str(sub['base_pool'].iloc[0]) if 'base_pool' in sub.columns else pool
        payload = prep_pool(sub)
        rows = []
        for k in LEG_COUNTS:
            rng = np.random.default_rng(SEED + 1000 * k + (abs(hash(pool)) % 9973))
            if construction == 'negcorr' and k >= 2:
                tickets = sample_negcorr(payload, k, rng)
            else:
                tickets = sample_random(payload, k, rng)
            r = summarize(tickets, k, pool, construction, base_pool)
            if r is not None:
                rows.append(r)
                print(f"{pool} k={k} n={r['n_tickets']} hit={r['ticket_hit_rate']:.3f} "
                      f"ask={r['avg_prod_ask']:.3f} roi_disc={r['roi_disc002']:.4f} "
                      f"roi_base={r['roi_base_curve']:.4f} h_be={r['break_even_haircut']:.4f} "
                      f"t={r['cluster_t_date_disc002']} G={r['n_date_clusters']}")
        results[pool] = rows
    out = {
        'seed': SEED, 'B': B, 'leg_counts': LEG_COUNTS,
        'haircut_curves': {'disc002_allin': HC_DISC, 'disc002_prefee': HC_DISC_PREFEE, 'fbq_win85_base': HC_BASE},
        'construction': 'same-ET-slate tickets; one leg per game; one leg per player/entity',
        'results': results,
    }
    (OUT / 'ticket_sim_results.json').write_text(json.dumps(out, indent=1))
    print('wrote', OUT / 'ticket_sim_results.json', 'pools', len(results))

if __name__ == '__main__':
    main()
