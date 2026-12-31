#!/usr/bin/env python3
"""Shared definitions for GB200-019-R3 NCAAB C_frontier refill pass 3.

Discovery-only / holdout-safe loaders and ticket/leg evaluators. No database
is opened. All dates are the pre-derived ET slate dates in the extracts.
"""
import json, os
import numpy as np
import pandas as pd
from scipy.stats import binom, t as tdist, norm

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN_ENV = os.environ.get('AGENT37_INPUT_DIR')
RNG_SEED = 20261230
NBOOT = 2000
HOLDOUT_START = '2026-12-28'


def inpath(name):
    cands = []
    if IN_ENV:
        cands += [os.path.join(IN_ENV, name), os.path.join(IN_ENV, 'inputs', name)]
    cands += [
        os.path.join(WORK, 'inputs', name),
        os.path.join(WORK, name),
        f'/workspace/master-betting/research/gb200_zero_miss/inputs/{name}',
        f'/workspace/master-betting/research/gb200_zero_miss/ncaab/{name}',
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(name)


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


def _rank_sort(d, rank, bottom=False):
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
    else:
        raise ValueError(rank)
    return d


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
    d = _rank_sort(d.copy(), rank, bottom)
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
            rows.append({'date': str(date), 'all_hit': int(hits.min()),
                         'implied': implied, 'payout': 1.0 / implied,
                         'min_leg_price': float(prices.min()),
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


def build_tiered_tickets(df, k, anchor_lo, anchor_hi, rest_lo, rest_hi,
                         rank='price', max_per_game=1):
    """One ticket per slate date: 1 anchor leg from [anchor_lo, anchor_hi)
    plus k-1 rest legs from [rest_lo, rest_hi). Distinct games."""
    if k < 2:
        return EMPTY_TD.copy()
    d = df.copy()
    ap = d[(d['price'] >= anchor_lo - 1e-9) & (d['price'] < anchor_hi - 1e-9)]
    rp = d[(d['price'] >= rest_lo - 1e-9) & (d['price'] < rest_hi - 1e-9)]
    if len(ap) == 0 or len(rp) == 0:
        return EMPTY_TD.copy()
    ap = _rank_sort(ap, rank, False)
    rp = _rank_sort(rp, rank, False)
    rows = []
    for date in sorted(set(ap['slate_date']).intersection(set(rp['slate_date']))):
        a = ap[ap['slate_date'] == date].drop_duplicates('game_key', keep='first').head(1)
        if len(a) == 0:
            continue
        ag = a['game_key'].iloc[0]
        r = rp[rp['slate_date'] == date]
        r = r[r['game_key'] != ag].drop_duplicates('game_key', keep='first')
        if max_per_game > 1:
            r = r.head(max_per_game * (k - 1))
        if len(r) < k - 1:
            continue
        sel = pd.concat([a, r.head(k - 1)], ignore_index=True)
        prices = sel['price'].to_numpy(dtype=float)
        hits = sel['hit'].astype(int).to_numpy()
        implied = float(np.clip(prices.prod(), 0.01, 0.999))
        rows.append({'date': str(date), 'all_hit': int(hits.min()),
                     'implied': implied, 'payout': 1.0 / implied,
                     'min_leg_price': float(prices.min()),
                     'max_leg_price': float(prices.max())})
    return pd.DataFrame(rows) if rows else EMPTY_TD.copy()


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


# ---------------- data loaders ----------------
def load_real(holdout=False):
    r = pd.read_parquet(inpath('real_distinct_legs.parquet'))
    d = r[r['sport'] == 'cbb'].copy()
    flag = 1 if holdout else 0
    d = d[d['is_holdout'] == flag].copy()
    d['slate_date'] = d['placed_date'].astype(str)
    if holdout:
        assert len(d) > 0 and d['slate_date'].min() >= HOLDOUT_START
    else:
        assert len(d) > 0 and d['slate_date'].max() < HOLDOUT_START
    d['price'] = pd.to_numeric(d['price'], errors='coerce')
    d['hit'] = pd.to_numeric(d['hit'], errors='coerce')
    d['mp'] = pd.to_numeric(d['cal_p'], errors='coerce').fillna(
        pd.to_numeric(d['model_p'], errors='coerce'))
    d['is_live'] = d['live'] == True
    d['n_tickets'] = pd.to_numeric(d['n_tickets'], errors='coerce')
    d['lead_h'] = pd.to_numeric(d['lead_h'], errors='coerce')
    d['game_key'] = d['game_key'].astype(str)
    d['mtype2'] = d['mtype2'].astype(str)
    d['side'] = d['side'].astype(str)
    pre = d[(~d['is_live']) & d['price'].notna() & d['hit'].notna()].copy()
    band = d[(d['price'] >= 0.80) & (d['price'] < 0.95)].copy()
    return d, pre, band


def load_kalshi():
    k = pd.read_csv(inpath('kalshi_legs_85_95.csv.gz'),
                    usecols=['date', 'sport', 'game', 'stat_family', 'leg_type',
                             'kalshi_ticker', 'side', 'bid', 'ask',
                             'quote_minutes_before_start', 'outcome_hit'])
    k = k[k['sport'] == 'NCAAB'].copy()
    k['qmin'] = pd.to_numeric(k['quote_minutes_before_start'], errors='coerce')
    k = k[k['qmin'] > 0].copy()
    k['bid'] = pd.to_numeric(k['bid'], errors='coerce')
    k['ask'] = pd.to_numeric(k['ask'], errors='coerce')
    k['price'] = k['ask']
    k['width_raw'] = k['ask'] - k['bid']
    k['width'] = k['width_raw'].round(4)
    k['mid'] = ((k['ask'] + k['bid']) / 2.0).round(6)
    k['hit'] = pd.to_numeric(k['outcome_hit'], errors='coerce')
    k['slate_date'] = k['date'].astype(str)
    k['game_key'] = k['game'].astype(str)
    assert k['slate_date'].max() < HOLDOUT_START
    k = k[k['price'].notna() & k['hit'].notna()].copy()
    k['game_legs'] = k.groupby(['slate_date', 'game_key'])['kalshi_ticker'].transform('nunique')
    k['game_fams'] = k.groupby(['slate_date', 'game_key'])['stat_family'].transform('nunique')
    return k


def load_fs():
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
    assert fs['slate_date'].max() < HOLDOUT_START
    return fs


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


def _prep_u3(d, fit):
    d = d.copy()
    d['p_raw'] = _model_p(d, fit, False)
    d['p_cal'] = _model_p(d, fit, True)
    d['price'] = d['ask'].astype(float)
    d['hit'] = d['y'].astype(int)
    d['slate_date'] = d['gd'].astype(str)
    d['game_key'] = d['gid'].astype(str)
    d['kind_l'] = d['kind'].astype(str).str.upper()
    d['side_l'] = d['side'].astype(str).str.lower()
    d['team_l'] = d['team'].fillna('na').astype(str).str.lower()
    d['line_num'] = d['line'].astype(float)
    d['abs_line'] = d['line_num'].abs()
    d['abs_mm'] = d['mm'].abs()
    d['rgap'] = d['p_raw'] - d['price']
    d['cgap'] = d['p_cal'] - d['price']
    d['delta_p'] = d['p_cal'] - d['p_raw']
    d['p_home'] = (pd.to_numeric(d['p_home'], errors='coerce')
                   if 'p_home' in d.columns else np.nan)
    d['min_games'] = pd.to_numeric(d['min_games'], errors='coerce')
    d['game_legs'] = d.groupby('game_key')['ticker'].transform('nunique')
    d['game_fams'] = d.groupby('game_key')['kind_l'].transform('nunique')
    return d


def load_u3(holdout=False):
    fit = json.loads(open(inpath('ncaab_calib_oos.json')).read())['fit']
    if holdout:
        d = pd.read_parquet(inpath('holdout_priced_legs.parquet')).copy()
        fc = pd.read_parquet(inpath('fc_finals.parquet'))
        fc['gid_s'] = fc['gid'].astype(str)
        gmap = fc.drop_duplicates('gid_s').set_index('gid_s')['min_games']
        d['min_games'] = d['gid'].astype(str).map(gmap)
        d = d[(d['ask'] >= 0.80 - 1e-9) & (d['ask'] <= 0.95 + 1e-9)].copy()
        assert len(d) > 0 and d['gd'].astype(str).min() >= HOLDOUT_START
    else:
        d = pd.read_parquet(inpath('oos_priced_legs.parquet')).copy()
        d = d[(d['ask'] >= 0.80 - 1e-9) & (d['ask'] <= 0.95 + 1e-9)].copy()
        assert len(d) > 0 and d['gd'].astype(str).max() < HOLDOUT_START
    d = _prep_u3(d, fit)
    return d, fit


# ---------------- new gate masks ----------------
def kal_gate_mask(df, gate):
    w = df['width']
    q = df['qmin']
    fam = df['stat_family']
    sd = df['side'].astype(str)
    w1 = w <= 0.01 + 1e-9
    return {
        'all': pd.Series(True, index=df.index),
        'w1': w1,
        'w1_q30': w1 & (q <= 30),
        'w1_q30_60': w1 & (q > 30) & (q <= 60),
        'w1_ML': w1 & (fam == 'ML'),
        'w1_Spread': w1 & (fam == 'Spread'),
        'w1_Total': w1 & (fam == 'Total'),
        'w1_notTotal': w1 & (fam != 'Total'),
        'w1_yes': w1 & (sd == 'yes'),
        'w1_no': w1 & (sd == 'no'),
        'w1_excl090_094': w1 & (~df['ask'].round(2).isin([0.90, 0.94])),
        'w1_ask91_93': w1 & (df['ask'].round(2).isin([0.91, 0.92, 0.93])),
        'excl090_094': (~df['ask'].round(2).isin([0.90, 0.94])),
        'ask91_93': df['ask'].round(2).isin([0.91, 0.92, 0.93]),
        'ask_not090': ~np.isclose(df['ask'], 0.90),
        'ask_not094': ~np.isclose(df['ask'], 0.94),
        'ask095': np.isclose(df['ask'], 0.95),
        'bid_ge088': df['bid'] >= 0.88 - 1e-9,
        'game_legs_ge3': df['game_legs'] >= 3,
        'game_fams_ge2': df['game_fams'] >= 2,
        'game_fams_ge3': df['game_fams'] >= 3,
        'w1_game_legs_ge3': w1 & (df['game_legs'] >= 3),
    }[gate]


def u3_gate_mask(df, gate):
    kd = df['kind_l']
    sd = df['side_l']
    tm = df['team_l']
    return {
        'all': pd.Series(True, index=df.index),
        'ask_excl090_094': (~df['ask'].round(2).isin([0.90, 0.94])),
        'ask_91_93': df['ask'].round(2).isin([0.91, 0.92, 0.93]),
        'team_home': tm == 'home',
        'team_away': tm == 'away',
        'home_yes': (tm == 'home') & (sd == 'yes'),
        'home_no': (tm == 'home') & (sd == 'no'),
        'away_yes': (tm == 'away') & (sd == 'yes'),
        'away_no': (tm == 'away') & (sd == 'no'),
        'p_home_ge90': df['p_home'] >= 0.90,
        'p_home_030_050': (df['p_home'] > 0.30) & (df['p_home'] <= 0.50),
        'delta_p_ge005': df['delta_p'] >= 0.005,
        'delta_p_ge020': df['delta_p'] >= 0.020,
        'abs_mm_5_10': (df['abs_mm'] > 5) & (df['abs_mm'] <= 10),
        'abs_mm_15_25': (df['abs_mm'] > 15) & (df['abs_mm'] <= 25),
        'abs_mm_ge25': df['abs_mm'] > 25,
        'min_games_8_9': df['min_games'].isin([8, 9]),
        'game_fams_ge3': df['game_fams'] >= 3,
        'game_legs_ge10': df['game_legs'] >= 10,
        'spread_home_yes': (kd == 'SPREAD') & (tm == 'home') & (sd == 'yes'),
        'spread_yes': (kd == 'SPREAD') & (sd == 'yes'),
        'ask_not090': ~np.isclose(df['ask'], 0.90),
        'ask_not094': ~np.isclose(df['ask'], 0.94),
        'ask095': np.isclose(df['ask'], 0.95),
        'game_legs_ge3': df['game_legs'] >= 3,
        'game_fams_ge2': df['game_fams'] >= 2,
    }[gate]


def real_gate_mask(df, gate):
    mt = df['mtype2']
    sd = df['side']
    nt = df['n_tickets']
    lh = df['lead_h']
    px = df['price']
    return {
        'all': pd.Series(True, index=df.index),
        'not_moneyline': mt != 'moneyline',
        'not_moneyline_not_total': mt.isin(['spread', 'alt_spread']),
        'alt_or_ml': mt.isin(['alt_spread', 'moneyline']),
        'not_total': mt != 'total',
        'n_tickets_ge3': nt >= 3,
        'n_tickets_eq2': nt == 2,
        'n_tickets_le2': nt <= 2,
        'price_not090_094': ~px.round(2).isin([0.90, 0.94]),
        'side_yes': sd == 'yes',
        'side_no': sd == 'no',
        'not_moneyline_yes': (mt != 'moneyline') & (sd == 'yes'),
        'not_moneyline_no': (mt != 'moneyline') & (sd == 'no'),
    }[gate]


# ---------------- red-team helpers ----------------
def kal_tickets_from_spec(k, gate, kk, floor=None, band=None):
    d = k[kal_gate_mask(k, gate)].copy()
    return build_tickets(d, kk, floor=floor, band=band, rank='price', max_per_game=1)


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
