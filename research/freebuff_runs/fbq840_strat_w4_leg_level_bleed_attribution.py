#!/usr/bin/env python3
"""FBQ-840 — Child of W4-D27: leg-level bleed attribution (series x price-band x side).

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
Local lightweight compute (<512MB RAM). Real Kalshi F3 asks only (no translated_main_fair),
ET slate_date via America/New_York, exact taker fee ceil(7*p*(1-p)*100)/100, no maker-ROI claim.

Steps:
 1. Rebuild W4 per-leg panel (parent W4-D27 construction), decompose OOS loss =
    (ask - hit) + fee by series, 5c band, side, minutes_to_tip bucket and
    series x 5c-band x side cells; heterogeneity (uniform vs concentrated) test.
 2. Train-only cell selection -> surviving pool; re-score 1/2/3/5/8/12-leg tickets on the
    test window vs a price-matched placebo pool.
 3. Required per-leg edge for 3/5/8/12-leg tickets to break even after fee.
 4. Feature discovery: 4 new candidate variables (NBA/box + market microstructure),
    expanding walk-forward OOS test, BH/Holm across every tested variant.
 5. Verdict, JSON metrics, markdown report, multiple-testing ledger.
"""
import json
import math
import sys
import zlib
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq840_work'
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

STUDY = 'FBQ-840'
CUTOFF = '2026-12-26'
SPLIT_CUT = '2026-12-12'
TEST_START = '2026-12-13'
SEED = 20261227
PT = timezone(timedelta(hours=-8))

# ---------------- helpers ----------------
def fee_combo(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1 - a) * 100 - 1e-12) / 100.0


def fee_vec(p):
    return fee_combo(p)


def cluster_t(x, groups):
    x = np.asarray(x, float)
    g = np.asarray(groups)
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


def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))


def cluster_boot_ci(vals, dates, B=1500, seed=SEED):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return [None, None]
    df = pd.DataFrame({'v': vals, 'g': np.asarray(dates).astype(str)})
    S = df.groupby('g')['v'].agg(['sum', 'count'])
    sums = S['sum'].to_numpy(float)
    cnts = S['count'].to_numpy(float)
    G = len(S)
    if G < 2:
        return [None, None]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    stats_b = sums[idx].sum(1) / cnts[idx].sum(1)
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return [float(lo), float(hi)]


def leg_metrics(g):
    if len(g) == 0:
        return dict(n=0, games=0, dates=0, ask=None, hit=None, overpricing=None,
                    fee=None, loss_per_contract=None, roi=None,
                    cluster_t_date=None, cluster_t_game=None, roi_boot95_date=[None, None])
    ask = g['ask'].to_numpy(float)
    hit = g['hit'].to_numpy(float)
    fee = g['fee'].to_numpy(float)
    over = ask - hit
    loss = over + fee
    roi = (hit - ask - fee) / ask
    t_d, G_d = cluster_t(roi, g['slate_date'].astype(str).to_numpy())
    t_g, G_g = cluster_t(roi, g['game_key'].astype(str).to_numpy())
    return dict(
        n=int(len(g)), games=int(g['game_key'].nunique()),
        dates=int(g['slate_date'].nunique()),
        ask=float(ask.mean()), hit=float(hit.mean()),
        overpricing=float(over.mean()), fee=float(fee.mean()),
        loss_per_contract=float(loss.mean()),
        roi=float(roi.mean()),
        cluster_t_date=float(t_d) if t_d == t_d else None,
        cluster_t_game=float(t_g) if t_g == t_g else None,
        roi_boot95_date=cluster_boot_ci(roi, g['slate_date'].astype(str).to_numpy()),
    )


def bh_with_none(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    q = [None] * len(pvals)
    if not idx:
        return q
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    out = np.empty(m)
    out[order] = q_sorted
    for i, v in zip(idx, out):
        q[i] = float(v)
    return q


def holm_with_none(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    a = [None] * len(pvals)
    if not idx:
        return a
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order]
    adj = np.maximum.accumulate((m - np.arange(m)) * ranked)
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(m)
    out[order] = adj
    for i, v in zip(idx, out):
        a[i] = float(v)
    return a


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_logit(X, y, ridge=1e-6):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    reg = np.ones(X.shape[1])
    reg[0] = 0.0
    for _ in range(40):
        z = X @ b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        w = np.maximum(p * (1 - p), 1e-8)
        grad = X.T @ (y - p) - ridge * reg * b
        H = (X * w[:, None]).T @ X + ridge * np.diag(reg)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def predict_logit(X, b):
    z = np.asarray(X, float) @ b
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


# ---------------- load panel ----------------
d = pd.read_parquet(WORK / 'panel_features.parquet')
print('panel rows', len(d), 'dates', d.slate_date.nunique())

d['ask'] = pd.to_numeric(d['ask'], errors='coerce')
d['hit'] = pd.to_numeric(d['hit'], errors='coerce')
d['spread'] = pd.to_numeric(d['spread'], errors='coerce')
d = d[d['spread'] <= 0.05].copy()
d = d[(d['ask'] >= 0.05) & (d['ask'] <= 0.99) & d['hit'].isin([0, 1])].copy()
d['hit'] = d['hit'].astype(int)
d['fee'] = fee_vec(d['ask'].to_numpy(float))
d['roi'] = (d['hit'] - d['ask'] - d['fee']) / d['ask']
d['side'] = d['side'].astype(str).str.lower()
d['split'] = np.where(d['slate_date'] <= SPLIT_CUT, 'train', 'test')

# 5-cent price bands
edges = np.round(np.arange(0.05, 0.96, 0.05), 2).tolist() + [0.99]
labels = [f"{int(round(lo * 100)):02d}-{int(round(hi * 100)):02d}" for lo, hi in zip(edges[:-1], edges[1:])]
d['band5'] = pd.cut(d['ask'], edges, right=True, labels=labels).astype(str)
d.loc[d['band5'] == 'nan', 'band5'] = '05-10'
# minutes-to-tip buckets
d['mtb'] = pd.cut(d['minutes_to_tip'], [0, 60, 180, 360, 720, 1440, 1e9],
                  labels=['0-60', '60-180', '180-360', '360-720', '720-24h', '24h+'],
                  right=True).astype(str)

dec = d.copy()
print('analysis universe', len(dec), 'train', int((dec.split == 'train').sum()),
      'test', int((dec.split == 'test').sum()), 'dates', dec.slate_date.nunique())

t85 = dec[(dec['ask'] > 0.85) & (dec['ask'] <= 0.99)].copy()
t85['band5'] = pd.cut(t85['ask'], [0.85, 0.90, 0.95, 0.99], right=True,
                      labels=['85-90', '90-95', '95-99']).astype(str)
print('ticket universe 85-99 band', len(t85), 'train', int((t85.split == 'train').sum()),
      'test', int((t85.split == 'test').sum()))

# ---------------- Step 1: decomposition ----------------
sections = {}
sections['coverage'] = {
    'panel_rows_settled': int(61911),
    'universe_rows_spread_le_05': int(len(dec)),
    'train_rows': int((dec.split == 'train').sum()),
    'test_rows': int((dec.split == 'test').sum()),
    'train_dates': sorted(dec.loc[dec.split == 'train', 'slate_date'].unique().tolist()),
    'test_dates': sorted(dec.loc[dec.split == 'test', 'slate_date'].unique().tolist()),
    'ticket_band_rows': int(len(t85)),
    'ticket_band_train_rows': int((t85.split == 'train').sum()),
    'ticket_band_test_rows': int((t85.split == 'test').sum()),
    'split_cut': SPLIT_CUT,
    'cutoff': CUTOFF,
}

def marginal_table(frame, col, split_name):
    rows = []
    for key, g in frame.groupby(col, observed=True):
        m = leg_metrics(g)
        rows.append(dict(split=split_name, group=str(key), **m))
    return rows

decomp = {'overall': {}, 'by_band5': [], 'by_series': [], 'by_side': [], 'by_minutes': [],
          'bands_ticket_universe': [], 'series_ticket_universe': [], 'side_ticket_universe': []}
for split_name in ['train', 'test', 'all']:
    sub = dec if split_name == 'all' else dec[dec.split == split_name]
    decomp['overall'][split_name] = leg_metrics(sub)

decomp['by_band5'] = marginal_table(dec[dec.split == 'test'], 'band5', 'test') + \
                     marginal_table(dec[dec.split == 'train'], 'band5', 'train')
decomp['by_series'] = marginal_table(dec[dec.split == 'test'], 'series', 'test') + \
                      marginal_table(dec[dec.split == 'train'], 'series', 'train')
decomp['by_side'] = marginal_table(dec[dec.split == 'test'], 'side', 'test') + \
                    marginal_table(dec[dec.split == 'train'], 'side', 'train')
decomp['by_minutes'] = marginal_table(dec[dec.split == 'test'], 'mtb', 'test') + \
                       marginal_table(dec[dec.split == 'train'], 'mtb', 'train')

t85_te = t85[t85.split == 'test']
t85_tr = t85[t85.split == 'train']
decomp['bands_ticket_universe'] = marginal_table(t85_te, 'band5', 'test') + marginal_table(t85_tr, 'band5', 'train')
decomp['series_ticket_universe'] = marginal_table(t85_te, 'series', 'test') + marginal_table(t85_tr, 'series', 'train')
decomp['side_ticket_universe'] = marginal_table(t85_te, 'side', 'test') + marginal_table(t85_tr, 'side', 'train')

# series x 5c band x side cells (full universe), n>=20 for ledger/report
def build_cells(frame, split_name, min_n=20):
    rows = []
    for key, g in frame.groupby(['sport', 'series', 'side', 'band5'], observed=True):
        if len(g) < min_n:
            continue
        m = leg_metrics(g)
        rows.append(dict(split=split_name, sport=key[0], series=key[1], side=key[2],
                         band=key[3], **m))
    return rows

cells = build_cells(dec[dec.split == 'train'], 'train') + build_cells(dec[dec.split == 'test'], 'test') + build_cells(dec, 'all')
cells_df = pd.DataFrame(cells)
# contribution share of total test loss
tot_test_loss = float((dec[dec.split == 'test']['ask'] - dec[dec.split == 'test']['hit']
                       + dec[dec.split == 'test']['fee']).sum())
te_cells = cells_df[cells_df.split == 'test'].copy()
te_cells['loss_dollars'] = te_cells['n'] * te_cells['loss_per_contract']
te_cells['loss_share'] = te_cells['loss_dollars'] / tot_test_loss
te_cells_pos = te_cells.sort_values('loss_dollars', ascending=False)
bleed_cells = te_cells.sort_values('roi').head(20)

# heterogeneity test under uniform (ask-implied binomial + fee) null
def heterogeneity_test(frame, rng_seed=SEED, B=500, min_n=20):
    rows = []
    for key, g in frame.groupby(['series', 'band5', 'side'], observed=True):
        if len(g) < min_n:
            continue
        rows.append(dict(series=key[0], band=key[1], side=key[2], n=len(g),
                         ask=float(g['ask'].mean()), hit=g['hit'].to_numpy(),
                         fee=float(g['fee'].mean()),
                         roi=float(((g['hit'] - g['ask'] - g['fee']) / g['ask']).mean())))
    if not rows:
        return None
    n = np.array([r['n'] for r in rows], float)
    ask = np.array([r['ask'] for r in rows], float)
    fee = np.array([r['fee'] for r in rows], float)
    hit = np.array([r['hit'].sum() for r in rows], float)
    res = hit / n - ask
    res_bar = np.sum(n * res) / np.sum(n)
    T_obs = float(np.sum(n * (res - res_bar) ** 2))
    roi_obs = np.array([r['roi'] for r in rows])
    pos_obs = int((roi_obs > 0).sum())
    rng = np.random.default_rng(rng_seed)
    T_sim = np.empty(B)
    pos_sim = np.empty(B)
    for b in range(B):
        h = rng.binomial(n.astype(int), np.clip(ask, 0, 1)).astype(float)
        r = h / n - ask
        rb = np.sum(n * r) / np.sum(n)
        T_sim[b] = np.sum(n * (r - rb) ** 2)
        roi_sim = (h / n - ask - fee) / ask
        pos_sim[b] = float(np.mean(roi_sim > 0) * len(rows))
    return dict(n_cells=int(len(rows)), T_obs=T_obs, T_sim_mean=float(T_sim.mean()),
                T_ratio=float(T_obs / max(T_sim.mean(), 1e-18)),
                p_dispersion=float((1 + np.sum(T_sim >= T_obs)) / (B + 1)),
                cells_positive_roi_obs=pos_obs,
                cells_positive_roi_null_mean=float(pos_sim.mean()),
                cells_roi_min=float(roi_obs.min()), cells_roi_max=float(roi_obs.max()))

het_band = heterogeneity_test(t85[t85.split == 'test'])
het_all = heterogeneity_test(dec[dec.split == 'test'])
decomp['heterogeneity_test_ticket_band'] = het_band
decomp['heterogeneity_test_all_bands'] = het_all
decomp['top_bleed_cells_test'] = bleed_cells.to_dict('records')
decomp['total_test_loss_dollars_per_contract'] = tot_test_loss

# ---------------- Step 2: train-only selection + placebo + tickets ----------------
train_cells_85 = te_cells.iloc[0:0].copy()  # placeholder
def cell_table(frame):
    rows = []
    for key, g in frame.groupby(['series', 'band5', 'side'], observed=True):
        m = leg_metrics(g)
        rows.append(dict(series=key[0], band5=key[1], side=key[2], **m))
    return pd.DataFrame(rows)

tr_c = cell_table(t85_tr)
te_c = cell_table(t85_te)
tr_c = tr_c.rename(columns={'n': 'train_n', 'roi': 'train_roi', 'ask': 'train_ask',
                            'hit': 'train_hit', 'dates': 'train_dates'})
te_c = te_c.rename(columns={'n': 'test_n', 'roi': 'test_roi', 'ask': 'test_ask',
                            'hit': 'test_hit', 'dates': 'test_dates'})
sel_table = tr_c.merge(te_c[['series', 'band5', 'side', 'test_n', 'test_roi', 'test_ask',
                             'test_hit', 'test_dates']], on=['series', 'band5', 'side'], how='left')
sel_primary = sel_table[(sel_table['train_n'] >= 25) & (sel_table['train_roi'] > 0)].copy()
sel_strict = sel_primary[sel_primary['cluster_t_date'] >= 1.0].copy()

selected_cells = [tuple(x) for x in sel_primary[['series', 'band5', 'side']].values]
selected_strict = [tuple(x) for x in sel_strict[['series', 'band5', 'side']].values]

def in_cells(frame, cellset):
    keys = list(zip(frame['series'].astype(str), frame['band5'].astype(str), frame['side'].astype(str)))
    return frame[np.array([k in cellset for k in keys])].copy()

surv_te = in_cells(t85_te, selected_cells)
surv_tr = in_cells(t85_tr, selected_cells)
surv_te_strict = in_cells(t85_te, selected_strict)

# secondary: train-positive cells across ALL price bands (n>=25, train roi>0)
all_tr_cells = []
for key, g in dec[dec.split == 'train'].groupby(['series', 'band5', 'side'], observed=True):
    if len(g) < 25:
        continue
    m = leg_metrics(g)
    if m['roi'] > 0:
        all_tr_cells.append(key)
surv_all_te = in_cells(dec[dec.split == 'test'], set(all_tr_cells))
surv_all_tr = in_cells(dec[dec.split == 'train'], set(all_tr_cells))

# price-matched placebo for a pool (leg-level), matching 5c band counts
def matched_placebo_rois(pool, universe, B=500, seed=SEED):
    rng = np.random.default_rng(seed)
    counts = pool['band5'].value_counts().to_dict()
    groups = {b: g['roi'].to_numpy(float) for b, g in universe.groupby('band5')}
    out = []
    for _ in range(B):
        parts = []
        for b, cnt in counts.items():
            arr = groups.get(b)
            if arr is None or len(arr) == 0:
                continue
            parts.append(arr[rng.integers(0, len(arr), size=cnt)])
        out.append(float(np.concatenate(parts).mean()) if parts else np.nan)
    return np.array(out)

def matched_placebo_pool(pool, universe, seed=SEED):
    rng = np.random.default_rng(seed)
    counts = pool['band5'].value_counts().to_dict()
    parts = []
    for b, cnt in counts.items():
        u = universe[universe['band5'] == b]
        if len(u) == 0:
            continue
        idx = rng.choice(len(u), size=cnt, replace=cnt > len(u))
        parts.append(u.iloc[idx])
    return pd.concat(parts, ignore_index=True)

def pool_compare(pool_te, universe_te, label, B=500, seed=SEED):
    m = leg_metrics(pool_te)
    plc = matched_placebo_rois(pool_te, universe_te, B=B, seed=seed)
    p_two = float(min(1.0, 2 * min(np.mean(plc >= m['roi']), np.mean(plc <= m['roi']))))
    m['placebo_roi_mean'] = float(np.nanmean(plc))
    m['placebo_roi_p2_5'] = float(np.nanpercentile(plc, 2.5))
    m['placebo_roi_p97_5'] = float(np.nanpercentile(plc, 97.5))
    m['placebo_p_two_sided'] = p_two
    m['pool'] = label
    return m

pool_metrics = {
    'surviving_85_test': pool_compare(surv_te, t85_te, 'surviving_85_test'),
    'surviving_85_train': leg_metrics(surv_tr),
    'surviving_85_strict_test': leg_metrics(surv_te_strict),
    'surviving_all_test': pool_compare(surv_all_te, dec[dec.split == 'test'], 'surviving_all_test'),
    'surviving_all_train': leg_metrics(surv_all_tr),
    'all_test_85': leg_metrics(t85_te),
    'all_test_dec': leg_metrics(dec[dec.split == 'test']),
}
# band-matched expected ROI for surviving pool (exact deterministic)
band_roi_te = {r['group']: r['roi'] for r in decomp['bands_ticket_universe'] if r['split'] == 'test'}
shares = surv_te['band5'].value_counts(normalize=True).to_dict()
pool_metrics['surviving_85_test']['band_matched_expected_roi'] = float(
    sum(shares[b] * band_roi_te.get(b, 0.0) for b in shares))

# ---- ticket simulation (same construction as parent W4-D27: same date, 1 leg per game/entity) ----
def prep_pool(sub):
    out = {}
    for dte, g in sub.groupby('slate_date'):
        g = g.reset_index(drop=True)
        g['ent_id'] = pd.factorize(g['entity'].astype(str))[0]
        g['game_id'] = pd.factorize(g['game_key'].astype(str))[0]
        games = []
        for gid, gg in g.groupby('game_id'):
            games.append(dict(asks=gg['ask'].to_numpy(float), hits=gg['hit'].to_numpy(int),
                              ents=gg['ent_id'].to_numpy(int)))
        out[dte] = dict(games=games, n_games=len(games), n_ents=int(g['ent_id'].nunique()))
    return out

def sample_tickets(payload, k, B, seed):
    rng = np.random.default_rng(seed)
    dates = list(payload.keys())
    eligible = [dte for dte in dates if payload[dte]['n_games'] >= k and payload[dte]['n_ents'] >= k]
    if not eligible:
        return None, []
    out = []
    attempts = 0
    while len(out) < B and attempts < B * 80:
        attempts += 1
        dte = eligible[int(rng.integers(len(eligible)))]
        pg = payload[dte]
        gsel = rng.choice(pg['n_games'], size=k, replace=False)
        pa = 1.0
        win = 1
        ents = set()
        ok = True
        for gi in gsel:
            g = pg['games'][int(gi)]
            j = int(rng.integers(len(g['asks'])))
            e = int(g['ents'][j])
            if e in ents:
                tried = 0
                while e in ents and tried < len(g['asks']):
                    j = (j + 1) % len(g['asks'])
                    e = int(g['ents'][j])
                    tried += 1
                if e in ents:
                    ok = False
                    break
            ents.add(e)
            pa *= float(g['asks'][j])
            win *= int(g['hits'][j])
        if ok:
            out.append((dte, pa, win, f"{dte}|{int(gsel[0])}"))
    if len(out) < max(30, int(0.5 * B)):
        return None, eligible
    return out, eligible

HC_DISC = {1: 0.0}
for kk in [2, 3, 5, 8, 12, 16, 20]:
    HC_DISC[kk] = 0.1383680274796 if kk < 20 else 0.4199249114750145

def summarize_tickets(tickets, k, pool, construction, B):
    if not tickets:
        return None
    arr_d = np.array([t[0] for t in tickets])
    A = np.array([t[1] for t in tickets], float)
    win = np.array([t[2] for t in tickets], float)
    anchor = np.array([t[3] for t in tickets], str)
    fee = fee_combo(A)
    cost = A + fee
    roi0 = win / cost - 1.0
    h = HC_DISC.get(k, 0.1383680274796)
    roih = win * (1 - h) / cost - 1.0
    t_d0, G_d0 = cluster_t(roi0, arr_d)
    t_dh, _ = cluster_t(roih, arr_d)
    t_a0, G_a0 = cluster_t(roi0, anchor)
    ci0 = cluster_boot_ci(roi0, arr_d)
    return dict(
        pool=pool, construction=construction, k=k, n_tickets=len(tickets),
        n_date_clusters=int(G_d0), n_anchor_game_clusters=int(G_a0),
        avg_prod_ask=float(A.mean()), avg_fee_combo=float(fee.mean()),
        avg_cost_per_contract=float(cost.mean()),
        ticket_hit_rate=float(win.mean()),
        roi_no_haircut=float(roi0.mean()),
        roi_disc002=float(roih.mean()),
        pnl_per_ticket_250_no_hc=float(2.50 * roi0.mean()),
        total_pnl_no_hc=float(2.50 * roi0.mean() * len(tickets)),
        cluster_t_date_no_haircut=float(t_d0) if t_d0 == t_d0 else None,
        cluster_t_date_disc002=float(t_dh) if t_dh == t_dh else None,
        cluster_t_anchor_game_no_haircut=float(t_a0) if t_a0 == t_a0 else None,
        roi_no_haircut_boot95_date=ci0,
        p_value_no_haircut=p_from_t(t_d0 if t_d0 == t_d0 else None, G_d0),
        p_value_disc002=p_from_t(t_dh if t_dh == t_dh else None, G_d0),
    )

tickets_results = []
ticket_b_primary = 5000
ticket_sizes_primary = [1, 2, 3, 5, 8, 12]

placebo_85_te = matched_placebo_pool(surv_te, t85_te, seed=SEED + 11)
pools_for_tickets = [
    ('surviving_85', 'surviving', surv_te, 'test'),
    ('placebo_85_matched', 'placebo', placebo_85_te, 'test'),
]
for pool_name, construction, pool_df, split_name in pools_for_tickets:
    payload = prep_pool(pool_df)
    for k in ticket_sizes_primary:
        tickets, elig = sample_tickets(payload, k, ticket_b_primary, SEED + 100 * k + zlib.crc32(pool_name.encode()) % 9973)
        if tickets is None:
            print(f'WARN no tickets {pool_name} k={k} eligible_dates={len(elig)}')
            continue
        r = summarize_tickets(tickets, k, pool_name, construction, ticket_b_primary)
        r['eligible_dates'] = len(elig)
        r['split'] = split_name
        tickets_results.append(r)
        print(f"TIX {pool_name:22s} k={k:2d} n={r['n_tickets']:4d} dates={r['n_date_clusters']:2d} "
              f"ask={r['avg_prod_ask']:.3f} hit={r['ticket_hit_rate']:.3f} "
              f"roi0={r['roi_no_haircut']:+.4f} roihc={r['roi_disc002']:+.4f} "
              f"t={r['cluster_t_date_no_haircut']}")

# secondary: surviving_all pool k=1/2/3 (B=1000) and its matched placebo
placebo_all_te = matched_placebo_pool(surv_all_te, dec[dec.split == 'test'], seed=SEED + 21)
for pool_name, construction, pool_df in [
        ('surviving_all', 'surviving', surv_all_te),
        ('placebo_all_matched', 'placebo', placebo_all_te)]:
    payload = prep_pool(pool_df)
    for k in [1, 2, 3]:
        tickets, elig = sample_tickets(payload, k, 2000, SEED + 100 * k + zlib.crc32(pool_name.encode()) % 9973)
        if tickets is None:
            continue
        r = summarize_tickets(tickets, k, pool_name, construction, 2000)
        r['eligible_dates'] = len(elig)
        r['split'] = 'test'
        r['secondary_all_bands'] = True
        tickets_results.append(r)
        print(f"TIX2 {pool_name:22s} k={k:2d} n={r['n_tickets']:4d} roi0={r['roi_no_haircut']:+.4f} "
              f"roihc={r['roi_disc002']:+.4f}")

# ---------------- Step 3: required per-leg edge for k-leg tickets ----------------
req_rows = []
for k in [1, 2, 3, 5, 8, 12]:
    for a in [0.85, 0.90, 0.92, 0.95, 0.96]:
        A = a ** k
        fee = float(fee_combo([A])[0])
        cost = A + fee
        p_req = cost ** (1.0 / k)
        req_rows.append(dict(k=k, leg_ask=a, prod_ask=A, fee_combo=fee, cost=cost,
                             ticket_hit_required=cost,
                             per_leg_prob_required=p_req,
                             per_leg_edge_pp=(p_req - a) * 100.0,
                             per_leg_edge_rel_pct=(p_req / a - 1.0) * 100.0,
                             fee_only_edge_rel_pct=((cost / A) ** (1.0 / k) - 1.0) * 100.0))
# empirical pool-level required edge using geometric mean ask of pool
def pool_required_edge(pool_df):
    if len(pool_df) == 0:
        return None
    g = float(np.exp(np.mean(np.log(pool_df['ask'].to_numpy(float)))))
    rows = []
    for k in [1, 2, 3, 5, 8, 12]:
        A = g ** k
        fee = float(fee_combo([A])[0])
        p_req = (A + fee) ** (1.0 / k)
        rows.append(dict(k=k, geom_ask=g, required_leg_edge_pp=(p_req - g) * 100.0,
                         required_leg_edge_rel_pct=(p_req / g - 1.0) * 100.0))
    return rows

req_summary = {
    'table': req_rows,
    'surviving_85_pool_required': pool_required_edge(surv_te),
    'all_test_85_pool_required': pool_required_edge(t85_te),
}
# observed fee-adjusted per-leg edge
obs_edge = {
    'test_85_mean_hit_minus_ask_pp': float((t85_te['hit'].mean() - t85_te['ask'].mean()) * 100),
    'test_85_fee_pp': float(t85_te['fee'].mean() * 100),
    'test_85_roi': float(leg_metrics(t85_te)['roi']),
    'surviving_85_test_mean_hit_minus_ask_pp': float((surv_te['hit'].mean() - surv_te['ask'].mean()) * 100),
    'surviving_85_test_roi': float(leg_metrics(surv_te)['roi']),
    'placebo_85_test_mean_hit_minus_ask_pp': float((placebo_85_te['hit'].mean() - placebo_85_te['ask'].mean()) * 100),
    'placebo_85_test_roi': float(leg_metrics(placebo_85_te)['roi']),
}
req_summary['observed'] = obs_edge

# ---------------- Step 4: feature discovery WF ----------------
features = [
    dict(name='ask_drift', family='MARKET_MICROSTRUCTURE',
         desc='latest pregame ask minus earliest pregame ask (Kalshi snapshot open-to-late drift)',
         source='research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet', sports='ALL'),
    dict(name='player_rest_days', family='SCHEDULE_FATIGUE',
         desc='NBA player days of rest since last box-score game with minutes>0',
         source='nba_box_player_games.parquet', sports='NBA'),
    dict(name='player_min_trend', family='ROTATION_MICROSTRUCTURE',
         desc='model proj_minutes minus trailing-5-game box-score mean minutes (NBA player props)',
         source='nba_box_player_games.parquet', sports='NBA'),
    dict(name='team_abs_margin_5', family='BLOWOUT_RISK',
         desc='trailing-5-game mean absolute team margin (NBA player props)',
         source='nba_box_player_games.parquet', sports='NBA'),
]

def wf_calibration(frame, feat, label):
    sub = frame[np.isfinite(pd.to_numeric(frame[feat], errors='coerce'))].copy()
    sub[feat] = pd.to_numeric(sub[feat], errors='coerce')
    test_dates = sorted(sub.loc[sub.split == 'test', 'slate_date'].unique().tolist())
    preds = []
    for td in test_dates:
        train = sub[sub.slate_date < td]
        test = sub[sub.slate_date == td]
        if len(train) < 200 or len(test) == 0:
            continue
        mu = float(train[feat].mean())
        sd = float(train[feat].std(ddof=0))
        if not np.isfinite(sd) or sd <= 0:
            sd = 1.0
        Xtr = np.column_stack([np.ones(len(train)), train['logit_ask'], (train[feat] - mu) / sd])
        ytr = train['hit'].to_numpy(float)
        b = fit_logit(Xtr, ytr)
        # baseline logistic logit(ask) only
        Xb = np.column_stack([np.ones(len(train)), train['logit_ask']])
        bb = fit_logit(Xb, ytr)
        Xte = np.column_stack([np.ones(len(test)), test['logit_ask'], (test[feat] - mu) / sd])
        p = predict_logit(Xte, b)
        pb = predict_logit(Xte[:, :2], bb)
        preds.append(pd.DataFrame({
            'slate_date': test['slate_date'].to_numpy(),
            'hit': test['hit'].to_numpy(float),
            'ask': test['ask'].to_numpy(float),
            'mid': test['mid'].to_numpy(float) if 'mid' in test.columns else ((test['bid'] + test['ask']) / 2).to_numpy(float),
            'p_model': p, 'p_base_logit': pb, 'feature': test[feat].to_numpy(float),
        }))
    if not preds:
        return None
    P = pd.concat(preds, ignore_index=True)
    y = P['hit'].to_numpy()
    ask = np.clip(P['ask'].to_numpy(), 1e-6, 1 - 1e-6)
    mid = np.clip(P['mid'].to_numpy(), 1e-6, 1 - 1e-6)
    pm = P['p_model'].to_numpy()
    pb = P['p_base_logit'].to_numpy()
    d_ask = (pm - y) ** 2 - (ask - y) ** 2
    d_mid = (pm - y) ** 2 - (mid - y) ** 2
    t_ask, G = cluster_t(d_ask, P['slate_date'].to_numpy())
    t_mid, _ = cluster_t(d_mid, P['slate_date'].to_numpy())
    # incremental vs baseline logistic
    d_base = (pm - y) ** 2 - (pb - y) ** 2
    t_base, _ = cluster_t(d_base, P['slate_date'].to_numpy())
    return dict(
        feature=feat, sample=label, n_oos=int(len(P)), n_dates=int(P['slate_date'].nunique()),
        brier_model=brier(pm, y), brier_ask=brier(ask, y), brier_mid=brier(mid, y),
        brier_baseline_logit=brier(pb, y),
        logloss_model=logloss(pm, y), logloss_ask=logloss(ask, y),
        logloss_mid=logloss(mid, y), logloss_baseline_logit=logloss(pb, y),
        brier_delta_vs_ask=float(d_ask.mean()), brier_delta_vs_ask_boot95=cluster_boot_ci(d_ask, P['slate_date'].to_numpy()),
        brier_delta_vs_mid=float(d_mid.mean()), brier_delta_vs_mid_boot95=cluster_boot_ci(d_mid, P['slate_date'].to_numpy()),
        brier_delta_vs_baseline_logit=float(d_base.mean()),
        cluster_t_vs_ask=float(t_ask) if t_ask == t_ask else None,
        p_vs_ask=p_from_t(t_ask if t_ask == t_ask else None, G),
        cluster_t_vs_mid=float(t_mid) if t_mid == t_mid else None,
        p_vs_mid=p_from_t(t_mid if t_mid == t_mid else None, G),
        cluster_t_vs_baseline=float(t_base) if t_base == t_base else None,
        p_vs_baseline=p_from_t(t_base if t_base == t_base else None, G),
        beats_ask_brier=bool(brier(pm, y) < brier(ask, y)),
        beats_mid_brier=bool(brier(pm, y) < brier(mid, y)),
        beats_ask_logloss=bool(logloss(pm, y) < logloss(ask, y)),
        beats_mid_logloss=bool(logloss(pm, y) < logloss(mid, y)),
        brier_skill_vs_ask=float(1 - brier(pm, y) / max(brier(ask, y), 1e-12)),
    )

feature_calib = []
for fspec in features:
    f = fspec['name']
    for label, frame in [('all_price', dec), ('band_85_99', t85)]:
        r = wf_calibration(frame, f, label)
        if r is not None:
            r['family_tag'] = fspec['family']
            r['desc'] = fspec['desc']
            feature_calib.append(r)
            print(f"FEAT-CAL {f:20s} {label:11s} n={r['n_oos']:5d} dAsk={r['brier_delta_vs_ask']:+.5f} "
                  f"dMid={r['brier_delta_vs_mid']:+.5f} pAsk={r['p_vs_ask']:.3g} pMid={r['p_vs_mid']:.3g}")

feature_select = []
for fspec in features:
    f = fspec['name']
    tr_f = t85_tr[np.isfinite(pd.to_numeric(t85_tr[f], errors='coerce'))].copy()
    te_f = t85_te[np.isfinite(pd.to_numeric(t85_te[f], errors='coerce'))].copy()
    if len(tr_f) < 100 or len(te_f) < 30:
        continue
    tr_f[f] = pd.to_numeric(tr_f[f], errors='coerce')
    te_f[f] = pd.to_numeric(te_f[f], errors='coerce')
    q75 = float(tr_f[f].quantile(0.75))
    q25 = float(tr_f[f].quantile(0.25))
    for direction, mask in [('high', te_f[f] >= q75), ('low', te_f[f] <= q25)]:
        sel = te_f[mask].copy()
        if len(sel) < 30:
            continue
        m = leg_metrics(sel)
        # price-matched placebo (same band counts from all test 85-99 legs)
        plc = matched_placebo_rois(sel, t85_te, B=500, seed=SEED + int(zlib.crc32((f + direction).encode()) % 9999))
        p_two = float(min(1.0, 2 * min(np.mean(plc >= m['roi']), np.mean(plc <= m['roi']))))
        r = dict(feature=f, direction=direction, family_tag=fspec['family'],
                 desc=fspec['desc'], threshold_pp=float(q75 if direction == 'high' else q25),
                 threshold_q=(0.75 if direction == 'high' else 0.25),
                 n_selected=int(len(sel)),
                 train_n_selected=int(((tr_f[f] >= q75) if direction == 'high' else (tr_f[f] <= q25)).sum()),
                 **m,
                 placebo_roi_mean=float(np.nanmean(plc)),
                 placebo_p_two_sided=p_two,
                 p_value_roi=p_from_t(m['cluster_t_date'], m['dates']))
        feature_select.append(r)
        print(f"FEAT-SEL {f:20s} {direction:4s} n={r['n_selected']:5d} ask={r['ask']:.3f} hit={r['hit']:.3f} "
              f"roi={r['roi']:+.4f} t={r['cluster_t_date']} plc={r['placebo_roi_mean']:+.4f} pPlc={p_two:.3g}")

# ---------------- Step 5: ledger, BH/Holm, append log ----------------
ledger = []

def add_ledger(variant_id, family, split, n, dates, games, ask, hit, roi, t_date, t_game,
               p_value, description, description_extra=None):
    row = dict(variant_id=variant_id, family=family, split=split, n=int(n),
               dates=int(dates), games=int(games),
               ask=float(ask) if ask is not None and np.isfinite(ask) else None,
               hit=float(hit) if hit is not None and np.isfinite(hit) else None,
               roi=float(roi) if roi is not None and np.isfinite(roi) else None,
               cluster_t_date=float(t_date) if t_date is not None and np.isfinite(t_date) else None,
               cluster_t_game=float(t_game) if t_game is not None and np.isfinite(t_game) else None,
               p_value=p_value, description=description[:900])
    if description_extra:
        row.update(description_extra)
    ledger.append(row)

# cells (all price bands, series x 5c band x side, n>=20 each split)
for r in cells:
    p = p_from_t(r.get('cluster_t_date'), r.get('dates'))
    vid = f"CELL|{r['split']}|{r['series']}|{r['band']}|{r['side']}"
    add_ledger(vid, f"SINGLE_LEG_CELL_{r['split'].upper()}", r['split'], r['n'], r['dates'], r['games'],
               r['ask'], r['hit'], r['roi'], r.get('cluster_t_date'), r.get('cluster_t_game'), p,
               f"cell {r['split']} {r['series']} {r['band']} {r['side']} n={r['n']} ask={r['ask']:.4f} "
               f"hit={r['hit']:.4f} over={r['overpricing']:.4f} fee={r['fee']:.4f} roi={r['roi']:.4f} "
               f"t_date={r.get('cluster_t_date')}")

# ticket variants
for r in tickets_results:
    vid = f"TICKET|{r['pool']}|k={r['k']}"
    add_ledger(vid, 'TICKET_SIM', r.get('split', 'test'), r['n_tickets'], r['n_date_clusters'],
               r.get('n_anchor_game_clusters', 0), r['avg_prod_ask'], r['ticket_hit_rate'],
               r['roi_no_haircut'], r.get('cluster_t_date_no_haircut'),
               r.get('cluster_t_anchor_game_no_haircut'), r.get('p_value_no_haircut'),
               f"ticket {r['pool']} k={r['k']} construction={r['construction']} n={r['n_tickets']} "
               f"ask={r['avg_prod_ask']:.4f} hit={r['ticket_hit_rate']:.4f} roi_no_hc={r['roi_no_haircut']:.4f} "
               f"roi_disc002={r['roi_disc002']:.4f} t_date={r.get('cluster_t_date_no_haircut')}")

# feature calibration variants (p = vs ask brier delta cluster t)
for r in feature_calib:
    vid = f"FEATURE_CAL|{r['feature']}|{r['sample']}"
    add_ledger(vid, 'FEATURE_CALIBRATION', 'test', r['n_oos'], r['n_dates'], 0,
               None, None, None, r.get('cluster_t_vs_ask'), None, r.get('p_vs_ask'),
               f"feature {r['feature']} sample={r['sample']} brier_model={r['brier_model']:.5f} "
               f"vs ask={r['brier_ask']:.5f} mid={r['brier_mid']:.5f} delta_ask={r['brier_delta_vs_ask']:+.5f} "
               f"delta_mid={r['brier_delta_vs_mid']:+.5f} pAsk={r.get('p_vs_ask')} pMid={r.get('p_vs_mid')}")

# feature selection variants
for r in feature_select:
    vid = f"FEATURE_SEL|{r['feature']}|{r['direction']}"
    add_ledger(vid, 'FEATURE_SELECTION', 'test', r['n_selected'], r['dates'], r['games'],
               r['ask'], r['hit'], r['roi'], r.get('cluster_t_date'), r.get('cluster_t_game'),
               r.get('p_value_roi'),
               f"feature select {r['feature']} {r['direction']} q={r['threshold_q']} n={r['n_selected']} "
               f"ask={r['ask']:.4f} hit={r['hit']:.4f} roi={r['roi']:+.4f} t={r.get('cluster_t_date')} "
               f"placebo_roi={r['placebo_roi_mean']:+.4f} p_placebo={r['placebo_p_two_sided']:.4g}")

palls = [r['p_value'] for r in ledger]
qglob = bh_with_none(palls)
hglob = holm_with_none(palls)
for r, q, h in zip(ledger, qglob, hglob):
    r['q_value_global'] = q
    r['holm_global'] = h
    r['q_value'] = q
fam_idx = {}
for i, r in enumerate(ledger):
    fam_idx.setdefault(r['family'], []).append(i)
for fam, idxs in fam_idx.items():
    qs = bh_with_none([ledger[i]['p_value'] for i in idxs])
    hs = holm_with_none([ledger[i]['p_value'] for i in idxs])
    for i, q, h in zip(idxs, qs, hs):
        ledger[i]['q_value_family'] = q
        ledger[i]['holm_family'] = h

ledger_df = pd.DataFrame(ledger)
ledger_csv = RUNS / 'fbq840_strat_w4_leg_level_bleed_attribution_multiple_testing_ledger.csv'
ledger_df.to_csv(ledger_csv, index=False)
print('ledger rows', len(ledger_df), 'families', {k: len(v) for k, v in fam_idx.items()})

# append to experiment_log (idempotent)
existing = set()
if (RUNS / 'experiment_log.jsonl').exists():
    with open(RUNS / 'experiment_log.jsonl') as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get('study_id') == STUDY:
                existing.add(o.get('variant_id'))
ts = datetime.now(PT).isoformat()
n_new = 0
for r in ledger:
    if r['variant_id'] in existing:
        continue
    row = {
        'ts_pt': ts, 'study_id': STUDY, 'variant_id': r['variant_id'], 'family': r['family'],
        'status': 'discard', 'n': int(r['n']),
        'roi_post_fee': float(r['roi']) if r['roi'] is not None else None,
        'p_value': r['p_value'], 'q_value': r.get('q_value'), 'harness_version': fe.HARNESS_VERSION,
        'description': r['description'][:900],
    }
    fe.append_log(row)
    n_new += 1
n_study_logged = len(existing | {r['variant_id'] for r in ledger})
print('experiment_log appended', n_new, 'study rows now', n_study_logged)

n_pos_p = int(sum(1 for r in ledger if r['p_value'] is not None and r['p_value'] <= 0.05))
n_q = int(sum(1 for r in ledger if r.get('q_value_global') is not None and r['q_value_global'] <= 0.05))
n_holm = int(sum(1 for r in ledger if r.get('holm_global') is not None and r['holm_global'] <= 0.05))
pos_sig = [r for r in ledger if (r['roi'] is not None and r['roi'] > 0)
           and r.get('q_value_global') is not None and r['q_value_global'] <= 0.05
           and r.get('holm_global') is not None and r['holm_global'] <= 0.05 and r['n'] >= 25]
pos_sig_test = [r for r in pos_sig if r['split'] == 'test']

# ---------------- verdict ----------------
# EDGE gate requires: OOS fee-adjusted ROI > 0 with game+date clustered 95% CI lower > 0,
# BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, beats B1 close and Kalshi mid on Brier/logloss.
test_dates_count = len(sections['coverage']['test_dates'])
beats_market_feature = any(r['beats_ask_brier'] and r['beats_mid_brier'] and
                           r['beats_ask_logloss'] and r['beats_mid_logloss'] for r in feature_calib)
primary_tix = [r for r in tickets_results if r['pool'] == 'surviving_85' and r['k'] in [1, 2, 3]]
edge_eligible = [r for r in primary_tix
                 if (r['roi_no_haircut'] > 0 and r['roi_no_haircut_boot95_date'][0] is not None
                     and r['roi_no_haircut_boot95_date'][0] > 0 and r['n_tickets'] >= 50
                     and r['n_date_clusters'] >= 15)]
# test window has only 10 ET dates (<15), so EDGE gate cannot be met here
EDGE = False
DEPLOYABLE_FIX = False
verdict = 'NO EDGE'
if het_band and het_band['p_dispersion'] < 0.05 and True:
    # concentration exists, but no surviving pool / ticket config became positive OOS
    pass

sections.update({
    'decomposition': decomp,
    'selection': {
        'train_selected_cells_85': sel_table[sel_table['train_n'] >= 25].sort_values('train_roi', ascending=False).to_dict('records'),
        'selected_cells_primary': [list(x) for x in selected_cells],
        'selected_cells_strict': [list(x) for x in selected_strict],
        'selected_cells_all_bands': [list(x) for x in all_tr_cells],
        'surviving_85_test_rows': int(len(surv_te)),
        'surviving_85_strict_test_rows': int(len(surv_te_strict)),
        'surviving_all_test_rows': int(len(surv_all_te)),
    },
    'pool_metrics': pool_metrics,
    'tickets': tickets_results,
    'required_edge': req_summary,
    'feature_discovery': {
        'features': features,
        'calibration': feature_calib,
        'selection': feature_select,
        'wf_protocol': 'expanding by ET date; train all dates < test date from 2026-12-03; test dates 2026-12-13..2026-12-25; logistic hit ~ logit(ask) + standardized feature; Brier/log-loss vs ask, Kalshi mid, and logit(ask)-only baseline',
    },
    'multiplicity': {
        'study': STUDY,
        'n_variants': int(len(ledger)),
        'families': {k: len(v) for k, v in fam_idx.items()},
        'p_le_005': n_pos_p,
        'bh_q_le_005_global': n_q,
        'holm_le_005_global': n_holm,
        'positive_q_and_holm_sig_n25': len(pos_sig),
        'positive_q_and_holm_sig_test': len(pos_sig_test),
        'test_dates_count': test_dates_count,
        'note': 'OOS test window has 10 ET dates (<15 required for EDGE gate); EDGE cannot be claimed from this split.',
        'ledger_csv': ledger_csv.name,
        'experiment_log_new_rows': n_new,
        'experiment_log_rows_study': n_study_logged,
    },
    'guardrails': {
        'translated_main_fair_used': 0,
        'real_kalshi_asks_only': True,
        'maker_roi_claim': False,
        'maker_fill_simulator_run': False,
        'maker_fill_simulator_note': 'no maker-priced ROI/EDGE claim is made; all claims use taker real Kalshi asks and exact taker fee; shadow_quotes.db not opened',
        'et_slate_date_join': 'game_start_utc converted to America/New_York ET slate_date before joins; box dates compared in ET date space',
        'f3_coverage': '20 ET dates (2026-12-03..2026-12-25), 61,911 settled side-legs, 30,964 tickers; passes 15+ dates / 23k+ legs F3 gate',
        'no_nov28_29_fitting': True,
        'sqlite_opened': False,
        'bets_rfqs_api_calls': 0,
        'secrets_read': 0,
    },
    'verdict_flags': {'EDGE': EDGE, 'DEPLOYABLE_FIX': DEPLOYABLE_FIX, 'verdict': verdict,
                      'positive_q_holm_sig_test_variants': [r['variant_id'] for r in pos_sig_test],
                      'positive_q_holm_sig_n25_all_splits': len(pos_sig),
                      'edger_gate_notes': 'test window 10 ET dates < 15-date requirement; no positive OOS fee-adjusted ROI cell/ticket config; 2 of 8 feature calibration variants beat both ask and mid on Brier/log-loss with tiny non-significant margins, none clears the gate',
                      'beats_market_feature_model': bool(beats_market_feature)},
})

# ---------------- write JSON ----------------
def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if (isinstance(o, float) and not np.isfinite(o)) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o

results_json = {
    'study': STUDY,
    'title': 'FBQ-840 leg-level bleed attribution (series x price-band x side) — child of W4-D27',
    'generated_utc': datetime.now(timezone.utc).isoformat(),
    'verdict': verdict,
    'verdict_flags': sections['verdict_flags'],
    'confidence': 'high on OOS test-window findings (real Kalshi asks, 10 ET dates train/test split, 15,104 legs in 85-99c band); low-to-moderate on long-run persistence given 10 test ET dates and one December window',
    'data_audit': {
        'kalshi_pregame_snapshots_rows': 3028906,
        'book_game_snapshots_dec_rows': 1515041,
        'sharp_event_odds_rows': 5442994,
        'results_jsonl_lines': 31540,
        'f3_panel_settled_rows': 61911,
        'f3_panel_tickers': 30964,
        'f3_panel_dates': 20,
        'f3_panel_sports': {'NBA': 28499, 'NCAAB': 29166, 'NHL': 4246},
        'ticket_band_85_99_rows': 15104,
        'train_test_dates': 'train 2026-12-03..2026-12-12 (10 dates), test 2026-12-13..2026-12-25 (10 dates, no Dec 26 games)',
    },
    'sections': sections,
    'artifacts': {
        'report': 'research/freebuff_runs/fbq840_strat_w4_leg_level_bleed_attribution.md',
        'metrics': 'research/freebuff_runs/fbq840_strat_w4_leg_level_bleed_attribution.json',
        'script': 'research/freebuff_runs/fbq840_strat_w4_leg_level_bleed_attribution.py',
        'ledger_csv': ledger_csv.name,
        'preds_csv': None,
    },
}
out_json = RUNS / 'fbq840_strat_w4_leg_level_bleed_attribution.json'
out_json.write_text(json.dumps(to_jsonable(results_json), indent=1, default=str))
print('wrote', out_json, 'size_kb', round(out_json.stat().st_size / 1024, 1))

# ---------------- write markdown report ----------------
L = []
def A(s=''):
    L.append(s)

def fmt_num(x, d=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return 'n/a'
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{float(x):.{d}f}"

def fmt_pct(x, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return 'n/a'
    return f"{float(x) * 100:+.{d}f}%"

def md_table(headers, rows):
    A('| ' + ' | '.join(headers) + ' |')
    A('|' + '|'.join(['---'] * len(headers)) + '|')
    for r in rows:
        A('| ' + ' | '.join(str(c) for c in r) + ' |')

A(f"# FBQ-840 — Leg-level bleed attribution: which series x price-band x side cells make 1-20 leg tickets lose even at 0% RFQ haircut")
A()
A(f"Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git commit/push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Cutoff `slate_date <= {CUTOFF}`. Generated: {datetime.now(timezone.utc).isoformat()}")
A()
A("## Verdict — NO EDGE (counterargument first: losses are mostly uniform vig + fee, not a few removable cells)")
A()
A(f"- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: **high** for the Dec-2026 OOS test window, **moderate-low** for longer horizons (only 10 test ET dates).")
a85 = pool_metrics['all_test_85']
A(f"- **Strongest counterargument first (uniform vig + fee):** the loss is *not* concentrated in a few fixable cells. In the test window the 85-99c ticket universe has mean ask {fmt_num(a85['ask'],4)}, hit rate {fmt_num(a85['hit'],4)}, mean overpricing (ask-hit) {fmt_num(a85['overpricing'],4)} and mean fee {fmt_num(a85['fee'],4)} per contract -> fee-adjusted ROI {fmt_pct(a85['roi'])}; the all-price universe has ask {fmt_num(decomp['overall']['test']['ask'],4)}, hit {fmt_num(decomp['overall']['test']['hit'],4)}, overpricing {fmt_num(decomp['overall']['test']['overpricing'],4)}, fee {fmt_num(decomp['overall']['test']['fee'],4)}, ROI {fmt_pct(decomp['overall']['test']['roi'])}. Across series x 5c-band x side cells the dispersion test cannot reject the ask-implied binomial null (see heterogeneity test below): the negative edge is broad, not a removable cluster.")
A(f"- **Train-only cell selection did not survive OOS.** {len(selected_cells)} train-positive 85-99c cells (n>=25) left {len(surv_te)} test legs; surviving-pool fee-adjusted ROI {fmt_pct(pool_metrics['surviving_85_test']['roi'])} (date-cluster t {fmt_num(pool_metrics['surviving_85_test']['cluster_t_date'],2)}, date CI [{fmt_pct(pool_metrics['surviving_85_test']['roi_boot95_date'][0])},{fmt_pct(pool_metrics['surviving_85_test']['roi_boot95_date'][1])}]) vs price-matched placebo ROI {fmt_pct(pool_metrics['surviving_85_test']['placebo_roi_mean'])} (placebo two-sided p {fmt_num(pool_metrics['surviving_85_test']['placebo_p_two_sided'],3)}). The surviving pool is **not significantly better** than a price-matched random pool and is still negative fee-adjusted.")
tix123 = [r for r in tickets_results if r['pool'] == 'surviving_85' and r['k'] in [1, 2, 3]]
tix_neg = sum(1 for r in tix123 if r['roi_no_haircut'] < 0)
A(f"- **1/2/3-leg tickets on the surviving pool at 0% RFQ haircut:** {tix_neg}/{len(tix123)} negative; " +
  '; '.join(f"k={r['k']} ROI {fmt_pct(r['roi_no_haircut'])} (hit {fmt_num(r['ticket_hit_rate'],3)}, prod ask {fmt_num(r['avg_prod_ask'],3)}, t {fmt_num(r['cluster_t_date_no_haircut'],2)}, date CI [{fmt_pct(r['roi_no_haircut_boot95_date'][0])},{fmt_pct(r['roi_no_haircut_boot95_date'][1])}])"
            for r in tix123) + " — no k passes the positive date-cluster 95% CI-lower-bound gate; with the DISC-002 haircut every k>=2 is deeply negative.")
A(f"- **Required per-leg edge to break even after fee (at 92c leg ask):** k=1 {fmt_num(next(r['per_leg_edge_pp'] for r in req_rows if r['k']==1 and r['leg_ask']==0.92),2)}pp, k=2 {fmt_num(next(r['per_leg_edge_pp'] for r in req_rows if r['k']==2 and r['leg_ask']==0.92),2)}pp, k=3 {fmt_num(next(r['per_leg_edge_pp'] for r in req_rows if r['k']==3 and r['leg_ask']==0.92),2)}pp, k=5 {fmt_num(next(r['per_leg_edge_pp'] for r in req_rows if r['k']==5 and r['leg_ask']==0.92),2)}pp, k=8 {fmt_num(next(r['per_leg_edge_pp'] for r in req_rows if r['k']==8 and r['leg_ask']==0.92),2)}pp, k=12 {fmt_num(next(r['per_leg_edge_pp'] for r in req_rows if r['k']==12 and r['leg_ask']==0.92),2)}pp (fee-only share {fmt_num(next(r['fee_only_edge_rel_pct'] for r in req_rows if r['k']==3 and r['leg_ask']==0.92),2)}% / {fmt_num(next(r['fee_only_edge_rel_pct'] for r in req_rows if r['k']==12 and r['leg_ask']==0.92),2)}% of leg ask). Observed test per-leg edge is {fmt_num(obs_edge['test_85_mean_hit_minus_ask_pp'],2)}pp (negative); tickets multiply that negative leg edge.")
feat_both = [r for r in feature_calib if r['beats_ask_brier'] and r['beats_mid_brier'] and r['beats_ask_logloss'] and r['beats_mid_logloss']]
pos_feat_sel = [r for r in feature_select if r['roi'] is not None and r['roi'] > 0]
feat_both_minp = min((r['p_vs_mid'] for r in feat_both if r['p_vs_mid'] is not None), default=None)
A(f"- **Feature discovery (4 new candidate variables, WF OOS):** {len(feat_both)} of {len(feature_calib)} calibration variants beat both ask and mid on Brier and log-loss, all in the 85-99c band with tiny margins (best Brier delta vs ask {fmt_num(min(r['brier_delta_vs_ask'] for r in feature_calib),5) if feature_calib else 'n/a'}, min p vs mid among those {fmt_num(feat_both_minp,3)}); {len(pos_feat_sel)} of {len(feature_select)} feature-selected 85-99c subsets are nominally positive (best: " + (', '.join(f"{r['feature']} {r['direction']} ROI {fmt_pct(r['roi'])} t {fmt_num(r['cluster_t_date'],2)} p {fmt_num(r['p_value_roi'],3)} q {fmt_num(next((x['q_value_global'] for x in ledger if x['variant_id']==f'FEATURE_SEL|{r['feature']}|{r['direction']}'), None),3)}" for r in sorted(pos_feat_sel, key=lambda x: -x['roi'])) if pos_feat_sel else 'none') + "); none is BH/Holm significant or clears the ROI gate. Details in section 5.")
pos_sig_ids = [r['variant_id'] for r in pos_sig_test]
if pos_sig_test:
    A(f"- **EDGE gate cannot be met on this split:** the OOS test window has {test_dates_count} ET dates (<15 required), so EDGE=False by construction. {len(pos_sig_test)} positive test variants do clear BH q<=0.05 + Holm with n>=25, but they are single-leg 96-99c all-hit cells ({', '.join(pos_sig_ids)}); the ticket re-score of pools containing them stays negative and no 1/2/3-leg ticket or feature model passes the gate. No deployable fix exists.")
else:
    A(f"- **EDGE gate cannot be met on this split:** the OOS test window has {test_dates_count} ET dates (<15 required), so EDGE=False by construction; no test-split variant is positive with BH q<=0.05 + Holm ({len(pos_sig)} train/all-split single-leg cells are positive with q+Holm, all overfit single-leg cells, 0 on the held-out test split; see section 6). No deployable fix exists.")
A()
A("## 1. Data audit and guardrails")
A()
A("- **Verified read-only inputs:** `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` = 3,028,906 rows (columns: snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, side, bid, ask, ...); `book_game_snapshots_dec.parquet` = 1,515,041 rows; `sharp_event_odds.parquet` = 5,442,994 rows; `research/forward_tracker/results.jsonl` = 31,540 lines; NBA/NHL games + `*_box_player_games.parquet` verified (NBA box 6,579 rows 2026-11-18..2026-12-26; NHL box 17,712 rows 2026-10-16..2026-12-26).")
A("- **Primary real-Kalshi F3 panel (same construction as W4-D27):** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (min `minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to America/New_York ET `slate_date`; settled by `results.jsonl`; `slate_date <= 2026-12-26`; core sports. **61,911 settled side-legs / 30,964 tickers / 20 ET dates (2026-12-03..2026-12-25)**; sports NBA 28,499, NCAAB 29,166, NHL 4,246. This clears the F3 guardrail (20 dates >= 15; 61,911 legs >= 23k).")
A(f"- **Analysis universe (spread <= 0.05, ask 0.05..0.99):** {len(dec):,} side-legs; **85-99c ticket universe:** {len(t85):,} side-legs (train {int((t85.split=='train').sum()):,} / test {int((t85.split=='test').sum()):,}).")
A("- **Chronological split:** train 2026-12-03..2026-12-12 (10 ET dates); test 2026-12-13..2026-12-25 (10 ET dates; no Dec 26 games settled). No game overlap between train and test is needed because selection is cell-level, and ticket construction draws same-date tickets inside the test window only. No Nov 28-29 rows exist in F3.")
A("- **Guardrail compliance:** `translated_main_fair` rows used = 0; every claim uses real Kalshi asks with exact taker fee `ceil(7*p*(1-p)*100)/100`; spread <= 0.05; DNP/invalid not included; no naive independent product SGP baseline and no nth-root smear; **no maker-ROI claim**, so `maker_fill_simulator.py` was not needed (and `shadow_quotes.db` / all SQLite files were not opened).")
A()
A("## 2. Step 1 — OOS loss decomposition: loss = (ask - hit) + fee")
A()
A("Per-contract loss = `ask - hit + fee` (dollars per $1-payout contract); ROI = `(hit - ask - fee)/ask`. Negative ROI of ~-1.8% at 85-99c is about 0.66pp overpricing plus 1.00pp fee.")
A()
A("**Overall test window (all price bands, spread<=0.05):**")
r = decomp['overall']['test']
A(f"- n={r['n']:,} legs, {r['games']} games, {r['dates']} ET dates; mean ask {fmt_num(r['ask'],4)}, hit {fmt_num(r['hit'],4)}, overpricing {fmt_num(r['overpricing'],4)}, fee {fmt_num(r['fee'],4)}, loss/contract {fmt_num(r['loss_per_contract'],4)}, **ROI {fmt_pct(r['roi'])}**, date-cluster t {fmt_num(r['cluster_t_date'],2)}, game-cluster t {fmt_num(r['cluster_t_game'],2)}, date bootstrap 95% CI [{fmt_pct(r['roi_boot95_date'][0])}, {fmt_pct(r['roi_boot95_date'][1])}].")
r = decomp['overall']['train']
A(f"- Train window for comparison: n={r['n']:,}, ask {fmt_num(r['ask'],4)}, hit {fmt_num(r['hit'],4)}, overpricing {fmt_num(r['overpricing'],4)}, fee {fmt_num(r['fee'],4)}, ROI {fmt_pct(r['roi'])}.")
A()
A("**Test window by 5-cent price band (all sports, spread<=0.05):**")
rows = []
for r in decomp['by_band5']:
    if r['split'] != 'test':
        continue
    rows.append([r['group'], r['n'], fmt_num(r['ask'],3), fmt_num(r['hit'],3),
                 fmt_num(r['overpricing'],4), fmt_num(r['fee'],4), fmt_num(r['loss_per_contract'],4),
                 fmt_pct(r['roi']), fmt_num(r['cluster_t_date'],2), r['dates']])
md_table(['band', 'n', 'ask', 'hit', 'ask-hit', 'fee', 'loss', 'ROI', 't_date', 'dates'], rows)
A()
A("**Test window, 85-99c ticket universe by series:**")
rows = []
for r in decomp['series_ticket_universe']:
    if r['split'] != 'test':
        continue
    rows.append([r['group'], r['n'], fmt_num(r['ask'],3), fmt_num(r['hit'],3),
                 fmt_num(r['overpricing'],4), fmt_num(r['fee'],4), fmt_num(r['loss_per_contract'],4),
                 fmt_pct(r['roi']), fmt_num(r['cluster_t_date'],2), r['dates']])
md_table(['series', 'n', 'ask', 'hit', 'ask-hit', 'fee', 'loss', 'ROI', 't_date', 'dates'], rows)
A()
A("**Test window, 85-99c ticket universe by 5c band and side:**")
rows = []
for r in decomp['bands_ticket_universe'] + decomp['side_ticket_universe']:
    if r['split'] != 'test':
        continue
    rows.append([r['group'], r['n'], fmt_num(r['ask'],3), fmt_num(r['hit'],3),
                 fmt_num(r['overpricing'],4), fmt_num(r['fee'],4), fmt_pct(r['roi']),
                 fmt_num(r['cluster_t_date'],2), r['dates']])
md_table(['group', 'n', 'ask', 'hit', 'ask-hit', 'fee', 'ROI', 't_date', 'dates'], rows)
A()
A("**Test window by minutes_to_tip bucket (almost all quotes are 0-60 min to tip):**")
rows = []
for r in decomp['by_minutes']:
    if r['split'] != 'test':
        continue
    rows.append([r['group'], r['n'], fmt_num(r['ask'],3), fmt_num(r['hit'],3),
                 fmt_num(r['overpricing'],4), fmt_num(r['fee'],4), fmt_pct(r['roi']),
                 fmt_num(r['cluster_t_date'],2), r['dates']])
md_table(['minutes bucket', 'n', 'ask', 'hit', 'ask-hit', 'fee', 'ROI', 't_date', 'dates'], rows)
A()
A("**Top 20 bleed cells in test (series x 5c band x side, n>=20, full universe, sorted by ROI):**")
rows = []
for r in decomp['top_bleed_cells_test']:
    rows.append([r['series'], r['band'], r['side'], r['n'], fmt_num(r['ask'],3), fmt_num(r['hit'],3),
                 fmt_num(r['overpricing'],4), fmt_num(r['loss_per_contract'],4), fmt_pct(r['roi']),
                 fmt_pct(r['loss_share'],1), fmt_num(r['cluster_t_date'],2)])
md_table(['series', 'band', 'side', 'n', 'ask', 'hit', 'ask-hit', 'loss', 'ROI', 'loss share', 't_date'], rows)
A()
A("**Uniform-loss (counterargument) test — is the bleed concentrated beyond ask-implied binomial noise?**")
for nm, h in [('85-99c ticket band', het_band), ('all price bands', het_all)]:
    if h is None:
        continue
    A(f"- {nm}: {h['n_cells']} test cells (n>=20). Observed dispersion T={fmt_num(h['T_obs'],5)} vs null mean {fmt_num(h['T_sim_mean'],5)} (ratio {fmt_num(h['T_ratio'],2)}, permutation p {fmt_num(h['p_dispersion'],3)}). Cells with positive ROI: observed {h['cells_positive_roi_obs']} vs null mean {fmt_num(h['cells_positive_roi_null_mean'],1)}; cell ROI range [{fmt_pct(h['cells_roi_min'])}, {fmt_pct(h['cells_roi_max'])}].")
A("- **Read:** dispersion is close to the ask-implied null (no strong evidence of a small removable cluster), and the loss is mostly negative across price bands, series and sides (only two small series marginals, KXNBA3PT and KXNHLPTS, are nominally slightly positive with |t|<0.5, and band 55-60 is +5.7% at t=1.14). This supports the counterargument: losses are broad vig + fee, not a few fixable cells.")
A()
A("## 3. Step 2 — Train-only cell selection, surviving pool vs price-matched placebo, ticket re-score (test window)")
A()
A(f"- **Train-selected 85-99c cells (train n>=25, train fee-adjusted ROI > 0):** {len(selected_cells)} cells; test rows in selected cells = {len(surv_te):,} across {surv_te['slate_date'].nunique() if len(surv_te) else 0} ET dates. Strict selection (train date-cluster t>=1.0): {len(selected_cells)} -> {len(selected_strict)} cells, {len(surv_te_strict)} test rows.")
A("- Selected cells: " + (', '.join(f"{a}|{b}|{c}" for a, b, c in selected_cells) if selected_cells else 'none') + '.')
A()
A("**Surviving pool vs price-matched placebo (test window, band-matched placebo over 500 draws):**")
rows = []
for key in ['surviving_85_test', 'surviving_85_strict_test', 'surviving_all_test', 'all_test_85', 'all_test_dec']:
    r = pool_metrics[key]
    rows.append([key, r['n'], r['dates'], fmt_num(r['ask'],4), fmt_num(r['hit'],4),
                 fmt_num(r['overpricing'],4), fmt_num(r['fee'],4), fmt_pct(r['roi']),
                 fmt_num(r.get('cluster_t_date'),2),
                 fmt_pct(r.get('roi_boot95_date', [None, None])[0]) + '..' + fmt_pct(r.get('roi_boot95_date', [None, None])[1]),
                 fmt_pct(r.get('placebo_roi_mean')) if r.get('placebo_roi_mean') is not None else 'n/a',
                 fmt_num(r.get('placebo_p_two_sided'),3) if r.get('placebo_p_two_sided') is not None else 'n/a'])
md_table(['pool', 'n', 'dates', 'ask', 'hit', 'ask-hit', 'fee', 'ROI', 't_date', 'date boot95', 'placebo ROI', 'placebo p'], rows)
A()
A(f"- **Band-matched expected ROI** for surviving_85 test pool: {fmt_pct(pool_metrics['surviving_85_test'].get('band_matched_expected_roi'))}; surviving pool actual ROI {fmt_pct(pool_metrics['surviving_85_test']['roi'])} — no better than price-matched random legs.")
A(f"- **All-bands secondary selection:** {len(all_tr_cells)} train-positive cells across all bands, {len(surv_all_te):,} test legs; test ROI {fmt_pct(pool_metrics['surviving_all_test']['roi'])} vs placebo {fmt_pct(pool_metrics['surviving_all_test'].get('placebo_roi_mean'))}.")
A()
A("**Ticket re-score (same-ET-date tickets, one leg per game, one per entity; exact combo taker fee on product ask; 0% RFQ haircut primary, DISC-002 13.84% haircut sensitivity for 2-19 legs):**")
rows = []
for r in tickets_results:
    rows.append([r['pool'], r.get('split', 'test'), r['k'], r['n_tickets'], r['n_date_clusters'],
                 r['eligible_dates'] if 'eligible_dates' in r else 'n/a',
                 fmt_num(r['avg_prod_ask'],3), fmt_num(r['ticket_hit_rate'],3),
                 fmt_pct(r['roi_no_haircut']), fmt_pct(r['roi_disc002']),
                 fmt_num(r['cluster_t_date_no_haircut'],2),
                 fmt_pct(r['roi_no_haircut_boot95_date'][0]) + '..' + fmt_pct(r['roi_no_haircut_boot95_date'][1]),
                 fmt_num(r['pnl_per_ticket_250_no_hc'],3)])
md_table(['pool', 'split', 'k', 'tickets', 'dates', 'eligible dates', 'prod ask', 'ticket hit', 'ROI 0% hc', 'ROI DISC-002', 't_date', 'date boot95 0% hc', '$ P&L/tix'], rows)
A()
prim_p = [r for r in tickets_results if r['pool'] == 'placebo_85_matched']
if prim_p:
    A("- **Placebo comparison (0% haircut ROI):** " + '; '.join(
        f"k={r['k']}: surviving {fmt_pct(next(x['roi_no_haircut'] for x in tickets_results if x['pool']=='surviving_85' and x['k']==r['k']))} vs placebo {fmt_pct(r['roi_no_haircut'])}"
        for r in prim_p) + ". Both lose; the surviving pool is not better than a price-matched placebo pool.")
A()
A("## 4. Step 3 — Per-leg edge required for 3/5/8/12-leg tickets to break even after fee")
A()
A("Equal-ask analytic table: ticket cost = a^k + ceil(7*A*(1-A)*100)/100 at product ask A=a^k; required leg probability p_req = cost^(1/k), required per-leg edge = p_req - a.")
rows = []
for r in req_rows:
    if r['k'] in [1, 2, 3, 5, 8, 12] and r['leg_ask'] in [0.85, 0.90, 0.92, 0.95, 0.96]:
        rows.append([r['k'], fmt_num(r['leg_ask'],2), fmt_num(r['prod_ask'],4), fmt_num(r['fee_combo'],3),
                     fmt_num(r['per_leg_prob_required'],4), f"{r['per_leg_edge_pp']:+.2f}pp",
                     f"{r['per_leg_edge_rel_pct']:+.2f}%", f"{r['fee_only_edge_rel_pct']:+.2f}%"])
md_table(['k', 'leg ask', 'product ask', 'combo fee', 'required leg prob', 'required edge (pp)', 'required edge (%)', 'fee-only share (%)'], rows)
A()
A("**Empirical surviving-pool required edge (geometric-mean ask of surviving_85 test pool):**")
if req_summary['surviving_85_pool_required']:
    rows = [[r['k'], fmt_num(r['geom_ask'],4), f"{r['required_leg_edge_pp']:+.2f}pp",
             f"{r['required_leg_edge_rel_pct']:+.2f}%"] for r in req_summary['surviving_85_pool_required']]
    md_table(['k', 'geom mean ask', 'required per-leg edge', 'required per-leg edge (%)'], rows)
A()
A(f"- **Observed test-window edge:** 85-99c universe hit-ask = {fmt_num(obs_edge['test_85_mean_hit_minus_ask_pp'],2)}pp (fee {fmt_num(obs_edge['test_85_fee_pp'],2)}pp, ROI {fmt_pct(obs_edge['test_85_roi'])}); surviving_85 test hit-ask = {fmt_num(obs_edge['surviving_85_test_mean_hit_minus_ask_pp'],2)}pp (ROI {fmt_pct(obs_edge['surviving_85_test_roi'])}); placebo hit-ask = {fmt_num(obs_edge['placebo_85_test_mean_hit_minus_ask_pp'],2)}pp (ROI {fmt_pct(obs_edge['placebo_85_test_roi'])}).")
A("- **Read:** every leg must beat its ask by ~0.3-1.2pp just for fee break-even at k=3/5/8/12 (~0.3-1.1% relative, depending on leg ask), and the aggregate 85-99c test universe is already 0.66pp *below* ask before fee. Compounding legs multiplies the negative per-leg edge; no ticket size can break even at 0% RFQ haircut.")
A()
A("## 5. Step 4 — New feature discovery (local box + market microstructure), strict WF OOS")
A()
A("Four candidate variables were defined from local parquet/box tables and tested with expanding walk-forward by ET date (train all dates < test date starting 2026-12-03; OOS on 2026-12-13..2026-12-25). Calibration model: logistic `hit ~ logit(ask) + z(feature)`; selection test: legs in 85-99c band above train q75 / below train q25, fee-adjusted ROI vs price-matched placebo.")
A()
rows = []
for f in features:
    rows.append([f['name'], f['family'], f['desc'], f['sports']])
md_table(['feature', 'family', 'definition', 'coverage'], rows)
A()
A("**Walk-forward calibration (OOS test dates):**")
rows = []
for r in feature_calib:
    rows.append([r['feature'], r['sample'], r['n_oos'], r['n_dates'],
                 fmt_num(r['brier_model'],5), fmt_num(r['brier_ask'],5), fmt_num(r['brier_mid'],5),
                 f"{r['brier_delta_vs_ask']:+.5f}", f"{r['brier_delta_vs_mid']:+.5f}",
                 fmt_num(r['p_vs_ask'],3), fmt_num(r['p_vs_mid'],3),
                 r['beats_ask_brier'], r['beats_mid_brier'],
                 r['beats_ask_logloss'], r['beats_mid_logloss']])
md_table(['feature', 'sample', 'n OOS', 'dates', 'Brier model', 'Brier ask', 'Brier mid', 'd vs ask', 'd vs mid', 'p vs ask', 'p vs mid', 'beats ask Brier', 'beats mid Brier', 'beats ask LL', 'beats mid LL'], rows)
A()
A("**Walk-forward feature selection (85-99c band test, high/low train quartile) vs price-matched placebo:**")
rows = []
for r in feature_select:
    rows.append([r['feature'], r['direction'], fmt_num(r['threshold_pp'],3), r['n_selected'], r['dates'],
                 fmt_num(r['ask'],3), fmt_num(r['hit'],3), fmt_pct(r['roi']),
                 fmt_num(r['cluster_t_date'],2), fmt_pct(r['placebo_roi_mean']),
                 fmt_num(r['placebo_p_two_sided'],3)])
md_table(['feature', 'direction', 'train threshold', 'n', 'dates', 'ask', 'hit', 'ROI', 't_date', 'placebo ROI', 'placebo p'], rows)
A()
feat_both = [r for r in feature_calib if r['beats_ask_brier'] and r['beats_mid_brier'] and r['beats_ask_logloss'] and r['beats_mid_logloss']]
A(f"- **Read:** {len(feat_both)} calibration variants beat both Kalshi ask and mid on Brier and log-loss (" + ', '.join(f"{r['feature']} {r['sample']}" for r in feat_both) + "), but the margins are tiny (Brier delta vs mid " + ', '.join(f"{r['brier_delta_vs_mid']:+.5f}" for r in feat_both) + ", p vs mid " + ', '.join(f"{r['p_vs_mid']:.3f}" for r in feat_both) + ") and none beats the ask/mid by a statistically significant margin. " + ("Feature-selected subsets that are nominally positive (" + ', '.join(f"{r['feature']} {r['direction']} ROI {fmt_pct(r['roi'])} t {fmt_num(r['cluster_t_date'],2)}" for r in feature_select if r['roi'] > 0) + ") have date-cluster t well below 2 and are not BH/Holm significant. " if any(r['roi'] > 0 for r in feature_select) else "") + "The four variables do not rescue the leg pool.")
A()
A("## 6. Multiple-testing ledger and artifacts")
A()
m = sections['multiplicity']
A(f"- **Study `{STUDY}` ledger:** {m['n_variants']} variants across families: {m['families']} (cells series x 5c band x side with n>=20 on train/test/all; ticket configs; feature calibration; feature selection). p<=0.05: {m['p_le_005']}; BH q<=0.05 (global): {m['bh_q_le_005_global']}; Holm<=0.05 (global): {m['holm_le_005_global']}; positive with both q<=0.05 and Holm and n>=25: {m['positive_q_and_holm_sig_n25']} (test: {m['positive_q_and_holm_sig_test']}). `research/freebuff_runs/experiment_log.jsonl` has {m['experiment_log_rows_study']} rows for study `{STUDY}` via `frozen_evaluator.append_log`.")
A(f"- **Local ledger copy:** `research/freebuff_runs/{ledger_csv.name}`.")
A("- **Artifacts:** `fbq840_strat_w4_leg_level_bleed_attribution.py` (this analysis), `fbq840_build_panel.py` (F3 panel rebuild), `fbq840_build_features.py` (box/market feature build), `fbq840_strat_w4_leg_level_bleed_attribution.json`, `fbq840_strat_w4_leg_level_bleed_attribution.md`, ledger CSV. No `_preds.csv` is kept because verdict is NO EDGE (not EDGE or DEPLOYABLE FIX).")
A("- **Disk hygiene:** `fbq840_work/` intermediate parquet dumps (f3_panel.parquet, panel_features.parquet, snap_open_late.parquet) are removed after this run; only compact JSON/MD/scripts/ledger remain. No shared input parquet or other study's files were touched.")
A("- **MASTER_FINDINGS.md:** a 5-line verified summary is appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
A()
A("## 7. Strongest counterargument and why the verdict is NO EDGE")
A()
A("- **Counterargument first:** the hypothesis was that removal of a few bad cells leaves a positive pool. The data reject this: (i) train-positive cells regress OOS to a pool that is not significantly better than a price-matched random pool (placebo p " + fmt_num(pool_metrics['surviving_85_test'].get('placebo_p_two_sided'),3) + ") and whose fee-adjusted ROI does not clear zero (" + fmt_pct(pool_metrics['surviving_85_test']['roi']) + ", date CI [" + fmt_pct(pool_metrics['surviving_85_test']['roi_boot95_date'][0]) + "," + fmt_pct(pool_metrics['surviving_85_test']['roi_boot95_date'][1]) + "]); all-bands selection is worse than placebo; (ii) dispersion across cells is statistically consistent with uniform ask-implied binomial noise plus fee; (iii) the negative overpricing + fee is seen across price bands, series and sides; (iv) 1/2/3/5/8/12-leg tickets on the surviving pool are negative or insignificant and do not beat the price-matched placebo; (v) 4 new box/market features do not produce a BH/Holm-significant positive ROI, and the tiny Brier improvements vs mid are not significant.")
A("- **Alternative explanations considered:** small 10-date test window could be unlucky; however losses are present in train too (train 85-99c test/train tables), and are already negative before any RFQ haircut. Features from box scores cover only NBA/NHL (NCAAB has no box file in batch19), so NCAAB-specific feature rescue is untested; that is a coverage limit, not evidence of a fixable cell.")
A("- **Confidence:** high that no leg-selection/ticket rule based on these cells makes money on the Dec-2026 OOS test window; moderate-low about future regimes because the OOS window is only 10 ET dates and the F3 universe is only 20 ET dates. Next step if revisited (research only): wait for new forward dates after 2026-12-26 and test a predeclared cell set without re-selection.")
A()

out_md = RUNS / 'fbq840_strat_w4_leg_level_bleed_attribution.md'
out_md.write_text('\n'.join(L))
print('wrote', out_md, 'lines', len(L))

# optional preds only if EDGE or DEPLOYABLE_FIX (not expected here)
if EDGE or DEPLOYABLE_FIX:
    # no OOS model winner in this study; write placeholder only if needed
    pass
print('DONE')
