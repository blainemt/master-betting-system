#!/usr/bin/env python3
"""FBQ-AC1230-4: Settlement-rule asymmetry locks — strict walk-forward real-ask study.

Runs on Agent37 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).
Read-only on all inputs; no SQLite, no API calls, no bets.
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
if (IN / 'input').is_dir():
    IN = IN / 'input'
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20261230
B = 2000
FEE_PCT = 0.07
RFQ_CUT = 0.01
WARM_END = '2026-12-09'
OOS_START = '2026-12-10'
OOS_MIN_GAMES = 15
OOS_MIN_DATES = 14


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return None if (np.isnan(obj) or np.isinf(obj)) else float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def fee_rule(p):
    p = min(max(float(p), 0.0), 1.0)
    return math.ceil(FEE_PCT * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ''
    s = str(s).lower().strip().replace('.', ' ').replace("'", '').replace('-', ' ')
    import re
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return ' '.join([t for t in s.split() if t and t not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}])


def boot_mean(cluster, vals, B=B, seed=SEED):
    df = pd.DataFrame({'c': np.asarray(cluster), 'v': np.asarray(vals, float)})
    g = df.groupby('c', sort=True)['v'].agg(['sum', 'count']).to_numpy()
    if len(g) == 0:
        return None
    obs = float(g[:, 0].sum() / g[:, 1].sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(g), size=(B, len(g)))
    num = g[:, 0][idx].sum(axis=1)
    den = g[:, 1][idx].sum(axis=1)
    means = num / np.where(den > 0, den, np.nan)
    means = means[np.isfinite(means)]
    if len(means) == 0:
        return dict(mean=obs, ci_low=None, ci_high=None, p=None, n_clusters=int(len(g)))
    lo, hi = np.percentile(means, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(means <= 0)), float(np.mean(means >= 0)))
    return dict(mean=obs, ci_low=float(lo), ci_high=float(hi),
                p=min(1.0, float(p)), n_clusters=int(len(g)), n_obs=int(g[:, 1].sum()))


def boot_ratio(cluster, profit, cost, B=B, seed=SEED + 1):
    df = pd.DataFrame({'c': np.asarray(cluster), 'p': np.asarray(profit, float),
                       'cst': np.asarray(cost, float)})
    g = df.groupby('c', sort=True)[['p', 'cst']].sum().to_numpy()
    if len(g) == 0 or g[:, 1].sum() <= 0:
        return None
    obs = float(g[:, 0].sum() / g[:, 1].sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(g), size=(B, len(g)))
    ps = g[:, 0][idx].sum(axis=1)
    cs = g[:, 1][idx].sum(axis=1)
    rois = ps / np.where(cs > 0, cs, np.nan)
    rois = rois[np.isfinite(rois)]
    if len(rois) == 0:
        return dict(roi=obs, ci_low=None, ci_high=None, p=None, n_clusters=int(len(g)))
    lo, hi = np.percentile(rois, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(rois <= 0)), float(np.mean(rois >= 0)))
    return dict(roi=obs, ci_low=float(lo), ci_high=float(hi),
                p=min(1.0, float(p)), n_clusters=int(len(g)))


def boot_diff(cluster, profit_a, mask_a, profit_b, mask_b, B=B, seed=SEED + 7):
    ma = np.asarray(mask_a, float)
    mb = np.asarray(mask_b, float)
    df = pd.DataFrame({'c': np.asarray(cluster),
                       'num': profit_a * ma - profit_b * mb,
                       'den': ma + mb})
    g = df.groupby('c', sort=True)[['num', 'den']].sum().to_numpy()
    if len(g) == 0 or g[:, 1].sum() <= 0:
        return None
    obs = float(g[:, 0].sum() / g[:, 1].sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(g), size=(B, len(g)))
    ns = g[:, 0][idx].sum(axis=1)
    ds = g[:, 1][idx].sum(axis=1)
    vals = ns / np.where(ds > 0, ds, np.nan)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return dict(diff=obs, ci_low=None, ci_high=None, p=None, n_clusters=int(len(g)))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(vals <= 0)), float(np.mean(vals >= 0)))
    return dict(diff=obs, ci_low=float(lo), ci_high=float(hi),
                p=min(1.0, float(p)), n_clusters=int(len(g)))


def contrast_metrics(df, name, mask_a, mask_b):
    ask = df['ask'].to_numpy(float)
    hit = df['hit'].to_numpy(float)
    fee = np.array([fee_rule(x) for x in ask], float)
    profit = hit - ask - fee - RFQ_CUT
    ma = np.asarray(mask_a, bool)
    mb = np.asarray(mask_b, bool)
    gm = df['game_id'].astype(str).to_numpy()
    dt = df['et_date'].astype(str).to_numpy()
    return dict(
        contrast=name, n_a=int(ma.sum()), n_b=int(mb.sum()),
        games_a=int(len(np.unique(gm[ma]))), games_b=int(len(np.unique(gm[mb]))),
        dates_a=int(len(np.unique(dt[ma]))), dates_b=int(len(np.unique(dt[mb]))),
        net_a=float(profit[ma].mean()) if ma.any() else None,
        net_b=float(profit[mb].mean()) if mb.any() else None,
        gid=boot_diff(gm, profit, ma, profit, mb, seed=SEED + 11),
        date=boot_diff(dt, profit, ma, profit, mb, seed=SEED + 13),
    )


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    bh = np.empty(m, float)
    running = 1.0
    for i in range(m - 1, -1, -1):
        running = min(running, ranked[i] * m / (i + 1))
        bh[i] = running
    q = np.empty(m, float)
    q[order] = bh
    holm = np.empty(m, float)
    mx = 0.0
    for i in range(m):
        mx = max(mx, ranked[i] * (m - i))
        holm[i] = min(1.0, mx)
    h = np.empty(m, float)
    h[order] = holm
    return q, h


def cell_metrics(sub, name, family):
    n = int(len(sub))
    if n == 0:
        return dict(cell=name, family=family, n=0, games=0, dates=0)
    ask = sub['ask'].to_numpy(float)
    hit = sub['hit'].to_numpy(float)
    fee = np.array([fee_rule(x) for x in ask], float)
    cost = ask + fee + RFQ_CUT
    profit = hit - cost
    gm = sub['game_id'].astype(str).to_numpy()
    dt = sub['et_date'].astype(str).to_numpy()
    return dict(
        cell=name, family=family, n=n,
        games=int(len(np.unique(gm))), dates=int(len(np.unique(dt))),
        hit=float(hit.mean()), mean_ask=float(ask.mean()),
        mean_fee=float(fee.mean()), mean_cost=float(cost.mean()),
        gross_edge=float((hit - ask).mean()),
        net_edge=float(profit.mean()),
        roi=float(profit.sum() / cost.sum()),
        gid_net=boot_mean(gm, profit),
        date_net=boot_mean(dt, profit),
        gid_roi=boot_ratio(gm, profit, cost),
        date_roi=boot_ratio(dt, profit, cost),
    )


def main():
    audit = {}
    dec = pd.read_parquet(IN / 'dec_legs.parquet')
    f3 = pd.read_parquet(IN / 'f3_dec2026_legs.parquet', columns=['ticker', 'side', 'et_date'])
    f3['et_date'] = f3['et_date'].astype(str).str[:10]
    gd = pd.read_parquet(IN / 'game_drivers_dec.parquet')
    inj = pd.read_parquet(IN / 'injuries_dec.parquet')
    box = pd.read_parquet(IN / 'nba_box_dec.parquet')

    dec['et_date'] = dec['et_date'].astype(str).str[:10]
    dec['sport'] = dec['sport'].astype(str)
    dec['series'] = dec['series'].astype(str)
    dec['side'] = dec['side'].astype(str).str.lower()
    dec['game_id'] = dec['game_id'].astype(str)
    dec['player_norm'] = dec['player'].map(norm)
    dec['team'] = dec['team'].astype(str)
    dec['ask'] = pd.to_numeric(dec['ask'], errors='coerce')
    dec['hit'] = pd.to_numeric(dec['hit'], errors='coerce')
    dec['ts'] = pd.to_datetime(dec['snapshot_ts_utc'], utc=True, errors='coerce')
    dec['game_start'] = pd.to_datetime(dec['game_start_utc'], utc=True, errors='coerce')

    # ET slate audit (strict ET conversion of game_start_utc; never raw UTC slicing)
    gs = dec['game_start']
    et_from_start = gs.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    m_gs = gs.notna()
    audit['dec_rows'] = int(len(dec))
    audit['dec_et_dates'] = int(dec['et_date'].nunique())
    audit['dec_date_range'] = [str(dec['et_date'].min()), str(dec['et_date'].max())]
    audit['game_start_utc_nonnull_rate'] = float(m_gs.mean())
    audit['et_date_matches_et_converted_start'] = float((et_from_start[m_gs] == dec['et_date'][m_gs]).mean())
    audit['et_date_matches_naive_utc_slice'] = float((gs.dt.strftime('%Y-%m-%d')[m_gs] == dec['et_date'][m_gs]).mean())
    audit['f3_rows'] = int(len(f3))
    audit['f3_et_dates'] = int(f3['et_date'].nunique())
    audit['warm_dates'] = sorted(dec.loc[dec['et_date'] <= WARM_END, 'et_date'].unique().tolist())
    audit['oos_dates'] = sorted(dec.loc[dec['et_date'] >= OOS_START, 'et_date'].unique().tolist())
    audit['oos_rows'] = int((dec['et_date'] >= OOS_START).sum())
    audit['sports'] = dec['sport'].value_counts().to_dict()
    audit['series'] = dec['series'].value_counts().to_dict()

    # Pre-tip injury reports: latest report_ts <= snapshot_ts_utc on game_date (ET)
    inj['nn'] = inj['nn'].map(norm)
    inj['team'] = inj['team'].astype(str)
    inj['game_date'] = inj['game_date'].astype(str).str[:10]
    inj['report_ts'] = pd.to_datetime(inj['report_ts'], utc=True, errors='coerce')
    inj['status'] = inj['status'].astype(str)
    inj = inj[inj['status'].isin(['Questionable', 'Doubtful', 'Day-To-Day', 'GTD', 'Out'])].copy()
    # Fallback: use all reports on game_date if snapshot_ts_utc is missing (pre-tip slate report)
    inj_key = inj[['game_date', 'team', 'nn', 'report_ts', 'status']].drop_duplicates(
        ['game_date', 'team', 'nn', 'report_ts'], keep='last').copy()
    inj_key['ikey'] = inj_key['game_date'] + '|' + inj_key['team'] + '|' + inj_key['nn']
    inj_key = inj_key.sort_values('report_ts')
    dec = dec.reset_index(drop=True)
    dec['ikey'] = dec['game_date'] + '|' + dec['team'] + '|' + dec['player_norm']
    # strict pre-tip as-of join: latest injury report at or before the quote snapshot
    dec_sorted = dec.sort_values('ts', kind='mergesort').copy()
    left = dec_sorted[['ikey', 'ts']].dropna(subset=['ts']).copy()
    left['_row'] = left.index
    left = left.sort_values('ts', kind='mergesort')
    right = inj_key[['ikey', 'report_ts', 'status']].rename(columns={'report_ts': 'ts'})
    right = right.sort_values('ts', kind='mergesort')
    asof = pd.merge_asof(left, right, on='ts', by='ikey', direction='backward')
    dec['inj_report_pretip'] = pd.NA
    dec.loc[asof['_row'].to_numpy(), 'inj_report_pretip'] = asof['status'].to_numpy()
    # fallback for rows lacking quote timestamp: reports on or before scheduled start
    miss = dec['ts'].isna()
    if miss.any():
        gm = dec.loc[miss, ['ikey', 'game_start']].dropna(subset=['game_start']).copy()
        gm['_row'] = gm.index
        gm = gm.rename(columns={'game_start': 'ts'}).sort_values('ts', kind='mergesort')
        asof2 = pd.merge_asof(gm, right, on='ts', by='ikey', direction='backward')
        dec.loc[asof2['_row'].to_numpy(), 'inj_report_pretip'] = asof2['status'].to_numpy()
    dec['inj_report_all'] = dec['inj_report_pretip']
    prop_mask = dec['series'].isin(['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT'])
    audit['injury_join_prop_rate'] = float(dec.loc[prop_mask, 'inj_report_all'].notna().mean())
    audit['injury_pretip_QD_status_rows'] = int(dec.loc[prop_mask, 'inj_report_all'].fillna('').str.contains(
        'Questionable|Doubtful|Day-To-Day|GTD', case=False).sum())

    # Pre-tip Q/D/GTD from injury reports or dec_legs.injury_status
    st = dec['injury_status'].fillna('').astype(str).str.lower()
    ir = dec['inj_report_all'].fillna('').astype(str).str.lower()
    dec['q_dtd'] = (st.str.contains('questionable|day-to-day|day to day|doubtful|gtd') |
                    ir.str.contains('questionable|day-to-day|day to day|doubtful|gtd')).astype('int8')
    dec['is_out_report'] = (st.str.contains('out|injured') | ir.str.contains('out')).astype('int8')

    # Pre-tip B2B from strictly prior game dates (rest days <= 1)
    gd['game_date'] = gd['game_date'].astype(str).str[:10]
    gd['game_id'] = gd['game_id'].astype(str)
    rest = []
    for col in ['home_team', 'away_team']:
        sub = gd[['sport', col, 'game_date', 'game_id']].rename(columns={col: 'team'})
        sub = sub.dropna(subset=['team', 'game_date']).drop_duplicates(['sport', 'game_id', 'team'])
        sub = sub.sort_values(['sport', 'team', 'game_date'])
        sub['prev_date'] = sub.groupby(['sport', 'team'])['game_date'].shift(1)
        sub['rest_days'] = (pd.to_datetime(sub['game_date']) - pd.to_datetime(sub['prev_date'])).dt.days
        rest.append(sub[['sport', 'team', 'game_date', 'rest_days']])
    rest_df = pd.concat(rest, ignore_index=True)
    rest_df['b2b'] = (rest_df['rest_days'] <= 1).astype('int8')
    rest_df = rest_df.groupby(['sport', 'team', 'game_date'], as_index=False)['b2b'].max()
    dec = dec.merge(rest_df, on=['sport', 'team', 'game_date'], how='left')
    dec['b2b'] = dec['b2b'].fillna(0).astype('int8')

    # Pre-tip minutes/early-exit risk strictly from prior games (< et_date)
    box['game_date'] = box['game_date'].astype(str).str[:10]
    box['gid'] = box['game_id'].astype(str)
    box['pnorm'] = box['athlete_display_name'].map(norm)
    box['minutes'] = pd.to_numeric(box['minutes'], errors='coerce')
    box = box[['gid', 'game_date', 'pnorm', 'minutes', 'dnp', 'played']].drop_duplicates(['gid', 'pnorm'])
    box = box.sort_values(['pnorm', 'game_date'])
    grp = box.groupby('pnorm', sort=False)['minutes']
    box['prior_n'] = grp.transform(lambda s: s.shift(1).rolling(10, min_periods=3).count())
    box['prior_mean_min'] = grp.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    box['prior_std_min'] = grp.transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    box['prior_exit_rate'] = ((box['minutes'] <= 12) & (box['minutes'] > 0)).groupby(box['pnorm']).transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    bx = box[['gid', 'pnorm', 'minutes', 'dnp', 'played', 'prior_n', 'prior_mean_min',
              'prior_std_min', 'prior_exit_rate']].rename(columns={'gid': 'game_id', 'pnorm': 'player_norm'})
    bx = bx.drop_duplicates(['game_id', 'player_norm'])
    dec = dec.merge(bx, on=['game_id', 'player_norm'], how='left')
    # Rule-diff event flags from realized box
    dec['dnp_flag'] = (dec['dnp'] == True).astype('int8')
    dec['early_exit_box'] = ((dec['played'] == True) & (dec['minutes'] > 0) &
                             (dec['minutes'] <= 12) & (dec['prior_mean_min'] >= 15) &
                             (dec['minutes'] <= 0.65 * dec['prior_mean_min'])).astype('int8')
    dec['min_restrict_proxy'] = ((dec['q_dtd'] == 1) |
                                 ((dec['prior_mean_min'].notna()) & (dec['prior_mean_min'] <= 20) &
                                  (dec['prior_n'] >= 3))).astype('int8')

    # Pre-tip projected-close spread for OT likelihood: warm-up 33rd percentile of |spread| per sport
    gd['abs_spread'] = pd.to_numeric(gd['home_spread'], errors='coerce').abs()
    gmap = gd[['sport', 'game_id', 'abs_spread', 'ot_flag', 'total_line']].drop_duplicates(['sport', 'game_id'])
    dec = dec.merge(gmap, on=['sport', 'game_id'], how='left', suffixes=('', '_gd'))
    dec['ot_event'] = pd.to_numeric(dec['ot_flag'], errors='coerce').fillna(
        pd.to_numeric(dec['ot_flag_gd'], errors='coerce') if 'ot_flag_gd' in dec.columns else np.nan)
    warm = dec[dec['et_date'] <= WARM_END]
    ot_thr = {}
    for sp, g in warm.groupby('sport'):
        x = pd.to_numeric(g['abs_spread'], errors='coerce').dropna()
        ot_thr[sp] = float(x.quantile(0.33)) if len(x) else np.nan
    audit['close_spread_threshold_warmup_p33'] = ot_thr
    dec['ot_likely'] = (dec['abs_spread'].notna() &
                        (dec['abs_spread'] <= dec['sport'].map(ot_thr))).astype('int8')

    # Soccer-style DNP/scalar audit on real-Kalshi settled legs
    prop_series = ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT']
    is_prop = dec['series'].isin(prop_series)
    audit['prop_rows'] = int(is_prop.sum())
    audit['prop_box_match'] = float(dec.loc[is_prop, 'dnp'].notna().mean())
    audit['prop_dnp_events'] = int(dec.loc[is_prop, 'dnp_flag'].sum())
    audit['prop_q_dtd_rows'] = int(dec.loc[is_prop, 'q_dtd'].sum())
    audit['prop_q_dtd_games'] = int(dec.loc[is_prop & (dec['q_dtd'] == 1), 'game_id'].nunique())
    audit['prop_q_dtd_dates'] = int(dec.loc[is_prop & (dec['q_dtd'] == 1), 'et_date'].nunique())
    audit['prop_early_exit_box'] = int(dec.loc[is_prop, 'early_exit_box'].sum())
    audit['prot_series_rows'] = int(dec['series'].str.contains('PROT').sum())
    audit['ot_event_rows'] = int((dec['ot_event'] == 1).sum())
    audit['ot_likely_rows'] = int(dec['ot_likely'].sum())
    audit['q_dtd_by_sport'] = dec.groupby('sport')['q_dtd'].sum().to_dict()
    audit['b2b_by_sport'] = dec.groupby('sport')['b2b'].sum().to_dict()

    # ---- Pre-registered primary family (strict OOS Dec 10-27; 7 warm-up dates fit nothing) ----
    oos = dec[dec['et_date'] >= OOS_START].copy()
    warm_only = dec[dec['et_date'] <= WARM_END].copy()
    prop = dec['series'].isin(prop_series)
    fullgame = ~prop
    b35 = dec['ask'].between(0.35, 0.70)
    b80 = dec['ask'].between(0.80, 0.95)
    y = dec['side'] == 'yes'
    n = dec['side'] == 'no'

    cells = []
    # 1. Q/D/GTD props (hypothesis NO vs rule-implied YES)
    for band_name, bm in [('35_70', b35), ('80_95', b80)]:
        for side_name, sm in [('YES', y), ('NO', n)]:
            cells.append((f'QDTD_PROP_{side_name}_{band_name}', 'primary_pretip',
                          prop & (dec['q_dtd'] == 1) & bm & sm))
            cells.append((f'PLACEBO_NONQDTD_PROP_{side_name}_{band_name}', 'placebo',
                          prop & (dec['q_dtd'] == 0) & bm & sm))
    # 2. B2B props
    for band_name, bm in [('35_70', b35), ('80_95', b80)]:
        for side_name, sm in [('YES', y), ('NO', n)]:
            cells.append((f'B2B_PROP_{side_name}_{band_name}', 'primary_pretip',
                          prop & (dec['b2b'] == 1) & bm & sm))
            cells.append((f'PLACEBO_RESTED_PROP_{side_name}_{band_name}', 'placebo',
                          prop & (dec['b2b'] == 0) & bm & sm))
    # 3. Minutes-restriction / early-exit-risk props
    for band_name, bm in [('35_70', b35), ('80_95', b80)]:
        for side_name, sm in [('YES', y), ('NO', n)]:
            cells.append((f'MINRISK_PROP_{side_name}_{band_name}', 'primary_pretip',
                          prop & (dec['min_restrict_proxy'] == 1) & bm & sm))
            cells.append((f'PLACEBO_NORMIN_PROP_{side_name}_{band_name}', 'placebo',
                          prop & (dec['min_restrict_proxy'] == 0) & bm & sm))
    # 4. OT-likelihood (small projected-close spread) full-game legs
    for band_name, bm in [('35_70', b35), ('80_95', b80)]:
        for side_name, sm in [('YES', y), ('NO', n)]:
            cells.append((f'OTLIKE_FULL_{side_name}_{band_name}', 'primary_pretip',
                          fullgame & (dec['ot_likely'] == 1) & bm & sm))
            cells.append((f'PLACEBO_WIDESPREAD_FULL_{side_name}_{band_name}', 'placebo',
                          fullgame & (dec['ot_likely'] == 0) & bm & sm))
    # 5. Realized event populations (post-tip descriptive only; excluded from pre-tip trading family)
    for band_name, bm in [('35_70', b35), ('80_95', b80)]:
        cells.append((f'OTGAME_FULL_NO_{band_name}', 'descriptive_posttip',
                      fullgame & (dec['ot_event'] == 1) & bm & n))
        cells.append((f'PLACEBO_REGULATION_FULL_NO_{band_name}', 'placebo',
                      fullgame & (dec['ot_event'] == 0) & bm & n))
        for side_name, sm in [('YES', y), ('NO', n)]:
            cells.append((f'EARLYEXIT_PROP_{side_name}_{band_name}', 'descriptive_posttip',
                          prop & (dec['early_exit_box'] == 1) & bm & sm))

    results_oos, results_warm = [], []
    for name, fam, mask in cells:
        results_oos.append(cell_metrics(dec.loc[mask & (dec['et_date'] >= OOS_START)], name, fam))
        results_warm.append(cell_metrics(dec.loc[mask & (dec['et_date'] <= WARM_END)], name, fam))

    prim_idx = [i for i, c in enumerate(cells) if c[1] == 'primary_pretip']
    p_date = np.array([(results_oos[i].get('date_net') or {}).get('p', 1.0) for i in prim_idx], float)
    p_gid = np.array([(results_oos[i].get('gid_net') or {}).get('p', 1.0) for i in prim_idx], float)
    q_date, h_date = bh_holm(p_date)
    q_gid, h_gid = bh_holm(p_gid)
    oos_games = int(dec.loc[dec['et_date'] >= OOS_START, 'game_id'].nunique())
    oos_dates = int(dec.loc[dec['et_date'] >= OOS_START, 'et_date'].nunique())
    audit['oos_game_clusters'] = oos_games
    audit['oos_et_dates'] = oos_dates
    audit['heldout_sufficient'] = bool(oos_games >= OOS_MIN_GAMES and oos_dates >= OOS_MIN_DATES)
    for j, i in enumerate(prim_idx):
        results_oos[i]['bh_q_date'] = float(q_date[j])
        results_oos[i]['holm_p_date'] = float(h_date[j])
        results_oos[i]['bh_q_gid'] = float(q_gid[j])
        results_oos[i]['holm_p_gid'] = float(h_gid[j])
        results_oos[i]['sig_pos_both'] = bool(
            audit['heldout_sufficient'] and
            results_oos[i].get('gid_net', {}).get('ci_low', -1) > 0 and
            results_oos[i].get('date_net', {}).get('ci_low', -1) > 0 and
            results_oos[i]['bh_q_date'] <= 0.05 and results_oos[i]['holm_p_date'] <= 0.05 and
            results_oos[i]['bh_q_gid'] <= 0.05 and results_oos[i]['holm_p_gid'] <= 0.05)

    contrasts = [
        ('QDTD_YES_vs_NONQDTD_YES_35_70', prop & (dec['q_dtd'] == 1) & b35 & y,
         prop & (dec['q_dtd'] == 0) & b35 & y),
        ('QDTD_NO_vs_NONQDTD_NO_35_70', prop & (dec['q_dtd'] == 1) & b35 & n,
         prop & (dec['q_dtd'] == 0) & b35 & n),
        ('QDTD_YES_vs_NO_35_70', prop & (dec['q_dtd'] == 1) & b35 & y,
         prop & (dec['q_dtd'] == 1) & b35 & n),
        ('QDTD_YES_vs_NONQDTD_YES_80_95', prop & (dec['q_dtd'] == 1) & b80 & y,
         prop & (dec['q_dtd'] == 0) & b80 & y),
        ('QDTD_NO_vs_NONQDTD_NO_80_95', prop & (dec['q_dtd'] == 1) & b80 & n,
         prop & (dec['q_dtd'] == 0) & b80 & n),
        ('MINRISK_YES_vs_NONMIN_YES_35_70', prop & (dec['min_restrict_proxy'] == 1) & b35 & y,
         prop & (dec['min_restrict_proxy'] == 0) & b35 & y),
        ('MINRISK_NO_vs_NONMIN_NO_80_95', prop & (dec['min_restrict_proxy'] == 1) & b80 & n,
         prop & (dec['min_restrict_proxy'] == 0) & b80 & n),
        ('OTLIKE_NO_vs_WIDE_NO_80_95', fullgame & (dec['ot_likely'] == 1) & b80 & n,
         fullgame & (dec['ot_likely'] == 0) & b80 & n),
        ('OTLIKE_NO_vs_WIDE_NO_35_70', fullgame & (dec['ot_likely'] == 1) & b35 & n,
         fullgame & (dec['ot_likely'] == 0) & b35 & n),
    ]
    oos_mask = dec['et_date'] >= OOS_START
    contrasts_oos = [contrast_metrics(dec.loc[oos_mask], nm,
                                      ma.loc[oos_mask].to_numpy(bool),
                                      mb.loc[oos_mask].to_numpy(bool))
                     for nm, ma, mb in contrasts]
    cp_date = np.array([(x['date'] or {}).get('p', 1.0) for x in contrasts_oos], float)
    cp_gid = np.array([(x['gid'] or {}).get('p', 1.0) for x in contrasts_oos], float)
    cq_date, ch_date = bh_holm(cp_date)
    cq_gid, ch_gid = bh_holm(cp_gid)
    for j, x in enumerate(contrasts_oos):
        x['bh_q_date'] = float(cq_date[j]); x['holm_p_date'] = float(ch_date[j])
        x['bh_q_gid'] = float(cq_gid[j]); x['holm_p_gid'] = float(ch_gid[j])

    # Rule-diff event population counts (full panel + OOS)
    event_pop = {}
    for ev, m in [('prop_dnp', prop & (dec['dnp_flag'] == 1)),
                  ('prop_early_exit_box', prop & (dec['early_exit_box'] == 1)),
                  ('prot_series', dec['series'].str.contains('PROT')),
                  ('postponed_unresolved', dec['hit'].isna()),
                  ('fullgame_ot', fullgame & (dec['ot_event'] == 1)),
                  ('q_dtd_prop', prop & (dec['q_dtd'] == 1)),
                  ('b2b_prop', prop & (dec['b2b'] == 1)),
                  ('min_restrict_prop', prop & (dec['min_restrict_proxy'] == 1)),
                  ('ot_likely_fullgame', fullgame & (dec['ot_likely'] == 1))]:
        event_pop[ev] = dict(
            n_all=int(m.sum()), games_all=int(dec.loc[m, 'game_id'].nunique()),
            dates_all=int(dec.loc[m, 'et_date'].nunique()),
            n_oos=int((m & (dec['et_date'] >= OOS_START)).sum()),
            games_oos=int(dec.loc[m & (dec['et_date'] >= OOS_START), 'game_id'].nunique()),
            dates_oos=int(dec.loc[m & (dec['et_date'] >= OOS_START), 'et_date'].nunique()))

    # Direct scalar settlement test: DNP / early-exit realized hit values
    scalar_audit = {}
    for ev, m in [('dnp', prop & (dec['dnp_flag'] == 1)),
                  ('early_exit_box', prop & (dec['early_exit_box'] == 1))]:
        z = dec.loc[m]
        scalar_audit[ev] = dict(
            n=int(len(z)),
            by_side={s: dict(n=int(len(z[z['side'] == s])),
                             hit_mean=float(z.loc[z['side'] == s, 'hit'].mean()) if len(z[z['side'] == s]) else None,
                             ask_mean=float(z.loc[z['side'] == s, 'ask'].mean()) if len(z[z['side'] == s]) else None)
                     for s in ['yes', 'no']})

    out = dict(audit=audit, event_population=event_pop, scalar_audit=scalar_audit,
               primary_family_size=len(prim_idx), contrast_family_size=len(contrasts_oos),
               cells_oos=results_oos, cells_warmup=results_warm, contrasts_oos=contrasts_oos)
    (OUT / 'study_results.json').write_text(json.dumps(clean(out), indent=2))
    print(json.dumps(dict(audit=audit, event_population=event_pop, scalar_audit=scalar_audit), indent=2))
    print('\n--- CONTRASTS (OOS, BH/Holm) ---')
    for x in contrasts_oos:
        dd = x['date'] or {}; gg = x['gid'] or {}
        print(f"{x['contrast']:36s} n={x['n_a']:5d}/{x['n_b']:5d} diff={dd.get('diff',0)*100:+.2f}c "
              f"dateCI=[{dd.get('ci_low',0)*100:+.2f},{dd.get('ci_high',0)*100:+.2f}] "
              f"gidCI=[{gg.get('ci_low',0)*100:+.2f},{gg.get('ci_high',0)*100:+.2f}] "
              f"p_d={dd.get('p')} q={x['bh_q_date']:.4f} holm={x['holm_p_date']:.4f}")
    print('\n--- TOP OOS CELLS (primary_pretip, n>=100) ---')
    for r in sorted([x for x in results_oos if x['family'] == 'primary_pretip' and x.get('n', 0) >= 100],
                    key=lambda x: -(x.get('net_edge') or -9))[:20]:
        dn = r.get('date_net') or {}
        gn = r.get('gid_net') or {}
        print(f"{r['cell']:36s} n={r['n']:6d} g={r['games']:4d} d={r['dates']:2d} "
              f"hit={r['hit']:.4f} ask={r['mean_ask']:.4f} net={r['net_edge']*100:+.2f}c "
              f"roi={r['roi']*100:+.2f}% dateCI=[{dn.get('ci_low',0)*100:+.2f},{dn.get('ci_high',0)*100:+.2f}] "
              f"p_d={dn.get('p'):.4f} q={r.get('bh_q_date'):.4f} holm={r.get('holm_p_date'):.4f} "
              f"suf={r.get('heldout_sufficient')} sig+={r.get('sig_pos_both')}")


if __name__ == '__main__':
    main()
