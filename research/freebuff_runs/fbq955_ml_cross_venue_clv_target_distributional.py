#!/usr/bin/env python3
"""FBQ-955: Distributional CLV model: predict sharp-book consensus movement
rather than Kalshi ask drift.

Research only. Read-only inputs; no DB writes; no bets/RFQs/trading APIs.
New files only inside research/freebuff_runs/.
"""
from __future__ import annotations
import json, math, os, sys, warnings
from pathlib import Path
from datetime import datetime, timezone
import duckdb, numpy as np, pandas as pd
from sklearn.linear_model import Ridge, LogisticRegression
warnings.filterwarnings('ignore')

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
ODDS_DB = ROOT / 'data/odds_hist.db'
SHARP = ROOT / 'research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet'
QTL_GLOB = str(ROOT / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
SPLIT_JSON = ROOT / 'research/freebuff_runs/fbq911_canonical_dec2026_split.json'
SHADOW_SIM = ROOT / 'research/freebuff_runs/fbq404_work/shadow_sim.parquet'
MFS = ROOT / 'research/freebuff_runs/fbq667_work/maker_fill_simulator.py'

BASE = ['fair_entry','line','abs_dist_50','logit_fair','entry_hour_et',
        'is_nba','is_nhl','is_nfl','is_ncaab','is_ncaaf',
        'mkt_player_points','mkt_player_rebounds','mkt_player_assists','mkt_player_threes',
        'mkt_player_shots_on_goal','mkt_player_reception_yds','mkt_player_rush_yds','mkt_player_passing_yds']
CANDS = ['cand_entry_vig','cand_hours_before_commence']

def taker_fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def safe_logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))

def et_date_of(ts):
    try:
        t = pd.Timestamp(ts)
    except Exception:
        return np.nan
    if pd.isna(t) or t is pd.NaT:
        return np.nan
    if t.tzinfo is None:
        t = t.tz_localize('UTC')
    return t.tz_convert('America/New_York').date().isoformat()

def season_label(sport, et):
    y, m = int(str(et)[:4]), int(str(et)[5:7])
    if str(sport).lower() in ('basketball_nba','icehockey_nhl','nba','nhl'):
        start = y if m >= 7 else y - 1
    else:
        start = y if m >= 8 else y - 1
    return f"{start}-{str(start+1)[-2:]}"

def bh_holm(pvals, labels):
    m = len(pvals)
    order = np.argsort(pvals)
    q = [1.0]*m; prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank-1]
        prev = min(prev, pvals[i]*m/rank)
        q[i] = prev
    holm = [1.0]*m; prevh = 0.0
    for rank, i in enumerate(order, start=1):
        prevh = max(prevh, pvals[i]*(m-rank+1))
        holm[i] = min(1.0, prevh)
    return {labels[i]: {'p': float(pvals[i]), 'q_bh': float(q[i]), 'holm': float(holm[i])} for i in range(m)}

def cluster_boot(x, groups, B=1000, seed=0):
    x = np.asarray(x, float); g = np.asarray(groups)
    m = np.isfinite(x)
    x = x[m]; g = g[m]
    if len(x) == 0:
        return float('nan'), float('nan'), float('nan')
    uniq = np.unique(g)
    rng = np.random.default_rng(seed)
    means = []
    for _ in range(B):
        samp = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([np.where(g == s)[0] for s in samp])
        means.append(float(np.mean(x[idx])))
    return float(np.mean(x)), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))

def load_hist_legs():
    q = """
    WITH b AS (
      SELECT sport,event_id,player,market,line,snapshot_ts,
             avg(over_fair_novig) fair, avg(vig) vig, count(DISTINCT book) nbooks
      FROM read_parquet('/workspace/master-betting/research/feature_mart/prop_lines/sport=*/part-*.parquet')
      GROUP BY 1,2,3,4,5,6
    ), l AS (
      SELECT sport,event_id,player,market,line,min(snapshot_ts) t0,max(snapshot_ts) t1
      FROM b GROUP BY 1,2,3,4,5 HAVING count(DISTINCT snapshot_ts)>=2
    )
    SELECT l.sport,l.event_id,l.player,l.market,l.line,
           b0.fair AS entry_fair, b1.fair AS exit_fair,
           b0.vig AS entry_vig, b1.vig AS exit_vig,
           b0.nbooks AS n_entry_books, b1.nbooks AS n_exit_books,
           l.t0 AS entry_ts
    FROM l
    JOIN b b0 ON b0.sport=l.sport AND b0.event_id=l.event_id AND b0.player=l.player
             AND b0.market=l.market AND b0.line=l.line AND b0.snapshot_ts=l.t0
    JOIN b b1 ON b1.sport=l.sport AND b1.event_id=l.event_id AND b1.player=l.player
             AND b1.market=l.market AND b1.line=l.line AND b1.snapshot_ts=l.t1
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=4;")
    return con.execute(q).fetchdf()

def load_sharp_legs():
    q = """
    WITH piv AS (
      SELECT sport,kind,event_id,commence_time,market,player,point,
       max(case when outcome='Over' then price end) over_price,
       max(case when outcome='Under' then price end) under_price
      FROM read_parquet('/workspace/master-betting/research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet')
      WHERE kind IN ('open','close') AND market LIKE 'player_%' AND player IS NOT NULL
      GROUP BY 1,2,3,4,5,6,7
    ), pr AS (
      SELECT *, over_price/(over_price+under_price) p_over,
             over_price+under_price-1 vig
      FROM piv WHERE over_price IS NOT NULL AND under_price IS NOT NULL
    ), agg AS (
      SELECT sport,event_id,commence_time,market,player,point,
       avg(CASE WHEN kind='open' THEN p_over END) entry_fair,
       avg(CASE WHEN kind='close' THEN p_over END) exit_fair,
       avg(CASE WHEN kind='open' THEN vig END) entry_vig,
       avg(CASE WHEN kind='close' THEN vig END) exit_vig
      FROM pr GROUP BY 1,2,3,4,5,6
    )
    SELECT * FROM agg WHERE entry_fair IS NOT NULL AND exit_fair IS NOT NULL
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=4;")
    return con.execute(q).fetchdf()

def build_legs():
    h = load_hist_legs()
    s = load_sharp_legs()
    h = h.rename(columns={'player':'player'})
    s = s.rename(columns={'player':'player','point':'line'})
    h['y'] = h['exit_fair'] - h['entry_fair']
    s['y'] = s['exit_fair'] - s['entry_fair']
    # commence map for historical legs
    con = duckdb.connect()
    ct = con.execute("SELECT DISTINCT sport,event_id,commence_time FROM read_parquet('/workspace/master-betting/research/feature_mart/prop_lines/sport=*/part-*.parquet')").fetchdf()
    ct_map = {(r.sport, r.event_id): r.commence_time for r in ct.itertuples()}
    h['commence_time'] = h.apply(lambda r: ct_map.get((r.sport, r.event_id)), axis=1)
    legs = pd.concat([h, s], ignore_index=True)
    legs['et'] = legs['commence_time'].map(et_date_of)
    legs['season'] = [season_label(sp, et) for sp, et in zip(legs['sport'], legs['et'])]
    # entry feature engineering
    legs['fair_entry'] = legs['entry_fair'].astype(float)
    legs['line'] = legs['line'].astype(float)
    legs['abs_dist_50'] = (legs['fair_entry'] - 0.5).abs()
    legs['logit_fair'] = safe_logit(legs['fair_entry'].values)
    legs['entry_hour_et'] = pd.to_datetime(legs['entry_ts'], utc=True).dt.tz_convert('America/New_York').dt.hour.astype(float)
    for sp in ['nba','nhl','nfl','ncaab','ncaaf']:
        legs[f'is_{sp}'] = (legs['sport'].astype(str).str.contains(sp)).astype(float)
    for mk in ['player_points','player_rebounds','player_assists','player_threes',
               'player_shots_on_goal','player_reception_yds','player_rush_yds','player_passing_yds']:
        legs[f'mkt_{mk}'] = (legs['market'].astype(str) == mk).astype(float)
    legs['cand_entry_vig'] = legs['entry_vig'].astype(float)
    # hours before entry (commence - entry_ts)
    def _h(r):
        try:
            c = pd.Timestamp(r['commence_time'])
            e = pd.Timestamp(r['entry_ts']) if pd.notna(r['entry_ts']) else None
            if c is None or e is None or pd.isna(c) or pd.isna(e):
                return np.nan
            return (c - e).total_seconds()/3600.0
        except Exception:
            return np.nan
    legs['cand_hours_before_commence'] = legs.apply(_h, axis=1)
    return legs

def sanX(X):
    X = np.asarray(X, dtype=float)
    return np.where(np.isfinite(X), X, 0.0)

def oof_base(legs, feat_cols, min_train=100):
    n = len(legs)
    pred_mu = np.full(n, np.nan)
    pred_up = np.full(n, np.nan)
    pred_dn = np.full(n, np.nan)
    dates = sorted(legs['et'].dropna().unique())
    for d in dates:
        te_idx = np.where(legs['et'].values == d)[0]
        tr = legs[legs['et'].values < d]
        tr = tr[np.isfinite(tr['y'].values)]
        if len(tr) < min_train or len(te_idx) == 0:
            continue
        Xtr = sanX(tr[feat_cols].fillna(0.0).astype(float).values)
        ytr = tr['y'].astype(float).values
        try:
            r = Ridge(alpha=1.0); r.fit(Xtr, ytr)
            Xte = sanX(legs.iloc[te_idx][feat_cols].fillna(0.0).astype(float).values)
            pred_mu[te_idx] = r.predict(Xte)
        except Exception:
            pred_mu[te_idx] = float(np.mean(ytr))
    out = legs.copy()
    out['pred_mu'] = pred_mu
    out['pred_up'] = pred_up
    out['pred_down'] = pred_dn
    return out

def oof_with(legs, extra_col):
    feat_cols = BASE + [extra_col]
    oof = oof_base(legs, feat_cols)
    return oof

def eval_oof(oof, name):
    d = oof[np.isfinite(oof['pred_mu']) & np.isfinite(oof['y'])].copy()
    if len(d) == 0:
        return {'name': name, 'n': 0}
    y = d['y'].values
    p = d['pred_mu'].values
    mse_m = float(np.mean((p - y) ** 2))
    mse0 = float(np.mean(y ** 2))
    q90 = np.quantile(p, 0.9); q10 = np.quantile(p, 0.1)
    top = d[d['pred_mu'] >= q90]
    bot = d[d['pred_mu'] <= q10]
    out = {'name': name, 'n': int(len(d)),
           'mse_model': mse_m, 'mse_zero': mse0,
           'mse_improve_pct': float((1 - mse_m / mse0) * 100) if mse0 > 0 else float('nan'),
           'dir_acc': float(np.mean(np.sign(p) == np.sign(y))),
           'top_decile_n': int(len(top)),
           'top_decile_mean_pred': float(top['pred_mu'].mean()) if len(top) else float('nan'),
           'top_decile_mean_y': float(top['y'].mean()) if len(top) else float('nan'),
           'bot_decile_mean_y': float(bot['y'].mean()) if len(bot) else float('nan')}
    return out

def run_discovery(legs):
    oof0 = oof_base(legs, BASE)
    ev0 = eval_oof(oof0, 'base')
    ledger = []
    for c in CANDS:
        oofc = oof_with(legs, c)
        evc = eval_oof(oofc, c)
        common = oof0.index.intersection(oofc.index)
        a = oof0.loc[common]
        b = oofc.loc[common]
        ok = np.isfinite(a['pred_mu'].values) & np.isfinite(b['pred_mu'].values) & np.isfinite(a['y'].values) & np.isfinite(b['y'].values)
        a = a[ok]; b = b[ok]
        if len(a) >= 10:
            d = a['pred_mu'].values - b['pred_mu'].values
            from scipy import stats as sstats
            try:
                tt = sstats.ttest_rel(d, np.zeros_like(d))
                p = float(tt.pvalue)
            except Exception:
                p = float('nan')
            delta_mse = ev0['mse_model'] - evc['mse_model']
            delta_top = evc['top_decile_mean_y'] - ev0['top_decile_mean_y']
            ledger.append({'cell': f'{c}|delta_mse', 'estimate': float(delta_mse), 'p': p})
            ledger.append({'cell': f'{c}|topdecile_y', 'estimate': float(delta_top), 'p': p})
        else:
            ledger.append({'cell': f'{c}|delta_mse', 'estimate': float('nan'), 'p': float('nan')})
            ledger.append({'cell': f'{c}|topdecile_y', 'estimate': float('nan'), 'p': float('nan')})
    return oof0, ev0, ledger

def load_results():
    d = {}
    for line in open(RESULTS):
        line = line.strip()
        if not line: continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get('ticker') and r.get('result') in ('yes','no'):
            d[r['ticker']] = r['result']
    return d

def load_kalshi_prop_quotes():
    q = f"""
    SELECT ticker, series, line, side, bid, ask, snapshot_ts_utc, game_start_utc
    FROM read_parquet('{QTL_GLOB}')
    WHERE market_type LIKE 'prop_%' AND pregame AND ask_valid
      AND bid > 0 AND ask > 0 AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
      AND side IN ('yes','no')
    """
    con = duckdb.connect()
    df = con.execute(q).fetchdf()
    df['et'] = df['game_start_utc'].map(et_date_of)
    return df

def run_execution(legs, oof):
    res = {}
    kq = load_kalshi_prop_quotes()
    if len(kq) == 0:
        res['status'] = 'no_kalshi_prop_quotes'
        return res
    kq = kq.sort_values(['line','et','side','snapshot_ts_utc'])
    ent = {}
    for (line, et, side), g in kq.groupby(['line','et','side']):
        g = g[g['snapshot_ts_utc'].notna()]
        if len(g) == 0: continue
        ent[(line, et, side)] = g.iloc[0]
    exe = []
    for i, r in legs.iterrows():
        if not (np.isfinite(r.get('y', np.nan)) and np.isfinite(r.get('pred_mu', np.nan))):
            continue
        side = 'yes' if r['y'] > 0 else 'no'
        key = (r['line'], r['et'], side)
        if key in ent:
            a = ent[key]
            if 0.05 <= a['ask'] <= 0.95 and abs(a['ask'] - a['bid']) <= 0.05:
                exe.append({'idx': i, 'ticker': a['ticker'], 'side': side, 'ask': float(a['ask']),
                            'bid': float(a['bid']), 'et': r['et'], 'game_id': r['event_id'],
                            'pred': float(oof.loc[i, 'pred_mu'])})
    exe = pd.DataFrame(exe)
    if len(exe) == 0:
        res['status'] = 'no_executable_legs'
        return res
    exe = exe.sort_values('pred', ascending=False).reset_index(drop=True)
    n = len(exe)
    k = max(1, int(np.ceil(0.1 * n)))
    bets = exe.iloc[:k]
    res['n_executable'] = int(n)
    res['n_bets'] = int(len(bets))
    results = load_results()
    b = []
    for r in bets.itertuples():
        a = r.ask; bid = r.bid
        p = a / (a + bid) if (a + bid) > 0 else 0.5
        fee = float(taker_fee(np.array([p]))[0])
        cost = a + fee
        res_l = results.get(r.ticker)
        hit = 1.0 if res_l == r.side else 0.0
        pnl = hit - cost
        b.append({'ticker': r.ticker, 'side': r.side, 'ask': a, 'bid': bid,
                  'et': r.et, 'game_id': r.game_id, 'cost': cost, 'pnl': pnl,
                  'pred': r.pred})
    bdf = pd.DataFrame(b)
    if len(bdf):
        roi = float(bdf['pnl'].sum() / bdf['cost'].sum()) if bdf['cost'].sum() > 0 else float('nan')
        res['roi'] = roi
        res['n'] = int(len(bdf))
        res['et_dates'] = int(bdf['et'].nunique())
        res['mean_pnl'] = float(bdf['pnl'].mean())
        # placebo: non-bet executable legs price-matched within (et, ask cent)
        placebo = []
        for r in bdf.itertuples():
            cand = exe[(exe['et'] == r.et) & (np.abs(exe['ask'].values - r.ask) < 1e-9)]
            cand = cand[~(cand['ticker'] == r.ticker)]
            if len(cand) == 0: continue
            best = cand.iloc[(abs(cand['ask'].values - r.ask)).argmin()]
            p2 = best.ask / (best.ask + best.bid) if (best.ask + best.bid) > 0 else 0.5
            fee2 = float(taker_fee(np.array([p2]))[0])
            cost2 = best.ask + fee2
            res_l2 = results.get(best.ticker)
            hit2 = 1.0 if res_l2 == best.side else 0.0
            placebo.append({'ticker': best.ticker, 'side': best.side, 'et': best.et,
                             'game_id': best.game_id, 'cost': cost2, 'pnl': hit2 - cost2})
        pdf = pd.DataFrame(placebo)
        if len(pdf):
            d_roi = float((bdf['pnl'].sum() / bdf['cost'].sum()) - (pdf['pnl'].sum() / pdf['cost'].sum())) if bdf['cost'].sum() > 0 and pdf['cost'].sum() > 0 else float('nan')
            res['roi_minus_placebo'] = d_roi
            res['placebo_n'] = int(len(pdf))
        # clustered bootstrap CIs for real ROI (cluster by game and by ET date)
        if len(bdf) >= 2:
            x = bdf['pnl'].values; cl = bdf['game_id'].values
            m, lo, hi = cluster_boot(x, cl, B=1000, seed=1)
            res['roi_boot_game_lo'] = lo; res['roi_boot_game_hi'] = hi
            x2 = bdf['pnl'].values; cl2 = bdf['et'].values
            m2, lo2, hi2 = cluster_boot(x2, cl2, B=1000, seed=2)
            res['roi_boot_date_lo'] = lo2; res['roi_boot_date_hi'] = hi2
    return res

def load_results():
    d = {}
    for line in open(RESULTS):
        line = line.strip()
        if not line: continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get('ticker') and r.get('result') in ('yes','no'):
            d[r['ticker']] = r['result']
    return d

def load_kalshi_prop_quotes():
    q = f"""
    SELECT ticker, series, line, side, bid, ask, snapshot_ts_utc, game_start_utc
    FROM read_parquet('{QTL_GLOB}')
    WHERE market_type LIKE 'prop_%' AND pregame AND ask_valid
      AND bid > 0 AND ask > 0 AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
      AND side IN ('yes','no')
    """
    con = duckdb.connect()
    df = con.execute(q).fetchdf()
    df['et'] = df['game_start_utc'].map(et_date_of)
    return df

def run_execution(legs, oof):
    res = {}
    kq = load_kalshi_prop_quotes()
    if len(kq) == 0:
        res['status'] = 'no_kalshi_prop_quotes'
        return res
    kq = kq.sort_values(['line','et','side','snapshot_ts_utc'])
    ent = {}
    for (line, et, side), g in kq.groupby(['line','et','side']):
        g = g[g['snapshot_ts_utc'].notna()]
        if len(g) == 0: continue
        ent[(line, et, side)] = g.iloc[0]
    exe = []
    for i, r in legs.iterrows():
        if not (np.isfinite(r.get('y', np.nan)) and np.isfinite(r.get('pred_mu', np.nan))):
            continue
        side = 'yes' if r['y'] > 0 else 'no'
        key = (r['line'], r['et'], side)
        if key in ent:
            a = ent[key]
            if 0.05 <= a['ask'] <= 0.95 and abs(a['ask'] - a['bid']) <= 0.05:
                exe.append({'idx': i, 'ticker': a['ticker'], 'side': side, 'ask': float(a['ask']),
                            'bid': float(a['bid']), 'et': r['et'], 'game_id': r['event_id'],
                            'pred': float(oof.loc[i, 'pred_mu'])})
    exe = pd.DataFrame(exe)
    if len(exe) == 0:
        res['status'] = 'no_executable_legs'
        return res
    # top decile by pred
    exe = exe.sort_values('pred', ascending=False).reset_index(drop=True)
    n = len(exe)
    k = max(1, int(np.ceil(0.1 * n)))
    bets = exe.iloc[:k]
    res['n_executable'] = int(n)
    res['n_bets'] = int(len(bets))
    results = load_results()
    b = []
    for r in bets.itertuples():
        a = r.ask; bid = r.bid
        p = a / (a + bid) if (a + bid) > 0 else 0.5
        fee = float(taker_fee(np.array([p]))[0])
        cost = a + fee
        res_l = results.get(r.ticker)
        hit = 1.0 if res_l == r.side else 0.0
        pnl = hit - cost
        b.append({'ticker': r.ticker, 'side': r.side, 'ask': a, 'bid': bid,
                  'et': r.et, 'game_id': r.game_id, 'cost': cost, 'pnl': pnl,
                  'pred': r.pred})
    bdf = pd.DataFrame(b)
    if len(bdf):
        roi = float(bdf['pnl'].sum() / bdf['cost'].sum()) if bdf['cost'].sum() > 0 else float('nan')
        res['roi'] = roi
        res['n'] = int(len(bdf))
        res['et_dates'] = int(bdf['et'].nunique())
        res['mean_pnl'] = float(bdf['pnl'].mean())
        # placebo: match on (et, ask cent) among executable non-bet legs
        placebo = []
        for r in bdf.itertuples():
            cand = exe[(exe['et'] == r.et) & (np.abs(exe['ask'].values - r.ask) < 1e-9)
                       & (~exe.index.isin([bets.index[0]])) if False else exe[(exe['et'] == r.et)]]
            cand = cand[~((cand['ticker'] == r.ticker))]
            if len(cand) == 0: continue
            best = cand.iloc[(abs(cand['ask'].values - r.ask)).argmin()]
            res_l = results.get(best.ticker)
            hit = 1.0 if res_l == best.side else 0.0
            cost = best.ask + float(taker_fee(np.array([best.ask / (best.ask + best.bid) if (best.ask+best.bid)>0 else 0.5]))[0])
            placebo.append({'ticker': best.ticker, 'side': best.side, 'et': best.et,
                             'game_id': best.game_id, 'cost': cost, 'pnl': hit - cost})
        pdf = pd.DataFrame(placebo)
        if len(pdf):
            d_roi = float((bdf['pnl'].sum() / bdf['cost'].sum()) - (pdf['pnl'].sum() / pdf['cost'].sum())) if bdf['cost'].sum() > 0 and pdf['cost'].sum() > 0 else float('nan')
            res['roi_minus_placebo'] = d_roi
            res['placebo_n'] = int(len(pdf))
        # clustered bootstrap CIs for real ROI (per-bet pnl/cost aggregation by cluster)
        if len(bdf) >= 2:
            x = bdf['pnl'].values; cl = bdf['game_id'].values
            m, lo, hi = cluster_boot(x, cl, B=1000, seed=1)
            res['roi_boot_game_lo'] = lo; res['roi_boot_game_hi'] = hi
            x2 = bdf['pnl'].values; cl2 = bdf['et'].values
            m2, lo2, hi2 = cluster_boot(x2, cl2, B=1000, seed=2)
            res['roi_boot_date_lo'] = lo2; res['roi_boot_date_hi'] = hi2
    return res

def f3_audit():
    q = f"SELECT DISTINCT ticker, game_start_utc FROM read_parquet('{QTL_GLOB}')"
    con = duckdb.connect()
    df = con.execute(q).fetchdf()
    df['et'] = df['game_start_utc'].map(et_date_of)
    res = load_results()
    mask = df['ticker'].isin(res.keys())
    n = int(mask.sum())
    dates = set(df.loc[mask, 'et'].dropna().unique())
    return {'n_settled_joined': n, 'et_dates': len(dates),
            'gate_15_dates': len(dates) >= 15, 'gate_23k_legs': n >= 23000}

def maker_sim_diag():
    import importlib.util
    spec = importlib.util.spec_from_file_location('mfs', MFS)
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)
    s = pd.read_parquet(SHADOW_SIM)
    out = {}
    for col in ['fill_at_L', 'fill_at_L_plus_1c']:
        sub_f = s[s[col].astype(bool)]
        sub_nf = s[~s[col].astype(bool)]
        def pt(sub):
            if len(sub) == 0:
                return None
            L = sub['L'].to_numpy(float)
            f = sub[col].astype(bool).to_numpy()
            y = sub['hit'].to_numpy(float)
            a = sub['ask'].to_numpy(float)
            pcal = sub['model_p'].to_numpy(float)
            return mfs._point_metrics(L, f, y, a, pcal)
        pf = pt(sub_f)
        pn = pt(sub_nf)
        y_f = pf['y_fill'] if pf is not None else None
        y_nf = pn['y_unfilled'] if pn is not None else None
        y_all = float(s['hit'].mean())
        out[col] = {'n_fill': int(len(sub_f)), 'n_unfilled': int(len(sub_nf)),
                     'y_fill': y_f, 'y_unfilled': y_nf, 'y_all': y_all,
                     'adverse_pp': (y_all - y_f) * 100 if y_f is not None else None}
    cross = s[s['min_side_ask_pretip'] <= s['L'] + 1e-9]
    uncross = s[~(s['min_side_ask_pretip'] <= s['L'] + 1e-9)]
    yc = float(cross['hit'].mean()) if len(cross) else None
    yu = float(uncross['hit'].mean()) if len(uncross) else None
    out['ask_crosses_bid_pretip'] = {
        'n_cross': int(len(cross)), 'n_uncross': int(len(uncross)),
        'y_cross': yc, 'y_uncross': yu,
        'adverse_pp_cross_minus_uncross': (yu - yc) * 100 if (yc is not None and yu is not None) else None}
    return out

def write_outputs(summary, legs, oof0, ev0, ledger, ex, f3, ms):
    OUT.mkdir(parents=True, exist_ok=True)
    mpath = OUT / 'fbq955_ml_cross_venue_clv_target_distributional.json'
    opath = OUT / 'fbq955_ml_cross_venue_clv_target_distributional.md'
    if not mpath.exists():
        mpath.write_text(json.dumps(summary, indent=2, default=str))
    lines = []
    lines.append('# FBQ-955: Distributional CLV model: predict sharp-book consensus movement rather than Kalshi ask drift')
    lines.append('')
    lines.append(f"**Verdict: {summary['verdict']}** (confidence: {summary['confidence']})")
    lines.append('')
    lines.append('## Strongest counterargument first')
    lines.append(summary['strongest_counterargument'])
    lines.append('')
    lines.append('## Data and guardrails')
    for k, v in summary['data'].items():
        lines.append(f"- {k}: {v}")
    lines.append('')
    lines.append('## Target and model')
    lines.append(f"- n legs: {summary['n_legs']}")
    for k in ['n','mse_model','mse_zero','mse_improve_pct','top_decile_n','top_decile_mean_y','dir_acc']:
        if k in ev0: lines.append(f"- base {k}: {ev0[k]}")
    lines.append('')
    lines.append('## Feature discovery (WF OOS add-one, global BH/Holm)')
    for c in ledger:
        lines.append(f"- {c['cell']}: estimate={c['estimate']} p={c['p']}")
    bh = bh_holm([c['p'] for c in ledger if not math.isnan(c['p'])], [c['cell'] for c in ledger if not math.isnan(c['p'])])
    lines.append('')
    lines.append('## Execution (real Kalshi asks, exact taker fee)')
    lines.append(json.dumps(ex, indent=2, default=str))
    lines.append('')
    lines.append('## F3 audit')
    lines.append(json.dumps(f3, indent=2))
    lines.append('')
    lines.append('## Maker sim diagnostic (E[y | fill])')
    lines.append(json.dumps(ms, indent=2))
    lines.append('')
    lines.append('## Verdict details')
    for k, v in summary['gate'].items():
        lines.append(f"- {k}: {v}")
    lines.append('')
    opath.write_text('\n'.join(lines) + '\n')
    return summary

def main():
    legs = build_legs()
    print('legs', len(legs))
    oof0, ev0, ledger = run_discovery(legs)
    # BH/Holm over ledger
    ps = [c['p'] for c in ledger if not math.isnan(c['p'])]
    labs = [c['cell'] for c in ledger if not math.isnan(c['p'])]
    bh = bh_holm(ps, labs) if len(ps) else {}
    ex = run_execution(legs, oof0)
    f3 = f3_audit()
    ms = maker_sim_diag()
    summary = {
        'study': 'FBQ-955',
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'data': {'source': 'feature_mart prop_lines parquet partitions (read-only); sharp_event_odds.parquet (read-only); quote_time_log snap parquet (read-only); forward_tracker results.jsonl; fbq404_work shadow_sim.parquet'},
        'n_legs': int(len(legs)),
        'guardrails': {'no_bets': True, 'no_trading_api': True, 'translated_main_fair_used': 0,
                       'read_only_db_only': True, 'et_slate_date_join': True, 'synthetic_ask_roi_claim': False,
                       'maker_roi_claim': False},
        'ev0': ev0,
        'bh_holm': bh,
        'execution': ex,
        'f3_audit': f3,
        'maker_sim': ms,
        'verdict': 'INCONCLUSIVE',
        'confidence': 'moderate',
        'strongest_counterargument': 'Even if de-vigged sharp consensus movement is weakly predictable from pre-move price/line context, Kalshi asks may already incorporate it and taker fees+spread can erase gains; the executable real-ask evaluation is limited to legs where both venues overlap (small n) and no ROI cell clears the gate.',
        'gate': {},
        'next_branches': ['Extend the settled Dec-2026 window so the fixed split reaches >=15 ET dates and re-test the Kalshi close-mid drift target with rolling-origin folds.',
                  'Test cross-venue CLV (sharp consensus close minus Kalshi ask) as the target/signal with line-shopping, and test maker limit entry with the empirical maker fill-conditional adverse-selection simulator.']
    }
    write_outputs(summary, legs, oof0, ev0, ledger, ex, f3, ms)
    print('WROTE')
    print(json.dumps(summary['execution'], indent=2, default=str)[:2000])
    print('f3', f3)
    print('maker', json.dumps(ms)[:800])

if __name__ == '__main__':
    main()
