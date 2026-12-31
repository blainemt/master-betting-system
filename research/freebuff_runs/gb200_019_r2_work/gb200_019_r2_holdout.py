#!/usr/bin/env python3
"""GB200-019-R2 NCAAB C_frontier refill pass 2 -- ONE-PASS HOLDOUT SCORING.

Verifies frozen_manifest.sha256, then loads holdout rows only:
  - real_distinct_legs.parquet cbb, is_holdout==1, placed_date >= 2026-12-28
  - research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet (real Kalshi
    shadow quotes, Dec 28-29 2026; min_games mapped from fc_finals.parquet)
Scores every frozen R2 rule once.  No rule is added, removed or tuned here.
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
        os.path.join(WORK, name),
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(name)


# ---------------- verify frozen manifest ----------------
h_expected = open(inpath('frozen_manifest.sha256')).read().strip()
h_actual = hashlib.sha256(open(inpath('frozen_manifest.json'), 'rb').read()).hexdigest()
assert h_expected == h_actual, 'frozen manifest hash mismatch'
manifest = json.load(open(inpath('frozen_manifest.json')))
print('Manifest verified:', h_actual[:16], 'tickets:', len(manifest['frozen_tickets']),
      'legs:', len(manifest['frozen_legs']))


# ---------------- helper functions ----------------
def build_tickets(df, k, floor=None, band=None, rank='price', max_per_game=1,
                  date_min_games=None, one_per_family=None, bottom=False):
    d = df
    if band is not None:
        d = d[(d['price'] >= band[0] - 1e-9) & (d['price'] < band[1] - 1e-9)]
    elif floor is not None:
        d = d[d['price'] >= floor - 1e-9]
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
                d2 = d.loc[g.index].copy()
                d2['_gcnt'] = d2.groupby('game_key', sort=False).cumcount()
                g2 = d2[d2['_gcnt'] < max_per_game]
            if len(g2) < k:
                continue
            sel = g2.head(k)
            prices = sel['price'].to_numpy(dtype=float)
            hits = sel['hit'].astype(int).to_numpy()
        implied = float(np.clip(prices.prod(), 0.01, 0.999))
        rows.append({'date': str(date), 'all_hit': int(hits.min()),
                     'implied': implied, 'payout': 1.0 / implied})
    return pd.DataFrame(rows) if rows else pd.DataFrame()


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


# ---------------- load holdout data only ----------------
real = pd.read_parquet(inpath('real_distinct_legs.parquet'))
h_all = real[(real['sport'] == 'cbb') & (real['is_holdout'] == 1)].copy()
assert len(h_all) > 0
assert h_all['placed_date'].astype(str).min() >= HOLDOUT_START
h_all['price'] = pd.to_numeric(h_all['price'], errors='coerce')
h_all['hit'] = pd.to_numeric(h_all['hit'], errors='coerce')
h_all['slate_date'] = h_all['placed_date'].astype(str)
h_all['is_live'] = h_all['live'] == True
h_all['n_tickets'] = pd.to_numeric(h_all['n_tickets'], errors='coerce')
h_all['lead_h'] = pd.to_numeric(h_all['lead_h'], errors='coerce')
h_pre = h_all[(~h_all['is_live']) & h_all['price'].notna() & h_all['hit'].notna()].copy()
print('Holdout real all:', len(h_all), 'pregame:', len(h_pre),
      'dates:', h_pre['slate_date'].nunique(), 'games:', h_pre['game_key'].nunique())

fit = json.loads(open(inpath('ncaab_calib_oos.json')).read())['fit']
u3h = pd.read_parquet(inpath('holdout_priced_legs.parquet')).copy()
fc = pd.read_parquet(inpath('fc_finals.parquet'))
fc['gid_s'] = fc['gid'].astype(str)
gmap = fc.drop_duplicates('gid_s').set_index('gid_s')['min_games']
u3h['min_games'] = u3h['gid'].astype(str).map(gmap)
u3h = u3h[(u3h['ask'] >= 0.80 - 1e-9) & (u3h['ask'] <= 0.95 + 1e-9)].copy()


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


u3h['p_raw'] = _model_p(u3h, fit, False)
u3h['p_cal'] = _model_p(u3h, fit, True)
u3h['price'] = u3h['ask'].astype(float)
u3h['hit'] = u3h['y'].astype(int)
u3h['slate_date'] = u3h['gd'].astype(str)
u3h['game_key'] = u3h['gid'].astype(str)
u3h['kind_l'] = u3h['kind'].astype(str).str.upper()
u3h['side_l'] = u3h['side'].astype(str).str.lower()
u3h['line_num'] = u3h['line'].astype(float)
u3h['abs_line'] = u3h['line_num'].abs()
u3h['abs_mm'] = u3h['mm'].abs()
u3h['rgap'] = u3h['p_raw'] - u3h['price']
u3h['cgap'] = u3h['p_cal'] - u3h['price']
print('Holdout U3 band:', len(u3h), 'dates:', u3h['slate_date'].nunique(),
      'games:', u3h['game_key'].nunique())


# ---------------- gate/rank maps ----------------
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


def kal_to_u3holdout(df, gate):
    if gate == 'all':
        return df
    if gate == 'ML':
        return df[df['kind_l'] == 'GAME']
    if gate == 'Spread':
        return df[df['kind_l'] == 'SPREAD']
    if gate == 'Total':
        return df[df['kind_l'] == 'TOTAL']
    if gate == 'notTotal':
        return df[df['kind_l'] != 'TOTAL']
    if gate == 'side=yes':
        return df[df['side_l'] == 'yes']
    if gate == 'side=no':
        return df[df['side_l'] == 'no']
    return None  # quote width/time gates have no holdout proxy


def apply_floor_band(pool, spec):
    if spec.get('band') is not None:
        pool = pool[(pool['price'] >= spec['band'][0] - 1e-9) &
                    (pool['price'] < spec['band'][1] - 1e-9)]
    elif spec.get('floor') is not None:
        pool = pool[pool['price'] >= spec['floor'] - 1e-9]
    return pool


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
    if fam == 'real_ticket_r2':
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
        pool = h_pre[real_gate_mask(h_pre, spec['gate'])].copy()
        pool = apply_floor_band(pool, spec)
        st = leg_edge_stats(pool)
        rec.update({f'hold_leg_{k}': v for k, v in st.items()})
        rec['proxy_note'] = 'real holdout leg pool matching shape gate/floor/band'
    elif fam == 'u3_ticket_r2':
        td = build_tickets(
            u3h[u3_gate_mask(u3h, spec['gate'])].copy(), spec['k'],
            floor=spec.get('floor'),
            band=(tuple(spec['band']) if spec.get('band') else None),
            rank=spec.get('rank', 'price'),
            max_per_game=spec.get('max_per_game', 1),
            one_per_family=spec.get('one_per_family'),
            bottom=spec.get('bottom', False))
        rec['hold_ticket_n'] = int(len(td))
        rec['hold_ticket_p0'] = float(td['all_hit'].mean()) if len(td) else np.nan
        rec['hold_ticket_payout_median'] = float(td['payout'].median()) if len(td) else np.nan
        pool = u3h[u3_gate_mask(u3h, spec['gate'])].copy()
        pool = apply_floor_band(pool, spec)
        st = leg_edge_stats(pool)
        rec.update({f'hold_leg_{k}': v for k, v in st.items()})
        rec['proxy_note'] = 'U3 holdout leg pool matching shape gate/floor/band'
    elif fam == 'kal_ticket_r2':
        pool = kal_to_u3holdout(u3h, spec['gate'])
        rec['hold_ticket_n'] = 0
        rec['hold_ticket_p0'] = np.nan
        rec['hold_ticket_payout_median'] = np.nan
        if pool is not None:
            pool = apply_floor_band(pool.copy(), spec)
            st = leg_edge_stats(pool)
            rec.update({f'hold_leg_{k}': v for k, v in st.items()})
            rec['proxy_note'] = 'U3 holdout leg-level proxy (market/side gate; width/time not available)'
        else:
            rec['proxy_note'] = 'n/a (quote width/time not in holdout)'
    else:  # fs_ticket_r2
        rec['hold_ticket_n'] = 0
        rec['hold_ticket_p0'] = np.nan
        rec['hold_ticket_payout_median'] = np.nan
        rec['proxy_note'] = 'n/a (no 2026-12-28+ real-vig book rows)'
    ticket_results.append(rec)

# ---------------- frozen real leg rules ----------------
leg_results = []
band_h = h_all[(h_all['price'] >= 0.80) & (h_all['price'] < 0.95)].copy()
band_h['n_tickets'] = pd.to_numeric(band_h['n_tickets'], errors='coerce')
band_h['lead_h'] = pd.to_numeric(band_h['lead_h'], errors='coerce')
band_h['is_live'] = band_h['live'] == True
band_h['mp'] = pd.to_numeric(band_h['cal_p'], errors='coerce').fillna(
    pd.to_numeric(band_h['model_p'], errors='coerce'))
band_h['cgap'] = band_h['mp'] - band_h['price']


def hold_leg_mask(df, spec):
    dim = spec['dimension']
    vals = spec['values']
    lo, hi = float(vals[-2]), float(vals[-1])
    pm = (df['price'] >= lo - 1e-9) & (df['price'] < hi - 1e-9)
    if dim == 'mtype2_x_side_x_band':
        return pm & (df['mtype2'] == vals[0]) & (df['side'].astype(str) == vals[1])
    if dim == 'lead_bucket_x_band':
        lh = df['lead_h']
        lbl = vals[0]
        if lbl == '<=1h':
            m = lh <= 1
        elif lbl == '1-2h':
            m = (lh > 1) & (lh <= 2)
        elif lbl == '2-4h':
            m = (lh > 2) & (lh <= 4)
        else:
            m = lh > 4
        return pm & m
    if dim == 'n_tickets_x_band':
        lbl = vals[0]
        m = (df['n_tickets'] == 1) if lbl == '==1' else (df['n_tickets'] >= 2)
        return pm & m
    if dim == 'cgap_x_band':
        lbl = vals[0]
        if lbl == 'cgap>=0.02':
            m = df['cgap'] >= 0.02
        elif lbl == 'cgap<=-0.02':
            m = df['cgap'] <= -0.02
        else:
            m = df['cgap'].abs() <= 0.01
        return pm & m
    if dim == 'live_x_band':
        lbl = vals[0]
        if lbl == 'live&side=yes':
            m = df['is_live'] & (df['side'].astype(str) == 'yes')
        elif lbl == 'live&notTotal':
            m = df['is_live'] & (df['mtype2'] != 'total')
        else:
            m = df['is_live']
        return pm & m
    if dim == 'mtype2_x_band':
        return pm & (df['mtype2'] == vals[0])
    return pd.Series(False, index=df.index)


for item in manifest['frozen_legs']:
    rec = dict(id=item['id'], family=item['family'], rule=item['rule'],
               disc_n=item['disc_n'], disc_games=item['disc_games'],
               disc_hit=item['disc_hit'], disc_price=item['disc_price'],
               disc_edge=item['disc_edge'], disc_p=item['disc_p'],
               disc_folds=item['disc_folds'], disc_q_bh=item['disc_q_bh'])
    mask = hold_leg_mask(band_h, item['spec'])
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

# ---------------- verdicts (fixed in manifest before holdout) ----------------
def verdict_ticket(rec):
    if rec['family'] == 'fs_ticket_r2':
        return 'INCONCLUSIVE'
    disc_edge = rec['disc_p0'] - rec['disc_price']
    hl_n = rec.get('hold_leg_n', 0)
    hl_edge = rec.get('hold_leg_edge', np.nan)
    if hl_n and hl_n >= 20 and pd.notna(hl_edge):
        if (disc_edge > 0 and hl_edge < 0) or (disc_edge < 0 and hl_edge > 0):
            return 'NOT CONFIRMED'
    if rec.get('hold_ticket_n', 0) >= 1 and disc_edge > 0 and rec.get('hold_ticket_p0', np.nan) == 0:
        return 'NOT CONFIRMED'
    folds = str(rec['disc_folds']).split('/')
    fold_stable = False
    if len(folds) == 2 and int(folds[1]) >= 2:
        fp, fv = int(folds[0]), int(folds[1])
        fold_stable = fp >= max(1, fv - 1)
    if (rec['disc_q_bh'] <= 0.10 and fold_stable and
            rec.get('hold_ticket_n', 0) >= 5 and
            rec.get('hold_ticket_p0', np.nan) >= rec['disc_p0'] - 0.05):
        return 'CONFIRMED'
    return 'INCONCLUSIVE'


def verdict_leg(rec):
    n = rec.get('hold_n', 0)
    he = rec.get('hold_edge', np.nan)
    de = rec['disc_edge']
    qualified = (rec['disc_q_bh'] <= 0.10)
    folds = str(rec['disc_folds']).split('/')
    fold_same = False
    if len(folds) == 2 and int(folds[1]) >= 2:
        fp, fv = int(folds[0]), int(folds[1])
        fold_same = (fp == fv) if de > 0 else (fp == 0)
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
tr.to_csv(f'{OUT}/holdout_tickets.csv', index=False)
lr.to_csv(f'{OUT}/holdout_legs.csv', index=False)
pd.DataFrame(cal).to_csv(f'{OUT}/holdout_leg_calibration.csv', index=False)

# ---------------- red-team holdout checks (R1 RLE-003, RTC-094) ----------------
rt_hold = {}
m_rle = ((band_h['mtype2'] == 'alt_spread') & (band_h['price'] >= 0.90) &
         (band_h['price'] < 0.92))
rt_hold['RLE003_holdout'] = leg_edge_stats(band_h[m_rle])
td094 = build_tickets(h_pre, 3, band=(0.90, 0.95), bottom=True)
rt_hold['RTC094_holdout_ticket'] = {
    'n': int(len(td094)), 'p0': float(td094['all_hit'].mean()) if len(td094) else np.nan,
    'payout_median': float(td094['payout'].median()) if len(td094) else np.nan,
    'records': td094.to_dict('records') if len(td094) else []}
pool094 = h_pre[(h_pre['price'] >= 0.90) & (h_pre['price'] < 0.95)]
rt_hold['RTC094_holdout_leg_pool'] = leg_edge_stats(pool094)

out = dict(
    created_utc=datetime.now(timezone.utc).isoformat(),
    manifest_sha256=h_actual,
    holdout_universe=dict(
        real_all_legs=int(len(h_all)), real_pregame_legs=int(len(h_pre)),
        real_dates=int(h_pre['slate_date'].nunique()),
        real_games=int(h_pre['game_key'].nunique()),
        real_band_80_95_legs=int(len(band_h)),
        u3_band_legs=int(len(u3h)), u3_dates=int(u3h['slate_date'].nunique()),
        u3_games=int(u3h['game_key'].nunique())),
    ticket_verdicts=tr['verdict'].value_counts().to_dict(),
    leg_verdicts=lr['verdict'].value_counts().to_dict(),
    tickets=ticket_results,
    legs=leg_results,
    holdout_calibration=cal,
    redteam_holdout=rt_hold,
)
json.dump(out, open(f'{OUT}/holdout_eval.json', 'w'), indent=1, default=str)

print('\nHoldout universe:', out['holdout_universe'])
print('Ticket verdicts:', out['ticket_verdicts'])
print('Leg verdicts:', out['leg_verdicts'])
print('\n--- Frozen RL2 leg rules scored on holdout ---')
if len(lr):
    print(lr[['id', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
              'disc_folds', 'disc_q_bh', 'hold_n', 'hold_games', 'hold_hit',
              'hold_price', 'hold_edge', 'hold_p', 'verdict']].round(4).to_string(index=False))
print('\n--- Frozen REAL ticket shapes (top 25 by disc p_cons) ---')
rt_ = tr[tr.family == 'real_ticket_r2'].sort_values('disc_p_cons')
if len(rt_):
    cols = ['id', 'spec', 'disc_n', 'disc_p0', 'disc_price', 'disc_payout_median',
            'disc_p_cons', 'hold_ticket_n', 'hold_ticket_p0', 'hold_leg_n',
            'hold_leg_hit', 'hold_leg_price', 'hold_leg_edge', 'verdict']
    print(rt_[cols].head(25).round(4).to_string(index=False))
print('\n--- Frozen U3 ticket shapes (top 25 by disc p_cons) ---')
ut_ = tr[tr.family == 'u3_ticket_r2'].sort_values('disc_p_cons')
if len(ut_):
    cols = ['id', 'spec', 'disc_n', 'disc_p0', 'disc_price', 'disc_payout_median',
            'disc_p_cons', 'hold_ticket_n', 'hold_ticket_p0', 'hold_leg_n',
            'hold_leg_hit', 'hold_leg_price', 'hold_leg_edge', 'verdict']
    print(ut_[cols].head(25).round(4).to_string(index=False))
print('\n--- Frozen KALSHI ticket shapes (U3 holdout proxy) ---')
kt_ = tr[tr.family == 'kal_ticket_r2'].sort_values('disc_p_cons')
if len(kt_):
    print(kt_[['id', 'spec', 'disc_n', 'disc_p0', 'disc_price', 'disc_payout_median',
               'disc_p_cons', 'hold_leg_n', 'hold_leg_hit', 'hold_leg_price',
               'hold_leg_edge', 'verdict', 'proxy_note']].head(25).round(4).to_string(index=False))
print('\n--- Holdout fine-band calibration (NCAAB pregame 80-95) ---')
print(pd.DataFrame(cal).round(4).to_string(index=False))
print('\n--- Red-team holdout checks ---')
print(json.dumps(rt_hold, indent=1, default=str))
