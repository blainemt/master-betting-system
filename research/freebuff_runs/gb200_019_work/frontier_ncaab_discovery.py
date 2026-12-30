#!/usr/bin/env python3
"""GB200-019 NCAAB C_frontier: discovery stage.

Uses ONLY NCAAB discovery rows (real_distinct_legs is_holdout==0), plus
pre-holdout Kalshi NCAAB 85-95 universe and historical real-vig NCAAB legs.
Writes discovery_ledger.jsonl and frozen_manifest.json (candidates frozen
before any holdout read).
"""
import json, os, hashlib
from datetime import datetime
import numpy as np
import pandas as pd
from scipy.stats import binom, t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss'
WORK = os.path.dirname(os.path.abspath(__file__))
RNG_SEED = 20261229
NBOOT = 2000
BAND_LO, BAND_HI = 0.80, 0.95

# ---------- load data (discovery only) ----------
real = pd.read_parquet(f'{BASE}/inputs/real_distinct_legs.parquet')
c_all = real[real['sport'] == 'cbb'].copy()
c_all['price'] = pd.to_numeric(c_all['price'], errors='coerce')
c_all['hit'] = pd.to_numeric(c_all['hit'], errors='coerce')
c_all['mp'] = pd.to_numeric(c_all['cal_p'], errors='coerce').fillna(pd.to_numeric(c_all['model_p'], errors='coerce'))
c_all['slate_date'] = c_all['placed_date'].astype(str)
c_all['is_live'] = c_all['live'] == True
c_all['is_prot'] = c_all['prot'] == True

disc_all = c_all[c_all['is_holdout'] == 0].copy()
disc_pre = disc_all[~disc_all['is_live']].copy()

kal = pd.read_csv(f'{BASE}/inputs/kalshi_legs_85_95.csv.gz',
                  usecols=['date', 'sport', 'game', 'stat_family', 'leg_type',
                           'kalshi_ticker', 'side', 'bid', 'ask',
                           'quote_minutes_before_start', 'outcome_hit'])
kal = kal[kal['sport'] == 'NCAAB'].copy()
kal = kal[pd.to_numeric(kal['quote_minutes_before_start'], errors='coerce') > 0].copy()
kal['price'] = pd.to_numeric(kal['ask'], errors='coerce')
kal['hit'] = pd.to_numeric(kal['outcome_hit'], errors='coerce')
kal['slate_date'] = kal['date'].astype(str)
kal['game_key'] = kal['game'].astype(str)
kal['mp'] = np.nan

fs = pd.read_parquet(f'{BASE}/inputs/fs_parlay_legs.parquet',
                     columns=['sport', 'season', 'date', 'gid', 'market', 'side',
                              'ask', 'fair', 'hit', 'price_source'])
fs = fs[(fs['sport'] == 'NCAAB') & (pd.to_numeric(fs['ask'], errors='coerce') >= 0.85)].copy()
fs = fs[fs['price_source'] == 'book_game_contract'].copy()  # real-vig, fair<ask
fs['price'] = pd.to_numeric(fs['ask'], errors='coerce')
fs['hit'] = pd.to_numeric(fs['hit'], errors='coerce')
fs['slate_date'] = fs['date'].astype(str)
fs['game_key'] = fs['gid'].astype(str)
fs['mp'] = np.nan

disc_pre = disc_pre[pd.to_numeric(disc_pre['price'], errors='coerce').notna()].copy()
kal = kal[pd.to_numeric(kal['price'], errors='coerce').notna() & pd.to_numeric(kal['hit'], errors='coerce').notna()].copy()
fs = fs[pd.to_numeric(fs['price'], errors='coerce').notna() & pd.to_numeric(fs['hit'], errors='coerce').notna()].copy()

# ---------- helpers ----------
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

_GROUP_CACHE = {}

def get_groups(df):
    key = id(df)
    if key not in _GROUP_CACHE:
        ng = {}
        for d, g in df.groupby('slate_date', sort=True):
            g = g.reset_index(drop=True)
            ng[str(d)] = (g, int(g['game_key'].nunique()))
        _GROUP_CACHE[key] = ng
    return _GROUP_CACHE[key]

def ticket_series(df, k, floor=None, band=None, rank='price'):
    rows = []
    groups = get_groups(df)
    for date in sorted(groups):
        g, n_games = groups[date]
        if band is not None:
            pool = g[(g['price'] >= band[0]) & (g['price'] < band[1])]
        else:
            pool = g[g['price'] >= floor]
        if rank == 'price':
            pool = pool.sort_values('price', ascending=False, kind='mergesort')
        elif rank == 'mp':
            pool = pool.dropna(subset=['mp']).sort_values('mp', ascending=False, kind='mergesort')
        else:
            raise ValueError(rank)
        pool = pool.drop_duplicates('game_key', keep='first')
        if len(pool) < k:
            continue
        sel = pool.head(k)
        implied = float(np.clip(np.prod(sel['price'].to_numpy(dtype=float)), 0.01, 0.999))
        rows.append({
            'date': str(date),
            'n_games': n_games,
            'all_hit': int(sel['hit'].astype(int).all()),
            'implied': implied,
            'payout': 1.0 / implied,
            'n_legs': int(k),
            'min_leg_price': float(sel['price'].min()),
        })
    return pd.DataFrame(rows)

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
        return {d: None for d in ds}
    # equal-date tertiles for larger universes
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

def eval_tickets(td, folds):
    n = len(td)
    if n == 0:
        return dict(n=0, hits=0, p0=np.nan, mean_implied=np.nan, edge=np.nan,
                    ev=np.nan, payout_median=np.nan, boot_p=np.nan, binom_p=np.nan,
                    p_cons=np.nan, folds_pos=0, folds_valid=0, min_fold_p0=np.nan)
    hits = int(td['all_hit'].sum())
    p0 = hits / n
    mean_implied = float(td['implied'].mean())
    edge = p0 - mean_implied
    ev = float((td['all_hit'] * td['payout']).mean() - 1.0)
    payout_median = float(td['payout'].median())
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
    return dict(n=n, hits=hits, p0=p0, mean_implied=mean_implied, edge=edge,
                ev=ev, payout_median=payout_median, boot_p=boot_p, binom_p=bp,
                p_cons=p_cons, folds_pos=folds_pos, folds_valid=folds_valid,
                min_fold_p0=min_fold_p0,
                fold_detail=';'.join(f'{f}:n={fn},p0={fp:.3f},edge={fe:+.3f}' for f, fn, fp, fe in fstats))

def leg_edge_stats(sub):
    n = len(sub)
    G = int(sub['game_key'].nunique()) if n else 0
    if n == 0 or G < 2:
        return dict(n=n, games=G, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan, p=np.nan)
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

# ---------- 1. Frontier scan (ticket shapes) ----------
FLOORS = [0.80, 0.85, 0.88, 0.90, 0.92, 0.94]
KS = [1, 2, 3, 4, 5, 6, 8, 10]
BANDS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.80, 0.90), (0.88, 0.95), (0.92, 0.95)]
KS_BAND = [1, 2, 3, 4, 5, 6, 8]
RANK_MP_FLOORS = [0.88, 0.90, 0.92]
RANK_MP_KS = [4, 5, 6, 8, 10]

folds_real = fold_assign(disc_pre['slate_date'], 'fixed_real')
folds_kal = fold_assign(kal['slate_date'], 'tertile')
folds_fs = {d: (str(d)[:4] + '-' + str(int(str(d)[:4]) + 1)[2:]) for d in pd.unique(fs['slate_date'])}

ledger = []

def add_ticket_variant(family, source, spec, td, folds, extra_fold=None):
    st = eval_tickets(td, folds)
    rec = dict(family='frontier_tickets', source=source, policy=spec['policy'],
               floor=spec.get('floor'), band_lo=spec.get('band', [None, None])[0],
               band_hi=spec.get('band', [None, None])[1], rank=spec.get('rank', 'price'),
               k=spec['k'], **st)
    if extra_fold:
        rec.update(extra_fold)
    ledger.append(rec)
    return rec

for source, df, folds in [('real_pregame_ncaab', disc_pre, folds_real),
                          ('kalshi85_95_ncaab', kal, folds_kal)]:
    for floor in FLOORS:
        for k in KS:
            td = ticket_series(df, k, floor=floor, rank='price')
            add_ticket_variant('frontier_tickets', source,
                               dict(policy='floor_topk', floor=floor, k=k, rank='price'),
                               td, folds)
    for band in BANDS:
        for k in KS_BAND:
            td = ticket_series(df, k, band=band, rank='price')
            add_ticket_variant('frontier_tickets', source,
                               dict(policy='band_topk', band=band, k=k, rank='price'),
                               td, folds)

for floor in RANK_MP_FLOORS:
    for k in RANK_MP_KS:
        td = ticket_series(disc_pre, k, floor=floor, rank='mp')
        add_ticket_variant('frontier_tickets', 'real_pregame_ncaab',
                           dict(policy='floor_topk_modelrank', floor=floor, k=k, rank='mp'),
                           td, folds_real)

# historical real-vig fs frontier (book_game_contract, fair<ask) by season
for floor in [0.85, 0.88, 0.90, 0.92]:
    for k in [1, 2, 3, 4, 5, 6, 8]:
        td = ticket_series(fs, k, floor=floor, rank='price')
        if len(td) == 0:
            continue
        st = eval_tickets(td, folds_fs)
        ledger.append(dict(family='frontier_tickets_fs_hist', source='fs_book_realvig_ncaab',
                           policy='floor_topk', floor=floor, band_lo=None, band_hi=None,
                           rank='price', k=k, **st))

# ---------- 2. Leg-level 80-95 band filters (real NCAAB) ----------
band_disc = disc_all[(disc_all['price'] >= BAND_LO) & (disc_all['price'] < BAND_HI)].copy()
band_disc['lead_b'] = pd.cut(band_disc['lead_h'], [-0.01, 1, 3, 8, 99],
                             labels=['0-1h', '1-3h', '3-8h', '>8h'])
band_disc['lead_b'] = band_disc['lead_b'].astype(object).where(band_disc['lead_h'].notna(), 'missing')
band_disc['gap'] = band_disc['mp'] - band_disc['price']
band_disc['gap_b'] = pd.cut(band_disc['gap'], [-9, -0.03, -0.01, 0.01, 0.03, 9],
                            labels=['<-3c', '-3..-1c', '-1..+1c', '+1..+3c', '>+3c'])
band_disc['gap_b'] = band_disc['gap_b'].astype(object).where(band_disc['gap'].notna(), 'missing')
band_disc['mp_b'] = pd.cut(band_disc['mp'], [0, 0.85, 0.90, 0.95, 1.01],
                           labels=['<0.85', '0.85-0.90', '0.90-0.95', '>=0.95'])
band_disc['mp_b'] = band_disc['mp_b'].astype(object).where(band_disc['mp'].notna(), 'missing')
band_disc['price_b'] = pd.cut(band_disc['price'], [0.80, 0.85, 0.90, 0.95],
                              labels=['0.80-0.85', '0.85-0.90', '0.90-0.95'], right=False)
band_disc['live_s'] = np.where(band_disc['is_live'], 'live', 'pregame')
band_disc['prot_s'] = np.where(band_disc['is_prot'], 'prot', 'unprot')
band_disc['side_s'] = band_disc['side'].astype(str)

# fold map for leg variants: date-based fixed_real
def leg_fold_eval(mask, folds):
    sub = band_disc[mask].copy()
    st = leg_edge_stats(sub)
    if len(sub) == 0:
        return st, 0, 0, np.nan
    sub['fold'] = sub['slate_date'].map(folds)
    fs_ = []
    for f, g in sub.groupby('fold'):
        if len(g) < 5:
            continue
        fs_.append(float(g['hit'].mean() - g['price'].mean()))
    return st, sum(1 for x in fs_ if x > 0), len(fs_), (min(fs_) if fs_ else np.nan)

leg_ledger = []
leg_fold_disc = folds_real

def add_leg(rule_label, dim, op, values, mask):
    st, fp, fv, mfe = leg_fold_eval(mask, leg_fold_disc)
    if st['n'] < 15 or st['games'] < 3:
        return None
    rec = dict(family='leg_band_real', source='real_all_ncaab_80_95', rule=rule_label,
               dimension=dim, op=op, values=values, **st,
               folds_pos=fp, folds_valid=fv, min_fold_edge=mfe)
    leg_ledger.append(rec)
    return rec

# baseline
add_leg('all 80-95 band legs', 'all', 'all', [], pd.Series(True, index=band_disc.index))
for v in ['alt_spread', 'spread', 'moneyline', 'total']:
    add_leg(f'mtype2={v}', 'mtype2', 'eq', [v], band_disc['mtype2'] == v)
for v in ['yes', 'no']:
    add_leg(f'side={v}', 'side', 'eq', [v], band_disc['side_s'] == v)
for v in ['0.80-0.85', '0.85-0.90', '0.90-0.95']:
    add_leg(f'price={v}', 'price_b', 'eq', [v], band_disc['price_b'].astype(str) == v)
for v in ['live', 'pregame']:
    add_leg(f'live={v}', 'live_s', 'eq', [v], band_disc['live_s'] == v)
for v in ['prot', 'unprot']:
    add_leg(f'prot={v}', 'prot_s', 'eq', [v], band_disc['prot_s'] == v)
for v in ['0-1h', '1-3h', '3-8h', '>8h', 'missing']:
    add_leg(f'lead={v}', 'lead_b', 'eq', [v], band_disc['lead_b'].astype(str) == v)
for v in ['<-3c', '-3..-1c', '-1..+1c', '+1..+3c', '>+3c', 'missing']:
    add_leg(f'mp_minus_price={v}', 'gap_b', 'eq', [v], band_disc['gap_b'].astype(str) == v)
for v in ['<0.85', '0.85-0.90', '0.90-0.95', '>=0.95', 'missing']:
    add_leg(f'mp={v}', 'mp_b', 'eq', [v], band_disc['mp_b'].astype(str) == v)
# two-way conjunctions
for mt in ['alt_spread', 'spread', 'moneyline', 'total']:
    for pb in ['0.80-0.85', '0.85-0.90', '0.90-0.95']:
        add_leg(f'mtype2={mt} AND price={pb}', 'mtype2_x_price', 'and_eq', [mt, pb],
                (band_disc['mtype2'] == mt) & (band_disc['price_b'].astype(str) == pb))
for sd in ['yes', 'no']:
    for pb in ['0.80-0.85', '0.85-0.90', '0.90-0.95']:
        add_leg(f'side={sd} AND price={pb}', 'side_x_price', 'and_eq', [sd, pb],
                (band_disc['side_s'] == sd) & (band_disc['price_b'].astype(str) == pb))
for mt in ['alt_spread', 'spread', 'moneyline', 'total']:
    for lv in ['live', 'pregame']:
        add_leg(f'mtype2={mt} AND live={lv}', 'mtype2_x_live', 'and_eq', [mt, lv],
                (band_disc['mtype2'] == mt) & (band_disc['live_s'] == lv))

# ---------- multiplicity correction ----------
def apply_correction(records):
    if not records:
        return
    p = np.array([r.get('p_cons', r.get('p')) for r in records], dtype=float)
    p = np.where(np.isnan(p), 1.0, p)
    q = bh_q(p)
    m = len(records)
    for r, qi, pi in zip(records, q, p):
        r['p_used'] = float(pi)
        r['q_bh'] = float(qi)
        r['bonf_p'] = float(min(1.0, pi * m))

apply_correction(ledger)
apply_correction(leg_ledger)

with open(f'{WORK}/discovery_ledger.jsonl', 'w') as f:
    for r in ledger + leg_ledger:
        f.write(json.dumps(r, default=str) + '\n')

# ---------- summaries for printing ----------
led = pd.DataFrame(ledger)
legs = pd.DataFrame(leg_ledger)
print('REAL pregame discovery:', len(disc_pre), 'legs', disc_pre.slate_date.nunique(), 'dates', disc_pre.game_key.nunique(), 'games')
print('REAL all discovery band 80-95:', len(band_disc), 'legs', band_disc.game_key.nunique(), 'games')
print('KALSHI NCAAB:', len(kal), kal.slate_date.nunique(), 'dates', kal.game_key.nunique(), 'games')
print('FS NCAAB realvig >=.85:', len(fs), fs.slate_date.nunique(), 'dates', fs.game_key.nunique(), 'games')
print('FRONTIER VARIANTS:', len(led), 'LEG VARIANTS:', len(legs), 'TOTAL:', len(led) + len(legs))

def fmt_frontier(source):
    sub = led[(led.source == source) & (led['policy'] == 'floor_topk') & (led['rank'] == 'price')]
    print(f'\n--- FRONTIER {source} (P0 / median payout / n tickets) ---')
    hdr = 'floor ' + ' '.join(f'k={k:<8}' for k in KS)
    print(hdr)
    for floor in FLOORS:
        cells = []
        for k in KS:
            r = sub[(sub.floor == floor) & (sub.k == k)]
            if len(r) == 0 or r.iloc[0]['n'] == 0:
                cells.append('   -          ')
            else:
                r = r.iloc[0]
                cells.append(f"{r['p0']:.3f}/{r['payout_median']:.2f}x/{int(r['n']):<3}")
        print(f'{floor:.2f}  ' + ' '.join(cells))

fmt_frontier('real_pregame_ncaab')
fmt_frontier('kalshi85_95_ncaab')
fmt_frontier('fs_book_realvig_ncaab')

# top shapes at payout thresholds
rt = led[(led.source == 'real_pregame_ncaab') & (led.family == 'frontier_tickets')]
print('\nTop real discovery shapes at payout >=1.25x (n>=5):')
x = rt[(rt.payout_median >= 1.25) & (rt.n >= 5)].sort_values(['p0', 'n'], ascending=[False, False]).head(10)
print(x[['policy', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n', 'hits', 'p0', 'mean_implied', 'payout_median', 'edge', 'ev', 'folds_pos', 'folds_valid', 'p_cons', 'q_bh']].to_string(index=False))
print('\nTop real discovery shapes at payout >=1.50x (n>=3):')
x = rt[(rt.payout_median >= 1.50) & (rt.n >= 3)].sort_values(['p0', 'n'], ascending=[False, False]).head(10)
print(x[['policy', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n', 'hits', 'p0', 'mean_implied', 'payout_median', 'edge', 'ev', 'folds_pos', 'folds_valid', 'p_cons', 'q_bh']].to_string(index=False))
print('\nTop real discovery shapes overall (n>=5):')
x = rt[rt.n >= 5].sort_values(['p0', 'n'], ascending=[False, False]).head(10)
print(x[['policy', 'floor', 'band_lo', 'band_hi', 'rank', 'k', 'n', 'hits', 'p0', 'mean_implied', 'payout_median', 'edge', 'ev', 'folds_pos', 'folds_valid', 'p_cons', 'q_bh']].to_string(index=False))

print('\nBH passing frontier variants:', int((led.q_bh <= 0.10).sum()), 'Bonferroni:', int((led.bonf_p <= 0.05).sum()))
if (led.q_bh <= 0.10).any():
    print(led[led.q_bh <= 0.10][['source', 'policy', 'floor', 'band_lo', 'band_hi', 'k', 'n', 'p0', 'mean_implied', 'edge', 'p_cons', 'q_bh']].to_string(index=False))

print('\nLeg band variants:', len(legs), 'BH passing:', int((legs.q_bh <= 0.10).sum()), 'Bonferroni:', int((legs.bonf_p <= 0.05).sum()))
cols = ['rule', 'n', 'games', 'hit', 'price', 'edge', 'folds_pos', 'folds_valid', 'p', 'q_bh']
print(legs.sort_values('p')[cols].head(20).to_string(index=False))

# ---------- freeze candidates ----------
def spec_from_row(r):
    if r['policy'] == 'band_topk':
        return dict(source='real_pregame_ncaab', policy='band_topk', floor=None,
                    band=[float(r['band_lo']), float(r['band_hi'])], k=int(r['k']), rank='price')
    return dict(source='real_pregame_ncaab', policy='floor_topk', floor=float(r['floor']),
                band=None, k=int(r['k']), rank=str(r['rank']))

frozen_tickets = []
seen = set()

def add_frozen_ticket(r, label):
    sp = spec_from_row(r)
    key = json.dumps(sp, sort_keys=True)
    if key in seen:
        return
    seen.add(key)
    frozen_tickets.append(dict(label=label, spec=sp,
                               disc_n=int(r['n']), disc_hits=int(r['hits']),
                               disc_p0=float(r['p0']), disc_price=float(r['mean_implied']),
                               disc_payout_median=float(r['payout_median']),
                               disc_edge=float(r['edge']),
                               disc_folds=f"{int(r['folds_pos'])}/{int(r['folds_valid'])}",
                               disc_p_cons=float(r['p_cons']) if not pd.isna(r['p_cons']) else None,
                               disc_q_bh=float(r['q_bh']) if not pd.isna(r['q_bh']) else None))

# deterministic discovery-only selection
cand = rt[(rt.payout_median >= 1.50) & (rt.n >= 3)].sort_values(['p0', 'n'], ascending=[False, False])
if len(cand):
    add_frozen_ticket(cand.iloc[0], 'best P0 at payout>=1.50x')
cand = rt[(rt.payout_median >= 1.25) & (rt.n >= 5)].sort_values(['p0', 'n'], ascending=[False, False])
if len(cand):
    add_frozen_ticket(cand.iloc[0], 'best P0 at payout>=1.25x')
cand = rt[rt.n >= 5].sort_values(['p0', 'n'], ascending=[False, False])
if len(cand):
    add_frozen_ticket(cand.iloc[0], 'best P0 overall (n>=5)')
# canonical shapes if present
for lab, pol, fl, bd, k, rk in [
    ('floor0.90 k=1', 'floor_topk', 0.90, None, 1, 'price'),
    ('floor0.90 k=2', 'floor_topk', 0.90, None, 2, 'price'),
    ('floor0.90 k=4', 'floor_topk', 0.90, None, 4, 'price'),
    ('floor0.92 k=6', 'floor_topk', 0.92, None, 6, 'price'),
    ('floor0.90 k=6 model-rank', 'floor_topk_modelrank', 0.90, None, 6, 'mp'),
    ('band0.90-0.95 k=4', 'band_topk', None, (0.90, 0.95), 4, 'price'),
    ('band0.85-0.90 k=4', 'band_topk', None, (0.85, 0.90), 4, 'price'),
]:
    q = rt[(rt.policy == pol) & (rt.k == k) & (rt['rank'] == rk)]
    if pol == 'band_topk':
        q = q[(q.band_lo == bd[0]) & (q.band_hi == bd[1])]
    else:
        q = q[q.floor == fl]
    if len(q):
        add_frozen_ticket(q.iloc[0], lab)

# leg rules frozen: deterministic discovery-only selection, deduped by actual mask
cand_legs = legs[(legs.n >= 15) & (legs.folds_valid >= 1)].copy()
pos = cand_legs.sort_values(['edge', 'n'], ascending=[False, False]).head(5)
neg = cand_legs.sort_values(['edge', 'n'], ascending=[True, False]).head(5)
force_rules = ['mtype2=total', 'price=0.80-0.85', 'side=yes']
force = cand_legs[cand_legs['rule'].isin(force_rules)]

def leg_mask_for_spec(spec):
    dim = spec['dimension']; op = spec['op']; vals = spec['values']
    if dim == 'all':
        return pd.Series(True, index=band_disc.index)
    if dim == 'mtype2':
        return band_disc['mtype2'] == vals[0]
    if dim == 'side':
        return band_disc['side_s'] == vals[0]
    if dim == 'price_b':
        return band_disc['price_b'].astype(str) == vals[0]
    if dim == 'live_s':
        return band_disc['live_s'] == vals[0]
    if dim == 'prot_s':
        return band_disc['prot_s'] == vals[0]
    if dim == 'lead_b':
        return band_disc['lead_b'].astype(str) == vals[0]
    if dim == 'gap_b':
        return band_disc['gap_b'].astype(str) == vals[0]
    if dim == 'mp_b':
        return band_disc['mp_b'].astype(str) == vals[0]
    if dim == 'mtype2_x_price':
        return (band_disc['mtype2'] == vals[0]) & (band_disc['price_b'].astype(str) == vals[1])
    if dim == 'side_x_price':
        return (band_disc['side_s'] == vals[0]) & (band_disc['price_b'].astype(str) == vals[1])
    if dim == 'mtype2_x_live':
        return (band_disc['mtype2'] == vals[0]) & (band_disc['live_s'] == vals[1])
    raise ValueError(dim)

frozen_legs = []
seen_l = set()
for r in pd.concat([pos, neg, force]).itertuples():
    spec = dict(family='leg_band_real', dimension=str(r.dimension), op=str(r.op),
                values=list(r.values) if isinstance(r.values, list) else [],
                rule=str(r.rule))
    mask = leg_mask_for_spec(spec)
    sig = hashlib.md5(np.packbits(mask.to_numpy(dtype=bool)).tobytes()).hexdigest()
    if sig in seen_l:
        continue
    seen_l.add(sig)
    frozen_legs.append(dict(label=str(r.rule), spec=spec, mask_sig=sig,
                            disc_n=int(r.n), disc_games=int(r.games),
                            disc_hit=float(r.hit), disc_price=float(r.price),
                            disc_edge=float(r.edge),
                            disc_folds=f"{int(r.folds_pos)}/{int(r.folds_valid)}",
                            disc_p=float(r.p) if not pd.isna(r.p) else None,
                            disc_q_bh=float(r.q_bh) if not pd.isna(r.q_bh) else None))

manifest = dict(
    created_utc=datetime.utcnow().isoformat() + 'Z',
    sport='cbb/NCAAB only',
    band=[BAND_LO, BAND_HI],
    discovery_universe=dict(real_pregame_legs=int(len(disc_pre)),
                            real_pregame_dates=int(disc_pre.slate_date.nunique()),
                            real_pregame_games=int(disc_pre.game_key.nunique()),
                            real_band_legs=int(len(band_disc)),
                            kalshi_legs=int(len(kal)),
                            kalshi_dates=int(kal.slate_date.nunique()),
                            kalshi_games=int(kal.game_key.nunique()),
                            fs_legs=int(len(fs))),
    variant_counts=dict(frontier_tickets=int(len(led)), leg_band=int(len(legs)),
                        total=int(len(led) + len(legs))),
    frozen_tickets=frozen_tickets,
    frozen_legs=frozen_legs,
)
with open(f'{WORK}/frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1, default=str)
sha = hashlib.sha256(open(f'{WORK}/frozen_manifest.json', 'rb').read()).hexdigest()
with open(f'{WORK}/frozen_manifest.sha256', 'w') as f:
    f.write(sha + '\n')
print('\nFROZEN tickets:', len(frozen_tickets), 'FROZEN legs:', len(frozen_legs), 'manifest sha', sha[:16])
for t in frozen_tickets:
    print(' T', t['label'], t['spec'], 'n', t['disc_n'], 'p0', round(t['disc_p0'], 3), 'pay', round(t['disc_payout_median'], 2), 'edge', round(t['disc_edge'], 3), 'folds', t['disc_folds'], 'q', t['disc_q_bh'])
for l in frozen_legs:
    print(' L', l['label'], 'n', l['disc_n'], 'hit', round(l['disc_hit'], 3), 'price', round(l['disc_price'], 3), 'edge', round(l['disc_edge'], 3), 'folds', l['disc_folds'], 'q', l['disc_q_bh'])
