#!/usr/bin/env python3
"""FBQ-865: resting limit at the mid on 85-95c pregame Kalshi legs.

Read-only research. Verifies inputs, computes split calibration on the 50,022-leg
export, simulates T-60 mid-limit fills on the Dec-2026 pregame snapshot path
(only dates with path data), and runs the mandated FBQ-400 shadow_sim
adverse-selection simulation. Writes compact JSON + ledger CSV to fbq865_work/.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds

ROOT = Path('/workspace/master-betting')
FR = ROOT / 'research/freebuff_runs'
WORK = FR / 'fbq865_work'
JSONL = ROOT / 'research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl'
SNAP = ROOT / 'research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet'
SHADOW = FR / 'xres042_work/inputs/shadow_sim.parquet'
SIM_PY = FR / 'xres042_work/inputs/maker_fill_simulator.py'
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'

FEE_TAKER = 0.07
FEE_MAKER = 0.0175
T60_LO, T60_HI, T60_TARGET = 45.0, 75.0, 60.0
BANDS = [('85-89', 0.85, 0.90), ('90-95', 0.90, 0.95)]
SPORTS = ['NBA', 'NCAAB', 'NCAAF', 'NFL', 'NHL']

LEDGER = []


def add_ledger(rec=None, **kw):
    if rec is not None:
        LEDGER.append(rec)
    else:
        LEDGER.append(kw)


def split_of(d: str) -> str:
    if d <= '2026-09-30':
        return 'train'
    if d <= '2026-11-30':
        return 'test'
    return 'holdout'


def band_of(ask: float):
    if 0.85 <= ask < 0.90:
        return '85-89'
    if 0.90 <= ask <= 0.95:
        return '90-95'
    return None


def taker_fee(p):
    p = np.asarray(p, float)
    return FEE_TAKER * p * (1.0 - p)


def maker_fee(p):
    p = np.asarray(p, float)
    return FEE_MAKER * p * (1.0 - p)


def mid_floor(bid, ask):
    """Executable cent-tick mid (floor-to-cent), capped to stay passive."""
    bid = np.asarray(bid, float)
    ask = np.asarray(ask, float)
    m = np.floor(((bid + ask) / 2.0) * 100.0 + 1e-9) / 100.0
    return np.minimum(np.maximum(m, bid), ask - 0.01)


def passive_1c(bid, ask):
    bid = np.asarray(bid, float)
    ask = np.asarray(ask, float)
    return np.minimum(bid + 0.01, ask - 0.01)


# ---------------------------------------------------------------------------
# Cluster SE helpers (influence function, G/(G-1) correction)
# ---------------------------------------------------------------------------
def _cluster_var(inf, clusters):
    inf = np.asarray(inf, float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(inf)
    if ok.sum() == 0:
        return np.nan
    codes, uniq = pd.factorize(cl[ok], sort=False)
    G = len(uniq)
    if G < 2:
        return np.nan
    s = np.bincount(codes, weights=inf[ok], minlength=G)
    return float((G / (G - 1.0)) * np.sum(s ** 2))


def mean_se(x, games, dates):
    x = np.asarray(x, float)
    ok = np.isfinite(x)
    n = int(ok.sum())
    if n < 2:
        return np.nan, np.nan, np.nan, 'none'
    m = float(x[ok].mean())
    inf = np.zeros(len(x))
    inf[ok] = (x[ok] - m) / n
    var_g = _cluster_var(inf, games)
    var_d = _cluster_var(inf, dates)
    if not np.isfinite(var_g):
        var_g = 0.0
    if not np.isfinite(var_d):
        var_d = 0.0
    if var_g >= var_d:
        return m, math.sqrt(var_g), (m / math.sqrt(var_g) if var_g > 0 else np.nan), 'game'
    return m, math.sqrt(var_d), (m / math.sqrt(var_d) if var_d > 0 else np.nan), 'date'


def diff_se(x, grp, games, dates):
    """Cluster SE of mean(x | grp=1) - mean(x | grp=0)."""
    x = np.asarray(x, float)
    g = np.asarray(grp, bool)
    n = len(x)
    n1 = int(g.sum())
    n0 = n - n1
    if n1 == 0 or n0 == 0:
        return np.nan, np.nan, np.nan, 'none'
    m1 = float(x[g].mean())
    m0 = float(x[~g].mean())
    d = m1 - m0
    inf = np.where(g, (x - m1) / (n * (n1 / n)), -(x - m0) / (n * (n0 / n)))
    var_g = _cluster_var(inf, games)
    var_d = _cluster_var(inf, dates)
    if not np.isfinite(var_g):
        var_g = 0.0
    if not np.isfinite(var_d):
        var_d = 0.0
    if var_g >= var_d:
        return d, math.sqrt(var_g), (d / math.sqrt(var_g) if var_g > 0 else np.nan), 'game'
    return d, math.sqrt(var_d), (d / math.sqrt(var_d) if var_d > 0 else np.nan), 'date'


def ratio_se(num, den, games, dates):
    """Cluster SE of sum(num)/sum(den) (rows with den>0)."""
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    ok = np.isfinite(num) & np.isfinite(den) & (den != 0)
    if ok.sum() < 2:
        return np.nan, np.nan, np.nan, 'none'
    r = float(num[ok].sum() / den[ok].sum())
    inf = np.zeros(len(num))
    inf[ok] = (num[ok] - r * den[ok]) / den[ok].sum()
    var_g = _cluster_var(inf, games)
    var_d = _cluster_var(inf, dates)
    if not np.isfinite(var_g):
        var_g = 0.0
    if not np.isfinite(var_d):
        var_d = 0.0
    if var_g >= var_d:
        return r, math.sqrt(var_g), (r / math.sqrt(var_g) if var_g > 0 else np.nan), 'game'
    return r, math.sqrt(var_d), (r / math.sqrt(var_d) if var_d > 0 else np.nan), 'date'


def summarize_binary(df, col, games_col='game', date_col='date'):
    return mean_se(df[col].to_numpy(float), df[games_col].to_numpy(), df[date_col].to_numpy())


# ---------------------------------------------------------------------------
# 1. JSONL calibration across splits
# ---------------------------------------------------------------------------
def load_jsonl():
    rows = [json.loads(l) for l in open(JSONL)]
    df = pd.DataFrame(rows)
    df['split'] = df['date'].map(split_of)
    df['mid'] = (df['bid'] + df['ask']) / 2.0
    df['hit'] = df['outcome_hit'].astype(float)
    df['band'] = np.where(df['ask'] < 0.90, '85-89', '90-95')
    df['spread'] = df['ask'] - df['bid']
    df['fee_taker'] = taker_fee(df['ask'])
    df['fee_maker_mid'] = maker_fee(df['mid'])
    df['pnl_ask'] = df['hit'] - df['ask'] - df['fee_taker']
    df['pnl_mid'] = df['hit'] - df['mid'] - df['fee_maker_mid']
    df['pnl_mid0'] = df['hit'] - df['mid']
    df['hit_minus_mid'] = df['hit'] - df['mid']
    df['hit_minus_ask'] = df['hit'] - df['ask']
    return df


def calibration_cell(df, label, split, sport, band, rule_note):
    x = df
    if split != 'ALL':
        x = x[x['split'] == split]
    if sport != 'ALL':
        x = x[x['sport'] == sport]
    if band != 'ALL':
        x = x[x['band'] == band]
    n = len(x)
    if n == 0:
        return None
    games = x['game'].to_numpy()
    dates = x['date'].to_numpy()
    hit, se_hit, t_hit, cl_hit = mean_se(x['hit'].to_numpy(), games, dates)
    hm, se_hm, t_hm, cl_hm = mean_se(x['hit_minus_mid'].to_numpy(), games, dates)
    ha, se_ha, t_ha, cl_ha = mean_se(x['hit_minus_ask'].to_numpy(), games, dates)
    # ROI at ask (taker fee)
    ask_num = x['pnl_ask'].to_numpy()
    ask_den = (x['ask'] + x['fee_taker']).to_numpy()
    r_ask, se_r_ask, t_r_ask, cl_r_ask = ratio_se(ask_num, ask_den, games, dates)
    # ROI at mid (maker fee stress), assumed fill
    mid_num = x['pnl_mid'].to_numpy()
    mid_den = (x['mid'] + x['fee_maker_mid']).to_numpy()
    r_mid, se_r_mid, t_r_mid, cl_r_mid = ratio_se(mid_num, mid_den, games, dates)
    mid0_num = x['pnl_mid0'].to_numpy()
    r_mid0, se_r_mid0, t_r_mid0, cl_r_mid0 = ratio_se(mid0_num, x['mid'].to_numpy(), games, dates)
    rec = dict(
        section='calibration', variant=label, rule=rule_note, split=split,
        sport=sport, band=band, n=int(n), n_games=int(x['game'].nunique()),
        n_dates=int(x['date'].nunique()),
        hit=hit, se_hit=se_hit, t_hit=t_hit, cluster_hit=cl_hit,
        hit_minus_mid=hm, se_hit_minus_mid=se_hm, t_hit_minus_mid=t_hm, cluster_hm=cl_hm,
        hit_minus_ask=ha, se_hit_minus_ask=se_ha, t_hit_minus_ask=t_ha, cluster_ha=cl_ha,
        roi_ask_taker=r_ask, se_roi_ask=se_r_ask, t_roi_ask=t_r_ask, cluster_roi_ask=cl_r_ask,
        roi_mid_maker170=r_mid, se_roi_mid=se_r_mid, t_roi_mid=t_r_mid, cluster_roi_mid=cl_r_mid,
        roi_mid_fee0=r_mid0, se_roi_mid0=se_r_mid0, t_roi_mid0=t_r_mid0, cluster_roi_mid0=cl_r_mid0,
    )
    add_ledger(rec)
    return rec


def run_calibration(df):
    out = []
    note = 'ask entry taker fee 0.07*p*(1-p); mid entry maker stress 0.0175*p*(1-p)'
    for split in ['train', 'test', 'holdout']:
        for sport in ['ALL'] + SPORTS:
            for band in ['ALL', '85-89', '90-95']:
                if sport != 'ALL' and band == 'ALL':
                    pass
                label = f'CAL|{split}|{sport}|{band}|quote_mid'
                r = calibration_cell(df, label, split, sport, band, note)
                if r:
                    out.append(r)
    # qmb==60 subset, all splits (T-60 quote legs)
    q60 = df[df['quote_minutes_before_start'] == 60.0].copy()
    for split in ['train', 'test', 'holdout']:
        for sport in ['ALL'] + SPORTS:
            for band in ['ALL', '85-89', '90-95']:
                label = f'CAL_T60|{split}|{sport}|{band}|qmb60_mid'
                r = calibration_cell(q60, label, split, sport, band, 'leg quote at T-60 (qmb==60)')
                if r:
                    out.append(r)
    return out


# ---------------------------------------------------------------------------
# 2. Holdout T-60 path fill simulation
# ---------------------------------------------------------------------------
def load_snapshots_for_tickers(tickers):
    dset = ds.dataset(str(SNAP), format='parquet')
    cols = ['ticker', 'side', 'sport', 'series', 'game_start_utc', 'minutes_to_tip', 'bid', 'ask', 'pregame', 'market_status']
    tbl = dset.to_table(columns=cols, filter=pc.field('ticker').isin(list(tickers)))
    s = tbl.to_pandas()
    s['game_start_utc'] = pd.to_datetime(s['game_start_utc'], utc=True)
    s['et_date'] = s['game_start_utc'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    return s


def build_t60_panel(hold):
    keys = set(zip(hold['kalshi_ticker'], hold['side']))
    tickers = sorted(set(t for t, _ in keys))
    s = load_snapshots_for_tickers(tickers)
    print('snapshot rows for holdout tickers:', len(s), 'ticker-sides:', s.groupby(['ticker', 'side']).ngroups)
    # integrity checks
    n_multi_gs = int((s.groupby(['ticker', 'side'])['game_start_utc'].nunique() > 1).sum())
    print('ticker-sides with >1 game_start_utc:', n_multi_gs)
    print('snapshot ET date range:', s['et_date'].min(), s['et_date'].max())
    assert s['et_date'].max() <= '2026-12-26', 'snapshot path includes post-cutoff date'
    # only keep ticker-side keys in holdout and valid rows
    s = s[s.set_index(['ticker', 'side']).index.isin(keys)].copy()
    s = s[(s['minutes_to_tip'] > 0) & (s['ask'] > 0) & (s['ask'] <= 1.0) & (s['bid'] >= 0)].copy()
    s = s.sort_values(['ticker', 'side', 'minutes_to_tip'], ascending=[True, True, False])

    hold_idx = hold.set_index(['kalshi_ticker', 'side'])
    recs = []
    for (tk, side), grp in s.groupby(['ticker', 'side'], sort=False):
        if (tk, side) not in hold_idx.index:
            continue
        r = hold_idx.loc[(tk, side)]
        if isinstance(r, pd.DataFrame):
            r = r.iloc[0]
        w = grp[(grp['minutes_to_tip'] > T60_LO) & (grp['minutes_to_tip'] <= T60_HI)]
        if len(w) == 0:
            continue
        ent_idx = (w['minutes_to_tip'] - T60_TARGET).abs().idxmin()
        ent = w.loc[ent_idx]
        fut = grp[grp['minutes_to_tip'] < ent['minutes_to_tip'] - 1e-9]
        nfut = int(len(fut))
        # require at least one later pre-tip snapshot to measure a later ask
        if nfut == 0:
            continue
        min_ask = float(fut['ask'].min())
        mt = float(ent['minutes_to_tip'])
        bid60 = float(ent['bid'])
        ask60 = float(ent['ask'])
        L_mid = float(mid_floor(bid60, ask60))
        L_bid = bid60
        L_1c = float(passive_1c(bid60, ask60))
        recs.append(dict(
            ticker=tk, side=side, sport=r['sport'], game=r['game'], date=r['date'],
            et_date=ent['et_date'], hit=float(r['outcome_hit']),
            j_bid=float(r['bid']), j_ask=float(r['ask']), j_qmb=float(r['quote_minutes_before_start']),
            mt60=mt, bid60=bid60, ask60=ask60, spread60=ask60 - bid60,
            nfut=nfut, min_fut_ask=min_ask, nsnaps=int(len(grp)),
            band60=('85-89' if 0.85 <= ask60 < 0.90 else ('90-95' if 0.90 <= ask60 <= 0.95 else 'OUT')),
            L_mid=L_mid, L_bid=L_bid, L_1c=L_1c,
            fill_mid=int(min_ask <= L_mid + 1e-9),
            fill_bid=int(min_ask <= L_bid + 1e-9),
            fill_1c=int(min_ask <= L_1c + 1e-9),
        ))
    p = pd.DataFrame(recs)
    # ET date vs JSONL date check
    date_mismatch = int((p['et_date'] != p['date']).sum()) if len(p) else 0
    print('T-60 panel legs:', len(p), 'date mismatch vs JSONL:', date_mismatch)
    print('T-60 ask band counts:', p['band60'].value_counts().to_dict())
    print('T-60 minutes_to_tip:', p['mt60'].describe().to_dict())
    print('future snapshots:', p['nfut'].value_counts().to_dict())
    return p


def fill_cell(p, variant, fill_col, limit_col, sport, band, pop_label):
    x = p
    if pop_label == 't60_band':
        x = x[x['band60'] != 'OUT']
        if sport != 'ALL':
            x = x[x['sport'] == sport]
        if band != 'ALL':
            x = x[x['band60'] == band]
    elif pop_label == 'jsonl_band':
        x = x[x['j_ask'].map(band_of).notna()]
        if sport != 'ALL':
            x = x[x['sport'] == sport]
        if band != 'ALL':
            x = x[x['j_ask'].map(band_of) == band]
    if len(x) == 0:
        return None
    games = x['game'].to_numpy()
    dates = x['date'].to_numpy()
    f = x[fill_col].to_numpy(bool)
    hit = x['hit'].to_numpy(float)
    L = x[limit_col].to_numpy(float)
    n = len(x)
    nf = int(f.sum())
    fr, se_fr, t_fr, cl_fr = mean_se(f.astype(float), games, dates)
    y_all, se_all, t_all, cl_all = mean_se(hit, games, dates)
    if nf > 0:
        y_f, se_yf, t_yf, cl_yf = mean_se(hit[f], games[f], dates[f])
    else:
        y_f, se_yf, t_yf, cl_yf = np.nan, np.nan, np.nan, 'none'
    if n - nf > 0:
        y_u, se_yu, t_yu, cl_yu = mean_se(hit[~f], games[~f], dates[~f])
    else:
        y_u, se_yu, t_yu, cl_yu = np.nan, np.nan, np.nan, 'none'
    if nf > 0 and n - nf > 0:
        adv, se_adv, t_adv, cl_adv = diff_se(hit, f, games, dates)
    else:
        adv, se_adv, t_adv, cl_adv = np.nan, np.nan, np.nan, 'none'
    adv_all = (y_f - y_all) if nf > 0 else np.nan
    # maker fee stress ROI per fill
    fee_m = maker_fee(L)
    profit = hit - L - fee_m
    cost = L + fee_m
    if nf > 0:
        roi_f, se_roi_f, t_roi_f, cl_roi_f = ratio_se(profit[f], cost[f], games[f], dates[f])
        roi_f0, se_roi_f0, t_roi_f0, cl_roi_f0 = ratio_se(hit[f] - L[f], L[f], games[f], dates[f])
    else:
        roi_f = se_roi_f = t_roi_f = cl_roi_f = np.nan
        roi_f0 = se_roi_f0 = t_roi_f0 = cl_roi_f0 = np.nan
    # profit per posted order ($ per $1 contract posted)
    pnl_posted = np.where(f, profit, 0.0)
    ppo, se_ppo, t_ppo, cl_ppo = mean_se(pnl_posted, games, dates)
    # taker ask ROI reference on same legs
    fee_t = taker_fee(x['ask60'].to_numpy())
    roi_ask, se_roi_ask, t_roi_ask, cl_roi_ask = ratio_se(
        hit - x['ask60'].to_numpy() - fee_t, x['ask60'].to_numpy() + fee_t, games, dates)
    rec = dict(
        section='t60_path', variant=variant, rule=f'{fill_col} min_ask<=L; L={limit_col}; pop={pop_label}',
        split='holdout', sport=sport, band=band,
        n=n, n_games=int(x['game'].nunique()), n_dates=int(x['date'].nunique()),
        n_fill=nf, fill_rate=fr, se_fill=se_fr, t_fill=t_fr, cluster_fill=cl_fr,
        hit= y_all, se_hit=se_all, t_hit=t_all, cluster_hit=cl_all,
        hit_fill=y_f, se_hit_fill=se_yf, t_hit_fill=t_yf, cluster_hit_fill=cl_yf,
        hit_unfill=y_u, se_hit_unfill=se_yu, t_hit_unfill=t_yu, cluster_hit_unfill=cl_yu,
        adverse_fill_unfill=adv, se_adverse=se_adv, t_adverse=t_adv, cluster_adverse=cl_adv,
        adverse_vs_all=adv_all,
        roi_fill_maker=roi_f, se_roi_fill=se_roi_f, t_roi_fill=t_roi_f, cluster_roi_fill=cl_roi_f,
        roi_fill_fee0=roi_f0, se_roi_fill0=se_roi_f0, t_roi_fill0=t_roi_f0,
        pnl_per_posted=ppo, se_pnl_posted=se_ppo, t_pnl_posted=t_ppo,
        mean_L=float(L.mean()), mean_ask60=float(x['ask60'].mean()),
        roi_ask_taker=roi_ask, se_roi_ask=se_roi_ask, t_roi_ask=t_roi_ask,
    )
    add_ledger(rec)
    return rec


def run_t60(p):
    out = []
    for pop in ['t60_band', 'jsonl_band']:
        for variant, fcol, lcol in [
            ('T60_MID', 'fill_mid', 'L_mid'),
            ('T60_BID', 'fill_bid', 'L_bid'),
            ('T60_BID1C', 'fill_1c', 'L_1c'),
        ]:
            for band in ['ALL', '85-89', '90-95']:
                r = fill_cell(p, f'{variant}|{pop}|ALL|{band}', fcol, lcol, 'ALL', band, pop)
                if r:
                    out.append(r)
            for sport in ['NBA', 'NCAAB', 'NHL', 'NFL']:
                for band in ['ALL', '85-89', '90-95']:
                    r = fill_cell(p, f'{variant}|{pop}|{sport}|{band}', fcol, lcol, sport, band, pop)
                    if r:
                        out.append(r)
    # spread sensitivity on primary T-60 85-95 population (t60_band)
    p85 = p[p['band60'] != 'OUT'].copy()
    for sp_label, cond in [
        ('spread_1c', p85['spread60'] <= 0.011),
        ('spread_2c', (p85['spread60'] > 0.011) & (p85['spread60'] <= 0.021)),
        ('spread_3-5c', (p85['spread60'] > 0.021) & (p85['spread60'] <= 0.051)),
        ('spread_gt5c', p85['spread60'] > 0.051),
    ]:
        sub = p85[cond].copy()
        if len(sub) == 0:
            continue
        for band in ['ALL', '85-89', '90-95']:
            r = fill_cell(sub, f'T60_MID|t60_band|{sp_label}|{band}', 'fill_mid', 'L_mid', 'ALL', band, 't60_band')
            if r:
                r['variant'] = f'T60_MID|t60_band|{sp_label}|{band}'
                out.append(r)
    # train-selected cell rule: pick best train CAL cell then evaluate holdout path for that sport/band
    return out


# ---------------------------------------------------------------------------
# 3. Mandated FBQ-400 shadow_sim adverse-selection simulation
# ---------------------------------------------------------------------------
def run_shadow():
    sys.path.insert(0, str(FR / 'xres042_work/inputs'))
    import maker_fill_simulator as mfs
    s = mfs.standardize_shadow_cache(str(SHADOW))
    s['hit'] = s['hit'].astype(float)
    print('shadow_sim rows:', len(s), 'dates:', s['slate_date'].nunique(),
          'range:', s['slate_date'].min(), s['slate_date'].max())
    # Restrict to 85-95c ask band
    s = s[(s['ask'] >= 0.85) & (s['ask'] <= 0.95)].copy()
    s['band'] = np.where(s['ask'] < 0.90, '85-89', '90-95')
    # add mid fill columns (FBQ-400 variant)
    s['fill_mid'] = (s['future_min_ask'].to_numpy(float) <= s['L_mid'].to_numpy(float) + 1e-9).astype(int)
    out = []
    for variant, fcol, lcol in [
        ('SHADOW_BID', 'fill_bid', 'L_bid'),
        ('SHADOW_BID1C', 'fill_1c', 'L_1c'),
        ('SHADOW_MID', 'fill_mid', 'L_mid'),
    ]:
        cells = [('ALL', 'ALL'), ('ALL', '85-89'), ('ALL', '90-95')]
        for sport in ['NBA', 'NCAAB', 'NHL']:
            cells.append((sport, 'ALL'))
            for b in ['85-89', '90-95']:
                cells.append((sport, b))
        for sport, band in cells:
            x = s[s['sport'] == sport] if sport != 'ALL' else s
            if band != 'ALL':
                x = x[x['band'] == band]
            if len(x) == 0:
                continue
            games = x['gid'].to_numpy()
            dates = x['slate_date'].to_numpy()
            f = x[fcol].to_numpy(bool)
            hit = x['hit'].to_numpy(float)
            L = x[lcol].to_numpy(float)
            ask = x['ask'].to_numpy(float)
            n = len(x)
            nf = int(f.sum())
            fr, se_fr, t_fr, cl_fr = mean_se(f.astype(float), games, dates)
            y_all, se_all, t_all, cl_all = mean_se(hit, games, dates)
            if nf > 0:
                y_f, se_yf, t_yf, cl_yf = mean_se(hit[f], games[f], dates[f])
            else:
                y_f = se_yf = t_yf = np.nan; cl_yf = 'none'
            if nf > 0 and n - nf > 0:
                y_u, se_yu, t_yu, cl_yu = mean_se(hit[~f], games[~f], dates[~f])
                adv, se_adv, t_adv, cl_adv = diff_se(hit, f, games, dates)
            else:
                y_u = se_yu = t_yu = adv = se_adv = t_adv = np.nan
                cl_yu = cl_adv = 'none'
            fee_m = maker_fee(L)
            profit = hit - L - fee_m
            cost = L + fee_m
            if nf > 0:
                roi_f, se_roi_f, t_roi_f, cl_roi_f = ratio_se(profit[f], cost[f], games[f], dates[f])
                roi_f0, se_roi_f0, t_roi_f0, _ = ratio_se(hit[f] - L[f], L[f], games[f], dates[f])
            else:
                roi_f = se_roi_f = t_roi_f = np.nan; cl_roi_f = 'none'
                roi_f0 = se_roi_f0 = t_roi_f0 = np.nan
            rec = dict(
                section='shadow_sim', variant=f'{variant}|{sport}|{band}',
                rule=f'FBQ-400 shadow_sim 85-95 subset; {fcol}; L={lcol}',
                split='holdout(Dec8-21)', sport=sport, band=band,
                n=n, n_games=int(x['gid'].nunique()), n_dates=int(x['slate_date'].nunique()),
                n_fill=nf, fill_rate=fr, se_fill=se_fr, t_fill=t_fr, cluster_fill=cl_fr,
                hit=y_all, se_hit=se_all, t_hit=t_all, cluster_hit=cl_all,
                hit_fill=y_f, se_hit_fill=se_yf, t_hit_fill=t_yf, cluster_hit_fill=cl_yf,
                hit_unfill=y_u, se_hit_unfill=se_yu, t_hit_unfill=t_yu, cluster_hit_unfill=cl_yu,
                adverse_fill_unfill=adv, se_adverse=se_adv, t_adverse=t_adv, cluster_adverse=cl_adv,
                adverse_vs_all=(y_f - y_all) if nf > 0 else np.nan,
                roi_fill_maker=roi_f, se_roi_fill=se_roi_f, t_roi_fill=t_roi_f, cluster_roi_fill=cl_roi_f,
                roi_fill_fee0=roi_f0, se_roi_fill0=se_roi_f0, t_roi_fill0=t_roi_f0,
                mean_L=float(L.mean()), mean_ask60=float(ask.mean()),
                roi_ask_taker=np.nan, se_roi_ask=np.nan, t_roi_ask=np.nan,
            )
            add_ledger(rec)
            out.append(rec)
            if sport == 'ALL' and band == 'ALL':
                # also run FBQ-400 cell_stats bootstrap CI for the pooled row
                cs = mfs.cell_stats(x, lcol, fcol, B=500, seed=20261227, rate=FEE_MAKER, include_date=True)
                rec['fbq400_cell_stats'] = {
                    'point': cs['point'],
                    'ci_gid': cs.get('ci_gid'),
                    'ci_date': cs.get('ci_date'),
                }
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # verify JSONL sha + row count
    import hashlib
    raw = open(JSONL, 'rb').read()
    sha = hashlib.sha256(raw).hexdigest()
    rows = [json.loads(l) for l in raw.decode().splitlines()]
    print('JSONL rows:', len(rows), 'sha256:', sha)
    # cutoff guard: no rows on/after 2026-12-27
    bad = [r for r in rows if r['date'] >= '2026-12-27']
    print('rows with date >= 2026-12-27:', len(bad))
    assert len(bad) == 0
    df = load_jsonl()
    print('split counts:', df['split'].value_counts().to_dict())
    print('sport counts:', df['sport'].value_counts().to_dict())
    cal = run_calibration(df)

    hold = df[df['split'] == 'holdout'].copy()
    p = build_t60_panel(hold)
    t60 = run_t60(p)

    # train-selected cell: best train (sport, band) with n>=100 by hit_minus_mid
    train_cells = [r for r in cal if r['variant'].startswith('CAL|train|') and r['sport'] != 'ALL' and r['band'] != 'ALL' and r['n'] >= 100]
    best_train = max(train_cells, key=lambda r: r['hit_minus_mid']) if train_cells else None
    sel_info = None
    if best_train:
        sel_info = dict(rule='highest train hit-minus-mid, n>=100', train=best_train)
        for split in ['test', 'holdout']:
            r = calibration_cell(df, f'CAL_SELECTED|{split}|{best_train["sport"]}|{best_train["band"]}',
                                 split, best_train['sport'], best_train['band'],
                                 f'train-selected cell {best_train["sport"]}/{best_train["band"]}')
            if r:
                cal.append(r)
        sub = p[(p['sport'] == best_train['sport']) & (p['band60'] == best_train['band'])]
        if len(sub) > 0:
            r = fill_cell(sub, f'SELECTED_T60_MID|holdout|{best_train["sport"]}|{best_train["band"]}',
                          'fill_mid', 'L_mid', 'ALL', 'ALL', 't60_band')
            if r:
                t60.append(r)
        else:
            print('selected train cell has no holdout T-60 path rows:', best_train['sport'], best_train['band'])
    # same selection restricted to sports present in the Dec snapshot path
    path_sports = ['NBA', 'NCAAB', 'NHL', 'NFL']
    train_ps = [r for r in train_cells if r['sport'] in path_sports]
    best_ps = max(train_ps, key=lambda r: r['hit_minus_mid']) if train_ps else None
    if best_ps:
        sel_info = dict(sel_info or {}, path_sports_pick=best_ps)
        for split in ['test', 'holdout']:
            r = calibration_cell(df, f'CAL_SELECTED_PATHSPORT|{split}|{best_ps["sport"]}|{best_ps["band"]}',
                                 split, best_ps['sport'], best_ps['band'],
                                 f'train-selected path-covered cell {best_ps["sport"]}/{best_ps["band"]}')
            if r:
                cal.append(r)
        sub = p[(p['sport'] == best_ps['sport']) & (p['band60'] == best_ps['band'])]
        if len(sub) > 0:
            r = fill_cell(sub, f'SELECTED_PATHSPORT_T60_MID|holdout|{best_ps["sport"]}|{best_ps["band"]}',
                          'fill_mid', 'L_mid', 'ALL', 'ALL', 't60_band')
            if r:
                t60.append(r)

    shadow = run_shadow()

    # outcomes verification against results.jsonl (holdout tickers only, if available)
    outcome_check = {'checked': 0, 'mismatch': 0}
    try:
        res = {}
        with open(RESULTS) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if isinstance(r, dict) and r.get('ticker') and r.get('result') in ('yes', 'no'):
                    res[r['ticker']] = r['result']
        sub = hold.head(5000)
        for r in sub.itertuples(index=False):
            rr = res.get(r.kalshi_ticker)
            if rr is None:
                continue
            outcome_check['checked'] += 1
            expected = 1.0 if ((rr == r.side)) else 0.0
            if abs(expected - r.outcome_hit) > 1e-9:
                outcome_check['mismatch'] += 1
    except Exception as e:
        outcome_check['error'] = str(e)
    print('outcome_check:', outcome_check)

    ledger = pd.DataFrame(LEDGER)
    ledger.to_csv(WORK / 'fbq865_ledger.csv', index=False)

    summary = dict(
        inputs=dict(jsonl_rows=len(rows), jsonl_sha256=sha),
        split_counts=df['split'].value_counts().to_dict(),
        sport_counts=df['sport'].value_counts().to_dict(),
        holdout_join=dict(
            holdout_legs=int(len(hold)),
            joined_tickers=int(p['ticker'].nunique()) if len(p) else 0,
            t60_panel_legs=int(len(p)),
            t60_band_legs=int((p['band60'] != 'OUT').sum()) if len(p) else 0,
        ),
        outcome_check=outcome_check,
        selected_rule=({k: v for k, v in sel_info.items() if k not in ('train', 'path_sports_pick')} | {
            'train_mean_hit_minus_mid': sel_info['train']['hit_minus_mid'] if sel_info else None,
            'train_sport': sel_info['train']['sport'] if sel_info else None,
            'train_band': sel_info['train']['band'] if sel_info else None,
            'train_n': sel_info['train']['n'] if sel_info else None,
            'train_roi_mid': sel_info['train']['roi_mid_maker170'] if sel_info else None,
            'path_sports_sport': sel_info['path_sports_pick']['sport'] if sel_info and sel_info.get('path_sports_pick') else None,
            'path_sports_band': sel_info['path_sports_pick']['band'] if sel_info and sel_info.get('path_sports_pick') else None,
            'path_sports_train_mean_hit_minus_mid': sel_info['path_sports_pick']['hit_minus_mid'] if sel_info and sel_info.get('path_sports_pick') else None,
            'path_sports_train_n': sel_info['path_sports_pick']['n'] if sel_info and sel_info.get('path_sports_pick') else None,
        }) if sel_info else None,
        ledger_rows=int(len(ledger)),
        ledger_counts=ledger.groupby('section').size().to_dict() if len(ledger) else {},
        calibration=cal,
        t60_path=t60,
        shadow_sim=shadow,
    )
    (WORK / 'fbq865_results.json').write_text(json.dumps(summary, indent=1, default=str))
    print('ledger rows:', len(ledger), 'sections:', summary['ledger_counts'])

    # print compact main tables
    print('\n== CALIBRATION (ALL sports, ALL bands, by split) ==')
    for r in cal:
        if r['variant'].startswith('CAL|') and r['sport'] == 'ALL' and r['band'] == 'ALL':
            print(r['split'], 'n', r['n'], 'hit %.4f mid-gap %+.4f (t %.2f) ask-gap %+.4f (t %.2f) roi_mid %+.3f roi_ask %+.3f' % (
                r['hit'], r['hit_minus_mid'], r['t_hit_minus_mid'], r['hit_minus_ask'], r['t_hit_minus_ask'],
                r['roi_mid_maker170'], r['roi_ask_taker']))
    print('\n== T60 PATH PRIMARY (t60_band, MID, ALL sports) ==')
    for r in t60:
        if r['variant'].startswith('T60_MID|t60_band|ALL|'):
            print(r['variant'], 'n', r['n'], 'fill %.4f (se %.4f) hit_fill %.4f hit_unfill %.4f adv %+.4f (se %.4f t %.2f) roi_fill %+.3f' % (
                r['fill_rate'], r['se_fill'], r['hit_fill'], r['hit_unfill'], r['adverse_fill_unfill'], r['se_adverse'], r['t_adverse'], r['roi_fill_maker']))
    print('\n== SHADOW SIM (ALL sports) ==')
    for r in shadow:
        if r['sport'] == 'ALL' and r['band'] == 'ALL':
            print(r['variant'], 'n', r['n'], 'fill %.4f (se %.4f) hit_fill %.4f hit_unfill %.4f adv %+.4f (se %.4f t %.2f) roi_fill %+.3f' % (
                r['fill_rate'], r['se_fill'], r['hit_fill'], r['hit_unfill'], r['adverse_fill_unfill'], r['se_adverse'], r['t_adverse'], r['roi_fill_maker']))


if __name__ == '__main__':
    main()
