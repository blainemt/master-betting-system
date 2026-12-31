#!/usr/bin/env python3
"""GB200-019-R2 NCAAB C_frontier refill pass 2 -- DISCOVERY ONLY.

Reads ONLY pre-holdout NCAAB discovery rows (real_distinct_legs is_holdout==0),
the pre-holdout Kalshi NCAAB 85-95 quote universe, NCAAB model-priced Kalshi
shadow-quote legs (oos_priced_legs, Dec 1-16 2026), and 2-season NCAAB real-vig
book_game_contract legs.  Holdout rows are never loaded here.

NEW families (not identical to GB200-019, GB200-019-R1, GB200-017-R2 or other
NCAAB lane ledgers):
  - KAL2: Kalshi ticket frontier with true cent-rounded quote-width gates
    (width<=1c/<=3c/3-5c, width x market/side combos), new quote-time buckets,
    new price bands, new ranks (latest quote, mid, width, cgap) and new
    structures.
  - RTC2: Real NCAAB ticket shapes with new gates (spread, non-alt-spread,
    non-moneyline, alt-or-ML, n_tickets>=2, lead-time buckets, market x side),
    new fine bands, new ranks (lead time, n_tickets in band), cap-2/one-per-
    family/availability variants.
  - RL2: Real NCAAB leg rules on new dimensions (mtype2 x side x band, lead_h
    buckets x band, n_tickets x band, cal-gap buckets, live interactions,
    spread band), using conservative p = max(cluster-t, exact binomial).
  - U3T: NEW ticket-shape frontier on NCAAB model-priced real Kalshi shadow
    quotes (oos_priced_legs, 16 discovery dates), gated by kind/side, model
    calibration gap, model margin/total magnitude, min_games and spread line.
  - FS2: supporting real-vig book ticket shapes (bottom-k, cap-2/game).
  - RT2: discovery-only red-team diagnostics of R1 candidates, including the
    float-threshold bug in R1 width<=2c/<=4c and the incorrect cluster-t
    p-value for all-hit leg cells (exact binomial p reported).

Writes discovery_ledger.jsonl, discovery_variants.csv, redteam.json,
frozen_manifest.json + sha256, and discovery_summary.json.
"""
import json, os, hashlib
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy.stats import binom, t as tdist, norm

WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('AGENT37_OUTPUT_DIR') or WORK
os.makedirs(OUT, exist_ok=True)
IN_ENV = os.environ.get('AGENT37_INPUT_DIR')
RNG_SEED = 20261230
NBOOT = 2000
HOLDOUT_START = '2026-12-28'


def inpath(name):
    cands = []
    if IN_ENV:
        cands += [os.path.join(IN_ENV, name)]
    cands += [
        f'/workspace/master-betting/research/gb200_zero_miss/inputs/{name}',
        f'/workspace/master-betting/research/gb200_zero_miss/ncaab/{name}',
        f'/workspace/master-betting/research/freebuff_runs/gb200_019_r1_work/{name}',
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(name)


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
    """One ticket per slate date. Returns date, all_hit, implied, payout."""
    d = df
    if band is not None:
        d = d[(d['price'] >= band[0] - 1e-9) & (d['price'] < band[1] - 1e-9)]
    elif floor is not None:
        d = d[d['price'] >= floor - 1e-9]
    if len(d) == 0:
        return EMPTY_TD.copy()
    if date_min_games is not None:
        ng = d.groupby('slate_date')['game_key'].nunique()
        ok = set(ng[ng >= date_min_games].index)
        d = d[d['slate_date'].isin(ok)]
        if len(d) == 0:
            return EMPTY_TD.copy()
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
    elif rank == 'qmin':
        d = d.dropna(subset=['qmin']).sort_values(
            ['slate_date', 'qmin', 'price'], ascending=[True, True, False], kind='mergesort')
    elif rank == 'mid':
        d = d.dropna(subset=['mid']).sort_values(
            ['slate_date', 'mid', 'price'], ascending=[True, False, False], kind='mergesort')
    elif rank == 'cgap':
        d = d.dropna(subset=['cgap']).sort_values(
            ['slate_date', 'cgap', 'price'], ascending=[True, False, False], kind='mergesort')
    elif rank == 'lead_desc':
        d = d.dropna(subset=['lead_h']).sort_values(
            ['slate_date', 'lead_h', 'price'], ascending=[True, False, False], kind='mergesort')
    elif rank == 'lead_asc':
        d = d.dropna(subset=['lead_h']).sort_values(
            ['slate_date', 'lead_h', 'price'], ascending=[True, True, False], kind='mergesort')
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
    out['n_games'] = d.groupby('slate_date')['game_key'].nunique().max() if len(d) else 0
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
    if n == 0:
        return dict(n=0, games=0, hit=np.nan, price=np.nan, edge=np.nan,
                    se=np.nan, p_cluster=np.nan, p_binom=np.nan, p=np.nan)
    hit = float(sub['hit'].astype(float).mean())
    price = float(sub['price'].astype(float).mean())
    edge = hit - price
    if G >= 2:
        r = (sub['hit'].astype(float) - sub['price'].astype(float)).to_numpy()
        mean_r = float(r.mean())
        tmp = sub[['game_key']].copy()
        tmp['r'] = r
        cl = tmp.groupby('game_key')['r'].agg(['sum', 'size'])
        scores = cl['sum'].to_numpy() - cl['size'].to_numpy() * mean_r
        var = (G / (G - 1.0)) * float(np.sum(scores ** 2)) / (n ** 2)
        se = float(np.sqrt(var))
        if se > 0:
            tstat = (hit - price) / se
            p_cluster = float(2 * (1 - tdist.cdf(abs(tstat), df=G - 1)))
        else:
            p_cluster = 0.0 if abs(edge) > 0 else 1.0
    else:
        se = np.nan
        p_cluster = np.nan
    k = int(round(sub['hit'].astype(float).sum()))
    p0 = min(max(price, 1e-9), 1 - 1e-9)
    upper = float(binom.sf(k - 1, n, p0)) if k > 0 else 1.0
    lower = float(binom.cdf(k, n, p0)) if k < n else 1.0
    p_binom = float(min(1.0, 2.0 * min(upper, lower)))
    ps = [x for x in [p_cluster, p_binom] if x is not None and not (isinstance(x, float) and np.isnan(x))]
    p = max(ps) if ps else np.nan
    return dict(n=n, games=G, hit=hit, price=price, edge=edge, se=se,
                p_cluster=p_cluster, p_binom=p_binom, p=p)


# ---------------- load discovery data only ----------------
real = pd.read_parquet(inpath('real_distinct_legs.parquet'))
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
disc_pre = disc_pre[disc_pre['price'].notna() & disc_pre['hit'].notna()].copy()

kal = pd.read_csv(inpath('kalshi_legs_85_95.csv.gz'),
                  usecols=['date', 'sport', 'game', 'stat_family', 'leg_type',
                           'kalshi_ticker', 'side', 'bid', 'ask',
                           'quote_minutes_before_start', 'outcome_hit'])
kal = kal[kal['sport'] == 'NCAAB'].copy()
kal['qmin'] = pd.to_numeric(kal['quote_minutes_before_start'], errors='coerce')
kal = kal[kal['qmin'] > 0].copy()
kal['bid'] = pd.to_numeric(kal['bid'], errors='coerce')
kal['ask'] = pd.to_numeric(kal['ask'], errors='coerce')
kal['price'] = kal['ask']
kal['width_raw'] = kal['ask'] - kal['bid']
kal['width'] = kal['width_raw'].round(4)
kal['mid'] = ((kal['ask'] + kal['bid']) / 2.0).round(6)
kal['hit'] = pd.to_numeric(kal['outcome_hit'], errors='coerce')
kal['slate_date'] = kal['date'].astype(str)
kal['game_key'] = kal['game'].astype(str)
kal['season_l'] = np.where(pd.to_datetime(kal['slate_date']) >= pd.Timestamp('2026-09-01'),
                           '2026-27', '2025-26')
assert kal['slate_date'].max() < HOLDOUT_START, kal['slate_date'].max()
kal = kal[kal['price'].notna() & kal['hit'].notna()].copy()

fs = pd.read_parquet(inpath('fs_parlay_legs.parquet'),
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
assert fs['slate_date'].max() < HOLDOUT_START, fs['slate_date'].max()

# U3: NCAAB model-priced real Kalshi shadow-quote legs (discovery only)
fit = json.loads(open(inpath('ncaab_calib_oos.json')).read())['fit']
u3 = pd.read_parquet(inpath('oos_priced_legs.parquet')).copy()
u3 = u3[(u3['ask'] >= 0.80 - 1e-9) & (u3['ask'] <= 0.95 + 1e-9)].copy()


def _model_p(d, fit, cal):
    if cal:
        bm, km, bt, kt = (fit['bias_margin'], fit['sd_mult_margin'],
                          fit['bias_total'], fit['sd_mult_total'])
    else:
        bm, km, bt, kt = 0.0, 1.0, 0.0, 1.0
    team = d['team'].astype(str).values
    sgn = np.where(team == 'home', 1.0, -1.0)
    zm = (d['line'].values - sgn * (d['mm'].values + bm)) / (d['sm'].values * km)
    zt = (d['line'].values - (d['mt'].values + bt)) / (d['st'].values * kt)
    py = 1 - norm.cdf(np.where(d['kind'].values == 'TOTAL', zt, zm))
    return np.where(d['side'].values == 'YES', py, 1 - py)


u3['p_raw'] = _model_p(u3, fit, False)
u3['p_cal'] = _model_p(u3, fit, True)
u3['price'] = u3['ask'].astype(float)
u3['hit'] = u3['y'].astype(int)
u3['slate_date'] = u3['gd'].astype(str)
u3['game_key'] = u3['gid'].astype(str)
u3['kind_l'] = u3['kind'].astype(str).str.upper()
u3['side_l'] = u3['side'].astype(str).str.lower()
u3['line_num'] = u3['line'].astype(float)
u3['abs_line'] = u3['line_num'].abs()
u3['abs_mm'] = u3['mm'].abs()
u3['rgap'] = u3['p_raw'] - u3['price']
u3['cgap'] = u3['p_cal'] - u3['price']
assert u3['slate_date'].max() < HOLDOUT_START, u3['slate_date'].max()

# folds
folds_real = fold_assign(disc_pre['slate_date'], 'fixed_real')
folds_kal = fold_assign(kal['slate_date'], 'tertile')
folds_fs = fold_assign(fs['slate_date'], 'season')
folds_u3 = fold_assign(u3['slate_date'], 'tertile')

ledger = []
vid = {}


def next_id(fam, prefix):
    vid[fam] = vid.get(fam, 0) + 1
    return f'{prefix}-{vid[fam]:03d}'


# ---------------- Family KAL2: Kalshi new gated ticket shapes ----------------
def kal_gate_mask(df, gate):
    w = df['width']
    q = df['qmin']
    fam = df['stat_family']
    sd = df['side']
    w2 = w <= 0.02 + 1e-9
    return {
        'all': pd.Series(True, index=df.index),
        'w1': w <= 0.01 + 1e-9,
        'w2': w2,
        'w3': w <= 0.03 + 1e-9,
        'w3_5': (w >= 0.03 - 1e-9) & (w <= 0.05 + 1e-9),
        'q15': q <= 15,
        'q15_30': (q > 15) & (q <= 30),
        'q30_60': (q > 30) & (q <= 60),
        'q60_120': (q > 60) & (q <= 120),
        'q120_240': (q > 120) & (q <= 240),
        'q_gt60': q > 60,
        'q_gt120': q > 120,
        'ML': fam == 'ML',
        'Spread': fam == 'Spread',
        'Total': fam == 'Total',
        'notTotal': fam != 'Total',
        'side=yes': sd == 'yes',
        'side=no': sd == 'no',
        'w2_ML': w2 & (fam == 'ML'),
        'w2_Spread': w2 & (fam == 'Spread'),
        'w2_Total': w2 & (fam == 'Total'),
        'w2_notTotal': w2 & (fam != 'Total'),
        'w2_yes': w2 & (sd == 'yes'),
        'w2_no': w2 & (sd == 'no'),
        'w2_q30': w2 & (q <= 30),
        'ML_q60': (fam == 'ML') & (q <= 60),
        'ML_q120p': (fam == 'ML') & (q >= 120),
    }[gate]


def add_kal2(gate, k, floor=None, band=None, rank='price', max_per_game=1,
             date_min_games=None, one_per_family=None, bottom=False):
    df = kal[kal_gate_mask(kal, gate)].copy()
    td = build_tickets(df, k, floor=floor, band=band, rank=rank,
                       max_per_game=max_per_game, date_min_games=date_min_games,
                       one_per_family=one_per_family, bottom=bottom)
    st = eval_tickets(td, folds_kal)
    rec = dict(family='kal_ticket_r2', id=next_id('kal_ticket_r2', 'K2'),
               source='kalshi85_95_ncaab', gate=gate, policy=(
                   'band_bottomk' if (bottom and band is not None) else
                   ('band_topk' if band is not None else 'floor_topk')),
               floor=floor, band_lo=(band[0] if band else None),
               band_hi=(band[1] if band else None), rank=rank,
               max_per_game=max_per_game, date_min_games=date_min_games,
               one_per_family=one_per_family, bottom=bottom, k=k, **st)
    ledger.append(rec)
    return rec


# KAL2-A: new gates x floors x k
kal_new_gates = ['w1', 'w2', 'w3', 'w3_5', 'q15', 'q15_30', 'q30_60',
                 'q60_120', 'q120_240', 'q_gt60', 'q_gt120', 'w2_ML',
                 'w2_Spread', 'w2_Total', 'w2_notTotal', 'w2_yes', 'w2_no',
                 'w2_q30', 'ML_q60', 'ML_q120p']
for gate in kal_new_gates:
    for floor in [0.85, 0.88, 0.90, 0.92]:
        for k in [1, 2, 3, 4]:
            add_kal2(gate, k, floor=floor)

# KAL2-B: new band shapes
kal_band_gates2 = ['all', 'w1', 'w3', 'w2_ML', 'w2_Spread', 'w2_Total',
                   'q15', 'q30_60', 'w2_q30']
kal_new_bands = [(0.86, 0.88), (0.88, 0.92), (0.90, 0.93), (0.91, 0.95),
                 (0.93, 0.95), (0.85, 0.92)]
for gate in kal_band_gates2:
    for band in kal_new_bands:
        for k in [2, 3, 4]:
            add_kal2(gate, k, band=band)

# KAL2-C: new rank variants
for rank in ['qmin', 'mid']:
    for gate in ['all', 'w2', 'ML']:
        for k in [2, 3, 4]:
            add_kal2(gate, k, floor=0.90, rank=rank)
        for band in [(0.90, 0.92), (0.90, 0.95)]:
            for k in [2, 3, 4]:
                add_kal2(gate, k, band=band, rank=rank)
for gate in ['all', 'ML']:
    for band in [(0.90, 0.92), (0.90, 0.95)]:
        for k in [2, 3, 4]:
            add_kal2(gate, k, band=band, rank='width')
# KAL2-D: new structure variants
for gate in ['all', 'w2']:
    add_kal2(gate, 3, band=(0.90, 0.92), one_per_family='stat_family')
    add_kal2(gate, 4, band=(0.90, 0.95), one_per_family='stat_family')
add_kal2('all', 4, floor=0.90, one_per_family='stat_family')
add_kal2('all', 4, band=(0.90, 0.92), date_min_games=10)
add_kal2('all', 3, floor=0.90, date_min_games=10)
add_kal2('all', 5, band=(0.90, 0.95), bottom=True)
add_kal2('w2', 4, band=(0.90, 0.94), bottom=True)
add_kal2('all', 4, band=(0.90, 0.94), bottom=True)

# ---------------- Family RTC2: Real NCAAB new ticket shapes ----------------
def real_gate_mask(df, gate):
    mt = df['mtype2']
    sd = df['side']
    nt = df['n_tickets']
    lh = df['lead_h']
    return {
        'all': pd.Series(True, index=df.index),
        'spread': mt == 'spread',
        'not_alt_spread': mt != 'alt_spread',
        'not_moneyline': mt != 'moneyline',
        'alt_or_ml': mt.isin(['alt_spread', 'moneyline']),
        'n_tickets>=2': nt >= 2,
        'n_tickets==1': nt == 1,
        'lead<=1h': lh <= 1,
        'lead<=2h': lh <= 2,
        'lead>4h': lh > 4,
        'alt_spread': mt == 'alt_spread',
        'moneyline': mt == 'moneyline',
        'total': mt == 'total',
        'not_total': mt != 'total',
        'side=yes': sd == 'yes',
        'side=no': sd == 'no',
        'alt_yes': (mt == 'alt_spread') & (sd == 'yes'),
        'alt_no': (mt == 'alt_spread') & (sd == 'no'),
        'total_no': (mt == 'total') & (sd == 'no'),
        'total_yes': (mt == 'total') & (sd == 'yes'),
        'ml_yes': (mt == 'moneyline') & (sd == 'yes'),
        'not_total_yes': (mt != 'total') & (sd == 'yes'),
    }[gate]


def add_rtc2(gate, k, floor=None, band=None, rank='price',
             max_per_game=1, date_min_games=None,
             one_per_family=None, bottom=False):
    df = disc_pre[real_gate_mask(disc_pre, gate)].copy()
    td = build_tickets(df, k, floor=floor, band=band, rank=rank,
                       max_per_game=max_per_game, date_min_games=date_min_games,
                       one_per_family=one_per_family, bottom=bottom)
    st = eval_tickets(td, folds_real)
    rec = dict(family='real_ticket_r2', id=next_id('real_ticket_r2', 'RT2'),
               source='real_pregame_ncaab', gate=gate, policy=(
                   'band_bottomk' if (bottom and band is not None) else
                   ('band_topk' if band is not None else 'floor_topk')),
               floor=floor, band_lo=(band[0] if band else None),
               band_hi=(band[1] if band else None), rank=rank,
               max_per_game=max_per_game, date_min_games=date_min_games,
               one_per_family=one_per_family, bottom=bottom, k=k, **st)
    ledger.append(rec)
    return rec


rtc_new_gates = ['spread', 'not_alt_spread', 'not_moneyline', 'alt_or_ml',
                 'n_tickets>=2', 'lead<=1h', 'lead<=2h', 'lead>4h',
                 'alt_yes', 'alt_no', 'total_no', 'total_yes', 'ml_yes',
                 'not_total_yes']
for gate in rtc_new_gates:
    for floor in [0.88, 0.90, 0.92]:
        for k in [2, 3, 4]:
            add_rtc2(gate, k, floor=floor)
rtc_band_gates = ['all', 'alt_spread', 'moneyline', 'not_total', 'total',
                  'side=yes', 'n_tickets>=2', 'alt_yes', 'total_no']
rtc_new_bands = [(0.86, 0.88), (0.90, 0.93), (0.91, 0.95), (0.93, 0.95)]
for gate in rtc_band_gates:
    for band in rtc_new_bands:
        for k in [2, 3, 4]:
            add_rtc2(gate, k, band=band)
for gate in ['all', 'moneyline']:
    for rank in ['lead_asc', 'lead_desc']:
        for k in [2, 3, 4]:
            add_rtc2(gate, k, floor=0.90, rank=rank)
for k in [3, 4]:
    add_rtc2('all', k, band=(0.90, 0.93), rank='n_tickets')
add_rtc2('all', 3, floor=0.90, max_per_game=2)
add_rtc2('all', 4, band=(0.90, 0.93), max_per_game=2)
add_rtc2('all', 3, band=(0.90, 0.93), max_per_game=2)
for k in [3, 4]:
    add_rtc2('all', k, band=(0.90, 0.93), one_per_family='mtype2')
add_rtc2('all', 3, floor=0.90, date_min_games=10)
add_rtc2('all', 4, floor=0.90, date_min_games=15)

# ---------------- Family RL2: Real NCAAB leg rules (new dimensions) ----------------
band_disc = disc_all[(disc_all['price'] >= 0.80) & (disc_all['price'] < 0.95)].copy()


def add_rl2(rule_label, dimension, values, mask):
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
    rec = dict(family='real_leg_r2', id=next_id('real_leg_r2', 'RL2'),
               source='real_all_ncaab_80_95', rule=rule_label,
               dimension=dimension, op='and_eq', values=values, **st,
               p_cons=st['p'],
               folds_pos=sum(1 for x in fs_ if x > 0), folds_valid=len(fs_),
               min_fold_edge=(min(fs_) if fs_ else np.nan),
               fold_detail=';'.join(f'{x:+.3f}' for x in fs_))
    ledger.append(rec)
    return rec


for mt in ['alt_spread', 'total', 'moneyline', 'spread']:
    for sd in ['yes', 'no']:
        for pbl, lo, hi in [('0.88-0.92', 0.88, 0.92), ('0.90-0.95', 0.90, 0.95)]:
            add_rl2(f'mtype2={mt} AND side={sd} AND price={pbl}',
                    'mtype2_x_side_x_band', [mt, sd, lo, hi],
                    (band_disc['mtype2'] == mt) & (band_disc['side'].astype(str) == sd) &
                    (band_disc['price'] >= lo) & (band_disc['price'] < hi))
lead_s = pd.to_numeric(band_disc['lead_h'], errors='coerce')
for lbl, m in [('<=1h', lead_s <= 1), ('1-2h', (lead_s > 1) & (lead_s <= 2)),
               ('2-4h', (lead_s > 2) & (lead_s <= 4)), ('>4h', lead_s > 4)]:
    for pbl, lo, hi in [('0.85-0.95', 0.85, 0.95), ('0.90-0.95', 0.90, 0.95)]:
        add_rl2(f'lead_h {lbl} AND price={pbl}', 'lead_bucket_x_band',
                [lbl, lo, hi], m & (band_disc['price'] >= lo) & (band_disc['price'] < hi))
for lbl, m in [('==1', band_disc['n_tickets'] == 1),
               ('>=2', band_disc['n_tickets'] >= 2)]:
    for pbl, lo, hi in [('0.85-0.95', 0.85, 0.95), ('0.90-0.95', 0.90, 0.95)]:
        add_rl2(f'n_tickets {lbl} AND price={pbl}', 'n_tickets_x_band',
                [lbl, lo, hi], m & (band_disc['price'] >= lo) & (band_disc['price'] < hi))
cgap = band_disc['mp'] - band_disc['price']
for lbl, m in [('cgap>=0.02', cgap >= 0.02), ('cgap<=-0.02', cgap <= -0.02),
               ('abs(cgap)<=0.01', cgap.abs() <= 0.01)]:
    add_rl2(f'{lbl} AND price=0.90-0.95', 'cgap_x_band', [lbl, 0.90, 0.95],
            m & (band_disc['price'] >= 0.90) & (band_disc['price'] < 0.95))
for lbl, m in [('live&side=yes', band_disc['is_live'] & (band_disc['side'].astype(str) == 'yes')),
               ('live&notTotal', band_disc['is_live'] & (band_disc['mtype2'] != 'total')),
               ('live_all', band_disc['is_live'])]:
    add_rl2(f'{lbl} AND price=0.80-0.95', 'live_x_band', [lbl, 0.80, 0.95], m)
add_rl2('mtype2=spread AND price=0.80-0.85', 'mtype2_x_band', ['spread', 0.80, 0.85],
        (band_disc['mtype2'] == 'spread') & (band_disc['price'] >= 0.80) &
        (band_disc['price'] < 0.85))

# ---------------- Family U3T: model-priced Kalshi ticket frontier ----------------
def u3_gate_mask(df, gate):
    kd = df['kind_l']
    sd = df['side_l']
    return {
        'all': pd.Series(True, index=df.index),
        'GAME': kd == 'GAME',
        'SPREAD': kd == 'SPREAD',
        'TOTAL': kd == 'TOTAL',
        'GAME_YES': (kd == 'GAME') & (sd == 'yes'),
        'GAME_NO': (kd == 'GAME') & (sd == 'no'),
        'SPREAD_YES': (kd == 'SPREAD') & (sd == 'yes'),
        'SPREAD_NO': (kd == 'SPREAD') & (sd == 'no'),
        'TOTAL_YES': (kd == 'TOTAL') & (sd == 'yes'),
        'TOTAL_NO': (kd == 'TOTAL') & (sd == 'no'),
        'cgap>=0': df['cgap'] >= 0,
        'cgap<=-0.03': df['cgap'] <= -0.03,
        'rgap>=0': df['rgap'] >= 0,
        'abs_mm<=5': df['abs_mm'] <= 5,
        'abs_mm>=15': df['abs_mm'] >= 15,
        'mt<=145': df['mt'] <= 145,
        'mt>=156': df['mt'] >= 156,
        'min_games>=10': df['min_games'] >= 10,
        'min_games<=7': df['min_games'] <= 7,
        'sp_abs<=7': (kd == 'SPREAD') & (df['abs_line'] <= 7),
        'sp_abs_ge15': (kd == 'SPREAD') & (df['abs_line'] >= 15),
    }[gate]


def add_u3t(gate, k, floor=None, band=None, rank='price', max_per_game=1,
            one_per_family=None, bottom=False):
    df = u3[u3_gate_mask(u3, gate)].copy()
    td = build_tickets(df, k, floor=floor, band=band, rank=rank,
                       max_per_game=max_per_game, one_per_family=one_per_family,
                       bottom=bottom)
    st = eval_tickets(td, folds_u3)
    rec = dict(family='u3_ticket_r2', id=next_id('u3_ticket_r2', 'U3T'),
               source='u3_shadow_ncaab_80_95', gate=gate, policy=(
                   'band_bottomk' if (bottom and band is not None) else
                   ('band_topk' if band is not None else 'floor_topk')),
               floor=floor, band_lo=(band[0] if band else None),
               band_hi=(band[1] if band else None), rank=rank,
               max_per_game=max_per_game, date_min_games=None,
               one_per_family=one_per_family, bottom=bottom, k=k, **st)
    ledger.append(rec)
    return rec


for gate in ['all', 'GAME', 'SPREAD', 'TOTAL', 'cgap>=0', 'min_games>=10']:
    for floor in [0.85, 0.88, 0.90, 0.92]:
        for k in [1, 2, 3, 4]:
            add_u3t(gate, k, floor=floor)
u3_other_gates = ['GAME_YES', 'GAME_NO', 'SPREAD_YES', 'SPREAD_NO',
                  'TOTAL_YES', 'TOTAL_NO', 'cgap<=-0.03', 'rgap>=0',
                  'abs_mm<=5', 'abs_mm>=15', 'mt<=145', 'mt>=156',
                  'min_games<=7', 'sp_abs<=7', 'sp_abs_ge15']
for gate in u3_other_gates:
    for floor in [0.88, 0.90]:
        for k in [2, 3, 4]:
            add_u3t(gate, k, floor=floor)
for gate in ['all', 'cgap>=0', 'GAME', 'SPREAD', 'TOTAL', 'min_games>=10']:
    for k in [2, 3, 4]:
        add_u3t(gate, k, band=(0.90, 0.95))
for gate in ['all', 'GAME', 'cgap>=0']:
    for k in [2, 3, 4]:
        add_u3t(gate, k, band=(0.85, 0.95), bottom=True)
for gate in ['all', 'GAME', 'TOTAL']:
    for k in [2, 3, 4]:
        add_u3t(gate, k, floor=0.90, rank='cgap')
for gate in ['all', 'GAME']:
    for band in [(0.90, 0.93), (0.85, 0.90)]:
        for k in [2, 3]:
            add_u3t(gate, k, band=band)
add_u3t('all', 3, band=(0.90, 0.95), max_per_game=2)
add_u3t('all', 3, floor=0.90, one_per_family='kind_l')

# ---------------- Family FS2: supporting real-vig book shapes ----------------
for band in [(0.85, 0.90), (0.90, 0.95), (0.85, 0.95)]:
    for k in [2, 3, 4, 5]:
        td = build_tickets(fs, k, band=band, bottom=True)
        if td.empty:
            continue
        st = eval_tickets(td, folds_fs)
        ledger.append(dict(family='fs_ticket_r2', id=next_id('fs_ticket_r2', 'FS2'),
                           source='fs_book_realvig_ncaab', gate='all',
                           policy='band_bottomk', floor=None,
                           band_lo=band[0], band_hi=band[1], rank='price',
                           max_per_game=1, date_min_games=None,
                           one_per_family=None, bottom=True, k=k, **st))
for k in [4, 6]:
    td = build_tickets(fs, k, floor=0.90, max_per_game=2)
    if td.empty:
        continue
    st = eval_tickets(td, folds_fs)
    ledger.append(dict(family='fs_ticket_r2', id=next_id('fs_ticket_r2', 'FS2'),
                       source='fs_book_realvig_ncaab', gate='all',
                       policy='floor_topk_cap2', floor=0.90, band_lo=None,
                       band_hi=None, rank='price', max_per_game=2,
                       date_min_games=None, one_per_family=None, bottom=False,
                       k=k, **st))

# ---------------- multiplicity correction ----------------
led = pd.DataFrame(ledger)
for fam, g in led.groupby('family'):
    p = np.where(g['p_cons'].isna(), 1.0, g['p_cons'].to_numpy(dtype=float))
    led.loc[g.index, 'q_bh_family'] = bh_q(p)
    led.loc[g.index, 'bonf_p_family'] = np.minimum(1.0, p * len(g))
p_all = np.where(led['p_cons'].isna(), 1.0, led['p_cons'].to_numpy(dtype=float))
led['q_bh_global'] = bh_q(p_all)
led['bonf_p_global'] = np.minimum(1.0, p_all * len(led))

# ---------------- red-team diagnostics (discovery only) ----------------
def kal_spec_td(spec, use_raw_width=False):
    d = kal.copy()
    g = spec['gate']
    if g in ('width<=2c', 'width<=4c', 'width>=6c'):
        if use_raw_width:
            if g == 'width<=2c':
                d = d[d['width_raw'] <= 0.02]
            elif g == 'width<=4c':
                d = d[d['width_raw'] <= 0.04]
            else:
                d = d[d['width_raw'] >= 0.06]
        else:
            if g == 'width<=2c':
                d = d[d['width'] <= 0.02 + 1e-9]
            elif g == 'width<=4c':
                d = d[d['width'] <= 0.04 + 1e-9]
            else:
                d = d[d['width'] >= 0.06 - 1e-9]
    else:
        d = d[kal_gate_mask(d, g)]
    return build_tickets(d, spec['k'], floor=spec.get('floor'),
                         band=spec.get('band'), rank=spec.get('rank', 'price'),
                         max_per_game=spec.get('max_per_game', 1),
                         date_min_games=spec.get('date_min_games'),
                         one_per_family=spec.get('one_per_family'),
                         bottom=spec.get('bottom', False))


prior_kal_specs = [
    ('R1 KAL-388 width<=2c band .90-.92 k4', dict(gate='width<=2c', band=(0.90, 0.92), k=4)),
    ('R1 KAL-387 width<=2c band .90-.92 k3', dict(gate='width<=2c', band=(0.90, 0.92), k=3)),
    ('R1 KAL-443 ML band .90-.92 k3', dict(gate='ML', band=(0.90, 0.92), k=3)),
    ('R1 KAL-206 ML floor .90 k2', dict(gate='ML', floor=0.90, k=2)),
    ('R1 KAL-194 ML floor .85 k2', dict(gate='ML', floor=0.85, k=2)),
    ('R1 KAL-198 ML floor .85 k6', dict(gate='ML', floor=0.85, k=6)),
    ('R1 KAL-384 width<=2c band .88-.90 k4', dict(gate='width<=2c', band=(0.88, 0.90), k=4)),
]
rt_kal = []
for label, spec in prior_kal_specs:
    td_raw = kal_spec_td(spec, use_raw_width=True)
    st = eval_tickets(td_raw, folds_kal)
    # attach bid/mid for decomposition by date mapping
    # recompute per-date ticket composition using the same builder on kal with bid/mid columns:
    td_mid = kal_spec_td(spec, use_raw_width=True)
    # mean bid/mid of selected legs: rebuild selection manually via join on ticket date is not exact;
    # instead compute leg-level pool stats for this gate/floor/band (approx decomposition)
    d = kal.copy()
    g = spec['gate']
    if g in ('width<=2c', 'width<=4c', 'width>=6c'):
        if g == 'width<=2c':
            d = d[d['width_raw'] <= 0.02]
        elif g == 'width<=4c':
            d = d[d['width_raw'] <= 0.04]
        else:
            d = d[d['width_raw'] >= 0.06]
    else:
        d = d[kal_gate_mask(d, g)]
    if spec.get('band') is not None:
        d = d[(d['price'] >= spec['band'][0] - 1e-9) & (d['price'] < spec['band'][1] - 1e-9)]
    elif spec.get('floor') is not None:
        d = d[d['price'] >= spec['floor'] - 1e-9]
    pool_ask = float(d['hit'].mean() - d['price'].mean()) if len(d) else np.nan
    pool_mid = float(d['hit'].mean() - d['mid'].mean()) if len(d) else np.nan
    pool_bid = float(d['hit'].mean() - d['bid'].mean()) if len(d) else np.nan
    # season split
    season_stats = {}
    for sn in ['2025-26', '2026-27']:
        ds = d[d['season_l'] == sn]
        if len(ds) == 0:
            continue
        tds = build_tickets(ds, spec['k'], floor=spec.get('floor'),
                            band=spec.get('band'), rank=spec.get('rank', 'price'),
                            max_per_game=spec.get('max_per_game', 1),
                            date_min_games=spec.get('date_min_games'),
                            one_per_family=spec.get('one_per_family'),
                            bottom=spec.get('bottom', False))
        season_stats[sn] = {'leg_n': int(len(ds)), 'leg_hit': float(ds['hit'].mean()),
                            'leg_ask': float(ds['price'].mean()),
                            'leg_edge_ask': float(ds['hit'].mean() - ds['price'].mean()),
                            'leg_edge_mid': float(ds['hit'].mean() - ds['mid'].mean()),
                            'ticket_n': int(len(tds)),
                            'ticket_p0': float(tds['all_hit'].mean()) if len(tds) else np.nan,
                            'ticket_edge': float(tds['all_hit'].mean() - tds['implied'].mean()) if len(tds) else np.nan}
    # rounded-width recomputation for width-gated prior candidates
    if spec['gate'].startswith('width'):
        td_round = kal_spec_td(spec, use_raw_width=False)
        st_round = eval_tickets(td_round, folds_kal)
    else:
        st_round = None
    rt_kal.append(dict(label=label, spec=spec,
                       raw_width_result={k: (float(v) if isinstance(v, (np.floating, np.integer)) else v) for k, v in st.items()},
                       rounded_width_result=({k: (float(v) if isinstance(v, (np.floating, np.integer)) else v) for k, v in st_round.items()} if st_round else None),
                       pool_n=int(len(d)), pool_edge_ask=pool_ask, pool_edge_mid=pool_mid,
                       pool_edge_bid=pool_bid, season_split=season_stats))

# exact width-threshold audit
kal_w_audit = {}
for thr in [0.01, 0.02, 0.03, 0.04, 0.05]:
    kal_w_audit[f'raw_le_{int(round(thr*100))}c'] = int((kal['width_raw'] <= thr).sum())
    kal_w_audit[f'round_le_{int(round(thr*100))}c'] = int((kal['width'] <= thr + 1e-9).sum())
kal_w_audit['width02_total'] = int((kal['width'].round(4) == 0.02).sum())
kal_w_audit['width02_raw_le_0.02'] = int(((kal['width'].round(4) == 0.02) & (kal['width_raw'] <= 0.02)).sum())

# RLE-003 red-team: corrected exact binomial p and R1 all-14 recomputation
rle_defs = [
    ('mtype2=alt_spread AND price=0.85-0.88', 'alt_spread', None, 0.85, 0.88),
    ('mtype2=alt_spread AND price=0.88-0.90', 'alt_spread', None, 0.88, 0.90),
    ('mtype2=alt_spread AND price=0.90-0.92', 'alt_spread', None, 0.90, 0.92),
    ('mtype2=total AND price=0.85-0.88', 'total', None, 0.85, 0.88),
    ('mtype2=total AND price=0.88-0.90', 'total', None, 0.88, 0.90),
    ('mtype2=total AND price=0.90-0.92', 'total', None, 0.90, 0.92),
    ('side=yes AND price=0.85-0.88', None, 'yes', 0.85, 0.88),
    ('side=yes AND price=0.88-0.90', None, 'yes', 0.88, 0.90),
    ('side=yes AND price=0.90-0.92', None, 'yes', 0.90, 0.92),
    ('side=yes AND price=0.92-0.95', None, 'yes', 0.92, 0.95),
    ('side=no AND price=0.85-0.88', None, 'no', 0.85, 0.88),
    ('side=no AND price=0.88-0.90', None, 'no', 0.88, 0.90),
    ('side=no AND price=0.90-0.92', None, 'no', 0.90, 0.92),
    ('side=no AND price=0.92-0.95', None, 'no', 0.92, 0.95),
]
rle_rt = []
for rule, mt, sd, lo, hi in rle_defs:
    m = (band_disc['price'] >= lo) & (band_disc['price'] < hi)
    if mt:
        m &= (band_disc['mtype2'] == mt)
    if sd:
        m &= (band_disc['side'].astype(str) == sd)
    sub = band_disc[m]
    st = leg_edge_stats(sub)
    # per-date breakdown
    pd_dates = sub.groupby('slate_date').agg(n=('hit', 'size'), hit=('hit', 'mean'),
                                             price=('price', 'mean')).reset_index()
    rle_rt.append(dict(rule=rule, **st,
                       dates=int(sub['slate_date'].nunique()) if len(sub) else 0,
                       n_dates_all_hit=int((pd_dates['hit'] == 1).sum()) if len(pd_dates) else 0,
                       per_date=pd_dates.to_dict('records')))
# BH recomputation across R1's 698 variants with corrected exact binomial p for RLE cells
r1_led_path = inpath('discovery_variants.csv')
rle_corrected = None
try:
    r1 = pd.read_csv(r1_led_path)
    r1 = r1[r1['family'] != 'redteam_diag'].copy()
    r1['p_used'] = r1['p_cons'].astype(float)
    rle_keys = {r['rule']: r for r in rle_rt}
    for idx, row in r1[r1['family'] == 'real_leg_fine_band'].iterrows():
        if row['rule'] in rle_keys:
            r1.loc[idx, 'p_used'] = float(rle_keys[row['rule']]['p'])
            r1.loc[idx, 'p_cluster_r1'] = float(rle_keys[row['rule']]['p_cluster']) if not np.isnan(rle_keys[row['rule']]['p_cluster']) else np.nan
            r1.loc[idx, 'p_binom_corrected'] = float(rle_keys[row['rule']]['p_binom'])
    r1['q_bh_corrected'] = bh_q(r1['p_used'].fillna(1.0).to_numpy())
    r1['bonf_corrected'] = np.minimum(1.0, r1['p_used'].fillna(1.0).to_numpy() * len(r1))
    rle_corrected = r1[r1['family'] == 'real_leg_fine_band'][
        ['id', 'rule', 'n', 'hit', 'price', 'edge', 'p', 'p_cluster_r1',
         'p_used', 'p_binom_corrected', 'q_bh_family', 'q_bh_corrected',
         'bonf_p_family', 'bonf_corrected']].sort_values('p_used').to_dict('records')
    rle003 = [x for x in rle_corrected if x['rule'] == 'mtype2=alt_spread AND price=0.90-0.92']
    rle003_global = rle003[0] if rle003 else None
except Exception as e:
    rle_corrected = {'error': str(e)}
    rle003_global = None

# RTC-094 red-team: per-ticket detail
td_rtc094 = build_tickets(disc_pre, 3, band=(0.90, 0.95), bottom=True)
rtc094_per_date = []
if len(td_rtc094):
    for r in td_rtc094.itertuples(index=False):
        rtc094_per_date.append(dict(date=str(r.date), all_hit=int(r.all_hit),
                                    implied=float(r.implied), payout=float(r.payout)))
rtc094_exact_prod = float(np.prod(td_rtc094['implied'])) if len(td_rtc094) else np.nan
rtc094_leg_pool = disc_pre[(disc_pre['price'] >= 0.90) & (disc_pre['price'] < 0.95)]
rtc094_leg = leg_edge_stats(rtc094_leg_pool)

redteam = {
    'note': 'Discovery-only diagnostics; R1 raw-width results reproduce R1 published gates; rounded-width results use cent-rounded width.',
    'kal_width_audit': kal_w_audit,
    'prior_kal_candidates': rt_kal,
    'rle_corrected': rle_corrected,
    'rle003_global_corrected': rle003_global,
    'rtc094_per_date': rtc094_per_date,
    'rtc094_exact_prod_implied': rtc094_exact_prod,
    'rtc094_leg_pool': rtc094_leg,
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
        elif isinstance(v, float) and np.isnan(v):
            v = None
        out[k] = v
    return out


def ticket_spec(r):
    return dict(gate=r['gate'], floor=(None if pd.isna(r.get('floor')) else float(r['floor'])),
                band=([float(r['band_lo']), float(r['band_hi'])] if pd.notna(r.get('band_lo')) else None),
                rank=r.get('rank', 'price'), k=int(r['k']),
                max_per_game=int(r.get('max_per_game', 1)),
                date_min_games=(None if pd.isna(r.get('date_min_games')) else int(r['date_min_games'])),
                one_per_family=(None if pd.isna(r.get('one_per_family')) else r['one_per_family']),
                bottom=bool(r.get('bottom', False)))


frozen_tickets = []
# real new shapes: all n>=5, plus top 10 with n in [3,4]
rt = led[led.family == 'real_ticket_r2']
rt_sel = pd.concat([
    rt[rt.n >= 5],
    rt[(rt.n >= 3) & (rt.n < 5)].sort_values('p_cons').head(10),
], ignore_index=True).drop_duplicates('id')
for _, r in rt_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

# U3 new shapes: all n>=5, plus top 10 n in [3,4]
ut = led[led.family == 'u3_ticket_r2']
ut_sel = pd.concat([
    ut[ut.n >= 5],
    ut[(ut.n >= 3) & (ut.n < 5)].sort_values('p_cons').head(10),
], ignore_index=True).drop_duplicates('id')
for _, r in ut_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

# Kalshi top 25 by p_cons with n>=30
kt = led[led.family == 'kal_ticket_r2']
kt_sel = kt[kt.n >= 30].sort_values('p_cons').head(25)
for _, r in kt_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))
# FS top 5 by p_cons with n>=20
fst = led[led.family == 'fs_ticket_r2']
fs_sel = fst[fst.n >= 20].sort_values('p_cons').head(5)
for _, r in fs_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

frozen_legs = []
leg_sel = led[led.family == 'real_leg_r2'].copy()
for _, r in leg_sel.iterrows():
    vals = r['values']
    if isinstance(vals, str):
        try:
            vals = json.loads(vals.replace("'", '"'))
        except Exception:
            vals = [vals]
    frozen_legs.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, rule=r['rule'],
        spec=dict(dimension=r['dimension'], values=list(vals)),
        disc_n=int(r['n']), disc_games=int(r['games']),
        disc_hit=float(r['hit']), disc_price=float(r['price']),
        disc_edge=float(r['edge']), disc_p=float(r['p']),
        disc_p_cluster=float(r['p_cluster']) if pd.notna(r['p_cluster']) else None,
        disc_p_binom=float(r['p_binom']),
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
        'u3_band_legs': int(len(u3)),
        'u3_dates': int(u3.slate_date.nunique()),
        'u3_games': int(u3.game_key.nunique()),
    },
    'variant_counts': {str(k): int(v) for k, v in led.family.value_counts().to_dict().items()},
    'total_variants': int(len(led)),
    'frozen_tickets': frozen_tickets,
    'frozen_legs': frozen_legs,
    'verdict_rules': {
        'ticket_confirmed': 'requires discovery BH q<=0.10, fold-stable, and holdout ticket n>=5 with P0>=disc-0.05 (not achievable with 1-2 holdout slates); NOT CONFIRMED if holdout leg pool n>=20 sign-flips vs discovery edge, or discovery edge>0 and holdout tickets n>=1 all miss; else INCONCLUSIVE',
        'leg_confirmed': 'requires discovery BH q<=0.10, fold-stable, holdout n>=20 same sign and |edge|>=0.5pp; NOT CONFIRMED if holdout n>=20 sign flip; else INCONCLUSIVE',
    },
}
with open(f'{OUT}/frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1, default=str, sort_keys=True)
h = hashlib.sha256(open(f'{OUT}/frozen_manifest.json', 'rb').read()).hexdigest()
open(f'{OUT}/frozen_manifest.sha256', 'w').write(h + '\n')

# ---------------- write outputs ----------------
led.to_json(f'{OUT}/discovery_ledger.jsonl', orient='records', lines=True, default_handler=str)
led.to_csv(f'{OUT}/discovery_variants.csv', index=False)
json.dump(redteam, open(f'{OUT}/redteam.json', 'w'), indent=1, default=str)

summary = {
    'real_pregame_discovery': {'n': int(len(disc_pre)), 'dates': int(disc_pre.slate_date.nunique()),
                               'games': int(disc_pre.game_key.nunique())},
    'kalshi': {'n': int(len(kal)), 'dates': int(kal.slate_date.nunique()),
               'games': int(kal.game_key.nunique())},
    'fs': {'n': int(len(fs)), 'dates': int(fs.slate_date.nunique())},
    'u3': {'n': int(len(u3)), 'dates': int(u3.slate_date.nunique()),
           'games': int(u3.game_key.nunique())},
    'variant_counts': manifest['variant_counts'],
    'total_variants': int(len(led)),
    'frozen_tickets': len(frozen_tickets),
    'frozen_legs': len(frozen_legs),
    'manifest_sha256': h,
    'bh_pass': {str(fam): int((g['q_bh_family'] <= 0.10).sum())
                for fam, g in led.groupby('family')},
    'bonf_pass': {str(fam): int((g['bonf_p_family'] <= 0.05).sum())
                  for fam, g in led.groupby('family')},
    'global_bh_pass': int((led['q_bh_global'] <= 0.10).sum()),
    'global_bonf_pass': int((led['bonf_p_global'] <= 0.05).sum()),
    'kal_width_audit': kal_w_audit,
}
json.dump(summary, open(f'{OUT}/discovery_summary.json', 'w'), indent=1, default=str)

print('REAL pregame discovery:', len(disc_pre), 'legs', disc_pre.slate_date.nunique(),
      'dates', disc_pre.game_key.nunique(), 'games')
print('KALSHI NCAAB:', len(kal), kal.slate_date.nunique(), 'dates', kal.game_key.nunique(), 'games')
print('FS NCAAB realvig >=.85:', len(fs), fs.slate_date.nunique(), 'dates')
print('U3 NCAAB 80-95:', len(u3), u3.slate_date.nunique(), 'dates', u3.game_key.nunique(), 'games')
print('VARIANTS:', led.family.value_counts().to_dict(), 'TOTAL:', len(led))
print('FROZEN tickets:', len(frozen_tickets), 'legs:', len(frozen_legs), 'sha256:', h[:16])
print('WIDTH AUDIT:', kal_w_audit)
for fam, g in led.groupby('family'):
    print(f'\n[{fam}] n={len(g)} bh(q<=.10)={int((g.q_bh_family<=0.10).sum())} '
          f'bonf(p<=.05)={int((g.bonf_p_family<=0.05).sum())} min_p={g.p_cons.min():.4g}')
    top = g.sort_values('p_cons').head(6)
    if fam == 'real_leg_r2':
        print(top[['id', 'rule', 'n', 'games', 'hit', 'price', 'edge',
                   'p_cluster', 'p_binom', 'p', 'folds_pos', 'folds_valid',
                   'q_bh_family']].to_string(index=False))
    else:
        print(top[['id', 'gate', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n',
                   'hits', 'p0', 'mean_implied', 'payout_median', 'edge',
                   'folds_pos', 'folds_valid', 'p_cons', 'q_bh_family']].to_string(index=False))

print('\n--- RED-TEAM prior R1 Kalshi candidates ---')
for r in rt_kal:
    rr = r['raw_width_result']
    sg = r.get('rounded_width_result')
    print(f"{r['label'][:44]:46s} n={rr['n']:3d} p0={rr['p0']:.3f} edge_ask={rr['edge']:+.3f} "
          f"pool_n={r['pool_n']} pool_ask={r['pool_edge_ask']:+.4f} pool_mid={r['pool_edge_mid']:+.4f} "
          f"pool_bid={r['pool_edge_bid']:+.4f} "
          f"seasons={ {s: round(v['leg_edge_ask'],4) for s,v in r['season_split'].items()} }"
          + (f" rounded_edge={sg['edge']:+.3f} rounded_p0={sg['p0']:.3f}" if sg else ''))

print('\n--- RED-TEAM RLE-003 corrected ---')
for x in (rle_corrected if isinstance(rle_corrected, list) else []):
    if 'alt_spread AND price=0.90-0.92' in x['rule']:
        print(x)
print('RLE-003 global corrected:', rle003_global)
print('RTC-094 per-date:', rtc094_per_date)
print('RTC-094 exact prod implied:', rtc094_exact_prod)

for thr in [1.25, 1.50]:
    for fam in ['real_ticket_r2', 'u3_ticket_r2']:
        x = led[(led.family == fam) & (led.payout_median >= thr) & (led.n >= 5)].sort_values(
            ['p0', 'n'], ascending=[False, False]).head(6)
        print(f'\n{fam} top shapes at payout>={thr}x (n>=5):')
        if len(x):
            print(x[['id', 'gate', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n',
                     'hits', 'p0', 'mean_implied', 'payout_median', 'edge', 'p_cons']].to_string(index=False))
    x = led[(led.family == 'kal_ticket_r2') & (led.payout_median >= thr) & (led.n >= 20)].sort_values(
        ['p0', 'n'], ascending=[False, False]).head(6)
    print(f'\nkal_ticket_r2 top shapes at payout>={thr}x (n>=20):')
    if len(x):
        print(x[['id', 'gate', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n',
                 'hits', 'p0', 'mean_implied', 'payout_median', 'edge', 'p_cons']].to_string(index=False))
