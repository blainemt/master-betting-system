#!/usr/bin/env python3
"""GB200-019-R1 NCAAB C_frontier refill pass 1 -- DISCOVERY ONLY.

Reads ONLY NCAAB discovery rows (real_distinct_legs is_holdout==0), the
pre-holdout Kalshi NCAAB 85-95 universe, and 2-season NCAAB real-vig
book_game_contract legs.  Holdout rows are never loaded into any variant
evaluation.  New families (not identical to prior GB200-019 / T2 ledger):
  - Kalshi ticket frontier gated by quote width, quote timing, market family,
    side; two-sided price bands; bottom-k; cap-2/game; one-per-family;
    availability filter; width-ranked selection.
  - Real NCAAB ticket shapes: new fine bands, new floors, market-family pools,
    side pools, bottom-k, cap-2/game, popularity (n_tickets) rank, mtype
    diversification, availability.
  - Real NCAAB leg-level fine-band x market/side rules (new cells).
  - Historical real-vig band shapes (supporting only).
  - Red-team diagnostics of prior GB200-019 frozen candidates (LOSO,
    date concentration, EV decomposition).
Writes discovery_ledger.jsonl, discovery_variants.csv, redteam.json,
frozen_manifest.json + sha256.
"""
import json, os, hashlib
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy.stats import binom, t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss'
WORK = os.path.dirname(os.path.abspath(__file__))
RNG_SEED = 20261230
NBOOT = 2000
HOLDOUT_START = '2026-12-28'

# ---------------- load discovery data only ----------------
real = pd.read_parquet(f'{BASE}/inputs/real_distinct_legs.parquet')
c_all = real[real['sport'] == 'cbb'].copy()
c_all['price'] = pd.to_numeric(c_all['price'], errors='coerce')
c_all['hit'] = pd.to_numeric(c_all['hit'], errors='coerce')
c_all['mp'] = pd.to_numeric(c_all['cal_p'], errors='coerce').fillna(
    pd.to_numeric(c_all['model_p'], errors='coerce'))
c_all['slate_date'] = c_all['placed_date'].astype(str)
c_all['is_live'] = c_all['live'] == True
c_all['n_tickets'] = pd.to_numeric(c_all['n_tickets'], errors='coerce')
c_all['lead_h'] = pd.to_numeric(c_all['lead_h'], errors='coerce')

disc_all = c_all[c_all['is_holdout'] == 0].copy()
assert disc_all['slate_date'].max() < HOLDOUT_START, disc_all['slate_date'].max()
disc_pre = disc_all[~disc_all['is_live']].copy()
# holdout frame is NOT constructed in this script.

kal = pd.read_csv(f'{BASE}/inputs/kalshi_legs_85_95.csv.gz',
                  usecols=['date', 'sport', 'game', 'stat_family', 'leg_type',
                           'kalshi_ticker', 'side', 'bid', 'ask',
                           'quote_minutes_before_start', 'outcome_hit'])
kal = kal[kal['sport'] == 'NCAAB'].copy()
kal['qmin'] = pd.to_numeric(kal['quote_minutes_before_start'], errors='coerce')
kal = kal[kal['qmin'] > 0].copy()
kal['bid'] = pd.to_numeric(kal['bid'], errors='coerce')
kal['ask'] = pd.to_numeric(kal['ask'], errors='coerce')
kal['price'] = kal['ask']
kal['width'] = kal['ask'] - kal['bid']
kal['hit'] = pd.to_numeric(kal['outcome_hit'], errors='coerce')
kal['slate_date'] = kal['date'].astype(str)
kal['game_key'] = kal['game'].astype(str)
assert kal['slate_date'].max() < HOLDOUT_START, kal['slate_date'].max()
kal = kal[kal['price'].notna() & kal['hit'].notna()].copy()

fs = pd.read_parquet(f'{BASE}/inputs/fs_parlay_legs.parquet',
                     columns=['sport', 'season', 'date', 'gid', 'market', 'side',
                              'ask', 'fair', 'hit', 'price_source'])
fs = fs[(fs['sport'] == 'NCAAB') & (pd.to_numeric(fs['ask'], errors='coerce') >= 0.85)].copy()
assert (fs['price_source'] == 'book_game_contract').all(), fs['price_source'].unique()
assert (pd.to_numeric(fs['fair'], errors='coerce') < pd.to_numeric(fs['ask'], errors='coerce')).all()
fs['price'] = pd.to_numeric(fs['ask'], errors='coerce')
fs['hit'] = pd.to_numeric(fs['hit'], errors='coerce')
fs['slate_date'] = fs['date'].astype(str)
fs['game_key'] = fs['gid'].astype(str)
fs = fs[fs['price'].notna() & fs['hit'].notna()].copy()

disc_pre = disc_pre[disc_pre['price'].notna() & disc_pre['hit'].notna()].copy()

# ---------------- helpers ----------------
def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def fold_assign(dates, kind='tertile'):
    ds = sorted(pd.unique(dates))
    if kind == 'fixed_real':
        def f(d):
            d = str(d)
            if d <= '2026-12-03':
                return 'F1'
            if d <= '2026-12-08':
                return 'F2'
            return 'F3'
        return {d: f(d) for d in ds}
    if kind == 'season':
        return {d: (str(d)[:4] + '-' + str(int(str(d)[:4]) + 1)[2:]) for d in ds}
    n = len(ds)
    edges = [0, max(1, n // 3), max(2, (2 * n) // 3), n]
    out = {}
    for i, d in enumerate(ds):
        if i < edges[1]:
            out[d] = 'F1'
        elif i < edges[2]:
            out[d] = 'F2'
        else:
            out[d] = 'F3'
    return out


EMPTY_TD = pd.DataFrame(columns=['date', 'n_games', 'all_hit', 'implied',
                                 'payout', 'min_leg_price', 'max_leg_price'])


def build_tickets(df, k, floor=None, band=None, rank='price', max_per_game=1,
                  date_min_games=None, one_per_family=None, bottom=False):
    """One ticket per slate date (vectorized). Returns date, all_hit, implied, payout."""
    d = df
    if band is not None:
        d = d[(d['price'] >= band[0]) & (d['price'] < band[1])]
    elif floor is not None:
        d = d[d['price'] >= floor]
    if len(d) == 0:
        return EMPTY_TD.copy()
    if date_min_games is not None:
        ng = d.groupby('slate_date')['game_key'].nunique()
        ok = set(ng[ng >= date_min_games].index)
        d = d[d['slate_date'].isin(ok)]
        if len(d) == 0:
            return EMPTY_TD.copy()
    if rank == 'price':
        # top-k: highest price first (bottom=False); bottom-k: lowest first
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
    else:
        raise ValueError(rank)
    if len(d) == 0:
        return EMPTY_TD.copy()
    if one_per_family is not None:
        rows = []
        for date, g in d.groupby('slate_date', sort=True):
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
            implied = float(np.clip(prices.prod(), 0.01, 0.999))
            rows.append({'date': str(date), 'n_games': int(g['game_key'].nunique()),
                         'all_hit': int(hits.min()), 'implied': implied,
                         'payout': 1.0 / implied, 'min_leg_price': float(prices.min()),
                         'max_leg_price': float(prices.max())})
        return pd.DataFrame(rows) if rows else EMPTY_TD.copy()
    if max_per_game == 1:
        d = d.drop_duplicates(['slate_date', 'game_key'], keep='first')
    else:
        d = d.copy()
        d['_gcnt'] = d.groupby(['slate_date', 'game_key']).cumcount()
        d = d[d['_gcnt'] < max_per_game]
    d = d.copy()
    d['_rk'] = d.groupby('slate_date', sort=False).cumcount()
    sel = d[d['_rk'] < k].copy()
    if len(sel) == 0:
        return EMPTY_TD.copy()
    g = sel.groupby('slate_date')
    out = pd.DataFrame({
        'n_legs': g['hit'].size(),
        'all_hit': g['hit'].min().astype(int),
        'implied': g['price'].prod().clip(0.01, 0.999),
        'min_leg_price': g['price'].min(),
        'max_leg_price': g['price'].max(),
    }).reset_index().rename(columns={'slate_date': 'date'})
    out = out[out['n_legs'] == k].copy()
    out['date'] = out['date'].astype(str)
    out['n_games'] = int(d['game_key'].nunique())
    out['payout'] = 1.0 / out['implied']
    out = out[['date', 'n_games', 'all_hit', 'implied', 'payout',
               'min_leg_price', 'max_leg_price']]
    return out if len(out) else EMPTY_TD.copy()


def eval_tickets(td, folds):
    n = len(td)
    if n == 0:
        return dict(n=0, hits=0, p0=np.nan, mean_implied=np.nan, edge=np.nan,
                    ev=np.nan, ev_median_payout=np.nan, payout_median=np.nan,
                    payout_mean=np.nan, boot_p=np.nan, binom_p=np.nan,
                    p_cons=np.nan, folds_pos=0, folds_valid=0, min_fold_p0=np.nan,
                    fold_detail='', date_share_top_hit=np.nan, loso_p0_min=np.nan,
                    loso_p0_max=np.nan)
    hits = int(td['all_hit'].sum())
    p0 = hits / n
    mean_implied = float(td['implied'].mean())
    edge = p0 - mean_implied
    ev = float((td['all_hit'] * td['payout']).mean() - 1.0)
    payout_median = float(td['payout'].median())
    payout_mean = float(td['payout'].mean())
    bp = float(binom.sf(hits - 1, n, np.clip(mean_implied, 1e-6, 1 - 1e-6)))
    vals = td[['all_hit', 'implied']].to_numpy(dtype=float)
    rng = np.random.default_rng(RNG_SEED)
    idx = rng.integers(0, n, size=(NBOOT, n))
    boot_edge = vals[idx, 0].mean(axis=1) - vals[idx, 1].mean(axis=1)
    boot_p = float((boot_edge <= 0).mean())
    p_cons = max(bp, boot_p)
    td = td.copy()
    td['fold'] = td['date'].map(folds)
    fstats = []
    for f, g in td.groupby('fold'):
        if len(g) == 0 or pd.isna(f):
            continue
        fe = float(g['all_hit'].mean() - g['implied'].mean())
        fstats.append((str(f), int(len(g)), float(g['all_hit'].mean()), fe))
    folds_valid = len(fstats)
    folds_pos = sum(1 for _, _, _, fe in fstats if fe > 0)
    min_fold_p0 = min([fp for _, _, fp, _ in fstats]) if fstats else np.nan
    # leave-one-date-out P0 (fast from date aggregates)
    byd = td.groupby('date')['all_hit'].agg(['sum', 'size'])
    if len(byd) >= 2:
        loso = (hits - byd['sum']) / (n - byd['size'])
        loso_min = float(loso.min())
        loso_max = float(loso.max())
    else:
        loso_min = loso_max = np.nan
    date_share = float(byd['sum'].max() / hits) if hits > 0 else np.nan
    return dict(n=n, hits=hits, p0=p0, mean_implied=mean_implied, edge=edge,
                ev=ev, ev_median_payout=(p0 * payout_median - 1.0),
                payout_median=payout_median, payout_mean=payout_mean,
                boot_p=boot_p, binom_p=bp, p_cons=p_cons,
                folds_pos=folds_pos, folds_valid=folds_valid,
                min_fold_p0=min_fold_p0,
                fold_detail=';'.join(f'{f}:n={fn},p0={fp:.3f},edge={fe:+.3f}'
                                     for f, fn, fp, fe in fstats),
                date_share_top_hit=date_share, loso_p0_min=loso_min,
                loso_p0_max=loso_max)


def leg_edge_stats(sub):
    n = len(sub)
    G = int(sub['game_key'].nunique()) if n else 0
    if n == 0 or G < 2:
        hit = float(sub['hit'].astype(float).mean()) if n else np.nan
        price = float(sub['price'].astype(float).mean()) if n else np.nan
        return dict(n=n, games=G, hit=hit, price=price,
                    edge=(hit - price) if n else np.nan, se=np.nan, p=np.nan)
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


# ---------------- folds ----------------
folds_real = fold_assign(disc_pre['slate_date'], 'fixed_real')
folds_kal = fold_assign(kal['slate_date'], 'tertile')
folds_fs = fold_assign(fs['slate_date'], 'season')

ledger = []
vid = {'kal_ticket_new': 0, 'real_ticket_new': 0, 'real_leg_fine_band': 0,
       'fs_hist_bands': 0, 'redteam_diag': 0}
PREFIX = {'kal_ticket_new': 'KAL', 'real_ticket_new': 'RTC',
          'real_leg_fine_band': 'RLE', 'fs_hist_bands': 'FSH',
          'redteam_diag': 'RTD'}


def next_id(family):
    vid[family] += 1
    return f'{PREFIX[family]}-{vid[family]:03d}'


# ---------------- Family A: Kalshi new gated ticket shapes ----------------
kal_gates = {
    'all': (kal['price'].notna()),
    'width<=2c': (kal['width'] <= 0.02),
    'width<=4c': (kal['width'] <= 0.04),
    'width>=6c': (kal['width'] >= 0.06),
    'qmin<=30': (kal['qmin'] <= 30),
    'qmin<=60': (kal['qmin'] <= 60),
    'qmin>=240': (kal['qmin'] >= 240),
    'width<=2c&qmin<=60': ((kal['width'] <= 0.02) & (kal['qmin'] <= 60)),
    'ML': (kal['stat_family'] == 'ML'),
    'Spread': (kal['stat_family'] == 'Spread'),
    'Total': (kal['stat_family'] == 'Total'),
    'notTotal': (kal['stat_family'] != 'Total'),
    'side=yes': (kal['side'] == 'yes'),
    'side=no': (kal['side'] == 'no'),
}


def add_kal_ticket(gate, k, floor=None, band=None, rank='price', max_per_game=1,
                   date_min_games=None, one_per_family=None, bottom=False):
    df = kal[kal_gates[gate]].copy()
    td = build_tickets(df, k, floor=floor, band=band, rank=rank,
                       max_per_game=max_per_game, date_min_games=date_min_games,
                       one_per_family=one_per_family, bottom=bottom)
    st = eval_tickets(td, folds_kal)
    rec = dict(family='kal_ticket_new', id=next_id('kal_ticket_new'),
               source='kalshi85_95_ncaab', gate=gate, policy=(
                   'band_bottomk' if (bottom and band is not None) else
                   ('band_topk' if band is not None else 'floor_topk')),
               floor=floor, band_lo=(band[0] if band else None),
               band_hi=(band[1] if band else None), rank=rank,
               max_per_game=max_per_game, date_min_games=date_min_games,
               one_per_family=one_per_family, bottom=bottom, k=k, **st)
    ledger.append(rec)
    return rec


# A1. gate x floor x k
for gate in kal_gates:
    for floor in [0.85, 0.88, 0.90, 0.92]:
        for k in [1, 2, 3, 4, 5, 6]:
            add_kal_ticket(gate, k, floor=floor)

# A2. gate x two-sided bands x k
kal_band_gates = ['all', 'width<=2c', 'qmin<=60', 'ML', 'notTotal', 'Spread']
kal_bands = [(0.85, 0.90), (0.90, 0.95), (0.88, 0.95), (0.85, 0.88),
             (0.88, 0.90), (0.90, 0.92), (0.92, 0.95)]
for gate in kal_band_gates:
    for band in kal_bands:
        for k in [1, 2, 3, 4]:
            add_kal_ticket(gate, k, band=band)

# A3. bottom-k (cheapest legs -> higher payout)
for gate in ['all', 'width<=2c', 'ML']:
    for band in [(0.85, 0.90), (0.90, 0.95), (0.85, 0.95)]:
        for k in [1, 2, 3]:
            add_kal_ticket(gate, k, band=band, bottom=True)

# A4. cap-2 per game
for gate in ['all', 'width<=2c']:
    for k in [4, 6]:
        add_kal_ticket(gate, k, floor=0.90, max_per_game=2)

# A5. one leg per market family
for floor in [0.90, 0.92]:
    add_kal_ticket('all', 3, floor=floor, one_per_family='stat_family')

# A6. availability filter (slates >= 10 eligible games)
for floor in [0.88, 0.90]:
    add_kal_ticket('all', 4, floor=floor, date_min_games=10)

# A7. width-ranked selection
for floor, ks in [(0.88, [4]), (0.90, [3, 4])]:
    for k in ks:
        add_kal_ticket('all', k, floor=floor, rank='width')

# ---------------- Family B: Real NCAAB new ticket shapes ----------------
real_gates = {
    'all': pd.Series(True, index=disc_pre.index),
    'alt_spread': disc_pre['mtype2'] == 'alt_spread',
    'total': disc_pre['mtype2'] == 'total',
    'moneyline': disc_pre['mtype2'] == 'moneyline',
    'not_total': disc_pre['mtype2'] != 'total',
    'side=yes': disc_pre['side'] == 'yes',
    'side=no': disc_pre['side'] == 'no',
}


def add_real_ticket(gate, k, floor=None, band=None, rank='price',
                    max_per_game=1, date_min_games=None,
                    one_per_family=None, bottom=False):
    df = disc_pre[real_gates[gate]].copy()
    td = build_tickets(df, k, floor=floor, band=band, rank=rank,
                       max_per_game=max_per_game, date_min_games=date_min_games,
                       one_per_family=one_per_family, bottom=bottom)
    st = eval_tickets(td, folds_real)
    rec = dict(family='real_ticket_new', id=next_id('real_ticket_new'),
               source='real_pregame_ncaab', gate=gate, policy=(
                   'band_bottomk' if (bottom and band is not None) else
                   ('band_topk' if band is not None else 'floor_topk')),
               floor=floor, band_lo=(band[0] if band else None),
               band_hi=(band[1] if band else None), rank=rank,
               max_per_game=max_per_game, date_min_games=date_min_games,
               one_per_family=one_per_family, bottom=bottom, k=k, **st)
    ledger.append(rec)
    return rec


# B1. new fine bands
for band in [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.88, 0.92)]:
    for k in [1, 2, 3, 4, 5]:
        add_real_ticket('all', k, band=band)
# B2. new floors
for floor in [0.86, 0.89, 0.91, 0.93]:
    for k in [1, 2, 3, 4, 5, 6]:
        add_real_ticket('all', k, floor=floor)
# B3. market-family pools
for gate in ['alt_spread', 'total', 'moneyline', 'not_total']:
    for floor in [0.85, 0.90]:
        for k in [1, 2, 3, 4]:
            add_real_ticket(gate, k, floor=floor)
# B4. side pools
for gate in ['side=yes', 'side=no']:
    for floor in [0.85, 0.90]:
        for k in [1, 2, 3]:
            add_real_ticket(gate, k, floor=floor)
# B5. bottom-k
for band in [(0.85, 0.90), (0.90, 0.95), (0.85, 0.95)]:
    for k in [1, 2, 3]:
        add_real_ticket('all', k, band=band, bottom=True)
# B6. cap-2 per game
for k in [4, 6]:
    add_real_ticket('all', k, floor=0.90, max_per_game=2)
# B7. popularity rank (n_tickets)
for floor in [0.88, 0.90]:
    for k in [3, 4]:
        add_real_ticket('all', k, floor=floor, rank='n_tickets')
# B8. availability filter (>=10 games)
add_real_ticket('all', 4, floor=0.90, date_min_games=10)
# B9. one leg per market type
for k in [2, 3]:
    add_real_ticket('all', k, floor=0.90, one_per_family='mtype2')

# ---------------- Family C: real leg-level fine bands (new cells) ----------------
band_disc = disc_all[(disc_all['price'] >= 0.80) & (disc_all['price'] < 0.95)].copy()
band_disc['price_b'] = pd.cut(band_disc['price'],
                              [0.80, 0.85, 0.88, 0.90, 0.92, 0.95],
                              labels=['0.80-0.85', '0.85-0.88', '0.88-0.90',
                                      '0.90-0.92', '0.92-0.95'], right=False)
band_disc['live_s'] = np.where(band_disc['is_live'], 'live', 'pregame')
band_disc['side_s'] = band_disc['side'].astype(str)


def add_leg(rule_label, dimension, op, values, mask):
    sub = band_disc[mask].copy()
    st = leg_edge_stats(sub)
    if st['n'] < 15 or st['games'] < 3:
        return None
    sub['fold'] = sub['slate_date'].map(folds_real)
    fs_ = []
    for f, g in sub.groupby('fold'):
        if len(g) < 5:
            continue
        fs_.append(float(g['hit'].mean() - g['price'].mean()))
    rec = dict(family='real_leg_fine_band', id=next_id('real_leg_fine_band'),
               source='real_all_ncaab_80_95', rule=rule_label,
               dimension=dimension, op=op, values=values, **st,
               p_cons=st['p'],
               folds_pos=sum(1 for x in fs_ if x > 0), folds_valid=len(fs_),
               min_fold_edge=(min(fs_) if fs_ else np.nan),
               fold_detail=';'.join(f'{x:+.3f}' for x in fs_))
    ledger.append(rec)
    return rec


fine_bands = [('0.85-0.88', 0.85, 0.88), ('0.88-0.90', 0.88, 0.90),
              ('0.90-0.92', 0.90, 0.92), ('0.92-0.95', 0.92, 0.95)]
# skip identical prior cells: total & 0.92-0.95 (U2R-13), alt_spread & 0.92-0.95 (U2R-14),
# alt_spread & >=0.90 (U2R-22).
skip_cells = {('alt_spread', '0.92-0.95'), ('total', '0.92-0.95')}
for mt in ['alt_spread', 'total', 'moneyline']:
    for pbl, lo, hi in fine_bands:
        if (mt, pbl) in skip_cells:
            continue
        add_leg(f'mtype2={mt} AND price={pbl}', 'mtype2_x_fine_band', 'and_eq',
                [mt, pbl], (band_disc['mtype2'] == mt) &
                (band_disc['price_b'].astype(str) == pbl))
for sd in ['yes', 'no']:
    for pbl, lo, hi in fine_bands:
        add_leg(f'side={sd} AND price={pbl}', 'side_x_fine_band', 'and_eq',
                [sd, pbl], (band_disc['side_s'] == sd) &
                (band_disc['price_b'].astype(str) == pbl))

# ---------------- Family D: FS historical band shapes (supporting) ----------------
for band in [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.92, 0.95),
             (0.85, 0.90), (0.90, 0.95)]:
    for k in [1, 2, 3, 4, 5, 6]:
        td = build_tickets(fs, k, band=band)
        if td.empty:
            continue
        st = eval_tickets(td, folds_fs)
        ledger.append(dict(family='fs_hist_bands', id=next_id('fs_hist_bands'),
                           source='fs_book_realvig_ncaab', gate='all',
                           policy='band_topk', floor=None,
                           band_lo=band[0], band_hi=band[1], rank='price',
                           max_per_game=1, date_min_games=None,
                           one_per_family=None, bottom=False, k=k, **st))

# ---------------- multiplicity correction per family and global ----------------
led = pd.DataFrame(ledger)
for fam, g in led.groupby('family'):
    p = np.where(g['p_cons'].isna(), 1.0, g['p_cons'].to_numpy(dtype=float))
    q = bh_q(p)
    led.loc[g.index, 'q_bh_family'] = q
    led.loc[g.index, 'bonf_p_family'] = np.minimum(1.0, p * len(g))
p_all = np.where(led['p_cons'].isna(), 1.0, led['p_cons'].to_numpy(dtype=float))
led['q_bh_global'] = bh_q(p_all)
led['bonf_p_global'] = np.minimum(1.0, p_all * len(led))

# ---------------- red-team diagnostics (discovery only) ----------------
prior_manifest = json.load(open('/workspace/master-betting/research/freebuff_runs/gb200_019_work/frozen_manifest.json'))
redteam_tickets = []
for item in prior_manifest['frozen_tickets']:
    spec = item['spec']
    td = build_tickets(disc_pre, spec['k'], floor=spec.get('floor'),
                       band=spec.get('band') if spec.get('band') else None,
                       rank=spec.get('rank', 'price'))
    st = eval_tickets(td, folds_real)
    per_date = td[['date', 'all_hit', 'implied', 'payout']].to_dict('records') if len(td) else []
    redteam_tickets.append(dict(label=item['label'], spec=spec, prior_disc_n=item['disc_n'],
                                prior_disc_p0=item['disc_p0'],
                                **{k: (float(v) if isinstance(v, (np.floating, np.integer)) else v)
                                   for k, v in st.items()},
                                per_date=per_date))
# same LOSO/date concentration for the strongest NEW real shapes (top 12 by p_cons, n>=5)
rt_new = led[(led.family == 'real_ticket_new') & (led.n >= 5)].sort_values('p_cons').head(12)
redteam_new = []
for _, r in rt_new.iterrows():
    spec = dict(k=int(r.k), floor=(None if pd.isna(r.floor) else float(r.floor)),
                band=([float(r.band_lo), float(r.band_hi)] if pd.notna(r.band_lo) else None),
                rank=r['rank'], gate=r['gate'], bottom=bool(r.bottom))
    td = build_tickets(disc_pre[real_gates[r['gate']]].copy(), spec['k'],
                       floor=spec['floor'], band=spec['band'],
                       rank=spec['rank'], bottom=spec['bottom'],
                       max_per_game=int(r.max_per_game),
                       date_min_games=(None if pd.isna(r.date_min_games) else int(r.date_min_games)),
                       one_per_family=(None if pd.isna(r.one_per_family) else r.one_per_family))
    per_date = td[['date', 'all_hit', 'implied', 'payout']].to_dict('records') if len(td) else []
    redteam_new.append(dict(id=r['id'], spec=spec, n=int(r.n),
                            p0=float(r.p0), p_cons=float(r.p_cons),
                            loso_min=float(r.loso_p0_min), loso_max=float(r.loso_p0_max),
                            date_share_top_hit=float(r.date_share_top_hit),
                            per_date=per_date))

redteam = {
    'prior_candidates': redteam_tickets,
    'new_best_candidates': redteam_new,
    'note': 'Discovery-only diagnostics; per_date exposes which slates drive each P0.',
}

# ---------------- freeze manifest (before holdout read) ----------------
def clean_rec(d):
    out = {}
    for k, v in d.items():
        if isinstance(v, (np.floating,)):
            v = None if np.isnan(v) else float(v)
        elif isinstance(v, (np.integer,)):
            v = int(v)
        elif isinstance(v, (np.bool_,)):
            v = bool(v)
        out[k] = v
    return out

frozen_tickets = []
# real new shapes: all with n>=5 plus top 10 with n in [3,4]
rt_mask = ((led.family == 'real_ticket_new') & (led.n >= 5))
rt_sel = led[rt_mask].copy()
rt_small = led[(led.family == 'real_ticket_new') & (led.n >= 3) & (led.n < 5)].sort_values('p_cons').head(10)
rt_sel = pd.concat([rt_sel, rt_small], ignore_index=True).drop_duplicates('id')
for _, r in rt_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source,
        spec=dict(gate=r['gate'], floor=(None if pd.isna(r.floor) else float(r.floor)),
                  band=([float(r.band_lo), float(r.band_hi)] if pd.notna(r.band_lo) else None),
                  rank=r['rank'], k=int(r.k), max_per_game=int(r.max_per_game),
                  date_min_games=(None if pd.isna(r.date_min_games) else int(r.date_min_games)),
                  one_per_family=(None if pd.isna(r.one_per_family) else r.one_per_family),
                  bottom=bool(r.bottom)),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))
# Kalshi top 20 by p_cons with n>=30
ks_sel = led[(led.family == 'kal_ticket_new') & (led.n >= 30)].sort_values('p_cons').head(20)
for _, r in ks_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source,
        spec=dict(gate=r['gate'], floor=(None if pd.isna(r.floor) else float(r.floor)),
                  band=([float(r.band_lo), float(r.band_hi)] if pd.notna(r.band_lo) else None),
                  rank=r['rank'], k=int(r.k), max_per_game=int(r.max_per_game),
                  date_min_games=(None if pd.isna(r.date_min_games) else int(r.date_min_games)),
                  one_per_family=(None if pd.isna(r.one_per_family) else r.one_per_family),
                  bottom=bool(r.bottom)),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))
# FS top 5 by p_cons with n>=20 (supporting)
fs_sel = led[(led.family == 'fs_hist_bands') & (led.n >= 20)].sort_values('p_cons').head(5)
for _, r in fs_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source,
        spec=dict(gate='all', floor=None,
                  band=[float(r.band_lo), float(r.band_hi)], rank='price',
                  k=int(r.k), max_per_game=1),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

frozen_legs = []
leg_sel = led[led.family == 'real_leg_fine_band'].copy()
for _, r in leg_sel.iterrows():
    frozen_legs.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, rule=r['rule'],
        spec=dict(dimension=r['dimension'], op=r['op'],
                  values=(list(r['values']) if isinstance(r['values'], (list, np.ndarray))
                          else [r['values']])),
        disc_n=int(r['n']), disc_games=int(r['games']),
        disc_hit=float(r['hit']), disc_price=float(r['price']),
        disc_edge=float(r['edge']), disc_p=float(r['p']),
        disc_folds=f"{int(r['folds_pos'])}/{int(r['folds_valid'])}",
        disc_q_bh=float(r['q_bh_family']))))

manifest = {
    'created_utc': datetime.now(timezone.utc).isoformat(),
    'sport': 'cbb/NCAAB only',
    'holdout_start': HOLDOUT_START,
    'discovery_universe': {
        'real_pregame_legs': int(len(disc_pre)),
        'real_pregame_dates': int(disc_pre.slate_date.nunique()),
        'real_pregame_games': int(disc_pre.game_key.nunique()),
        'real_all_band_80_95_legs': int(len(band_disc)),
        'kalshi_legs': int(len(kal)),
        'kalshi_dates': int(kal.slate_date.nunique()),
        'kalshi_games': int(kal.game_key.nunique()),
        'fs_legs': int(len(fs)),
    },
    'variant_counts': led.family.value_counts().to_dict(),
    'total_variants': int(len(led)),
    'frozen_tickets': frozen_tickets,
    'frozen_legs': frozen_legs,
}
with open(f'{WORK}/frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1, default=str, sort_keys=True)
h = hashlib.sha256(open(f'{WORK}/frozen_manifest.json', 'rb').read()).hexdigest()
open(f'{WORK}/frozen_manifest.sha256', 'w').write(h + '\n')

# ---------------- write outputs ----------------
led.to_json(f'{WORK}/discovery_ledger.jsonl', orient='records', lines=True, default_handler=str)
led.to_csv(f'{WORK}/discovery_variants.csv', index=False)
json.dump(redteam, open(f'{WORK}/redteam.json', 'w'), indent=1, default=str)

print('REAL pregame discovery:', len(disc_pre), 'legs', disc_pre.slate_date.nunique(),
      'dates', disc_pre.game_key.nunique(), 'games')
print('KALSHI NCAAB:', len(kal), kal.slate_date.nunique(), 'dates', kal.game_key.nunique(), 'games')
print('FS NCAAB realvig >=.85:', len(fs), fs.slate_date.nunique(), 'dates')
print('VARIANTS:', led.family.value_counts().to_dict(), 'TOTAL:', len(led))
print('FROZEN tickets:', len(frozen_tickets), 'legs:', len(frozen_legs), 'sha256:', h[:16])

for fam, g in led.groupby('family'):
    print(f'\n[{fam}] n={len(g)} bh(q<=.10)={int((g.q_bh_family<=0.10).sum())} '
          f'bonf(p<=.05)={int((g.bonf_p_family<=0.05).sum())} '
          f'min_p={g.p_cons.min():.4g}')
    top = g.sort_values('p_cons').head(6)
    if fam == 'real_leg_fine_band':
        print(top[['id', 'rule', 'n', 'games', 'hit', 'price', 'edge', 'p',
                   'folds_pos', 'folds_valid', 'q_bh_family']].to_string(index=False))
    else:
        print(top[['id', 'gate', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n', 'hits',
                   'p0', 'mean_implied', 'payout_median', 'edge', 'folds_pos',
                   'folds_valid', 'p_cons', 'q_bh_family']].to_string(index=False))

# red-team summary
print('\n--- RED-TEAM prior GB200-019 frozen ticket shapes (discovery only) ---')
for r in redteam_tickets:
    print(f"{r['label'][:40]:42s} n={r['n']:2d} hits={r['hits']:2d} p0={r['p0']:.3f} "
          f"edge={r['edge']:+.3f} folds={r['folds_pos']}/{r['folds_valid']} "
          f"loso=[{r['loso_p0_min']:.3f},{r['loso_p0_max']:.3f}] "
          f"top_date_share={r['date_share_top_hit']:.2f} "
          f"ev={r['ev']:+.3f} ev_med={r['ev_median_payout']:+.3f}")
print('\n--- RED-TEAM top NEW real shapes date concentration ---')
for r in redteam_new:
    print(f"{r['id']} spec={r['spec']} n={r['n']} p0={r['p0']:.3f} "
          f"loso=[{r['loso_min']:.3f},{r['loso_max']:.3f}] "
          f"top_date_share={r['date_share_top_hit']:.2f}")

# Frontier highlights: real new shapes at payout thresholds
rt = led[led.family == 'real_ticket_new']
for thr in [1.25, 1.50]:
    x = rt[(rt.payout_median >= thr) & (rt.n >= 3)].sort_values(['p0', 'n'], ascending=[False, False]).head(8)
    print(f'\nReal NEW top shapes at payout>={thr}x (n>=3):')
    if len(x):
        print(x[['id', 'gate', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n', 'hits',
                 'p0', 'mean_implied', 'payout_median', 'p_cons', 'folds_pos',
                 'folds_valid']].to_string(index=False))
kt = led[led.family == 'kal_ticket_new']
for thr in [1.25, 1.50]:
    x = kt[(kt.payout_median >= thr) & (kt.n >= 20)].sort_values(['p0', 'n'], ascending=[False, False]).head(8)
    print(f'\nKalshi NEW top shapes at payout>={thr}x (n>=20):')
    if len(x):
        print(x[['id', 'gate', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n', 'hits',
                 'p0', 'mean_implied', 'payout_median', 'p_cons', 'folds_pos',
                 'folds_valid']].to_string(index=False))
