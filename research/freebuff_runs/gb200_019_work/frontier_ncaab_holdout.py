#!/usr/bin/env python3
"""GB200-019 NCAAB C_frontier: single holdout scoring pass.

Reads frozen_manifest.json written by frontier_ncaab_discovery.py (hash checked),
then scores NCAAB holdout rows (is_holdout==1) ONCE. No tuning after this.
Writes holdout_eval.json.
"""
import json, os, hashlib
from datetime import datetime
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss'
WORK = os.path.dirname(os.path.abspath(__file__))
BAND_LO, BAND_HI = 0.80, 0.95

manifest = json.load(open(f'{WORK}/frozen_manifest.json'))
sha_now = hashlib.sha256(open(f'{WORK}/frozen_manifest.json', 'rb').read()).hexdigest()
sha_rec = open(f'{WORK}/frozen_manifest.sha256').read().strip()
assert sha_now == sha_rec, 'manifest hash mismatch'
print('manifest sha OK', sha_now[:16])

real = pd.read_parquet(f'{BASE}/inputs/real_distinct_legs.parquet')
c_all = real[real['sport'] == 'cbb'].copy()
c_all['price'] = pd.to_numeric(c_all['price'], errors='coerce')
c_all['hit'] = pd.to_numeric(c_all['hit'], errors='coerce')
c_all['mp'] = pd.to_numeric(c_all['cal_p'], errors='coerce').fillna(pd.to_numeric(c_all['model_p'], errors='coerce'))
c_all['slate_date'] = c_all['placed_date'].astype(str)
c_all['is_live'] = c_all['live'] == True
c_all['is_prot'] = c_all['prot'] == True

hold_all = c_all[(c_all['is_holdout'] == 1) & c_all['price'].notna() & c_all['hit'].notna()].copy()
hold_pre = hold_all[~hold_all['is_live']].copy()

# derived band columns (same definitions as discovery)
band_hold = hold_all[(hold_all['price'] >= BAND_LO) & (hold_all['price'] < BAND_HI)].copy()
band_hold['lead_b'] = pd.cut(band_hold['lead_h'], [-0.01, 1, 3, 8, 99],
                             labels=['0-1h', '1-3h', '3-8h', '>8h'])
band_hold['lead_b'] = band_hold['lead_b'].astype(object).where(band_hold['lead_h'].notna(), 'missing')
band_hold['gap'] = band_hold['mp'] - band_hold['price']
band_hold['gap_b'] = pd.cut(band_hold['gap'], [-9, -0.03, -0.01, 0.01, 0.03, 9],
                            labels=['<-3c', '-3..-1c', '-1..+1c', '+1..+3c', '>+3c'])
band_hold['gap_b'] = band_hold['gap_b'].astype(object).where(band_hold['gap'].notna(), 'missing')
band_hold['mp_b'] = pd.cut(band_hold['mp'], [0, 0.85, 0.90, 0.95, 1.01],
                           labels=['<0.85', '0.85-0.90', '0.90-0.95', '>=0.95'])
band_hold['mp_b'] = band_hold['mp_b'].astype(object).where(band_hold['mp'].notna(), 'missing')
band_hold['price_b'] = pd.cut(band_hold['price'], [0.80, 0.85, 0.90, 0.95],
                              labels=['0.80-0.85', '0.85-0.90', '0.90-0.95'], right=False)
band_hold['live_s'] = np.where(band_hold['is_live'], 'live', 'pregame')
band_hold['prot_s'] = np.where(band_hold['is_prot'], 'prot', 'unprot')
band_hold['side_s'] = band_hold['side'].astype(str)


def leg_edge_stats(sub):
    n = len(sub)
    G = int(sub['game_key'].nunique()) if n else 0
    if n == 0 or G < 2:
        return dict(n=n, games=G, hit=(float(sub['hit'].mean()) if n else None),
                    price=(float(sub['price'].mean()) if n else None),
                    edge=(float(sub['hit'].mean() - sub['price'].mean()) if n else None),
                    se=None, p=None)
    r = (sub['hit'].astype(float) - sub['price'].astype(float)).to_numpy()
    mean_r = float(r.mean())
    hit = float(sub['hit'].astype(float).mean())
    price = float(sub['price'].astype(float).mean())
    tmp = sub[['game_key']].copy()
    tmp['r'] = r
    cl = tmp.groupby('game_key')['r'].agg(['sum', 'size'])
    scores = cl['sum'].to_numpy() - cl['size'].to_numpy() * mean_r
    var = (G / (G - 1.0)) * float(np.sum(scores ** 2)) / (n ** 2)
    se = float(np.sqrt(var))
    if se > 0:
        tstat = (hit - price) / se
        p = float(2 * (1 - tdist.cdf(abs(tstat), df=G - 1)))
    else:
        p = 1.0
    return dict(n=n, games=G, hit=hit, price=price, edge=hit - price, se=se, p=p)


def leg_mask_for_spec(spec):
    dim = spec['dimension']; vals = spec['values']
    if dim == 'all':
        return pd.Series(True, index=band_hold.index)
    if dim == 'mtype2':
        return band_hold['mtype2'] == vals[0]
    if dim == 'side':
        return band_hold['side_s'] == vals[0]
    if dim == 'price_b':
        return band_hold['price_b'].astype(str) == vals[0]
    if dim == 'live_s':
        return band_hold['live_s'] == vals[0]
    if dim == 'prot_s':
        return band_hold['prot_s'] == vals[0]
    if dim == 'lead_b':
        return band_hold['lead_b'].astype(str) == vals[0]
    if dim == 'gap_b':
        return band_hold['gap_b'].astype(str) == vals[0]
    if dim == 'mp_b':
        return band_hold['mp_b'].astype(str) == vals[0]
    if dim == 'mtype2_x_price':
        return (band_hold['mtype2'] == vals[0]) & (band_hold['price_b'].astype(str) == vals[1])
    if dim == 'side_x_price':
        return (band_hold['side_s'] == vals[0]) & (band_hold['price_b'].astype(str) == vals[1])
    if dim == 'mtype2_x_live':
        return (band_hold['mtype2'] == vals[0]) & (band_hold['live_s'] == vals[1])
    raise ValueError(dim)


def ticket_holdout(spec):
    df = hold_pre
    rows = []
    for date, g in df.groupby('slate_date', sort=True):
        if spec['policy'] == 'band_topk':
            pool = g[(g['price'] >= spec['band'][0]) & (g['price'] < spec['band'][1])]
        else:
            pool = g[g['price'] >= spec['floor']]
        if spec.get('rank', 'price') == 'mp':
            pool = pool.dropna(subset=['mp']).sort_values('mp', ascending=False, kind='mergesort')
        else:
            pool = pool.sort_values('price', ascending=False, kind='mergesort')
        pool = pool.drop_duplicates('game_key', keep='first')
        if len(pool) < spec['k']:
            continue
        sel = pool.head(spec['k'])
        implied = float(np.clip(np.prod(sel['price'].to_numpy(dtype=float)), 0.01, 0.999))
        rows.append(dict(date=str(date), n_games=int(g['game_key'].nunique()),
                         all_hit=int(sel['hit'].astype(int).all()), implied=implied,
                         payout=1.0 / implied))
    return pd.DataFrame(rows)


def ticket_holdout_legs(spec):
    if spec['policy'] == 'band_topk':
        sub = hold_pre[(hold_pre['price'] >= spec['band'][0]) & (hold_pre['price'] < spec['band'][1])]
    else:
        sub = hold_pre[hold_pre['price'] >= spec['floor']]
    return leg_edge_stats(sub)


def verdict_for(disc_edge, disc_q, folds_pos, folds_valid, hold_edge, hold_n, kind='leg',
                hold_ticket_n=0, hold_ticket_hits=0, hold_ticket_p0=None, disc_p0=None):
    discsig = (disc_edge is not None and not pd.isna(disc_edge) and disc_edge != 0)
    sign = 1 if (disc_edge is not None and disc_edge > 0) else -1
    folds_same = (folds_valid > 0) and ((folds_pos == folds_valid) if sign > 0 else (folds_pos == 0))
    disc_confirmed_signal = bool(discsig and (disc_q is not None) and (not pd.isna(disc_q)) and disc_q <= 0.10 and folds_same)
    if hold_n is not None and hold_n >= 20 and hold_edge is not None and disc_edge is not None and (disc_edge * hold_edge < 0):
        return 'NOT CONFIRMED'
    if kind == 'ticket':
        if hold_ticket_n >= 1 and sign > 0 and hold_ticket_hits == 0:
            return 'NOT CONFIRMED'
        if (disc_confirmed_signal and hold_n is not None and hold_n >= 20 and hold_edge is not None
                and sign * hold_edge >= 0 and hold_ticket_n >= 5 and hold_ticket_p0 is not None
                and hold_ticket_p0 >= disc_p0 - 0.05):
            return 'CONFIRMED'
        return 'INCONCLUSIVE'
    else:
        if (disc_confirmed_signal and hold_n >= 20 and hold_edge is not None
                and sign * hold_edge > 0 and abs(hold_edge) >= 0.005):
            return 'CONFIRMED'
        return 'INCONCLUSIVE'


out = {
    'scored_utc': datetime.utcnow().isoformat() + 'Z',
    'manifest_sha256': sha_now,
    'holdout_universe': {
        'all_ncaab_legs': int(len(hold_all)),
        'pregame_legs': int(len(hold_pre)),
        'band_80_95_legs': int(len(band_hold)),
        'dates': sorted(hold_all['slate_date'].unique().tolist()),
        'games_all': int(hold_all['game_key'].nunique()),
        'games_pregame': int(hold_pre['game_key'].nunique()),
    },
    'tickets': [],
    'legs': [],
}

for t in manifest['frozen_tickets']:
    spec = t['spec']
    td = ticket_holdout(spec)
    hl = ticket_holdout_legs(spec)
    tn = int(len(td))
    th = int(td['all_hit'].sum()) if tn else 0
    tp0 = float(th / tn) if tn else None
    timp = float(td['implied'].mean()) if tn else None
    tpayout = float(td['payout'].median()) if tn else None
    fedges = None
    q = t.get('disc_q_bh')
    fp, fv = [int(x) for x in t['disc_folds'].split('/')]
    v = verdict_for(t['disc_edge'], q, fp, fv, hl.get('edge'), hl.get('n'),
                    kind='ticket', hold_ticket_n=tn, hold_ticket_hits=th,
                    hold_ticket_p0=tp0, disc_p0=t['disc_p0'])
    rec = dict(
        label=t['label'], spec=spec,
        disc=dict(n=t['disc_n'], hits=t['disc_hits'], p0=t['disc_p0'], price=t['disc_price'],
                  payout=t['disc_payout_median'], edge=t['disc_edge'], folds=t['disc_folds'],
                  p_cons=t.get('disc_p_cons'), q_bh=q),
        hold_ticket=dict(n=tn, hits=th, p0=tp0, implied=timp, payout_median=tpayout,
                         detail=td.to_dict('records')),
        hold_legs=dict(hl),
        verdict=v,
    )
    out['tickets'].append(rec)

for l in manifest['frozen_legs']:
    spec = l['spec']
    mask = leg_mask_for_spec(spec)
    hl = leg_edge_stats(band_hold[mask])
    q = l.get('disc_q_bh')
    fp, fv = [int(x) for x in l['disc_folds'].split('/')]
    v = verdict_for(l['disc_edge'], q, fp, fv, hl.get('edge'), hl.get('n'), kind='leg')
    rec = dict(
        label=l['label'], spec=spec,
        disc=dict(n=l['disc_n'], games=l['disc_games'], hit=l['disc_hit'], price=l['disc_price'],
                  edge=l['disc_edge'], folds=l['disc_folds'], p=l.get('disc_p'), q_bh=q),
        hold=dict(hl), verdict=v,
    )
    out['legs'].append(rec)

with open(f'{WORK}/holdout_eval.json', 'w') as f:
    json.dump(out, f, indent=1, default=str)

print('HOLDOUT universe:', out['holdout_universe'])
print('\nTICKET CANDIDATES')
for r in out['tickets']:
    d = r['disc']; h = r['hold_ticket']; hl = r['hold_legs']
    print(f"{r['label'][:34]:34s} disc n={d['n']} p0={d['p0']:.3f} pr={d['price']:.3f} edge={d['edge']:+.3f} folds={d['folds']} q={d['q_bh']} | "
          f"hold ticket n={h['n']} p0={h['p0']} pay={h['payout_median']} | hold legs n={hl['n']} hit={hl['hit']} pr={hl['price']} edge={hl['edge']} | {r['verdict']}")
print('\nLEG CANDIDATES')
for r in out['legs']:
    d = r['disc']; h = r['hold']
    print(f"{r['label'][:38]:38s} disc n={d['n']} hit={d['hit']:.3f} pr={d['price']:.3f} edge={d['edge']:+.3f} folds={d['folds']} q={d['q_bh']} | "
          f"hold n={h['n']} hit={h['hit']} pr={h['price']} edge={h['edge']} | {r['verdict']}")

from collections import Counter
print('\nTICKET verdicts:', Counter(r['verdict'] for r in out['tickets']))
print('LEG verdicts:', Counter(r['verdict'] for r in out['legs']))
