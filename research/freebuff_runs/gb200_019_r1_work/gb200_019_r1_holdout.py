#!/usr/bin/env python3
"""GB200-019-R1 NCAAB C_frontier refill pass 1 -- ONE-PASS HOLDOUT SCORING.

Verifies frozen_manifest.sha256, then loads holdout rows (real_distinct_legs
NCAAB, is_holdout==1, placed >= 2026-12-28) and scores every frozen rule once.
No rule is added, removed or tuned here.
"""
import json, os, hashlib
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy.stats import binom, t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss'
WORK = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_START = '2026-12-28'

# ---------------- verify frozen manifest ----------------
h_expected = open(f'{WORK}/frozen_manifest.sha256').read().strip()
h_actual = hashlib.sha256(open(f'{WORK}/frozen_manifest.json', 'rb').read()).hexdigest()
assert h_expected == h_actual, 'frozen manifest hash mismatch'
manifest = json.load(open(f'{WORK}/frozen_manifest.json'))
print('Manifest verified:', h_actual[:16], 'tickets:', len(manifest['frozen_tickets']),
      'legs:', len(manifest['frozen_legs']))

# ---------------- load holdout only ----------------
real = pd.read_parquet(f'{BASE}/inputs/real_distinct_legs.parquet')
h_all = real[(real['sport'] == 'cbb') & (real['is_holdout'] == 1)].copy()
assert len(h_all) > 0
assert h_all['placed_date'].astype(str).min() >= HOLDOUT_START
h_all['price'] = pd.to_numeric(h_all['price'], errors='coerce')
h_all['hit'] = pd.to_numeric(h_all['hit'], errors='coerce')
h_all['slate_date'] = h_all['placed_date'].astype(str)
h_all['is_live'] = h_all['live'] == True
h_all['n_tickets'] = pd.to_numeric(h_all['n_tickets'], errors='coerce')
h_all['lead_h'] = pd.to_numeric(h_all['lead_h'], errors='coerce')
h_pre = h_all[(~h_all['is_live']) &
              h_all['price'].notna() & h_all['hit'].notna()].copy()
print('Holdout all:', len(h_all), 'pregame:', len(h_pre),
      'dates:', h_pre['slate_date'].nunique(), 'games:', h_pre['game_key'].nunique())


def leg_edge_stats(sub):
    n = len(sub)
    G = int(sub['game_key'].nunique()) if n else 0
    if n == 0 or G < 2:
        hit = float(sub['hit'].astype(float).mean()) if n else np.nan
        price = float(sub['price'].astype(float).mean()) if n else np.nan
        return dict(n=n, games=G, hit=hit, price=price,
                    edge=(hit - price) if n else np.nan, p=np.nan)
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
    return dict(n=n, games=G, hit=hit, price=price, edge=hit - price, p=p)


def build_tickets(df, k, floor=None, band=None, rank='price', max_per_game=1,
                  date_min_games=None, one_per_family=None, bottom=False):
    d = df
    if band is not None:
        d = d[(d['price'] >= band[0]) & (d['price'] < band[1])]
    elif floor is not None:
        d = d[d['price'] >= floor]
    if len(d) == 0:
        return pd.DataFrame()
    if date_min_games is not None:
        ng = d.groupby('slate_date')['game_key'].nunique()
        ok = set(ng[ng >= date_min_games].index)
        d = d[d['slate_date'].isin(ok)]
        if len(d) == 0:
            return pd.DataFrame()
    if rank == 'price':
        d = d.sort_values(['slate_date', 'price'], ascending=[True, bottom], kind='mergesort')
    elif rank == 'mp':
        d = d.dropna(subset=['mp']).sort_values(['slate_date', 'mp'],
                                                ascending=[True, False], kind='mergesort')
    elif rank == 'width':
        d = d.sort_values(['slate_date', 'width', 'price'],
                          ascending=[True, True, False], kind='mergesort')
    elif rank == 'n_tickets':
        d = d.dropna(subset=['n_tickets']).sort_values(
            ['slate_date', 'n_tickets', 'price'], ascending=[True, False, False], kind='mergesort')
    if len(d) == 0:
        return pd.DataFrame()
    rows = []
    for date, g in d.groupby('slate_date', sort=True):
        if one_per_family is not None:
            seen_fam, seen_game, chosen = set(), set(), []
            for r in g.itertuples(index=False):
                fam = getattr(r, one_per_family)
                if fam in seen_fam or r.game_key in seen_game:
                    continue
                seen_fam.add(fam)
                seen_game.add(r.game_key)
                chosen.append(r)
                if len(chosen) == k:
                    break
            if len(chosen) < k:
                continue
            prices = np.array([float(r.price) for r in chosen])
            hits = np.array([int(r.hit) for r in chosen])
        else:
            if max_per_game == 1:
                g2 = g.drop_duplicates('game_key', keep='first')
            else:
                g2 = g.groupby('game_key', sort=False).head(max_per_game)
            if len(g2) < k:
                continue
            sel = g2.head(k)
            prices = sel['price'].to_numpy(dtype=float)
            hits = sel['hit'].astype(int).to_numpy()
        implied = float(np.clip(prices.prod(), 0.01, 0.999))
        rows.append({'date': str(date), 'all_hit': int(hits.min()),
                     'implied': implied, 'payout': 1.0 / implied})
    return pd.DataFrame(rows)


real_gates = {
    'all': pd.Series(True, index=h_pre.index),
    'alt_spread': h_pre['mtype2'] == 'alt_spread',
    'total': h_pre['mtype2'] == 'total',
    'moneyline': h_pre['mtype2'] == 'moneyline',
    'not_total': h_pre['mtype2'] != 'total',
    'side=yes': h_pre['side'] == 'yes',
    'side=no': h_pre['side'] == 'no',
}


def gate_legs(df, gate):
    if gate == 'all':
        return df
    if gate == 'alt_spread':
        return df[df['mtype2'] == 'alt_spread']
    if gate == 'total':
        return df[df['mtype2'] == 'total']
    if gate == 'moneyline':
        return df[df['mtype2'] == 'moneyline']
    if gate == 'not_total':
        return df[df['mtype2'] != 'total']
    if gate == 'side=yes':
        return df[df['side'] == 'yes']
    if gate == 'side=no':
        return df[df['side'] == 'no']
    return None


def kal_gate_to_holdout_proxy(df, gate):
    if gate == 'all':
        return df
    if gate == 'ML':
        return df[df['mtype2'] == 'moneyline']
    if gate == 'Spread':
        return df[df['mtype2'].isin(['spread', 'alt_spread'])]
    if gate == 'Total':
        return df[df['mtype2'] == 'total']
    if gate == 'notTotal':
        return df[df['mtype2'] != 'total']
    if gate == 'side=yes':
        return df[df['side'] == 'yes']
    if gate == 'side=no':
        return df[df['side'] == 'no']
    return None  # width/time gates: no holdout fields


ticket_results = []
for item in manifest['frozen_tickets']:
    spec = item['spec']
    fam = item['family']
    rec = dict(id=item['id'], family=fam, source=item['source'],
               spec=json.dumps(spec, sort_keys=True),
               disc_n=item['disc_n'], disc_hits=item['disc_hits'],
               disc_p0=item['disc_p0'], disc_price=item['disc_price'],
               disc_payout_median=item['disc_payout_median'],
               disc_folds=item['disc_folds'], disc_p_cons=item['disc_p_cons'],
               disc_q_bh=item['disc_q_bh'])
    if fam == 'real_ticket_new':
        td = build_tickets(
            h_pre, spec['k'], floor=spec.get('floor'),
            band=(tuple(spec['band']) if spec.get('band') else None),
            rank=spec.get('rank', 'price'),
            max_per_game=spec.get('max_per_game', 1),
            date_min_games=spec.get('date_min_games'),
            one_per_family=spec.get('one_per_family'),
            bottom=spec.get('bottom', False))
        rec['hold_ticket_n'] = int(len(td))
        rec['hold_ticket_p0'] = float(td['all_hit'].mean()) if len(td) else np.nan
        rec['hold_ticket_payout_median'] = float(td['payout'].median()) if len(td) else np.nan
        pool = gate_legs(h_pre, spec['gate'])
        if pool is not None:
            if spec.get('band') is not None:
                pool = pool[(pool['price'] >= spec['band'][0]) &
                            (pool['price'] < spec['band'][1])]
            elif spec.get('floor') is not None:
                pool = pool[pool['price'] >= spec['floor']]
            st = leg_edge_stats(pool)
            rec.update({f'hold_leg_{k}': v for k, v in st.items()})
            rec['proxy_note'] = 'leg-level pool matching shape gate/floor/band'
        else:
            rec['proxy_note'] = 'n/a'
    elif fam == 'kal_ticket_new':
        # no Kalshi quote fields in holdout; map market/side/all gates only
        pool = kal_gate_to_holdout_proxy(h_pre, spec['gate'])
        if pool is not None:
            if spec.get('band') is not None:
                pool = pool[(pool['price'] >= spec['band'][0]) &
                            (pool['price'] < spec['band'][1])]
            elif spec.get('floor') is not None:
                pool = pool[pool['price'] >= spec['floor']]
            st = leg_edge_stats(pool)
            rec.update({f'hold_leg_{k}': v for k, v in st.items()})
            rec['proxy_note'] = 'leg-level holdout proxy (market/side gate; width/time not available)'
        else:
            rec['proxy_note'] = 'n/a (quote width/time not in holdout)'
        rec['hold_ticket_n'] = 0
        rec['hold_ticket_p0'] = np.nan
    else:  # fs_hist_bands
        rec['proxy_note'] = 'n/a (no 2026-12-28+ real-vig book rows)'
        rec['hold_ticket_n'] = 0
        rec['hold_ticket_p0'] = np.nan
    ticket_results.append(rec)

leg_results = []
band_h = h_all[(h_all['price'] >= 0.80) & (h_all['price'] < 0.95)].copy()
for item in manifest['frozen_legs']:
    vals = item['spec']['values']
    dim = item['spec']['dimension']
    rec = dict(id=item['id'], family=item['family'], rule=item['rule'],
               disc_n=item['disc_n'], disc_games=item['disc_games'],
               disc_hit=item['disc_hit'], disc_price=item['disc_price'],
               disc_edge=item['disc_edge'], disc_folds=item['disc_folds'],
               disc_p=item['disc_p'], disc_q_bh=item['disc_q_bh'])
    if dim == 'mtype2_x_fine_band':
        mt, pbl = vals
        lo, hi = [float(x) for x in pbl.split('-')]
        mask = ((band_h['mtype2'] == mt) &
                (band_h['price'] >= lo) & (band_h['price'] < hi))
    elif dim == 'side_x_fine_band':
        sd, pbl = vals
        lo, hi = [float(x) for x in pbl.split('-')]
        mask = ((band_h['side'].astype(str) == sd) &
                (band_h['price'] >= lo) & (band_h['price'] < hi))
    else:
        mask = pd.Series(False, index=band_h.index)
    st = leg_edge_stats(band_h[mask])
    rec.update({f'hold_{k}': v for k, v in st.items()})
    leg_results.append(rec)

# descriptive holdout fine-band calibration (holdout only, no selection)
h_band = band_h.copy()
h_band['pb'] = pd.cut(h_band['price'], [0.80, 0.85, 0.88, 0.90, 0.92, 0.95],
                      labels=['0.80-0.85', '0.85-0.88', '0.88-0.90',
                              '0.90-0.92', '0.92-0.95'], right=False)
cal = []
for (pbl, mt), g in h_band.groupby(['pb', 'mtype2'], observed=True):
    st = leg_edge_stats(g)
    cal.append(dict(price_band=str(pbl), mtype2=str(mt), **st))


def verdict_ticket(rec):
    # Ticket-level confirmation impossible on a single holdout slate (n<=1).
    hl_n = rec.get('hold_leg_n', 0)
    hl_edge = rec.get('hold_leg_edge', np.nan)
    if rec['family'] == 'fs_hist_bands':
        return 'INCONCLUSIVE'
    disc_edge = rec['disc_p0'] - rec['disc_price']
    if hl_n and hl_n >= 20 and pd.notna(hl_edge):
        if (disc_edge > 0 and hl_edge < 0) or (disc_edge < 0 and hl_edge > 0):
            return 'NOT CONFIRMED'
    if rec.get('hold_ticket_n', 0) == 1 and disc_edge > 0 and rec['hold_ticket_p0'] == 0:
        # single holdout ticket missed
        return 'NOT CONFIRMED'
    return 'INCONCLUSIVE'


def verdict_leg(rec):
    n = rec.get('hold_n', 0)
    he = rec.get('hold_edge', np.nan)
    de = rec['disc_edge']
    qualified = (rec['disc_q_bh'] <= 0.10)
    folds = rec['disc_folds'].split('/')
    if len(folds) == 2 and int(folds[1]) >= 2:
        fp, fv = int(folds[0]), int(folds[1])
        fold_same = (fp == fv) if de > 0 else (fp == 0)
    else:
        fold_same = False
    if n is None or n < 20 or pd.isna(he):
        return 'INCONCLUSIVE'
    if (de > 0 and he < 0) or (de < 0 and he > 0):
        return 'NOT CONFIRMED'
    if qualified and fold_same and abs(he) >= 0.005:
        return 'CONFIRMED'
    return 'INCONCLUSIVE'


for r in ticket_results:
    r['verdict'] = verdict_ticket(r)
for r in leg_results:
    r['verdict'] = verdict_leg(r)

tr = pd.DataFrame(ticket_results)
lr = pd.DataFrame(leg_results)
tr.to_csv(f'{WORK}/holdout_tickets.csv', index=False)
lr.to_csv(f'{WORK}/holdout_legs.csv', index=False)
pd.DataFrame(cal).to_csv(f'{WORK}/holdout_leg_calibration.csv', index=False)

out = dict(
    created_utc=datetime.now(timezone.utc).isoformat(),
    manifest_sha256=h_actual,
    holdout_universe=dict(all_legs=int(len(h_all)), pregame_legs=int(len(h_pre)),
                          dates=int(h_pre['slate_date'].nunique()),
                          games=int(h_pre['game_key'].nunique()),
                          band_80_95_legs=int(len(band_h))),
    ticket_verdicts=tr['verdict'].value_counts().to_dict(),
    leg_verdicts=lr['verdict'].value_counts().to_dict(),
    tickets=ticket_results,
    legs=leg_results,
    holdout_calibration=cal,
)
json.dump(out, open(f'{WORK}/holdout_eval.json', 'w'), indent=1, default=str)

print('\nHoldout universe:', out['holdout_universe'])
print('Ticket verdicts:', out['ticket_verdicts'])
print('Leg verdicts:', out['leg_verdicts'])
print('\n--- Frozen leg rules scored on holdout ---')
print(lr[['id', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
          'disc_folds', 'disc_q_bh', 'hold_n', 'hold_games', 'hold_hit',
          'hold_price', 'hold_edge', 'hold_p', 'verdict']].round(4).to_string(index=False))
print('\n--- Frozen REAL ticket shapes scored on holdout (top by disc p_cons) ---')
rt = tr[tr.family == 'real_ticket_new'].sort_values('disc_p_cons')
cols = ['id', 'spec', 'disc_n', 'disc_p0', 'disc_price', 'disc_payout_median',
        'disc_p_cons', 'hold_ticket_n', 'hold_ticket_p0', 'hold_leg_n',
        'hold_leg_hit', 'hold_leg_price', 'hold_leg_edge', 'verdict']
print(rt[cols].head(25).round(4).to_string(index=False))
print('\n--- Frozen KALSHI ticket shapes (holdout proxy) ---')
kt = tr[tr.family == 'kal_ticket_new'].sort_values('disc_p_cons')
print(kt[['id', 'spec', 'disc_n', 'disc_p0', 'disc_price', 'disc_payout_median',
          'disc_p_cons', 'hold_leg_n', 'hold_leg_hit', 'hold_leg_price',
          'hold_leg_edge', 'verdict', 'proxy_note']].head(20).round(4).to_string(index=False))
print('\n--- Holdout fine-band calibration (NCAAB pregame 80-95) ---')
print(pd.DataFrame(cal).round(4).to_string(index=False))
