#!/usr/bin/env python3
"""DISC-008: Learn-Then-Test risk-controlled leg-filter selection with a fixed
familywise error budget across seasons.

Research only.  Read-only inputs; all outputs stay under research/freebuff_runs/.
No SQLite writes, no live wiring, no bets, no credentials, no git actions.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs'
WORK = HERE / 'disc008_work'
OUT_JSON = HERE / 'disc008_learn_then_test_leg_filter_selection.json'
HIST = HERE / 'fs_parlay_legs.parquet'
FWD = HERE / 'fs_parlay_forward_legs.parquet'
NBA_BASE = HERE / 'fs_nba_base.parquet'
NBA_BOX26 = HERE / 'fbq704_work_v2/nba_box_2026.parquet'
QUOTE_GLOB = str(ROOT / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
RESULTS_JSONL = ROOT / 'research/forward_tracker/results.jsonl'
ODDS_DB = ROOT / 'data/odds_hist.db'

SEED = 20261226
B_BOOT = 4000
ALPHA_RISK = 0.5
DELTA_FWER = 0.05
FEE_RATE = 0.07
ASK_LO, ASK_HI = 0.70, 0.98
MIN_DATES_CAL = 20
MIN_LEGS_PER_DATE = 5
MIN_N_PRIOR = 5
PRIOR_WINDOW = 24
CAL_SEASONS = ['2024-25', '2025-26']
DEC_LO, DEC_HI = '2026-12-01', '2026-12-16'
BAD_MMDD = ('11-28', '11-29')
STAT_MAP = {'points': 'pts', 'pts': 'pts', 'rebounds': 'reb', 'reb': 'reb',
            'assists': 'ast', 'ast': 'ast', 'threes': 'tpm', 'tpm': 'tpm'}
MARKET_MAP = {'player_points': 'pts', 'pts': 'pts', 'player_rebounds': 'reb', 'reb': 'reb',
              'player_assists': 'ast', 'ast': 'ast', 'player_threes': 'tpm', 'tpm': 'tpm'}


def log(msg):
    print(f'[{time.time() - T0:6.1f}s] {msg}', flush=True)


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def h1(a, b):
    a = float(np.clip(a, 1e-12, 1 - 1e-12))
    b = float(np.clip(b, 1e-12, 1 - 1e-12))
    return a * np.log(a / b) + (1.0 - a) * np.log((1.0 - a) / (1.0 - b))


def hb_pvalue(cluster_edge, alpha=ALPHA_RISK):
    """Finite-sample Hoeffding-Bentkus p-value for H0: E[edge] <= 0.

    Maps bounded cluster mean edge c in [-1,1] to loss l=(1-c)/2 in [0,1],
    so E[edge]>0 <=> E[loss]<0.5=alpha.  Valid under cluster independence.
    """
    c = np.asarray(cluster_edge, dtype=float)
    n = len(c)
    if n < MIN_DATES_CAL:
        return 1.0
    loss = (1.0 - np.clip(c, -1.0, 1.0)) / 2.0
    rhat = float(loss.mean())
    hoeff = float(np.exp(-n * h1(min(rhat, alpha), alpha)))
    bentkus = float(np.e * binom.cdf(int(np.ceil(n * rhat)), n, alpha))
    return float(min(1.0, min(hoeff, bentkus)))


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    q = np.ones(m)
    holm = np.ones(m)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return q, holm
    pv = p[idx]
    mm = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    qs = np.empty(mm)
    prev = 1.0
    for i in range(mm - 1, -1, -1):
        prev = min(prev, ranked[i] * mm / (i + 1))
        qs[i] = prev
    q[idx[order]] = np.clip(qs, 0, 1)
    hs = np.empty(mm)
    run = 0.0
    for i in range(mm):
        run = max(run, min(1.0, ranked[i] * (mm - i)))
        hs[i] = run
    holm[idx[order]] = np.clip(hs, 0, 1)
    return q, holm


def ltt_fixed_sequence_multi_start(pvals, order_idx, delta=DELTA_FWER, n_starts=8):
    """LTT Algorithm 1 (Angelopoulos et al.): multi-start fixed sequence testing."""
    m = len(order_idx)
    starts = np.unique(np.round(np.linspace(0, m - 1, n_starts)).astype(int))
    thresh = delta / len(starts)
    selected = set()
    for s in starts:
        j = s
        while j < m:
            cand = order_idx[j]
            if cand in selected:
                j += 1
                continue
            if pvals[cand] <= thresh:
                selected.add(cand)
                j += 1
            else:
                break
    return sorted(selected), float(thresh)


def cluster_boot_ci(values, clusters, B=B_BOOT, seed=SEED):
    """Date-clustered bootstrap mean CI and one-sided p for mean > 0."""
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return {'point': None, 'ci95': [None, None], 'p_one': 1.0, 'n': 0, 'n_clusters': 0}
    codes, uniq = pd.factorize(np.asarray(clusters), sort=True)
    G = len(uniq)
    csum = np.bincount(codes, weights=v, minlength=G)
    cnum = np.bincount(codes, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    reps = csum[idx].sum(axis=1) / np.maximum(cnum[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    p_one = (1.0 + np.sum(reps <= 0.0)) / (B + 1.0)
    return {'point': float(v.mean()), 'ci95': [float(lo), float(hi)],
            'p_one': float(p_one), 'n': int(len(v)), 'n_clusters': int(G)}


def build_box_history():
    b = pd.read_parquet(NBA_BASE, columns=[
        'date_et', 'player', 'min', 'pts', 'reb', 'ast', 'tpm'])
    b['date'] = pd.to_datetime(b['date_et']).dt.strftime('%Y-%m-%d')
    b['pk'] = b['player'].astype(str).str.lower().str.strip()
    b = b[['pk', 'date', 'min', 'pts', 'reb', 'ast', 'tpm']].copy()
    b2 = pd.read_parquet(NBA_BOX26, columns=[
        'slate_date', 'pk', 'min', 'pts', 'reb', 'ast', 'tpm'])
    b2['date'] = pd.to_datetime(b2['slate_date']).dt.strftime('%Y-%m-%d')
    b2['pk'] = b2['pk'].astype(str).str.lower().str.strip()
    b2 = b2[['pk', 'date', 'min', 'pts', 'reb', 'ast', 'tpm']].copy()
    box = pd.concat([b, b2], ignore_index=True)
    for c in ['min', 'pts', 'reb', 'ast', 'tpm']:
        box[c] = pd.to_numeric(box[c], errors='coerce')
    box = box.dropna(subset=['min', 'pts', 'reb', 'ast', 'tpm'])
    box = box.drop_duplicates(['pk', 'date'], keep='first')
    box = box.sort_values(['pk', 'date']).reset_index(drop=True)
    pk = box['pk'].to_numpy()
    starts = np.r_[0, np.flatnonzero(pk[1:] != pk[:-1]) + 1, len(pk)]
    vals = {c: box[c].to_numpy(float) for c in ['min', 'pts', 'reb', 'ast', 'tpm']}
    n = len(box)
    out = {k: np.full(n, np.nan) for k in
           ['pct_min24', 'pct_min20', 'min_mean', 'min_sd', 'n_prior',
            'mean_pts', 'sd_pts', 'mean_reb', 'sd_reb', 'mean_ast', 'sd_ast',
            'mean_tpm', 'sd_tpm']}
    for s, e in zip(starts[:-1], starts[1:]):
        for i in range(e - s):
            sl = slice(s, max(s, s + i))
            idx = s + i
            vmin = vals['min'][sl][-PRIOR_WINDOW:]
            out['n_prior'][idx] = len(vmin)
            if len(vmin) == 0:
                continue
            out['pct_min24'][idx] = np.mean(vmin >= 24.0)
            out['pct_min20'][idx] = np.mean(vmin >= 20.0)
            out['min_mean'][idx] = np.mean(vmin)
            out['min_sd'][idx] = np.std(vmin) if len(vmin) > 1 else 0.0
            for st in ['pts', 'reb', 'ast', 'tpm']:
                vs = vals[st][sl][-PRIOR_WINDOW:]
                out['mean_' + st][idx] = np.mean(vs)
                out['sd_' + st][idx] = np.std(vs) if len(vs) > 1 else 0.0
    for k, v in out.items():
        box[k] = v
    return box


def attach_prior_features(legs, box):
    """Attach strictly causal prior features to a leg panel via (pk, date)."""
    cols = ['pk', 'date', 'pct_min24', 'pct_min20', 'min_mean', 'min_sd', 'n_prior',
            'mean_pts', 'sd_pts', 'mean_reb', 'sd_reb', 'mean_ast', 'sd_ast',
            'mean_tpm', 'sd_tpm']
    m = legs.merge(box[cols], left_on=['player_key', 'date'],
                   right_on=['pk', 'date'], how='left', suffixes=('', '_bx'))
    bmap = {}
    for pk, g in box.groupby('pk', sort=False):
        bmap[pk] = (g['date'].to_numpy(), {st: g[st].to_numpy(float)
                                          for st in ['pts', 'reb', 'ast', 'tpm']})
    pmiss = np.full(len(m), np.nan)
    mstat = np.full(len(m), np.nan)
    msd = np.full(len(m), np.nan)
    pks = m['player_key'].to_numpy()
    dates = m['date'].to_numpy()
    stats = m['stat'].to_numpy()
    sides = m['side'].to_numpy()
    lines = m['line'].to_numpy(float)
    for i in range(len(m)):
        rec = bmap.get(pks[i])
        if rec is None:
            continue
        bd, bv = rec
        st = stats[i]
        if st not in bv:
            continue
        prior = np.searchsorted(bd, dates[i], side='left')
        if prior < 1:
            continue
        v = bv[st][max(0, prior - PRIOR_WINDOW):prior]
        thr = float(np.ceil(lines[i]))
        hit_prior = (v >= thr) if sides[i] == 'YES' else (v < thr)
        pmiss[i] = float(np.mean(~hit_prior))
        mstat[i] = float(np.mean(v))
        msd[i] = float(np.std(v)) if len(v) > 1 else 0.0
    m['prior_miss'] = pmiss
    m['stat_mean'] = mstat
    m['stat_sd'] = msd
    m['stat_z'] = (m['stat_mean'] - np.ceil(m['line'])) / np.maximum(m['stat_sd'], 1.0)
    m['minutes_cushion'] = m['pct_min24']
    return m


def define_filters():
    """A priori frozen grid over stat, alt rung, prior-miss, minutes cushion."""
    F = []

    def add(name, group, expr):
        F.append({'name': name, 'group': group, 'expr': expr})

    for nm, st in [('STAT_PTS', 'pts'), ('STAT_AST', 'ast'),
                   ('STAT_REB', 'reb'), ('STAT_TPM', 'tpm')]:
        add(nm, 'single_stat', lambda d, st=st: d['stat'] == st)
    add('STAT_NO_TPM', 'single_stat', lambda d: d['stat'] != 'tpm')
    add('STAT_ALL', 'single_stat', lambda d: np.ones(len(d), dtype=bool))

    for a in [0, 1, 2, 5]:
        add(f'ALT_LE_{a}', 'single_alt', lambda d, a=a: d['alt_dist'] <= a)

    for pm in [0.05, 0.10, 0.15, 0.20, 0.25]:
        add(f'PMISS_LE_{int(pm*100):02d}', 'single_pmiss',
            lambda d, pm=pm: d['prior_miss'] <= pm)

    for mc in [0.50, 0.65, 0.75, 0.85, 0.90]:
        add(f'MINCUSH_GE_{int(mc*100):02d}', 'single_mincush',
            lambda d, mc=mc: d['minutes_cushion'] >= mc)

    two = [
        ('ASK85_PMISS15', lambda d: (d['ask'] >= 0.85) & (d['prior_miss'] <= 0.15)),
        ('ASK85_MINCUSH65', lambda d: (d['ask'] >= 0.85) & (d['minutes_cushion'] >= 0.65)),
        ('ASK85_ALTLE2', lambda d: (d['ask'] >= 0.85) & (d['alt_dist'] <= 2)),
        ('PMISS10_MINCUSH65', lambda d: (d['prior_miss'] <= 0.10) & (d['minutes_cushion'] >= 0.65)),
        ('PMISS15_MINCUSH75', lambda d: (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.75)),
        ('PMISS20_MINCUSH85', lambda d: (d['prior_miss'] <= 0.20) & (d['minutes_cushion'] >= 0.85)),
        ('ALTLE2_PMISS15', lambda d: (d['alt_dist'] <= 2) & (d['prior_miss'] <= 0.15)),
        ('ALTLE2_MINCUSH75', lambda d: (d['alt_dist'] <= 2) & (d['minutes_cushion'] >= 0.75)),
        ('ALTLE5_PMISS10', lambda d: (d['alt_dist'] <= 5) & (d['prior_miss'] <= 0.10)),
        ('PTS_MINCUSH75', lambda d: (d['stat'] == 'pts') & (d['minutes_cushion'] >= 0.75)),
        ('AST_PMISS15', lambda d: (d['stat'] == 'ast') & (d['prior_miss'] <= 0.15)),
        ('REB_MINCUSH65', lambda d: (d['stat'] == 'reb') & (d['minutes_cushion'] >= 0.65)),
        ('NOTPM_PMISS15', lambda d: (d['stat'] != 'tpm') & (d['prior_miss'] <= 0.15)),
        ('YES_PMISS15', lambda d: (d['side'] == 'YES') & (d['prior_miss'] <= 0.15)),
        ('NO_MINCUSH75', lambda d: (d['side'] == 'NO') & (d['minutes_cushion'] >= 0.75)),
        ('Z_M05', lambda d: d['stat_z'] >= 0.5),
    ]
    for nm, ex in two:
        add(nm, 'two_way', ex)

    three = [
        ('ALTLE2_PMISS15_MINCUSH65',
         lambda d: (d['alt_dist'] <= 2) & (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.65)),
        ('ALTLE2_PMISS10_MINCUSH75',
         lambda d: (d['alt_dist'] <= 2) & (d['prior_miss'] <= 0.10) & (d['minutes_cushion'] >= 0.75)),
        ('ALTLE5_PMISS15_MINCUSH85',
         lambda d: (d['alt_dist'] <= 5) & (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.85)),
        ('ASK85_PMISS15_MINCUSH65',
         lambda d: (d['ask'] >= 0.85) & (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.65)),
        ('ASK90_PMISS10_MINCUSH75',
         lambda d: (d['ask'] >= 0.90) & (d['prior_miss'] <= 0.10) & (d['minutes_cushion'] >= 0.75)),
        ('ASK85_ALTLE2_PMISS15',
         lambda d: (d['ask'] >= 0.85) & (d['alt_dist'] <= 2) & (d['prior_miss'] <= 0.15)),
        ('ASK85_ALTLE2_MINCUSH75',
         lambda d: (d['ask'] >= 0.85) & (d['alt_dist'] <= 2) & (d['minutes_cushion'] >= 0.75)),
        ('PTS_PMISS15_MINCUSH65',
         lambda d: (d['stat'] == 'pts') & (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.65)),
        ('AST_PMISS15_MINCUSH65',
         lambda d: (d['stat'] == 'ast') & (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.65)),
        ('REB_PMISS15_MINCUSH65',
         lambda d: (d['stat'] == 'reb') & (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.65)),
        ('NOTPM_ALTLE2_PMISS15_MINCUSH65',
         lambda d: (d['stat'] != 'tpm') & (d['alt_dist'] <= 2) &
                   (d['prior_miss'] <= 0.15) & (d['minutes_cushion'] >= 0.65)),
        ('PROD_ZOO',
         lambda d: (d['ask'] >= 0.80) & (d['prior_miss'] <= 0.15) &
                   (d['minutes_cushion'] >= 0.65) & (d['alt_dist'] <= 5)),
    ]
    for nm, ex in three:
        add(nm, 'three_four_way', ex)
    return F


def filter_mask(f, d):
    return np.asarray(f['expr'](d), dtype=bool) & np.isfinite(d['prior_miss'].to_numpy()) & \
           np.isfinite(d['minutes_cushion'].to_numpy()) & \
           (d['n_prior'].to_numpy() >= MIN_N_PRIOR)


def clt_cluster_pvalue(edge, cluster_ids):
    """One-sided asymptotically valid cluster-robust p-value for H0: E[edge] <= 0."""
    e = np.asarray(edge, dtype=float)
    if len(e) < 100:
        return 1.0
    codes, uniq = pd.factorize(np.asarray(cluster_ids), sort=True)
    G = len(uniq)
    if G < MIN_DATES_CAL:
        return 1.0
    n_g = np.bincount(codes, minlength=G).astype(float)
    s_g = np.bincount(codes, weights=e, minlength=G)
    n = float(n_g.sum())
    mu = float(s_g.sum() / n)
    resid = s_g - mu * n_g
    se = float(np.sqrt((G / (G - 1.0)) * np.sum(resid ** 2))) / n
    if se <= 1e-12:
        return 1.0 if mu <= 0 else 0.0
    return float(norm.sf(mu / se))


def calib_pvalues(filters, panel, edge_col):
    """Calibration p-values for all filters under HB (finite-sample, date
    clusters) and CLT (asymptotic, date- and game-clustered) risk control."""
    d = panel.reset_index(drop=True)
    dates = d['date'].to_numpy()
    gids = d['gid'].astype(str).to_numpy()
    edge = d[edge_col].to_numpy(float)
    p_hb, p_clt_date, p_clt_gid, details = [], [], [], []
    base_ok = (d['ask'] >= ASK_LO) & (d['ask'] <= ASK_HI) & np.isfinite(edge)
    for f in filters:
        m = filter_mask(f, d) & base_ok
        e = edge[m]
        sub = d.loc[m, ['date']].copy()
        sub['e'] = e
        grp = sub.groupby('date')['e']
        csum, cnum = grp.sum(), grp.size()
        keep = cnum >= MIN_LEGS_PER_DATE
        clusters = (csum[keep] / cnum[keep]).to_numpy(float)
        pv_hb = hb_pvalue(clusters)
        pv_cd = clt_cluster_pvalue(e, dates[m])
        pv_cg = clt_cluster_pvalue(e, gids[m])
        p_hb.append(pv_hb)
        p_clt_date.append(pv_cd)
        p_clt_gid.append(pv_cg)
        details.append({
            'name': f['name'], 'group': f['group'], 'p_hb_date': pv_hb,
            'p_clt_date': pv_cd, 'p_clt_gid': pv_cg,
            'n_legs': int(m.sum()), 'n_dates': int(len(clusters)),
            'n_games': int(d.loc[m, 'gid'].nunique()),
            'cal_mean_edge': float(e.mean()) if len(e) else None,
            'cal_mean_ask': float(d.loc[m, 'ask'].mean()) if len(e) else None,
            'cal_hit': float(d.loc[m, 'hit'].mean()) if len(e) else None,
            'cal_fee': float(taker_fee(d.loc[m, 'ask']).mean()) if len(e) else None,
        })
    return {'hb_date': np.asarray(p_hb), 'clt_date': np.asarray(p_clt_date),
            'clt_gid': np.asarray(p_clt_gid)}, details


def score_test(filters, panel):
    d = panel.reset_index(drop=True)
    dates = d['date'].to_numpy()
    ask = d['ask'].to_numpy(float)
    hit = d['hit'].to_numpy(float)
    fee = taker_fee(ask)
    profit = hit - ask - fee
    rows = []
    base_ok = (ask >= ASK_LO) & (ask <= ASK_HI)
    for f in filters:
        m = filter_mask(f, d) & base_ok
        if m.sum() == 0:
            rows.append({'name': f['name'], 'group': f['group'], 'n_legs': 0,
                         'n_dates': 0, 'roi_post_fee': None, 'p_one': 1.0})
            continue
        p = profit[m]
        cl = dates[m]
        a = ask[m]
        h = hit[m]
        b = cluster_boot_ci(p, cl, B=B_BOOT, seed=SEED)
        b95 = float(np.mean(0.95 * h - a - fee[m]))
        b90 = float(np.mean(0.90 * h - a - fee[m]))
        rows.append({
            'name': f['name'], 'group': f['group'],
            'n_legs': int(m.sum()), 'n_dates': int(len(np.unique(cl))),
            'mean_ask': float(a.mean()), 'hit_rate': float(h.mean()),
            'edge_vs_ask': float((h - a).mean()),
            'mean_fee': float(fee[m].mean()),
            'roi_post_fee': b['point'], 'ci95': b['ci95'], 'p_one': b['p_one'],
            'roi_stake': float(np.mean(p / a)),
            'roi_haircut95': b95, 'roi_haircut90': b90,
        })
    return rows


def f3_coverage():
    """Full F3 coverage audit: UTC game start -> America/New_York slate_date."""
    res = {}
    for line in open(RESULTS_JSONL):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get('ticker') and r.get('result') in ('yes', 'no'):
            res[r['ticker']] = r['result']
    rd = pd.DataFrame({'ticker': list(res.keys()), 'result': list(res.values())})
    con = duckdb.connect()
    P = f"read_parquet('{QUOTE_GLOB}')"
    con.register('res', rd)
    q = f"""
        SELECT t.ticker, t.sport, t.game_key AS gid,
               CAST(t.game_start_utc AS TIMESTAMPTZ) AS gt
        FROM {P} t JOIN res r USING(ticker)
        WHERE t.side='yes' AND t.pregame AND t.ask_valid
          AND t.bid>0 AND t.ask>0 AND t.ask<1
          AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
          AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df['slate_date'] = pd.to_datetime(df['gt'], utc=True).dt.tz_convert(
        'America/New_York').dt.strftime('%Y-%m-%d')
    df = df[~df['slate_date'].str[5:].isin(list(BAD_MMDD))]
    dates = sorted(df['slate_date'].unique().tolist())
    return {
        'rows': int(len(df)), 'legs': int(df['ticker'].nunique()),
        'games': int(df['gid'].nunique()), 'et_dates': len(dates),
        'date_min': dates[0], 'date_max': dates[-1],
        'by_sport': {str(k): {'legs': int(v['ticker'].nunique()),
                              'et_dates': int(v['slate_date'].nunique())}
                     for k, v in df.groupby('sport')},
        'et_slate_date_join': 'game_start_utc -> America/New_York; no UTC [:10] slicing',
        'coverage_gate_15d_23k': bool(len(dates) >= 15 and df['ticker'].nunique() >= 23000),
    }


def readonly_sqlite_audit():
    con = sqlite3.connect(f'file:{ODDS_DB}?mode=ro', uri=True)
    r1 = con.execute("SELECT count(*), min(commence_time), max(commence_time) FROM prop_lines").fetchone()
    r2 = con.execute("SELECT count(DISTINCT line) FROM prop_lines WHERE sport='basketball_nba'").fetchone()
    con.close()
    return {'db': 'data/odds_hist.db?mode=ro', 'prop_lines_rows': int(r1[0]),
            'commence_min': str(r1[1]), 'commence_max': str(r1[2]),
            'nba_distinct_lines': int(r2[0]),
            'note': 'read-only URI probe; real-vig main lines only (no historical alt line book prices)'}


def main():
    log('build causal box history')
    box = build_box_history()
    log(f'box rows={len(box)} players={box.pk.nunique()}')

    log('load historical NBA panels')
    h = pd.read_parquet(HIST, columns=[
        'sport', 'season', 'date', 'gid', 'player_key', 'market', 'side', 'line',
        'alt_dist', 'ask', 'fair', 'hit', 'price_source'])
    h = h[(h.sport == 'NBA') & (h.season.isin(CAL_SEASONS))].copy()
    h['date'] = pd.to_datetime(h['date']).dt.strftime('%Y-%m-%d')
    h['stat'] = h['market'].map(STAT_MAP)
    h['ask'] = pd.to_numeric(h['ask'], errors='coerce')
    h['fair'] = pd.to_numeric(h['fair'], errors='coerce')
    h['hit'] = pd.to_numeric(h['hit'], errors='coerce')
    h = h.dropna(subset=['ask', 'fair', 'hit', 'stat'])
    h = h[(h.ask > 0) & (h.ask < 1) & h.hit.isin([0, 1])]

    real = h[h.price_source == 'consensus_main'].copy()
    proxy = h[h.price_source == 'translated_main_fair'].copy()
    real['edge_real'] = real['hit'] - real['ask'] - taker_fee(real['ask'])
    proxy['edge_proxy_zero_vig'] = proxy['hit'] - proxy['fair']
    proxy['edge_proxy_fee'] = proxy['hit'] - proxy['fair'] - taker_fee(proxy['fair'])
    log(f'cal real-vig rows={len(real)} (fair==ask {(real.ask==real.fair).mean():.4f}); '
        f'proxy rows={len(proxy)} (fair==ask {(proxy.ask==proxy.fair).mean():.4f})')

    log('attach causal features to calibration panels')
    real = attach_prior_features(real, box)
    proxy = attach_prior_features(proxy, box)
    del box

    filters = define_filters()
    log(f'frozen filter zoo size={len(filters)}')

    order_names = ([f['name'] for f in filters if f['group'] == 'three_four_way'] +
                   [f['name'] for f in filters if f['group'] == 'two_way'] +
                   [f['name'] for f in filters if f['group'] == 'single_pmiss'] +
                   [f['name'] for f in filters if f['group'] == 'single_mincush'] +
                   [f['name'] for f in filters if f['group'] == 'single_alt'] +
                   [f['name'] for f in filters if f['group'] == 'single_stat'])
    name_to_idx = {f['name']: i for i, f in enumerate(filters)}
    order_idx = [name_to_idx[n] for n in order_names]

    log('calibration p-values (HB finite-sample date clusters + CLT date/game clusters)')
    p_proxy, det_proxy = calib_pvalues(filters, proxy, 'edge_proxy_zero_vig')
    p_real, det_real = calib_pvalues(filters, real, 'edge_real')

    def select(pv):
        q_bh, h_holm = bh_holm(pv)
        fs_idx, fs_thr = ltt_fixed_sequence_multi_start(pv, order_idx)
        bonf = [int(i) for i in np.flatnonzero(pv <= DELTA_FWER / len(pv))]
        return {
            'ltt_fixed_seq': fs_idx, 'ltt_fixed_seq_thresh': fs_thr,
            'ltt_bonferroni': bonf,
            'bh': [int(i) for i in np.flatnonzero(q_bh <= DELTA_FWER)],
            'holm': [int(i) for i in np.flatnonzero(h_holm <= DELTA_FWER)],
            'q_bh': q_bh.tolist(), 'p_holm': h_holm.tolist(),
        }

    sel_proxy = {mode: select(p_proxy[mode]) for mode in p_proxy}
    sel_real = {mode: select(p_real[mode]) for mode in p_real}
    for tag, sd in [('proxy', sel_proxy), ('real-vig', sel_real)]:
        for mode, s in sd.items():
            log(f'selection [{tag}/{mode}] LTT_FS={len(s["ltt_fixed_seq"])} '
                f'LTT_Bf={len(s["ltt_bonferroni"])} BH={len(s["bh"])} Holm={len(s["holm"])}')

    log('walk-forward real-vig season holdout 2024-25 -> 2025-26')
    p_wf, det_wf = calib_pvalues(filters, real[real.season == '2024-25'], 'edge_real')
    sel_wf = {mode: select(p_wf[mode]) for mode in p_wf}
    wf_rows = score_test(filters, real[real.season == '2025-26'])
    wf_q, wf_holm = bh_holm([r['p_one'] if r['p_one'] is not None else 1.0 for r in wf_rows])
    for r, q, hh in zip(wf_rows, wf_q, wf_holm):
        r['q_bh_roi'] = float(q)
        r['p_holm_roi'] = float(hh)

    log('load Dec 1-16 2026 real Kalshi ask panel')
    fwd = pd.read_parquet(FWD)
    fwd['date'] = pd.to_datetime(fwd['date']).dt.strftime('%Y-%m-%d')
    fwd = fwd[(fwd.price_source == 'kalshi_ask') & (fwd.sport == 'NBA') &
              (fwd.date >= DEC_LO) & (fwd.date <= DEC_HI) &
              (~fwd.date.str[5:].isin(list(BAD_MMDD)))].copy()
    fwd['stat'] = fwd['market'].map(STAT_MAP)
    fwd['alt_dist'] = pd.to_numeric(fwd['alt_dist'], errors='coerce').fillna(0.0)
    fwd['ask'] = pd.to_numeric(fwd['ask'], errors='coerce')
    fwd['hit'] = pd.to_numeric(fwd['hit'], errors='coerce')
    fwd = fwd.dropna(subset=['ask', 'hit', 'stat'])
    fwd = fwd[(fwd.ask > 0) & (fwd.ask < 1) & fwd.hit.isin([0, 1])]
    fwd = fwd.drop_duplicates(subset=['date', 'gid', 'player_key', 'market', 'side', 'line', 'ask'])
    log('attach causal features to Dec test')
    test = attach_prior_features(fwd, build_box_history())
    log(f'Dec test rows={len(test)} dates={test.date.nunique()} '
        f'ask>=0.70 rows={int(((test.ask>=ASK_LO)&(test.ask<=ASK_HI)).sum())}')

    log('score frozen filters on Dec 1-16 real Kalshi asks')
    test_rows = score_test(filters, test)
    test_q, test_holm = bh_holm([r['p_one'] if r['p_one'] is not None else 1.0 for r in test_rows])
    for r, q, hh in zip(test_rows, test_q, test_holm):
        r['q_bh_roi'] = float(q)
        r['p_holm_roi'] = float(hh)

    def summarize_set(indices, rows, label):
        sel = [rows[i] for i in indices if rows[i].get('n_legs', 0) > 0]
        rois = [r['roi_post_fee'] for r in sel]
        neg = sum(1 for v in rois if v <= 0)
        ci_neg = sum(1 for r in sel if r['ci95'][0] <= 0)
        qsig = sum(1 for r in sel if r.get('q_bh_roi', 1.0) <= 0.05)
        return {
            'label': label, 'n_selected': len(indices), 'n_scored': len(sel),
            'mean_roi_post_fee': float(np.mean(rois)) if rois else None,
            'median_roi_post_fee': float(np.median(rois)) if rois else None,
            'min_roi_post_fee': float(np.min(rois)) if rois else None,
            'max_roi_post_fee': float(np.max(rois)) if rois else None,
            'mean_edge_vs_ask': float(np.mean([r['edge_vs_ask'] for r in sel])) if sel else None,
            'mean_hit_rate': float(np.mean([r['hit_rate'] for r in sel])) if sel else None,
            'mean_ask': float(np.mean([r['mean_ask'] for r in sel])) if sel else None,
            'mean_n_legs': float(np.mean([r['n_legs'] for r in sel])) if sel else None,
            'n_roi_le_0': int(neg), 'false_selection_rate_point': float(neg / len(sel)) if sel else None,
            'n_ci_lo_le_0': int(ci_neg),
            'n_bh_roi_sig': int(qsig),
            'names': [filters[i]['name'] for i in indices],
        }

    sets = {}
    for panel_tag, sd in [('proxy', sel_proxy), ('realvig', sel_real), ('wf2425', sel_wf)]:
        for mode, s in sd.items():
            for meth in ['ltt_fixed_seq', 'ltt_bonferroni', 'bh', 'holm']:
                key = f'{meth.upper()}_{panel_tag}_{mode}'
                sets[key] = summarize_set(s[meth], test_rows, key)

    d = test.reset_index(drop=True)
    base_ok = (d['ask'] >= ASK_LO) & (d['ask'] <= ASK_HI) & \
              np.isfinite(d['prior_miss']) & (d['n_prior'] >= MIN_N_PRIOR)
    fee_all = taker_fee(d['ask'].to_numpy(float))
    prod_base = {}
    for label, m in [
        ('UNFILTERED_70_98', base_ok),
        ('PROD_ZOO', base_ok & filter_mask(filters[-1], d)),
        ('ASK_GE_90_RAW', (d['ask'] >= 0.90) & np.isfinite(d['prior_miss']) &
                         (d['n_prior'] >= MIN_N_PRIOR)),
    ]:
        m = np.asarray(m, dtype=bool)
        if m.sum() == 0:
            continue
        p = d.loc[m, 'hit'].to_numpy(float) - d.loc[m, 'ask'].to_numpy(float) - fee_all[m]
        b = cluster_boot_ci(p, d.loc[m, 'date'].to_numpy())
        prod_base[label] = {
            'n_legs': int(m.sum()), 'n_dates': int(d.loc[m, 'date'].nunique()),
            'mean_ask': float(d.loc[m, 'ask'].mean()),
            'hit_rate': float(d.loc[m, 'hit'].mean()),
            'roi_post_fee': b['point'], 'ci95': b['ci95'], 'p_one': b['p_one'],
            'roi_haircut95': float(np.mean(0.95 * d.loc[m, 'hit'].to_numpy(float) -
                                          d.loc[m, 'ask'].to_numpy(float) - fee_all[m])),
        }

    log('score frozen filters on full F3 Dec 3-25 real Kalshi asks (n_days>=14)')
    ext = pd.read_parquet(HERE / '_fbq711_work/f3_panel.parquet')
    ext['date'] = pd.to_datetime(ext['date']).dt.strftime('%Y-%m-%d')
    ext = ext[(ext.sport == 'NBA') & (ext.date >= '2026-12-01') &
              (ext.date <= '2026-12-25') &
              (~ext.date.str[5:].isin(list(BAD_MMDD)))].copy()
    ext['stat'] = ext['market_type'].map({'prop_points': 'pts', 'prop_rebounds': 'reb',
                                          'prop_assists': 'ast', 'prop_threes': 'tpm'})
    ext['side'] = ext['side'].astype(str).str.upper()
    ext['player_key'] = ext['player'].astype(str).str.lower().str.strip()
    ext['gid'] = ext['game_key'].astype(str)
    ext['alt_dist'] = (ext['ticker'].astype(str).str.rsplit('-', n=1).str[-1]
                       .astype(int) - 1).astype(float)
    ext['ask'] = pd.to_numeric(ext['ask'], errors='coerce')
    ext['bid'] = pd.to_numeric(ext['bid'], errors='coerce')
    ext['hit'] = pd.to_numeric(ext['hit'], errors='coerce')
    ext = ext.dropna(subset=['ask', 'bid', 'hit', 'stat'])
    ext = ext[(ext.ask > 0) & (ext.ask < 1) & (ext.ask - ext.bid <= 0.05) &
              ext.hit.isin([0, 1])]
    ext = ext.drop_duplicates(subset=['ticker', 'side'])
    ext = attach_prior_features(ext, build_box_history())
    ext_rows = score_test(filters, ext)
    ext_q, ext_holm = bh_holm([r['p_one'] if r['p_one'] is not None else 1.0 for r in ext_rows])
    for r, q, hh in zip(ext_rows, ext_q, ext_holm):
        r['q_bh_roi'] = float(q)
        r['p_holm_roi'] = float(hh)
    ext_sets = {
        k: summarize_set([name_to_idx[n] for n in sets[k + '_proxy_clt_gid']['names']],
                         ext_rows, k + '_f3')
        for k in ['LTT_FIXED_SEQ', 'LTT_BONFERRONI', 'BH', 'HOLM']
    }
    log(f'F3 ext rows={len(ext)} dates={ext.date.nunique()} tickers={ext.ticker.nunique()}')

    log('F3 coverage audit')
    f3 = f3_coverage()
    db_audit = readonly_sqlite_audit()

    out = {
        'study': 'DISC-008',
        'title': 'Learn-Then-Test risk-controlled leg-filter selection with a fixed familywise error budget across seasons',
        'seed': SEED, 'b_boot': B_BOOT, 'delta_fwer': DELTA_FWER,
        'risk_alpha_edge_zero': ALPHA_RISK,
        'filter_zoo': [{'name': f['name'], 'group': f['group']} for f in filters],
        'selection_order': order_names,
        'calibration': {
            'seasons': CAL_SEASONS,
            'real_vig_rows': int(len(real)),
            'real_vig_dates': int(real['date'].nunique()),
            'real_vig_fair_eq_ask_rate': float((real['ask'] == real['fair']).mean()),
            'proxy_rows': int(len(proxy)),
            'proxy_dates': int(proxy['date'].nunique()),
            'proxy_fair_eq_ask_rate': float((proxy['ask'] == proxy['fair']).mean()),
            'proxy_note': 'ZERO-VIG calibration score only; NO ROI/EDGE claim from translated_main_fair rows',
            'p_proxy_zero_vig': {k: v.tolist() for k, v in p_proxy.items()},
            'p_real_vig': {k: v.tolist() for k, v in p_real.items()},
            'detail_proxy_zero_vig': det_proxy,
            'detail_real_vig': det_real,
            'selections_proxy': sel_proxy,
            'selections_real_vig': sel_real,
            'walk_forward_2425_to_2526': {
                'sel_2425': sel_wf,
                'p_2425': {k: v.tolist() for k, v in p_wf.items()},
                'test_2526_summary': [
                    {'name': r['name'], 'n_legs': r['n_legs'], 'n_dates': r['n_dates'],
                     'edge_vs_ask': r.get('edge_vs_ask'), 'roi_post_fee': r.get('roi_post_fee'),
                     'ci95': r.get('ci95'), 'p_one': r.get('p_one'),
                     'q_bh_roi': r.get('q_bh_roi')}
                    for r in wf_rows
                ],
            },
        },
        'test_dec_1_16_2026': {
            'panel': 'fs_parlay_forward_legs.parquet price_source==kalshi_ask (real Kalshi asks)',
            'n_rows': int(len(test)), 'n_dates': int(test['date'].nunique()),
            'n_games': int(test['gid'].nunique()),
            'date_min': str(test['date'].min()), 'date_max': str(test['date'].max()),
            'note': 'ET slate dates; Nov 28-29 excluded; exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100',
            'filter_scores': test_rows,
            'selected_sets': sets,
            'production_baselines': prod_base,
            'extension_f3_dec_1_25': {
                'panel': '_fbq711_work/f3_panel.parquet (quote_time_log + results.jsonl; real Kalshi asks, spread<=0.05)',
                'n_rows': int(len(ext)), 'n_dates': int(ext['date'].nunique()),
                'n_tickers': int(ext['ticker'].nunique()),
                'date_min': str(ext['date'].min()), 'date_max': str(ext['date'].max()),
                'alt_dist_note': 'rung index minus 1 (monotone proxy for line distance from main)',
                'selected_sets': ext_sets,
                'filter_scores': ext_rows,
            },
        },
        'coverage_and_guardrails': {
            'f3': f3, 'readonly_sqlite': db_audit,
            'translated_main_fair_in_dec_test': 0,
            'maker_roi_or_edge_claim': False,
            'maker_note': 'No maker-priced ROI/EDGE claim; taker real-ask only.',
            'nov_28_29_excluded': True,
            'no_live_wiring': True,
        },
    }
    OUT_JSON.write_text(json.dumps(out, indent=1, default=str) + '\n')
    log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)')
    print(json.dumps({
        'f3': f3,
        'cal_real_vig': out['calibration']['real_vig_rows'],
        'cal_proxy': out['calibration']['proxy_rows'],
        'test': {'rows': out['test_dec_1_16_2026']['n_rows'],
                 'dates': out['test_dec_1_16_2026']['n_dates']},
        'n_filters': len(filters),
        'sel_proxy': {mode: {k: len(s[k]) for k in
                             ['ltt_fixed_seq', 'ltt_bonferroni', 'bh', 'holm']}
                      for mode, s in sel_proxy.items()},
        'sel_real': {mode: {k: len(s[k]) for k in
                            ['ltt_fixed_seq', 'ltt_bonferroni', 'bh', 'holm']}
                     for mode, s in sel_real.items()},
        'sets': {k: {'n': v['n_selected'], 'roi': v['mean_roi_post_fee'],
                     'fsl': v['false_selection_rate_point']}
                 for k, v in sets.items()},
        'prod_base': prod_base,
    }, indent=1, default=str))


T0 = time.time()
if __name__ == '__main__':
    main()
