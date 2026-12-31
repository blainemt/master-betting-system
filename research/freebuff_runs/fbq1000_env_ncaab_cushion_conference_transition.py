#!/usr/bin/env python3
"""FBQ-1000: NCAAB big-favorite alt-spread cushion conference transition.

Research only. Read-only derived parquet/csv inputs. Real Kalshi asks only.
No DB writes, no bets, no commits. Lightweight local compute (DuckDB 450MB, 1 thread).
"""
from __future__ import annotations
import json, math, os, re, time, warnings, glob
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')

BASE = Path('/workspace/master-betting')
RUN = BASE / 'research/freebuff_runs'
OUT_JSON = RUN / 'fbq1000_env_ncaab_cushion_conference_transition.json'
OUT_LEDGER = RUN / 'fbq1000_env_ncaab_cushion_conference_transition_ledger.csv'
OUT_PREDS = RUN / 'fbq1000_env_ncaab_cushion_conference_transition_preds.csv'
ENTRY = RUN / 'fbq_fs_20261228_1733_0019_work/entry_panel.parquet'
GAMES = BASE / 'data/cbb/games.parquet'
CLOSE = BASE / 'data/cbb/closing_lines.parquet'
SCHED = BASE / 'data/lake/sport=ncaab/table=schedule/season=*/part.parquet'
TBOX = BASE / 'data/lake/sport=ncaab/table=team_box/season=*/part.parquet'
PBOX = BASE / 'data/cbb/player_box_202?.parquet'
QTL = str(BASE / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
KALSHI = BASE / 'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz'
KP_PIT = BASE / 'data/lake/layer=gold/paid_feeds/kenpom_team_ratings_pit.parquet'
KP_FF_PIT = BASE / 'data/lake/layer=gold/paid_feeds/kenpom_four_factors_pit.parquet'
RESULTS = BASE / 'research/forward_tracker/results.jsonl'
SEED = 20261230
rng = np.random.default_rng(SEED)
B = 2000
EPS = 1e-9
T0 = time.time()

def log(m):
    print(f'[fbq1000 {time.strftime("%H:%M:%S")}] {m}', flush=True)

def fee_dollars(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    raw = np.round(0.07 * p * (1.0 - p) * 100.0, 10)
    return np.ceil(raw) / 100.0

def factorize(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    return codes, len(uniq)

def cluster_boot_ratio(profit, cost, cl, B=B):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    ok = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    profit = profit[ok]; cost = cost[ok]
    n = len(profit)
    if n == 0:
        return dict(n=0, C=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    codes, C = factorize(pd.Series(cl).iloc[np.where(ok)[0]])
    if C < 2:
        val = float(profit.sum() / cost.sum())
        return dict(n=n, C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    val = float(P.sum() / K.sum())
    idx = rng.integers(0, C, size=(B, C))
    bs = P[idx].sum(axis=1) / K[idx].sum(axis=1)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    p = 2.0 * min((np.sum(bs <= 0.0) + 1.0) / (B + 1.0), (np.sum(bs >= 0.0) + 1.0) / (B + 1.0))
    return dict(n=n, C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)))

def cluster_boot_diff_ratio(profit, cost, mask, cl, B=B):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    mask = np.asarray(mask, bool)
    ok = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    profit = profit[ok]; cost = cost[ok]; mask = mask[ok]
    codes, C = factorize(pd.Series(cl).iloc[np.where(ok)[0]])
    if C < 2 or mask.sum() == 0 or (~mask).sum() == 0:
        return dict(n=len(profit), C=C, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    P1 = np.bincount(codes[mask], weights=profit[mask], minlength=C)
    K1 = np.bincount(codes[mask], weights=cost[mask], minlength=C)
    P0 = np.bincount(codes[~mask], weights=profit[~mask], minlength=C)
    K0 = np.bincount(codes[~mask], weights=cost[~mask], minlength=C)
    if P1.sum() == 0 or K1.sum() == 0 or P0.sum() == 0 or K0.sum() == 0:
        return dict(n=len(profit), C=C, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    val = float(P1.sum() / K1.sum() - P0.sum() / K0.sum())
    idx = rng.integers(0, C, size=(B, C))
    s1 = P1[idx].sum(axis=1); k1 = K1[idx].sum(axis=1); s0 = P0[idx].sum(axis=1); k0 = K0[idx].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        bs = np.where((k1 > 0) & (k0 > 0), s1 / k1 - s0 / k0, np.nan)
    bs = bs[np.isfinite(bs)]
    if len(bs) < 10:
        return dict(n=len(profit), C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    p = 2.0 * min((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0), (np.sum(bs >= 0.0) + 1.0) / (len(bs) + 1.0))
    return dict(n=len(profit), C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)))

def cluster_boot_mean(x, cl, B=B):
    x = np.asarray(x, float); ok = np.isfinite(x); x = x[ok]
    n = len(x)
    if n == 0:
        return dict(n=0, C=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    codes, C = factorize(pd.Series(cl).iloc[np.where(ok)[0]])
    val = float(x.mean())
    if C < 2:
        return dict(n=n, C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    S = np.bincount(codes, weights=x, minlength=C); N = np.bincount(codes, minlength=C).astype(float)
    idx = rng.integers(0, C, size=(B, C))
    with np.errstate(divide='ignore', invalid='ignore'):
        bs = S[idx].sum(axis=1) / N[idx].sum(axis=1)
    bs = bs[np.isfinite(bs)]
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    p = 2.0 * min((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0), (np.sum(bs >= 0.0) + 1.0) / (len(bs) + 1.0))
    return dict(n=n, C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)))

def cluster_boot_diff_mean(x, mask, cl, B=B):
    x = np.asarray(x, float); mask = np.asarray(mask, bool)
    ok = np.isfinite(x)
    x = x[ok]; mask = mask[ok]
    codes, C = factorize(pd.Series(cl).iloc[np.where(ok)[0]])
    if C < 2 or mask.sum() == 0 or (~mask).sum() == 0:
        return dict(n=len(x), C=C, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    S1 = np.bincount(codes[mask], weights=x[mask], minlength=C); N1 = np.bincount(codes[mask], minlength=C).astype(float)
    S0 = np.bincount(codes[~mask], weights=x[~mask], minlength=C); N0 = np.bincount(codes[~mask], minlength=C).astype(float)
    if S1.sum() == 0 or S0.sum() == 0:
        return dict(n=len(x), C=C, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    val = float(S1.sum() / N1.sum() - S0.sum() / N0.sum())
    idx = rng.integers(0, C, size=(B, C))
    with np.errstate(divide='ignore', invalid='ignore'):
        bs = S1[idx].sum(axis=1) / N1[idx].sum(axis=1) - S0[idx].sum(axis=1) / N0[idx].sum(axis=1)
    bs = bs[np.isfinite(bs)]
    if len(bs) < 10:
        return dict(n=len(x), C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    p = 2.0 * min((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0), (np.sum(bs >= 0.0) + 1.0) / (len(bs) + 1.0))
    return dict(n=len(x), C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)))

def cluster_boot_paired(x, cl, B=B):
    return cluster_boot_mean(x, cl, B=B)

def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = int(np.isfinite(p).sum())
    q = np.full_like(p, np.nan); h = np.full_like(p, np.nan)
    if m == 0:
        return q, h
    order = np.argsort(np.where(np.isfinite(p), p, 1.0))
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        if not np.isfinite(p[idx]):
            continue
        prev = min(prev, p[idx] * m / rank)
        q[idx] = min(1.0, prev)
    prevh = 0.0
    for rank, idx in enumerate(order[:m], start=1):
        if not np.isfinite(p[idx]):
            continue
        prevh = max(prevh, p[idx] * (m - rank + 1))
        h[idx] = min(1.0, prevh)
    return q, h

def roi_cell(d, y_col='y', ask_col='ask', game_col='game_id', date_col='et_date', label='', B=B):
    """Fee-adjusted ROI cell with game and ET-date clustered bootstrap."""
    if d is None or len(d) == 0:
        return dict(label=label, n=0, games=0, dates=0, hit=np.nan, ask=np.nan, roi=np.nan,
                    ci_date_lo=np.nan, ci_date_hi=np.nan, p_date=np.nan,
                    ci_game_lo=np.nan, ci_game_hi=np.nan, p_game=np.nan, p_cons=np.nan)
    y = pd.to_numeric(d[y_col], errors='coerce').values.astype(float)
    ask = pd.to_numeric(d[ask_col], errors='coerce').values.astype(float)
    ok = np.isfinite(y) & np.isfinite(ask) & (ask > 0) & (ask < 1)
    dd = d.loc[ok].copy(); y = y[ok]; ask = ask[ok]
    if len(dd) == 0:
        return dict(label=label, n=0, games=0, dates=0, hit=np.nan, ask=np.nan, roi=np.nan,
                    ci_date_lo=np.nan, ci_date_hi=np.nan, p_date=np.nan,
                    ci_game_lo=np.nan, ci_game_hi=np.nan, p_game=np.nan, p_cons=np.nan)
    fee = fee_dollars(ask)
    cost = ask + fee
    profit = y - cost
    ds = cluster_boot_ratio(profit, cost, dd[date_col].astype(str).values, B=B)
    gs = cluster_boot_ratio(profit, cost, dd[game_col].astype(str).values, B=B)
    p_cons = np.nan
    if np.isfinite(ds['p']) and np.isfinite(gs['p']):
        p_cons = float(max(ds['p'], gs['p']))
    elif np.isfinite(ds['p']):
        p_cons = ds['p']
    return dict(label=label, n=int(len(dd)), games=int(dd[game_col].nunique()), dates=int(dd[date_col].nunique()),
                hit=float(y.mean()), ask=float(ask.mean()), roi=float(profit.sum() / cost.sum()),
                ci_date_lo=ds['ci_lo'], ci_date_hi=ds['ci_hi'], p_date=ds['p'],
                ci_game_lo=gs['ci_lo'], ci_game_hi=gs['ci_hi'], p_game=gs['p'], p_cons=p_cons,
                C_date=ds['C'], C_game=gs['C'])

def load_meta():
    import duckdb
    con = duckdb.connect(); con.execute("SET memory_limit='450MB'; SET threads=1;")
    gm = con.execute(f"""
        SELECT g.game_id, g.season, g.game_day, g.start_utc, g.home_id, g.away_id,
               g.home_abbr, g.away_abbr, g.home_name, g.away_name, g.home_score, g.away_score,
               strftime(timezone('America/New_York', CAST(g.start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS et_date,
               s.conference_competition AS conf, s.neutral_site AS neutral
        FROM read_parquet('{GAMES}') g
        LEFT JOIN read_parquet('{SCHED}') s ON g.game_id = s.game_id
        WHERE g.final=1 AND g.season BETWEEN 2024 AND 2027
    """).df()
    gm['et_date'] = gm['et_date'].astype(str)
    gm = gm[~gm['et_date'].isin(['2026-11-28', '2026-11-29'])].copy()
    gm = gm[~((gm['season'] == 2027) & (gm['et_date'] > '2026-12-26'))].copy()
    gm['conf'] = gm['conf'].fillna(False).astype(bool)
    gm['neutral'] = gm['neutral'].fillna(False).astype(bool)
    log(f'games meta rows={len(gm)} seasons={gm.season.value_counts().to_dict()}')
    return con, gm

def build_team_features(con):
    tb = con.execute(f"""
        SELECT game_id, season, CAST(game_date AS DATE) AS game_date, team_id, team_home_away,
               COALESCE(TRY_CAST(team_score AS DOUBLE),0) AS pts,
               COALESCE(TRY_CAST(opponent_team_score AS DOUBLE),0) AS opp_pts,
               COALESCE(TRY_CAST(fouls AS DOUBLE),0) AS fouls,
               COALESCE(TRY_CAST(sc_poss AS DOUBLE),0) AS sc_poss,
               COALESCE(TRY_CAST(turnovers AS DOUBLE),0) AS tov,
               COALESCE(TRY_CAST(field_goals_attempted AS DOUBLE),0) AS fga,
               COALESCE(TRY_CAST(free_throws_attempted AS DOUBLE),0) AS fta,
               COALESCE(TRY_CAST(offensive_rebounds AS DOUBLE),0) AS oreb,
               COALESCE(TRY_CAST(three_point_field_goals_attempted AS DOUBLE),0) AS tpa,
               COALESCE(TRY_CAST(total_rebounds AS DOUBLE),0) AS reb,
               COALESCE(TRY_CAST(points_in_paint AS DOUBLE),0) AS paint,
               COALESCE(TRY_CAST(fast_break_points AS DOUBLE),0) AS fb
        FROM read_parquet('{TBOX}', union_by_name=true)
        WHERE season BETWEEN 2024 AND 2027
    """).df()
    tb = tb.drop_duplicates(['game_id', 'team_id']).copy()
    tb['poss'] = np.where(tb['sc_poss'] > 0, tb['sc_poss'], np.maximum(1.0, tb['fga'] + 0.44 * tb['fta'] - tb['oreb'] + tb['tov']))
    tb['net_eff'] = (tb['pts'] - tb['opp_pts']) / tb['poss'] * 100.0
    tb['pace'] = tb['poss']
    tb['foul_rate'] = tb['fouls'] / tb['poss'] * 100.0
    tb['tov_rate'] = tb['tov'] / tb['poss'] * 100.0
    tb['three_share'] = np.where(tb['fga'] > 0, tb['tpa'] / tb['fga'], np.nan)
    tb['margin'] = tb['pts'] - tb['opp_pts']
    tb['blowout'] = (tb['margin'] >= 15).astype(float)
    # player box bench minutes share
    bench = con.execute(f"""
        SELECT game_id, team_id, season,
               SUM(CASE WHEN NOT COALESCE(starter,false) THEN COALESCE(TRY_CAST(minutes AS DOUBLE),0) ELSE 0 END) AS bench_min,
               SUM(COALESCE(TRY_CAST(minutes AS DOUBLE),0)) AS total_min
        FROM read_parquet('{PBOX}', union_by_name=true)
        WHERE season BETWEEN 2024 AND 2027
        GROUP BY 1,2,3
    """).df()
    bench['bench_share'] = np.where(bench['total_min'] > 0, bench['bench_min'] / bench['total_min'], np.nan)
    tb = tb.merge(bench[['game_id', 'team_id', 'bench_share']], on=['game_id', 'team_id'], how='left')
    # prior-game expanding features (leak-free: shifted by 1 game within season/team)
    tb = tb.sort_values(['team_id', 'season', 'game_date', 'game_id']).reset_index(drop=True)
    cols = ['net_eff', 'pace', 'foul_rate', 'tov_rate', 'three_share', 'margin', 'blowout', 'bench_share']
    for c in cols:
        tb[f'prior_{c}'] = tb.groupby(['team_id', 'season'])[c].transform(lambda s: s.shift(1).expanding().mean())
    tb['prior_n_games'] = tb.groupby(['team_id', 'season']).cumcount()
    tb['prev_date'] = tb.groupby(['team_id', 'season'])['game_date'].shift(1)
    tb['rest_days'] = (pd.to_datetime(tb['game_date']) - pd.to_datetime(tb['prev_date'])).dt.days
    keep = ['game_id', 'team_id', 'season', 'prior_net_eff', 'prior_pace', 'prior_foul_rate',
            'prior_tov_rate', 'prior_three_share', 'prior_margin', 'prior_blowout',
            'prior_bench_share', 'prior_n_games', 'rest_days']
    feat = tb[keep].copy()
    log(f'team features rows={len(feat)} coverage prior_net_eff={feat.prior_net_eff.notna().mean():.3f}')
    return feat

FEAT_COLS = ['prior_net_eff', 'prior_pace', 'prior_foul_rate', 'prior_tov_rate',
             'prior_three_share', 'prior_margin', 'prior_blowout', 'prior_bench_share',
             'prior_n_games', 'rest_days']

def attach_team_feats(df, feat, fav_col='fav_team_id', dog_col='dog_team_id'):
    f = feat.copy()
    fav = f.rename(columns={c: f'fav_{c}' for c in FEAT_COLS}).rename(columns={'team_id': fav_col})
    keepf = ['game_id', fav_col] + [f'fav_{c}' for c in FEAT_COLS]
    out = df.merge(fav[keepf], on=['game_id', fav_col], how='left')
    dog = f.rename(columns={c: f'dog_{c}' for c in FEAT_COLS}).rename(columns={'team_id': dog_col})
    keepd = ['game_id', dog_col] + [f'dog_{c}' for c in FEAT_COLS]
    out = out.merge(dog[keepd], on=['game_id', dog_col], how='left')
    # candidate features
    out['dog_prior_foul_rate'] = out.get('dog_prior_foul_rate')
    out['diff_prior_net_eff'] = out.get('fav_prior_net_eff') - out.get('dog_prior_net_eff')
    out['diff_prior_tov_rate'] = out.get('fav_prior_tov_rate') - out.get('dog_prior_tov_rate')
    out['diff_prior_three_share'] = out.get('fav_prior_three_share') - out.get('dog_prior_three_share')
    out['game_prior_pace'] = (out.get('fav_prior_pace') + out.get('dog_prior_pace')) / 2.0
    out['rest_days_diff'] = out.get('fav_rest_days') - out.get('dog_rest_days')
    out['bench_share_diff'] = out.get('fav_prior_bench_share') - out.get('dog_prior_bench_share')
    out['fav_prior_blowout_rate'] = out.get('fav_prior_blowout')
    return out

def build_proxy(con, gm):
    cl = con.execute(f"""
        SELECT game_id, season, home_spread, away_spread, book
        FROM read_parquet('{CLOSE}') WHERE phase='explicit_close'
    """).df()
    cl['prio'] = cl['book'].map({'DraftKings': 0}).fillna(1)
    cl = cl.sort_values(['game_id', 'prio']).drop_duplicates('game_id')
    d = gm.merge(cl[['game_id', 'home_spread', 'away_spread']], on='game_id', how='inner')
    d['home_spread'] = pd.to_numeric(d['home_spread'], errors='coerce')
    d['away_spread'] = pd.to_numeric(d['away_spread'], errors='coerce')
    d = d[d['home_spread'].notna() & (d['home_spread'] != 0)].copy()
    d['home_fav'] = d['home_spread'] < 0
    d['main_line'] = np.where(d['home_fav'], -d['home_spread'], d['home_spread'])
    d['fav_margin'] = np.where(d['home_fav'], d['home_score'] - d['away_score'], d['away_score'] - d['home_score'])
    d['fav_team_id'] = np.where(d['home_fav'], d['home_id'], d['away_id'])
    d['dog_team_id'] = np.where(d['home_fav'], d['away_id'], d['home_id'])
    for c in [0, 5, 7, 10, 12, 15]:
        d[f'cov{c}'] = (d['fav_margin'] > (d['main_line'] - c)).astype(float)
    log(f'closing proxy rows={len(d)} seasons={d.season.value_counts().to_dict()}')
    return d

def match_game(date, codes, byday, aliases):
    cands = byday.get(date, [])
    c2 = [aliases.get(c, c) for c in codes if c]
    if len(c2) < 1:
        return None, 'miss'
    if len(c2) >= 2:
        found = [g for g in cands if {str(g.home_abbr), str(g.away_abbr)} == set(c2[:2])]
        if len(found) == 1:
            return found[0], 'pair'
        if len(found) > 1:
            return found[0], 'pair_multi'
    hit = {}
    for g in cands:
        ab = {str(g.home_abbr), str(g.away_abbr)}
        if any(c in ab for c in c2):
            hit[g.game_id] = g
    if len(hit) == 1:
        g = list(hit.values())[0]
        ab = {str(g.home_abbr), str(g.away_abbr)}
        ins = [c for c in c2 if c in ab]
        outs = [c for c in c2 if c not in ab]
        status = 'one:' + (ins[0] if ins else '') + '|' + (outs[0] if outs else '')
        return g, status
    return None, 'miss'

def learn_aliases(pairs, byday, init=None):
    aliases = dict(init or {})
    remaining = pairs.copy()
    for it in range(4):
        new = {}
        still = []
        matched = 0
        for r in remaining.itertuples(index=False):
            codes = list(r.codes)
            g, st = match_game(r.date, codes, byday, aliases)
            if g is not None:
                matched += 1
                if st.startswith('one:'):
                    ins, outs = st[4:].split('|', 1)
                    if ins and outs:
                        ab = {str(g.home_abbr), str(g.away_abbr)}
                        mapped = aliases.get(ins, ins)
                        if mapped in ab:
                            target = [a for a in ab if a != mapped]
                            if len(target) == 1:
                                new[outs] = target[0]
            else:
                still.append(r)
        # merge non-conflicting aliases only; avoid overwriting exact abbr keys
        for k_, v_ in list(new.items()):
            if k_ in aliases and aliases[k_] != v_:
                continue
            aliases[k_] = v_
        log(f'alias iter {it}: matched={matched} remaining={len(still)} new={len(new)}')
        remaining = pd.DataFrame(still) if still else pd.DataFrame(columns=pairs.columns)
        if len(remaining) == 0 or matched == 0:
            break
    return aliases

def build_games_byday(gm):
    byday = {}
    for r in gm.itertuples(index=False):
        byday.setdefault(r.et_date, []).append(r)
    return byday

def code_to_team_id(game, code, aliases):
    ab = aliases.get(code, code)
    if str(game.home_abbr) == str(ab):
        return game.home_id
    if str(game.away_abbr) == str(ab):
        return game.away_id
    # fallback similarity on matched game only
    for a, tid in [(str(game.home_abbr), game.home_id), (str(game.away_abbr), game.away_id)]:
        if len(code) >= 2 and (code[:2] == a[:2] or code[:1] == a[:1] or code in a or a in code):
            return tid
    return None

def build_kalshi_legs(gm, proxy_cols):
    log('building kalshi real-ask legs panel')
    byday = build_games_byday(gm[gm.season.isin([2026, 2027])])
    k = pd.read_csv(KALSHI)
    kn = k[k.sport == 'NCAAB'].copy()
    kn['suffix'] = kn.kalshi_ticker.str.split('-').str[-1]
    sp = kn[kn.stat_family == 'Spread'].copy()
    ex = sp.suffix.str.extract(r'^([A-Z]+)(\d+)$')
    sp['teamcode'] = ex[0]
    sp['line'] = ex[1].astype(float) - 0.5
    sp['ev'] = sp.game.str.split(':').str[-1]
    sp['evteams'] = sp.ev.str[7:]
    sp['oppcode'] = [r.evteams.replace(r.teamcode, '', 1) if isinstance(r.teamcode, str) and r.teamcode in r.evteams else None for r in sp.itertuples()]
    keys = sp[['date', 'game', 'teamcode', 'oppcode']].drop_duplicates('game')
    pairs = keys[['date', 'game']].copy()
    pairs['codes'] = [[r.teamcode, r.oppcode] for r in keys.itertuples()]
    pairs = pairs.rename(columns={'date': 'date'})
    aliases = learn_aliases(pairs, byday, init={})
    keymap = {}
    for r in keys.itertuples(index=False):
        g, st = match_game(r.date, [r.teamcode, r.oppcode], byday, aliases)
        keymap[r.game] = g.game_id if g is not None else None
    sp['game_id'] = sp['game'].map(keymap)
    sp = sp[sp.game_id.notna()].copy()
    gmcols = ['game_id', 'season', 'et_date', 'home_id', 'away_id', 'home_abbr', 'away_abbr', 'conf', 'neutral', 'home_score', 'away_score']
    sp = sp.merge(gm[gmcols], on='game_id', how='left')
    cl = proxy_cols[['game_id', 'home_spread', 'main_line', 'home_fav']].copy()
    sp = sp.merge(cl, on='game_id', how='left')
    sp['team_abbr'] = sp['teamcode'].map(lambda c: aliases.get(c, c))
    sp['is_home'] = sp['team_abbr'] == sp['home_abbr']
    sp['is_away'] = sp['team_abbr'] == sp['away_abbr']
    sp['is_fav'] = np.where(sp['home_fav'], sp['is_home'], sp['is_away'])
    sp['is_dog'] = np.where(sp['home_fav'], sp['is_away'], sp['is_home'])
    sp['fav_team_id'] = np.where(sp['home_fav'], sp['home_id'], sp['away_id'])
    sp['dog_team_id'] = np.where(sp['home_fav'], sp['away_id'], sp['home_id'])
    sp['cushion'] = sp['main_line'] - sp['line']
    sp['width'] = sp['ask'] - sp['bid']
    sp['et_date'] = sp['et_date'].astype(str)
    sp['y'] = pd.to_numeric(sp['outcome_hit'], errors='coerce')
    sp['ask'] = pd.to_numeric(sp['ask'], errors='coerce')
    sp['bid'] = pd.to_numeric(sp['bid'], errors='coerce')
    sp['quote_minutes_before_start'] = pd.to_numeric(sp['quote_minutes_before_start'], errors='coerce')
    log(f'kalshi legs mapped rows={len(sp)} team_side_resolved={(sp.is_home | sp.is_away).mean():.3f} seasons={sp.season.value_counts().to_dict()}')
    return sp, aliases

def build_f3_panel(con, gm, feat):
    log('building F3 real-ask Dec-2026 panels (entry T60 + qtl bands T75/T105/T18)')
    ep = con.execute(f"""
        SELECT ticker, series, sport, market_type, game_key, sd, line AS line_num, team, is_main,
               bid, ask, yes_bid, yes_ask, no_bid, no_ask, spread, minutes_to_tip, snapshot_id,
               snapshot_ts_utc, main_line_rank, y, y_source, model_p_hist, model_p_log
        FROM read_parquet('{ENTRY}')
        WHERE sport='NCAAB' AND market_type='spread' AND y IS NOT NULL
    """).df()
    ep['line_num'] = pd.to_numeric(ep['line_num'], errors='coerce')
    main = ep[ep['is_main'] == True][['game_key', 'sd', 'team', 'line_num']].drop_duplicates(['game_key', 'sd'])
    main = main.rename(columns={'team': 'main_team', 'line_num': 'main_line'})
    main = main.groupby(['game_key', 'sd'], as_index=False).first()
    ep = ep.merge(main, on=['game_key', 'sd'], how='left')
    miss = ep['main_line'].isna()
    if miss.any():
        fb = ep.loc[miss].sort_values('main_line_rank').groupby(['game_key', 'sd'], as_index=False).first()
        fb = fb[['game_key', 'sd', 'team', 'line_num']].rename(columns={'team': 'main_team_fb', 'line_num': 'main_line_fb'})
        ep = ep.merge(fb, on=['game_key', 'sd'], how='left')
        ep['main_team'] = ep['main_team'].fillna(ep['main_team_fb'])
        ep['main_line'] = ep['main_line'].fillna(ep['main_line_fb'])
        ep = ep.drop(columns=[c for c in ['main_team_fb', 'main_line_fb'] if c in ep.columns])
    ep['is_fav'] = ep['team'].astype(str) == ep['main_team'].astype(str)
    ep['cushion'] = pd.to_numeric(ep['main_line'], errors='coerce') - pd.to_numeric(ep['line_num'], errors='coerce')
    ep['yes_ask'] = pd.to_numeric(ep['yes_ask'], errors='coerce')
    ep['yes_bid'] = pd.to_numeric(ep['yes_bid'], errors='coerce')
    ep['spread'] = pd.to_numeric(ep['spread'], errors='coerce')
    ep['y'] = pd.to_numeric(ep['y'], errors='coerce')
    ep['model_p_hist'] = pd.to_numeric(ep['model_p_hist'], errors='coerce')
    ep['model_p_log'] = pd.to_numeric(ep['model_p_log'], errors='coerce')
    ep['entry_band'] = 'T60'
    ep['sd'] = ep['sd'].astype(str)
    log(f'entry panel NCAAB spread graded rows={len(ep)} games={ep.game_key.nunique()} dates={ep.sd.nunique()}')

    # quote_time_log band extraction (same snapshot-selection logic as FBQ-AC1230-1)
    q = f"""
        WITH raw AS (
          SELECT ticker, game_key, line, CAST(bid AS DOUBLE) AS q_bid, CAST(ask AS DOUBLE) AS q_ask,
                 CAST(yes_bid AS DOUBLE) AS q_yes_bid, CAST(yes_ask AS DOUBLE) AS q_yes_ask,
                 CAST(no_bid AS DOUBLE) AS q_no_bid, CAST(no_ask AS DOUBLE) AS q_no_ask,
                 (CAST(ask AS DOUBLE)-CAST(bid AS DOUBLE)) AS q_spread,
                 snapshot_id, snapshot_ts_utc, CAST(minutes_to_tip AS DOUBLE) AS minutes_to_tip,
                 CAST(main_line_rank AS DOUBLE) AS main_line_rank,
                 strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
          FROM read_parquet('{QTL}', union_by_name=true)
          WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame AND side='yes'
            AND ask_valid AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0
            AND minutes_to_tip>10 AND minutes_to_tip<=120 AND game_start_utc IS NOT NULL
            AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') BETWEEN '2026-12-03' AND '2026-12-26'
            AND (ask-bid)<=0.05
            AND ((minutes_to_tip>90 AND minutes_to_tip<=120) OR (minutes_to_tip>60 AND minutes_to_tip<=90) OR (minutes_to_tip>10 AND minutes_to_tip<=30))
        ), banded AS (
          SELECT *, CASE WHEN minutes_to_tip>90 THEN 'T105' WHEN minutes_to_tip>60 THEN 'T75' ELSE 'T18' END AS entry_band,
                 CASE WHEN minutes_to_tip>90 THEN 105.0 WHEN minutes_to_tip>60 THEN 75.0 ELSE 18.0 END AS target
          FROM raw
        ), cnt AS (
          SELECT game_key, entry_band, snapshot_id, count(*) AS nrows, any_value(target) AS target, any_value(minutes_to_tip) AS mtt
          FROM banded GROUP BY 1,2,3
        ), mx AS (SELECT game_key, entry_band, max(nrows) AS nrows_max FROM cnt GROUP BY 1,2),
        elig AS (SELECT c.* FROM cnt c JOIN mx m USING(game_key,entry_band) WHERE c.nrows=m.nrows_max),
        ranked AS (SELECT *, row_number() OVER (PARTITION BY game_key,entry_band ORDER BY abs(mtt-target), mtt, snapshot_id) AS rn FROM elig),
        sel AS (SELECT game_key, entry_band, snapshot_id FROM ranked WHERE rn=1)
        SELECT b.ticker, b.game_key, b.line, b.q_bid, b.q_ask, b.q_yes_bid, b.q_yes_ask,
               b.q_no_bid, b.q_no_ask, b.q_spread, b.snapshot_id, b.snapshot_ts_utc,
               b.minutes_to_tip, b.main_line_rank, b.sd, b.entry_band
        FROM banded b JOIN sel s USING(game_key, entry_band, snapshot_id)
    """
    bands = con.execute(q).df()
    log(f'qtl bands rows={len(bands)} by_band={bands.entry_band.value_counts().to_dict() if len(bands) else {}}')
    if len(bands):
        bands['line'] = pd.to_numeric(bands['line'], errors='coerce')
        epk = ep[['ticker', 'y', 'y_source', 'team', 'is_main', 'main_team', 'main_line', 'model_p_hist', 'model_p_log']].drop_duplicates('ticker')
        bands = bands.merge(epk, on='ticker', how='left')
        bands['is_fav'] = bands['team'].astype(str) == bands['main_team'].astype(str)
        bands['cushion'] = pd.to_numeric(bands['main_line'], errors='coerce') - pd.to_numeric(bands['line'], errors='coerce')
        bands['yes_ask'] = pd.to_numeric(bands['q_yes_ask'], errors='coerce')
        bands['yes_bid'] = pd.to_numeric(bands['q_yes_bid'], errors='coerce')
        bands['spread'] = pd.to_numeric(bands['q_spread'], errors='coerce')
        bands['y'] = pd.to_numeric(bands['y'], errors='coerce')
        bands['model_p_hist'] = pd.to_numeric(bands['model_p_hist'], errors='coerce')
        bands['model_p_log'] = pd.to_numeric(bands['model_p_log'], errors='coerce')
        bands = bands[bands['y'].notna()].copy()
        log(f'qtl bands graded={len(bands)} by_band={bands.entry_band.value_counts().to_dict()}')
    keep = ['ticker', 'game_key', 'sd', 'entry_band', 'line', 'team', 'is_main', 'main_line', 'main_team',
            'is_fav', 'cushion', 'yes_ask', 'yes_bid', 'spread', 'y', 'model_p_hist', 'model_p_log',
            'minutes_to_tip', 'snapshot_id']
    ep_out = ep.copy()
    if 'q_bid' in ep_out.columns:
        pass
    for c in keep:
        if c not in ep_out.columns:
            ep_out[c] = np.nan
    if len(bands):
        panel = pd.concat([ep_out[keep], bands[keep]], ignore_index=True)
    else:
        panel = ep_out[keep].copy()
    panel['et_date'] = panel['sd'].astype(str)
    panel['game_key'] = panel['game_key'].astype(str)
    panel['yes_ask'] = pd.to_numeric(panel['yes_ask'], errors='coerce')
    panel['yes_bid'] = pd.to_numeric(panel['yes_bid'], errors='coerce')
    panel['spread'] = pd.to_numeric(panel['spread'], errors='coerce')
    panel['y'] = pd.to_numeric(panel['y'], errors='coerce')
    panel['main_line'] = pd.to_numeric(panel['main_line'], errors='coerce')
    panel['cushion'] = pd.to_numeric(panel['cushion'], errors='coerce')
    panel['ask'] = panel['yes_ask']
    log(f'combined F3 panel rows={len(panel)} by_band={panel.entry_band.value_counts().to_dict()}')
    return ep, panel

def map_entry_games(panel_game_keys, gm, aliases0):
    """Map entry game_key -> game_id/game row and team code -> team_id for season 2027 games."""
    g27 = gm[gm.season == 2027].copy()
    byday = build_games_byday(g27)
    # pairs from game_key remainder split into codes
    pairs = panel_game_keys[['game_key', 'sd']].drop_duplicates().copy()
    def split_codes(rem, date, aliases):
        cands = byday.get(date, [])
        for i in range(1, len(rem)):
            a, b = rem[:i], rem[i:]
            a2, b2 = aliases.get(a, a), aliases.get(b, b)
            found = [g for g in cands if {str(g.home_abbr), str(g.away_abbr)} == {a2, b2}]
            if len(found) == 1:
                return found[0], [a, b]
        for i in range(1, len(rem)):
            a, b = rem[:i], rem[i:]
            for side, other in [(a, b), (b, a)]:
                s2 = aliases.get(side, side)
                hit = {g.game_id: g for g in cands if s2 in {str(g.home_abbr), str(g.away_abbr)}}
                if len(hit) == 1:
                    return list(hit.values())[0], [side, other]
        return None, [rem]
    aliases = dict(aliases0)
    # learn aliases from these pairs iteratively
    remaining = pairs.copy()
    for it in range(4):
        new = {}; still = []
        for r in remaining.itertuples(index=False):
            rem = r.game_key.split('|')[-1][7:]
            g, codes = split_codes(rem, r.sd, aliases)
            if g is not None:
                ab = {str(g.home_abbr), str(g.away_abbr)}
                if len(codes) == 2:
                    for c in codes:
                        if c not in ab:
                            mapped = aliases.get(c, c)
                            if mapped not in ab:
                                others = [x for x in ab if x != mapped]
                                if len(others) >= 1 and len(c) >= 2:
                                    # assign to the ab member not matched by the other code (if other code matches)
                                    other = codes[0] if codes[1] == c else codes[1]
                                    omapped = aliases.get(other, other)
                                    if omapped in ab:
                                        target = [x for x in ab if x != omapped]
                                        if len(target) == 1:
                                            new.setdefault(c, target[0])
            else:
                still.append(r)
        for k_, v_ in list(new.items()):
            if k_ in aliases and aliases[k_] != v_:
                continue
            aliases[k_] = v_
        remaining = pd.DataFrame(still) if still else pd.DataFrame(columns=pairs.columns)
        if len(remaining) == 0:
            break
    gmap = {}
    for r in pairs.itertuples(index=False):
        rem = r.game_key.split('|')[-1][7:]
        g, codes = split_codes(rem, r.sd, aliases)
        gmap[r.game_key] = (g.game_id if g is not None else None, codes)
    return gmap, aliases, byday

def enrich_f3_game_features(panel, gm, feat, gmap, aliases, byday):
    g27 = gm[gm.season == 2027].copy()
    game_rows = {r.game_id: r for r in g27.itertuples(index=False)}
    gid_map = {}
    code_team = {}
    for gk, (gid, codes) in gmap.items():
        gid_map[gk] = gid
        if gid is not None and gid in game_rows:
            g = game_rows[gid]
            cmap = {}
            for c in codes:
                tid = code_to_team_id(g, c, aliases)
                if tid is not None:
                    cmap[c] = int(tid)
            code_team[gk] = cmap
        else:
            code_team[gk] = {}
    panel['game_id'] = panel['game_key'].map(gid_map)
    mconf = gm[['game_id', 'conf', 'neutral', 'home_id', 'away_id', 'home_abbr', 'away_abbr']].drop_duplicates('game_id')
    panel = panel.merge(mconf, on='game_id', how='left')
    # team_id for each row's team code
    tids = []
    fav_tids = []
    dog_tids = []
    for r in panel.itertuples(index=False):
        cmap = code_team.get(r.game_key, {})
        tid = cmap.get(str(r.team))
        if tid is None and isinstance(r.team, str):
            # try similarity within aliases
            for c, t in cmap.items():
                pass
        tids.append(tid)
        # favorite is main_team code row; determine fav team id from cmap main_team
        ftid = cmap.get(str(r.main_team)) if hasattr(r, 'main_team') else None
        if ftid is None and r.game_id in game_rows:
            g = game_rows[r.game_id]
            # fallback via is_fav and row team id
            if bool(r.is_fav) and tid is not None:
                ftid = tid
        fav_tids.append(ftid)
        if ftid is not None and r.game_id in game_rows:
            g = game_rows[r.game_id]
            dtid = g.home_id if int(ftid) == int(g.away_id) else g.away_id
        else:
            dtid = None
        dog_tids.append(dtid)
    panel['team_id'] = tids
    panel['fav_team_id'] = fav_tids
    panel['dog_team_id'] = dog_tids
    # attach features by game_id/fav_team_id
    f = feat.copy()
    fav = f.rename(columns={c: f'fav_{c}' for c in FEAT_COLS}).rename(columns={'team_id': 'fav_team_id'})
    panel = panel.merge(fav[['game_id', 'fav_team_id'] + [f'fav_{c}' for c in FEAT_COLS]].drop_duplicates(['game_id', 'fav_team_id']), on=['game_id', 'fav_team_id'], how='left')
    dog = f.rename(columns={c: f'dog_{c}' for c in FEAT_COLS}).rename(columns={'team_id': 'dog_team_id'})
    panel = panel.merge(dog[['game_id', 'dog_team_id'] + [f'dog_{c}' for c in FEAT_COLS]].drop_duplicates(['game_id', 'dog_team_id']), on=['game_id', 'dog_team_id'], how='left')
    panel['dog_prior_foul_rate'] = panel.get('dog_prior_foul_rate')
    panel['diff_prior_net_eff'] = panel.get('fav_prior_net_eff') - panel.get('dog_prior_net_eff')
    panel['diff_prior_tov_rate'] = panel.get('fav_prior_tov_rate') - panel.get('dog_prior_tov_rate')
    panel['diff_prior_three_share'] = panel.get('fav_prior_three_share') - panel.get('dog_prior_three_share')
    panel['game_prior_pace'] = (panel.get('fav_prior_pace') + panel.get('dog_prior_pace')) / 2.0
    panel['rest_days_diff'] = panel.get('fav_rest_days') - panel.get('dog_rest_days')
    panel['bench_share_diff'] = panel.get('fav_prior_bench_share') - panel.get('dog_prior_bench_share')
    panel['fav_prior_blowout_rate'] = panel.get('fav_prior_blowout')
    panel['et_date'] = panel['sd'].astype(str)
    log(f'F3 game mapping: game_id mapped={panel.game_id.notna().mean():.3f} conf true={panel.conf.fillna(False).sum()} dog_foul_cov={panel.dog_prior_foul_rate.notna().mean():.3f}')
    return panel

def add_ledger(ledger, test_id, family, scope, rule, res, metric='roi', note=''):
    ledger.append(dict(test_id=test_id, family=family, scope=scope, rule=rule, metric=metric,
                       n=res.get('n'), games=res.get('games', res.get('C_game', np.nan)),
                       dates=res.get('dates', res.get('C_date', np.nan)),
                       value=res.get('val', res.get('roi')), ci_lo=res.get('ci_lo', res.get('ci_date_lo')),
                       ci_hi=res.get('ci_hi', res.get('ci_date_hi')), p=res.get('p', res.get('p_cons')),
                       note=note))

def main():
    con, gm = load_meta()
    feat = build_team_features(con)
    proxy = build_proxy(con, gm)
    proxy = attach_team_feats(proxy, feat)
    proxy['neutral_site'] = proxy['neutral'].astype(float)
    proxy['fav_is_home'] = proxy['home_fav'].astype(float)

    # Historical KenPom PIT availability check
    kp = con.execute(f"SELECT min(as_of_date) mn, max(as_of_date) mx, count(DISTINCT as_of_date) nd FROM read_parquet('{KP_PIT}')").df()
    kp_ff = con.execute(f"SELECT min(as_of_date) mn, max(as_of_date) mx, count(DISTINCT as_of_date) nd FROM read_parquet('{KP_FF_PIT}')").df()
    kp_info = dict(min_as_of=str(kp.mn.iloc[0]), max_as_of=str(kp.mx.iloc[0]), n_dates=int(kp.nd.iloc[0]),
                   ff_min_as_of=str(kp_ff.mn.iloc[0]), ff_max_as_of=str(kp_ff.mx.iloc[0]))
    log(f'kenpom PIT: {kp_info}')

    # Kalshi real-ask legs panel
    sp, aliases = build_kalshi_legs(gm, proxy)
    sp = attach_team_feats(sp, feat)
    # dog foul threshold fixed from 2024-2026 prior-season team-game distribution
    hist_foul = feat[feat.season.isin([2024, 2025, 2026])]['prior_foul_rate'].dropna()
    foul_low_thr = float(hist_foul.quantile(1.0 / 3.0))
    foul_med = float(hist_foul.median())
    log(f'dog foul prior-season distribution n={len(hist_foul)} low_tercile_thr={foul_low_thr:.3f} median={foul_med:.3f}')
    sp['dog_foul_low'] = sp['dog_prior_foul_rate'] <= foul_low_thr

    # Real-ask datasets
    kl_all = sp[sp.season == 2027].copy()
    kl_fav = kl_all[(kl_all.side == 'yes') & kl_all.ask.between(0.85, 0.95) & (kl_all.width <= 0.050001) &
                    (kl_all.is_fav == True) & (kl_all.cushion > 0) & (kl_all.main_line >= 21)].copy()
    kl_dog = kl_all[(kl_all.side == 'no') & kl_all.ask.between(0.85, 0.95) & (kl_all.width <= 0.050001) &
                    (kl_all.is_fav == True) & (kl_all.line > kl_all.main_line) & (kl_all.main_line >= 21)].copy()
    for d in [kl_fav, kl_dog]:
        d['y'] = pd.to_numeric(d['y'], errors='coerce')
    log(f'kl_fav n={len(kl_fav)} games={kl_fav.game_id.nunique()} dates={kl_fav.et_date.nunique()}; kl_dog n={len(kl_dog)} games={kl_dog.game_id.nunique()} dates={kl_dog.et_date.nunique()}')

    # F3 panel
    ep, panel = build_f3_panel(con, gm, feat)
    gmap, aliases2, byday27 = map_entry_games(panel[['game_key', 'sd']], gm, aliases)
    panel = enrich_f3_game_features(panel, gm, feat, gmap, aliases2, byday27)
    # Save compact OOS prediction dump (will be deleted after eval if non-winner per disk hygiene)
    pred_cols = ['ticker', 'game_key', 'et_date', 'game_id', 'entry_band', 'main_line', 'cushion', 'is_fav',
                 'yes_ask', 'yes_bid', 'spread', 'y', 'model_p_hist', 'model_p_log', 'conf', 'line']
    panel[panel.entry_band == 'T75'][pred_cols].to_csv(OUT_PREDS, index=False)
    log(f'wrote temporary OOS preds rows={len(panel[panel.entry_band=="T75"])} -> {OUT_PREDS.name}')

    ledger = []

    # ---------------- Primary & replication real-ask rule cells ----------------
    log('evaluating real-ask rule cells')
    base_f3_no_band = (panel.y.notna()) & (panel.is_fav == True) & (panel.cushion > 0) & (panel.main_line >= 21) & \
              (panel.yes_ask.between(0.85, 0.95)) & (panel.spread <= 0.050001)
    base_f3 = base_f3_no_band & (panel.entry_band == 'T75')
    f3_v11 = panel[base_f3].copy()
    res_f3_all = roi_cell(f3_v11, label='F3 T75 V11 all')
    add_ledger(ledger, 'H1_f3_t75_v11_all', 'H1_realask', 'F3_Dec2026', 'T75 V11 main>=21 ask85-95 tight', res_f3_all, 'roi')
    f3_non = f3_v11[f3_v11.conf == False]
    f3_conf = f3_v11[f3_v11.conf == True]
    res_f3_non = roi_cell(f3_non, label='F3 T75 V11 nonconf')
    res_f3_conf = roi_cell(f3_conf, label='F3 T75 V11 conf')
    add_ledger(ledger, 'H1_f3_t75_v11_nonconf', 'H1_realask', 'F3_Dec2026', 'T75 V11 nonconf', res_f3_non, 'roi')
    add_ledger(ledger, 'H1_f3_t75_v11_conf', 'H1_realask', 'F3_Dec2026', 'T75 V11 conf', res_f3_conf, 'roi')
    # nonconf - conf difference
    if len(f3_v11) > 0 and f3_conf.shape[0] > 0 and f3_non.shape[0] > 0:
        y = f3_v11.y.values.astype(float); ask = f3_v11.yes_ask.values.astype(float)
        fee = fee_dollars(ask); cost = ask + fee; profit = y - cost
        mask = (f3_v11.conf == False).values
        diff_f3_conf = cluster_boot_diff_ratio(profit, cost, mask, f3_v11.et_date.astype(str).values)
        diff_f3_conf_game = cluster_boot_diff_ratio(profit, cost, mask, f3_v11.game_id.astype(str).values)
        p_diff_conf = max(diff_f3_conf['p'], diff_f3_conf_game['p']) if np.isfinite(diff_f3_conf['p']) and np.isfinite(diff_f3_conf_game['p']) else np.nan
    else:
        diff_f3_conf = dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan, n=0)
        diff_f3_conf_game = diff_f3_conf.copy(); p_diff_conf = np.nan
    diff_f3_conf['p_cons'] = p_diff_conf
    add_ledger(ledger, 'H1_f3_t75_v11_nonconf_minus_conf', 'H1_realask', 'F3_Dec2026', 'nonconf - conf ROI diff', dict(val=diff_f3_conf['val'], ci_lo=diff_f3_conf['ci_lo'], ci_hi=diff_f3_conf['ci_hi'], p=p_diff_conf, n=len(f3_v11)), 'roi_diff')

    # F3 sensitivity bands T60/T105/T18 and early/late
    for band in ['T60', 'T105', 'T18']:
        mb = base_f3_no_band & (panel.entry_band == band)
        d = panel[mb]
        r = roi_cell(d, label=f'{band} V11 all')
        add_ledger(ledger, f'H1_{band.lower()}_v11_all', 'sensitivity_realask', 'F3_Dec2026', f'{band} V11 main>=21 ask85-95 tight', r, 'roi')
    for name, mask in [('early_le_2026-12-13', f3_v11.et_date <= '2026-12-13'), ('late_ge_2026-12-16', f3_v11.et_date >= '2026-12-16')]:
        pass
        r = roi_cell(f3_v11[mask], label=f'F3 T75 V11 {name}')
        add_ledger(ledger, f'H1_f3_t75_{name}', 'stability_realask', 'F3_Dec2026', name, r, 'roi')

    # kalshi real-ask Nov-Dec 2026-27 V11-like
    kl_fav_dec = kl_fav[kl_fav.et_date.between('2026-12-03', '2026-12-23')].copy()
    res_kl_all = roi_cell(kl_fav, y_col='y', ask_col='ask', label='kalshi V11-like all Nov-Dec 2026-27')
    res_kl_dec = roi_cell(kl_fav_dec, y_col='y', ask_col='ask', label='kalshi V11-like Dec3-23')
    add_ledger(ledger, 'H1_kalshi_v11_novdec2026', 'H1_realask', 'kalshi_NovDec2026', 'V11-like favorite cushion main>=21 ask85-95 tight', res_kl_all, 'roi')
    add_ledger(ledger, 'H1_kalshi_v11_dec2026', 'H1_realask', 'kalshi_Dec2026', 'V11-like Dec3-23', res_kl_dec, 'roi')
    for label, sub in [('nonconf', kl_fav_dec[kl_fav_dec.conf == False]), ('conf', kl_fav_dec[kl_fav_dec.conf == True])]:
        r = roi_cell(sub, y_col='y', ask_col='ask', label=f'kalshi Dec V11 {label}')
        add_ledger(ledger, f'H1_kalshi_dec_v11_{label}', 'H1_realask', 'kalshi_Dec2026', label, r, 'roi')
    # kalshi main>=15/25 sensitivity
    for ml in [15, 25]:
        sub = kl_all[(kl_all.side == 'yes') & kl_all.ask.between(0.85, 0.95) & (kl_all.width <= 0.050001) &
                     (kl_all.is_fav == True) & (kl_all.cushion > 0) & (kl_all.main_line >= ml)]
        r = roi_cell(sub, y_col='y', ask_col='ask', label=f'kalshi fav cushion main>={ml}')
        add_ledger(ledger, f'H1_kalshi_fav_main_ge_{ml}', 'sensitivity_realask', 'kalshi_NovDec2026', f'main>={ml}', r, 'roi')

    # ---------------- H1 full-season closing proxy ----------------
    log('evaluating full-season closing proxy H1')
    proxy_cells = {}
    for c in [5, 7, 10, 12, 15]:
        base = proxy[proxy.main_line >= 21].copy()
        x = base[f'cov{c}'].values.astype(float)
        res_non = cluster_boot_mean(x[base.conf.values == False], base.loc[base.conf == False, 'et_date'].values)
        res_conf = cluster_boot_mean(x[base.conf.values == True], base.loc[base.conf == True, 'et_date'].values)
        dm = cluster_boot_diff_mean(x, base.conf.values == False, base.et_date.values)
        dg = cluster_boot_diff_mean(x, base.conf.values == False, base.game_id.values)
        p_cons = max(dm['p'], dg['p']) if np.isfinite(dm['p']) and np.isfinite(dg['p']) else np.nan
        proxy_cells[f'cushion_{c}'] = dict(n_non=int((base.conf.values == False).sum()), n_conf=int((base.conf.values == True).sum()),
                                           cover_non=res_non, cover_conf=res_conf,
                                           diff=dict(val=dm['val'], ci_lo=dm['ci_lo'], ci_hi=dm['ci_hi'], p=p_cons, n=len(base)))
        add_ledger(ledger, f'H1_proxy_main21_cushion{c}_nonconf', 'H1_proxy', 'closing_proxy_2024_2027', f'main>=21 cover nonconf cushion {c}', dict(n=int((base.conf.values == False).sum()), games=int(base[base.conf == False].game_id.nunique()), dates=int(base[base.conf == False].et_date.nunique()), val=res_non['val'], ci_lo=res_non['ci_lo'], ci_hi=res_non['ci_hi'], p=res_non['p']), 'cover_rate')
        add_ledger(ledger, f'H1_proxy_main21_cushion{c}_conf', 'H1_proxy', 'closing_proxy_2024_2027', f'main>=21 cover conf cushion {c}', dict(n=int((base.conf.values == True).sum()), games=int(base[base.conf == True].game_id.nunique()), dates=int(base[base.conf == True].et_date.nunique()), val=res_conf['val'], ci_lo=res_conf['ci_lo'], ci_hi=res_conf['ci_hi'], p=res_conf['p']), 'cover_rate')
        add_ledger(ledger, f'H1_proxy_main21_cushion{c}_diff', 'H1_proxy', 'closing_proxy_2024_2027', f'nonconf - conf cover cushion {c}', dict(n=len(base), val=dm['val'], ci_lo=dm['ci_lo'], ci_hi=dm['ci_hi'], p=p_cons), 'cover_diff')
    # main threshold sensitivity at cushion 10
    for thr in [15, 18, 25]:
        base = proxy[proxy.main_line >= thr].copy()
        x = base['cov10'].values.astype(float)
        dm = cluster_boot_diff_mean(x, base.conf.values == False, base.et_date.values)
        dg = cluster_boot_diff_mean(x, base.conf.values == False, base.game_id.values)
        p_cons = max(dm['p'], dg['p']) if np.isfinite(dm['p']) and np.isfinite(dg['p']) else np.nan
        add_ledger(ledger, f'H1_proxy_main{thr}_cushion10_diff', 'H1_proxy', 'closing_proxy_2024_2027', f'main>={thr} cushion10 nonconf-conf', dict(n=len(base), val=dm['val'], ci_lo=dm['ci_lo'], ci_hi=dm['ci_hi'], p=p_cons), 'cover_diff')
    # season folds for cushion 10 main>=21
    season_fold_cells = []
    for season in [2025, 2026, 2027]:
        base = proxy[(proxy.main_line >= 21) & (proxy.season == season)].copy()
        x = base['cov10'].values.astype(float)
        for conf in [False, True]:
            sub = base[base.conf == conf]
            r = cluster_boot_mean(sub['cov10'].values.astype(float), sub['et_date'].values) if len(sub) else dict(n=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
            season_fold_cells.append(dict(season=int(season), conf=bool(conf), n=int(len(sub)), cover=float(sub['cov10'].mean()) if len(sub) else np.nan, p=r['p']))
        dm = cluster_boot_diff_mean(x, base.conf.values == False, base.et_date.values)
        dg = cluster_boot_diff_mean(x, base.conf.values == False, base.game_id.values)
        p_cons = max(dm['p'], dg['p']) if np.isfinite(dm['p']) and np.isfinite(dg['p']) else np.nan
        add_ledger(ledger, f'H1_proxy_fold_{season}_cushion10_diff', 'H1_proxy_fold', f'fold_test_{season}', 'nonconf - conf cover cushion 10', dict(n=len(base), val=dm['val'], ci_lo=dm['ci_lo'], ci_hi=dm['ci_hi'], p=p_cons), 'cover_diff')
    # phase descriptive table (no p)
    proxy['month'] = proxy['et_date'].str[:7]
    pivot_proxy = proxy[proxy.main_line >= 21].groupby(['season', 'month', 'conf']).agg(
        n=('game_id', 'size'), cov0=('cov0', 'mean'), cov5=('cov5', 'mean'), cov10=('cov10', 'mean'), cov15=('cov15', 'mean')).reset_index()

    # ---------------- H2: favorite vs underdog cushion by dog prior foul rate ----------------
    log('evaluating H2 favorite vs underdog cushion')
    h2 = {}
    for name, d in [('fav', kl_fav), ('dog', kl_dog)]:
        for grp_name, mask in [('low', d.dog_foul_low == True), ('high', d.dog_foul_low == False)]:
            sub = d[mask]
            r = roi_cell(sub, y_col='y', ask_col='ask', label=f'H2 {name} cushion {grp_name} dog foul')
            h2[f'{name}_{grp_name}'] = r
            add_ledger(ledger, f'H2_kl_{name}_cushion_{grp_name}_dogfoul', 'H2_realask', 'kalshi_NovDec2026', f'{name} cushion, dog prior foul {grp_name}', r, 'roi')
    # interaction diff-in-diff = (fav_low - fav_high) - (dog_low - dog_high) using date bootstrap
    both = pd.concat([kl_fav.assign(leg='fav'), kl_dog.assign(leg='dog')], ignore_index=True)
    both['y'] = pd.to_numeric(both['y'], errors='coerce')
    both['ask'] = pd.to_numeric(both['ask'], errors='coerce')
    both = both[(both.y.notna()) & both.ask.notna() & (both.ask > 0) & (both.ask < 1) & both.dog_foul_low.notna()].copy()
    both['fee'] = fee_dollars(both.ask.values)
    both['cost'] = both.ask + both.fee
    both['profit'] = both.y - both.cost
    def boot_did(data, cluster_col):
        # four cells: fav_low, fav_high, dog_low, dog_high
        codes, C = factorize(data[cluster_col].astype(str).values)
        cell_masks = {
            'fav_low': (data.leg == 'fav') & (data.dog_foul_low == True),
            'fav_high': (data.leg == 'fav') & (data.dog_foul_low == False),
            'dog_low': (data.leg == 'dog') & (data.dog_foul_low == True),
            'dog_high': (data.leg == 'dog') & (data.dog_foul_low == False),
        }
        stats = {}
        for nm, m in cell_masks.items():
            P = np.bincount(codes[m.values], weights=data.profit.values[m.values], minlength=C)
            K = np.bincount(codes[m.values], weights=data.cost.values[m.values], minlength=C)
            stats[nm] = (P, K, P.sum() / K.sum() if K.sum() > 0 else np.nan)
        val = (stats['fav_low'][2] - stats['fav_high'][2]) - (stats['dog_low'][2] - stats['dog_high'][2])
        idx = rng.integers(0, C, size=(B, C))
        ratios = {}
        for nm, (P, K, _r) in stats.items():
            Kb = K[idx].sum(axis=1)
            with np.errstate(divide='ignore', invalid='ignore'):
                ratios[nm] = np.where(Kb > 0, P[idx].sum(axis=1) / Kb, np.nan)
        bs = (ratios['fav_low'] - ratios['fav_high']) - (ratios['dog_low'] - ratios['dog_high'])
        bs = bs[np.isfinite(bs)]
        if len(bs) < 10:
            return dict(val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan, n=len(data))
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        p = 2.0 * min((np.sum(bs <= 0) + 1) / (len(bs) + 1), (np.sum(bs >= 0) + 1) / (len(bs) + 1))
        return dict(val=float(val), ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)), n=len(data))
    did_date = boot_did(both, 'et_date')
    did_game = boot_did(both, 'game_id')
    did = dict(val=did_date['val'], ci_lo=did_date['ci_lo'], ci_hi=did_date['ci_hi'],
               p=max(did_date['p'], did_game['p']) if np.isfinite(did_date['p']) and np.isfinite(did_game['p']) else np.nan, n=len(both))
    add_ledger(ledger, 'H2_kl_did_lowfoul', 'H2_realask', 'kalshi_NovDec2026', 'DiD (fav_low-fav_high)-(dog_low-dog_high)', did, 'roi_did')
    # H2 closing proxy replicate: fav cushion cover at cushion 10 vs dog cushion (fav fails by > main+10)
    proxy_h2 = proxy[proxy.main_line >= 21].copy()
    proxy_h2['dog_cov10'] = (proxy_h2['fav_margin'] <= (proxy_h2['main_line'] + 10)).astype(float)
    proxy_h2['dog_foul_low'] = proxy_h2['dog_prior_foul_rate'] <= foul_low_thr
    h2_proxy = {}
    for nm, col in [('fav_cov10', 'cov10'), ('dog_cov10', 'dog_cov10')]:
        for grp, mask in [('low', proxy_h2.dog_foul_low == True), ('high', proxy_h2.dog_foul_low == False)]:
            sub = proxy_h2[mask]
            r = cluster_boot_mean(sub[col].values.astype(float), sub['et_date'].values) if len(sub) else dict(n=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
            h2_proxy[f'{nm}_{grp}'] = r
            add_ledger(ledger, f'H2_proxy_{nm}_{grp}_dogfoul', 'H2_proxy', 'closing_proxy_2024_2027', f'{nm} dog foul {grp}', dict(n=int(len(sub)), val=r['val'], ci_lo=r['ci_lo'], ci_hi=r['ci_hi'], p=r['p']), 'cover_rate')
    # proxy DiD on cover (fav cov10 vs dog cov10): (fav_low-fav_high)-(dog_low-dog_high)
    ph = proxy_h2[proxy_h2.dog_prior_foul_rate.notna()].copy()
    def proxy_did(data, cluster_col):
        codes, C = factorize(data[cluster_col].astype(str).values)
        specs = {
            'fav_low': ((data.dog_foul_low == True).values, data.cov10.values.astype(float)),
            'fav_high': ((data.dog_foul_low == False).values, data.cov10.values.astype(float)),
            'dog_low': ((data.dog_foul_low == True).values, data.dog_cov10.values.astype(float)),
            'dog_high': ((data.dog_foul_low == False).values, data.dog_cov10.values.astype(float)),
        }
        stats = {}
        for nm, (m, x) in specs.items():
            S = np.bincount(codes[m], weights=x[m], minlength=C)
            N = np.bincount(codes[m], minlength=C).astype(float)
            stats[nm] = (S, N, S.sum() / N.sum() if N.sum() > 0 else np.nan)
        val = (stats['fav_low'][2] - stats['fav_high'][2]) - (stats['dog_low'][2] - stats['dog_high'][2])
        idx = rng.integers(0, C, size=(B, C))
        ratios = {}
        for nm, (S, N, _r) in stats.items():
            Nb = N[idx].sum(axis=1)
            with np.errstate(divide='ignore', invalid='ignore'):
                ratios[nm] = np.where(Nb > 0, S[idx].sum(axis=1) / Nb, np.nan)
        bs = (ratios['fav_low'] - ratios['fav_high']) - (ratios['dog_low'] - ratios['dog_high'])
        bs = bs[np.isfinite(bs)]
        if len(bs) < 10:
            return dict(val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan, n=len(data))
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        p = 2.0 * min((np.sum(bs <= 0) + 1) / (len(bs) + 1), (np.sum(bs >= 0) + 1) / (len(bs) + 1))
        return dict(val=float(val), ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)), n=len(data))
    pdid_date = proxy_did(ph, 'et_date'); pdid_game = proxy_did(ph, 'game_id')
    pdid = dict(val=pdid_date['val'], ci_lo=pdid_date['ci_lo'], ci_hi=pdid_date['ci_hi'],
                p=max(pdid_date['p'], pdid_game['p']) if np.isfinite(pdid_date['p']) and np.isfinite(pdid_game['p']) else np.nan, n=len(ph))
    add_ledger(ledger, 'H2_proxy_did_lowfoul', 'H2_proxy', 'closing_proxy_2024_2027', 'proxy DiD cover fav/dog low foul', pdid, 'cover_did')

    # ---------------- H3: open vs close entry ----------------
    log('evaluating H3 open vs close')
    h3 = {}
    # timing bins on kalshi V11-like 2026-27
    bins = [(-1, 30, '<=30m'), (30, 60, '31-60m'), (60, 120, '61-120m'), (120, 100000, '>120m')]
    timing_cells = []
    for lo, hi, nm in bins:
        sub = kl_fav[(kl_fav.quote_minutes_before_start > lo) & (kl_fav.quote_minutes_before_start <= hi)]
        r = roi_cell(sub, y_col='y', ask_col='ask', label=f'kalshi V11 timing {nm}')
        timing_cells.append(dict(bin=nm, **r))
        add_ledger(ledger, f'H3_timing_{nm}', 'H3_realask', 'kalshi_NovDec2026', f'kalshi V11 timing {nm}', r, 'roi')
    early = kl_fav[kl_fav.quote_minutes_before_start > 60]
    late = kl_fav[kl_fav.quote_minutes_before_start <= 30]
    y = kl_fav.y.values.astype(float); ask = kl_fav.ask.values.astype(float)
    fee = fee_dollars(ask); cost = ask + fee; profit = y - cost
    mlate = (kl_fav.quote_minutes_before_start <= 30).values
    if early.shape[0] > 0 and late.shape[0] > 0:
        de = cluster_boot_diff_ratio(profit, cost, mlate, kl_fav.et_date.astype(str).values)  # late minus early? mask true=late; pass mask as group1; we want early-late so compute manually
        # compute early - late: mask early
        mearly = (kl_fav.quote_minutes_before_start > 60).values
        de1 = cluster_boot_diff_ratio(profit, cost, mearly, kl_fav.et_date.values)
        de2 = cluster_boot_diff_ratio(profit, cost, mearly, kl_fav.game_id.values)
        early_late = dict(val=de1['val'], ci_lo=de1['ci_lo'], ci_hi=de1['ci_hi'],
                          p=max(de1['p'], de2['p']) if np.isfinite(de1['p']) and np.isfinite(de2['p']) else np.nan, n=len(kl_fav))
    else:
        early_late = dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan, n=len(kl_fav))
    add_ledger(ledger, 'H3_timing_early_minus_late', 'H3_realask', 'kalshi_NovDec2026', 'early (>60m) - late (<=30m) ROI', early_late, 'roi_diff')

    # same-ticker open vs close on F3 V11 T75 tickers from quote_time_log
    v11_tickers = f3_v11[['ticker', 'y', 'game_id', 'et_date']].drop_duplicates('ticker').copy()
    openclose = pd.DataFrame()
    if len(v11_tickers):
        con.register('v11_tk', v11_tickers[['ticker']])
        oc = con.execute(f"""
            SELECT ticker,
                   arg_max(yes_ask, minutes_to_tip) AS ask_open,
                   arg_max(yes_bid, minutes_to_tip) AS bid_open,
                   max(minutes_to_tip) AS mtt_open,
                   arg_min(yes_ask, minutes_to_tip) AS ask_close,
                   arg_min(yes_bid, minutes_to_tip) AS bid_close,
                   min(minutes_to_tip) AS mtt_close
            FROM read_parquet('{QTL}', union_by_name=true)
            WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid
              AND ticker IN (SELECT ticker FROM v11_tk)
            GROUP BY ticker
        """).df()
        openclose = v11_tickers.merge(oc, on='ticker', how='inner')
        openclose = openclose[(openclose.mtt_open > openclose.mtt_close) & (openclose.mtt_open > 120)].copy()
        openclose['spread_open'] = openclose['ask_open'] - openclose['bid_open']
        openclose['spread_close'] = openclose['ask_close'] - openclose['bid_close']
        oc_valid = openclose[(openclose.ask_open > 0) & (openclose.ask_open < 1) & (openclose.ask_close > 0) & (openclose.ask_close < 1) &
                             (openclose.spread_open <= 0.050001) & (openclose.spread_close <= 0.050001)].copy()
        r_open = roi_cell(oc_valid, y_col='y', ask_col='ask_open', label='F3 V11 open (>120m)')
        r_close = roi_cell(oc_valid, y_col='y', ask_col='ask_close', label='F3 V11 close')
        add_ledger(ledger, 'H3_f3_paired_open', 'H3_realask', 'F3_Dec2026', 'same-ticker open ask', r_open, 'roi')
        add_ledger(ledger, 'H3_f3_paired_close', 'H3_realask', 'F3_Dec2026', 'same-ticker close ask', r_close, 'roi')
        # paired difference close - open per ticker, date cluster bootstrap
        yv = oc_valid.y.values.astype(float)
        fee_o = fee_dollars(oc_valid.ask_open.values); cost_o = oc_valid.ask_open.values + fee_o; prof_o = yv - cost_o; ret_o = prof_o / cost_o
        fee_c = fee_dollars(oc_valid.ask_close.values); cost_c = oc_valid.ask_close.values + fee_c; prof_c = yv - cost_c; ret_c = prof_c / cost_c
        diff_ret = ret_c - ret_o
        oc_diff = cluster_boot_mean(diff_ret, oc_valid.et_date.values)
        oc_diff_g = cluster_boot_mean(diff_ret, oc_valid.game_id.values)
        p_oc = max(oc_diff['p'], oc_diff_g['p']) if np.isfinite(oc_diff['p']) and np.isfinite(oc_diff_g['p']) else np.nan
        paired = dict(val=oc_diff['val'], ci_lo=oc_diff['ci_lo'], ci_hi=oc_diff['ci_hi'], p=p_oc, n=len(oc_valid),
                      games=int(oc_valid.game_id.nunique()), dates=int(oc_valid.et_date.nunique()))
        add_ledger(ledger, 'H3_f3_paired_close_minus_open', 'H3_realask', 'F3_Dec2026', 'paired return close - open', paired, 'return_diff')
        h3 = dict(n_pairs=len(oc_valid), open=r_open, close=r_close, diff=paired,
                  mean_ask_open=float(oc_valid.ask_open.mean()) if len(oc_valid) else np.nan,
                  mean_ask_close=float(oc_valid.ask_close.mean()) if len(oc_valid) else np.nan,
                  n_open_gt120=int((openclose.mtt_open > 120).sum()) if len(openclose) else 0,
                  n_total_tickers=int(len(v11_tickers)))
    else:
        h3 = dict(n_pairs=0)
    h3['timing_bins'] = timing_cells
    h3['early_minus_late'] = early_late

    # ---------------- Model comparison Brier/log-loss ----------------
    log('evaluating Brier/log-loss vs market')
    def brier(p, y):
        p = np.clip(np.asarray(p, float), 0, 1); y = np.asarray(y, float)
        return float(np.mean((p - y) ** 2))
    def logloss(p, y):
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    model_cmp = {}
    # Fit logistic model on closing proxy stacked cushions 5/7/10/12/15 using seasons 2024-2026 only
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline
    tr = proxy[proxy.season.isin([2024, 2025, 2026])].copy()
    stacked = []
    for c in [5, 7, 10, 12, 15]:
        s = tr.copy(); s['cushion_pts'] = c; s['cover'] = s[f'cov{c}']
        stacked.append(s[['main_line', 'cushion_pts', 'conf', 'neutral', 'cover', 'season']])
    trstack = pd.concat(stacked, ignore_index=True)
    trstack['conf'] = trstack['conf'].astype(float)
    trstack['neutral'] = trstack['neutral'].astype(float)
    logit_model = None
    try:
        logit_model = Pipeline([('sc', StandardScaler()), ('lr', LogisticRegression(C=1.0, max_iter=1000))])
        logit_model.fit(trstack[['main_line', 'cushion_pts', 'conf', 'neutral']].values, trstack['cover'].values.astype(int))
    except Exception as e:
        log(f'logit fit error: {e}')
    if len(f3_v11):
        yv = f3_v11.y.values.astype(float)
        p_mid_entry = ((f3_v11.yes_bid.values.astype(float) + f3_v11.yes_ask.values.astype(float)) / 2.0)
        # market close mid: latest pregame quote per V11 ticker
        con.register('v11_tk2', f3_v11[['ticker']].drop_duplicates())
        clm = con.execute(f"""
            SELECT ticker, arg_min((COALESCE(yes_bid,0)+COALESCE(yes_ask,0))/2.0, minutes_to_tip) AS mid_close
            FROM read_parquet('{QTL}', union_by_name=true)
            WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid
              AND ticker IN (SELECT ticker FROM v11_tk2)
            GROUP BY ticker
        """).df()
        f3c = f3_v11.merge(clm, on='ticker', how='left')
        p_mid_close = f3c['mid_close'].values.astype(float)
        p_mid_close = np.where(np.isfinite(p_mid_close) & (p_mid_close > 0) & (p_mid_close < 1), p_mid_close, p_mid_entry)
        p_hist = f3_v11['model_p_hist'].values.astype(float)
        p_log = f3_v11['model_p_log'].values.astype(float)
        # our fitted logit model p
        Xf = np.column_stack([f3_v11['main_line'].values.astype(float), f3_v11['cushion'].values.astype(float),
                              f3_v11['conf'].fillna(False).astype(float).values, f3_v11['neutral'].fillna(False).astype(float).values])
        p_logit = logit_model.predict_proba(Xf)[:, 1] if logit_model is not None else np.full(len(f3_v11), np.nan)
        for nm, p in [('model_hist', p_hist), ('model_logit', p_logit), ('model_log_col', p_log), ('market_mid_entry', p_mid_entry), ('market_mid_close', p_mid_close)]:
            ok = np.isfinite(p)
            model_cmp[nm] = dict(n=int(ok.sum()), brier=brier(p[ok], yv[ok]) if ok.any() else np.nan,
                                 logloss=logloss(p[ok], yv[ok]) if ok.any() else np.nan)
        # deltas vs market mid entry & close
        for nm, p in [('model_hist', p_hist), ('model_logit', p_logit), ('model_log_col', p_log)]:
            if not np.isfinite(p).all():
                continue
            d_brier = (p_mid_entry - yv) ** 2 - (p - yv) ** 2  # positive = model better
            d_ll = -(yv * np.log(np.clip(p_mid_entry, 1e-6, 1 - 1e-6)) + (1 - yv) * np.log(np.clip(1 - p_mid_entry, 1e-6, 1 - 1e-6))) - \
                   -(yv * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - yv) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6)))
            rb = cluster_boot_mean(d_brier, f3_v11.et_date.values)
            rg = cluster_boot_mean(d_brier, f3_v11.game_id.values)
            p_b = max(rb['p'], rg['p']) if np.isfinite(rb['p']) and np.isfinite(rg['p']) else np.nan
            add_ledger(ledger, f'model_{nm}_vs_mid_entry_dBrier', 'model_compare', 'F3_Dec2026', f'{nm} Brier improvement vs entry mid', dict(n=len(f3_v11), val=float(np.mean(d_brier)), ci_lo=rb['ci_lo'], ci_hi=rb['ci_hi'], p=p_b), 'dbrier')
            # vs close
            d_brier_c = (p_mid_close - yv) ** 2 - (p - yv) ** 2
            rb2 = cluster_boot_mean(d_brier_c, f3_v11.et_date.values)
            rg2 = cluster_boot_mean(d_brier_c, f3_v11.game_id.values)
            p_b2 = max(rb2['p'], rg2['p']) if np.isfinite(rb2['p']) and np.isfinite(rg2['p']) else np.nan
            add_ledger(ledger, f'model_{nm}_vs_mid_close_dBrier', 'model_compare', 'F3_Dec2026', f'{nm} Brier improvement vs close mid', dict(n=len(f3_v11), val=float(np.mean(d_brier_c)), ci_lo=rb2['ci_lo'], ci_hi=rb2['ci_hi'], p=p_b2), 'dbrier')
        model_cmp['n_rows'] = len(f3_v11)
        model_cmp['beats_mid_entry_brier'] = bool(model_cmp['model_hist']['brier'] < model_cmp['market_mid_entry']['brier'] or (np.isfinite(model_cmp['model_logit']['brier']) and model_cmp['model_logit']['brier'] < model_cmp['market_mid_entry']['brier']))
        model_cmp['beats_mid_close_brier'] = bool(model_cmp['model_hist']['brier'] < model_cmp['market_mid_close']['brier'] or (np.isfinite(model_cmp['model_logit']['brier']) and model_cmp['model_logit']['brier'] < model_cmp['market_mid_close']['brier']))
        model_cmp['beats_mid_entry_logloss'] = bool(model_cmp['model_hist']['logloss'] < model_cmp['market_mid_entry']['logloss'] or (np.isfinite(model_cmp['model_logit']['logloss']) and model_cmp['model_logit']['logloss'] < model_cmp['market_mid_entry']['logloss']))
        model_cmp['beats_mid_close_logloss'] = bool(model_cmp['model_hist']['logloss'] < model_cmp['market_mid_close']['logloss'] or (np.isfinite(model_cmp['model_logit']['logloss']) and model_cmp['model_logit']['logloss'] < model_cmp['market_mid_close']['logloss']))
        model_cmp['beats_B1_market_close'] = bool(model_cmp['beats_mid_close_brier'] and model_cmp['beats_mid_close_logloss'])
        model_cmp['beats_Kalshi_mid'] = bool(model_cmp['beats_mid_entry_brier'] and model_cmp['beats_mid_entry_logloss'])
    else:
        model_cmp = dict(n_rows=0, beats_B1_market_close=False, beats_Kalshi_mid=False)

    # ---------------- Price-matched placebo (permute y within ask bins on F3 V11) ----------------
    placebo = {}
    if len(f3_v11) >= 10:
        yv = f3_v11.y.values.astype(float); askv = f3_v11.yes_ask.values.astype(float)
        fee = fee_dollars(askv); cost = askv + fee
        treated_roi = float((yv - cost).sum() / cost.sum())
        pool = panel[(panel.entry_band == 'T75') & panel.y.notna() & panel.yes_ask.between(0.85, 0.95) & (panel.spread <= 0.050001)].copy()
        ctrl = pool[~pool.ticker.isin(set(f3_v11.ticker.astype(str)))].copy()
        ctrl['ask'] = pd.to_numeric(ctrl['yes_ask'], errors='coerce'); ctrl['y'] = pd.to_numeric(ctrl['y'], errors='coerce')
        ctrl = ctrl[ctrl.ask.notna() & ctrl.y.notna() & (ctrl.ask > 0) & (ctrl.ask < 1)]
        pl_rois = []
        if len(ctrl) >= 10:
            c_ask = ctrl.ask.values.astype(float); c_y = ctrl.y.values.astype(float)
            c_fee = fee_dollars(c_ask); c_cost = c_ask + c_fee
            cand_lists = []
            for a0 in askv:
                cand = np.where(np.abs(c_ask - a0) <= 0.0100001)[0]
                if len(cand) == 0:
                    cand = np.arange(len(c_ask))
                cand_lists.append(cand)
            for b in range(B):
                picks = np.array([cand_lists[i][rng.integers(0, len(cand_lists[i]))] for i in range(len(askv))])
                pl_rois.append(float((c_y[picks] - c_cost[picks]).sum() / c_cost[picks].sum()))
            pl_rois = np.array(pl_rois)
            p_pl = float((np.sum(pl_rois >= treated_roi) + 1.0) / (B + 1.0))
            placebo = dict(method='price-matched control legs (ask within +/-0.01) sampled from all non-V11 T75 85-95 tight spread legs, 2000x',
                           treated_roi=treated_roi, n_controls=int(len(ctrl)), placebo_mean=float(pl_rois.mean()),
                           placebo_ci=[float(np.percentile(pl_rois, 2.5)), float(np.percentile(pl_rois, 97.5))],
                           p_placebo_ge_treated=p_pl, n=int(len(f3_v11)))
            add_ledger(ledger, 'placebo_f3_v11_price_matched', 'placebo', 'F3_Dec2026', 'price-matched control legs', dict(n=len(f3_v11), val=treated_roi, ci_lo=placebo['placebo_ci'][0], ci_hi=placebo['placebo_ci'][1], p=p_pl), 'roi_placebo')
        else:
            placebo = dict(n=int(len(f3_v11)), n_controls=int(len(ctrl)), p_placebo_ge_treated=np.nan, note='insufficient controls')
    else:
        placebo = dict(n=0)

    # ---------------- Mandatory autonomous feature discovery ----------------
    log('running mandatory candidate feature discovery (closing proxy WF + real-ask Nov->Dec sweep)')
    candidates = ['dog_prior_foul_rate', 'diff_prior_net_eff', 'diff_prior_tov_rate', 'diff_prior_three_share',
                  'game_prior_pace', 'rest_days_diff', 'bench_share_diff', 'fav_prior_blowout_rate']
    cand_results = []
    # Closing proxy WF: sample main>=21, outcome cov10
    cand_df = proxy[proxy.main_line >= 21].copy()
    cand_df['y_cover'] = cand_df['cov10']
    cand_df['et_date'] = cand_df['et_date'].astype(str)
    cand_df['neutral_f'] = cand_df['neutral'].astype(float)
    cand_df['conf_f'] = cand_df['conf'].astype(float)
    test_seasons = [2025, 2026, 2027]
    train_seasons_map = {2025: [2024], 2026: [2024, 2025], 2027: [2024, 2025, 2026]}
    total_test_rows = len(cand_df[cand_df.season.isin(test_seasons)])
    for cand in candidates:
        oos = []
        fold_rows = []
        for ts in test_seasons:
            tr = cand_df[(cand_df.season.isin(train_seasons_map[ts])) & cand_df[cand].notna() & cand_df['y_cover'].notna()].copy()
            te = cand_df[(cand_df.season == ts) & cand_df[cand].notna() & cand_df['y_cover'].notna()].copy()
            if len(tr) < 30 or len(te) < 10 or tr[cand].nunique() < 2:
                fold_rows.append(dict(season=ts, n_train=len(tr), n_test=len(te), delta_brier=np.nan))
                continue
            base_cols = ['main_line', 'conf_f', 'neutral_f']
            Xtr_b = tr[base_cols].values.astype(float); Xte_b = te[base_cols].values.astype(float)
            Xtr_c = np.column_stack([Xtr_b, tr[cand].values.astype(float)])
            Xte_c = np.column_stack([Xte_b, te[cand].values.astype(float)])
            ytr = tr['y_cover'].values.astype(int); yte = te['y_cover'].values.astype(float)
            try:
                mb = Pipeline([('sc', StandardScaler()), ('lr', LogisticRegression(C=1.0, max_iter=1000))]).fit(Xtr_b, ytr)
                mc = Pipeline([('sc', StandardScaler()), ('lr', LogisticRegression(C=1.0, max_iter=1000))]).fit(Xtr_c, ytr)
                pb = mb.predict_proba(Xte_b)[:, 1]; pc = mc.predict_proba(Xte_c)[:, 1]
            except Exception as e:
                log(f'cand {cand} fold {ts} fit err {e}')
                fold_rows.append(dict(season=ts, n_train=len(tr), n_test=len(te), delta_brier=np.nan))
                continue
            tmp = te[['et_date', 'game_id']].copy()
            tmp['y'] = yte; tmp['db'] = (pb - yte) ** 2 - (pc - yte) ** 2
            tmp['dll'] = (-(yte * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - yte) * np.log(np.clip(1 - pb, 1e-6, 1 - 1e-6)))) - \
                         (-(yte * np.log(np.clip(pc, 1e-6, 1 - 1e-6)) + (1 - yte) * np.log(np.clip(1 - pc, 1e-6, 1 - 1e-6))))
            oos.append(tmp)
            fold_rows.append(dict(season=ts, n_train=len(tr), n_test=len(te), delta_brier=float(tmp.db.mean()), delta_logloss=float(tmp.dll.mean())))
        if oos:
            o = pd.concat(oos, ignore_index=True)
            rd = cluster_boot_mean(o.db.values, o.et_date.values)
            rg = cluster_boot_mean(o.db.values, o.game_id.values)
            p_cons = max(rd['p'], rg['p']) if np.isfinite(rd['p']) and np.isfinite(rg['p']) else np.nan
            rdl = cluster_boot_mean(o.dll.values, o.et_date.values)
            rgl = cluster_boot_mean(o.dll.values, o.game_id.values)
            p_cons_ll = max(rdl['p'], rgl['p']) if np.isfinite(rdl['p']) and np.isfinite(rgl['p']) else np.nan
            rec = dict(candidate=cand, scope='closing_proxy_WF', n=len(o), coverage=float(len(o) / total_test_rows),
                       delta_brier=float(o.db.mean()), ci_lo=rd['ci_lo'], ci_hi=rd['ci_hi'], p=p_cons,
                       delta_logloss=float(o.dll.mean()), p_logloss=p_cons_ll, folds=fold_rows)
            cand_results.append(rec)
            add_ledger(ledger, f'cand_proxy_{cand}', 'feature_discovery', 'closing_proxy_WF', f'base+{cand} vs base OOS dBrier', dict(n=len(o), games=int(o.game_id.nunique()), dates=int(o.et_date.nunique()), val=float(o.db.mean()), ci_lo=rd['ci_lo'], ci_hi=rd['ci_hi'], p=p_cons), 'dbrier')
        else:
            cand_results.append(dict(candidate=cand, scope='closing_proxy_WF', n=0, coverage=0.0, delta_brier=np.nan, p=np.nan, folds=fold_rows))
            add_ledger(ledger, f'cand_proxy_{cand}', 'feature_discovery', 'closing_proxy_WF', f'base+{cand} vs base OOS dBrier', dict(n=0, val=np.nan, p=np.nan), 'dbrier', 'insufficient coverage')

    # Real-ask temporal sweep: Nov 2026 train -> Dec 2026 test on kl_fav
    kl_fav['et_date'] = kl_fav['et_date'].astype(str)
    kl_fav['conf_f'] = kl_fav['conf'].fillna(False).astype(float)
    tr_ask = kl_fav[kl_fav.et_date <= '2026-11-30'].copy()
    te_ask = kl_fav[kl_fav.et_date >= '2026-12-01'].copy()
    for cand in candidates:
        tr = tr_ask[tr_ask[cand].notna() & tr_ask.y.notna()].copy()
        te = te_ask[te_ask[cand].notna() & te_ask.y.notna()].copy()
        if len(tr) < 30 or len(te) < 10 or tr[cand].nunique() < 2:
            rec = dict(candidate=cand, scope='realask_NovDec2026_WF', n_test=len(te), n_train=len(tr), coverage=np.nan, delta_brier=np.nan, p=np.nan, status='insufficient')
            cand_results.append(rec)
            add_ledger(ledger, f'cand_realask_{cand}', 'feature_discovery', 'realask_NovDec2026_WF', f'Nov->Dec base+{cand} vs base dBrier', dict(n=len(te), val=np.nan, p=np.nan), 'dbrier', 'insufficient coverage')
            continue
        base_cols = ['main_line', 'cushion']
        Xtr_b = tr[base_cols].values.astype(float); Xte_b = te[base_cols].values.astype(float)
        Xtr_c = np.column_stack([Xtr_b, tr[cand].values.astype(float)])
        Xte_c = np.column_stack([Xte_b, te[cand].values.astype(float)])
        ytr = tr['y'].values.astype(int); yte = te['y'].values.astype(float)
        try:
            mb = Pipeline([('sc', StandardScaler()), ('lr', LogisticRegression(C=1.0, max_iter=1000))]).fit(Xtr_b, ytr)
            mc = Pipeline([('sc', StandardScaler()), ('lr', LogisticRegression(C=1.0, max_iter=1000))]).fit(Xtr_c, ytr)
            pb = mb.predict_proba(Xte_b)[:, 1]; pc = mc.predict_proba(Xte_c)[:, 1]
            tmp = te[['et_date', 'game_id']].copy()
            tmp['db'] = (pb - yte) ** 2 - (pc - yte) ** 2
            rd = cluster_boot_mean(tmp.db.values, tmp.et_date.values)
            rg = cluster_boot_mean(tmp.db.values, tmp.game_id.values)
            p_cons = max(rd['p'], rg['p']) if np.isfinite(rd['p']) and np.isfinite(rg['p']) else np.nan
            rec = dict(candidate=cand, scope='realask_NovDec2026_WF', n_test=len(te), n_train=len(tr), coverage=float(len(te) / max(1, len(te_ask))),
                       delta_brier=float(tmp.db.mean()), ci_lo=rd['ci_lo'], ci_hi=rd['ci_hi'], p=p_cons)
            cand_results.append(rec)
            add_ledger(ledger, f'cand_realask_{cand}', 'feature_discovery', 'realask_NovDec2026_WF', f'Nov->Dec base+{cand} vs base dBrier', dict(n=len(te), games=int(tmp.game_id.nunique()), dates=int(tmp.et_date.nunique()), val=float(tmp.db.mean()), ci_lo=rd['ci_lo'], ci_hi=rd['ci_hi'], p=p_cons), 'dbrier')
        except Exception as e:
            log(f'cand realask {cand} err {e}')
            cand_results.append(dict(candidate=cand, scope='realask_NovDec2026_WF', n_test=len(te), n_train=len(tr), delta_brier=np.nan, p=np.nan, status='fit_error'))
            add_ledger(ledger, f'cand_realask_{cand}', 'feature_discovery', 'realask_NovDec2026_WF', f'Nov->Dec base+{cand} vs base dBrier', dict(n=len(te), val=np.nan, p=np.nan), 'dbrier', 'fit_error')

    # ---------------- Multiplicity across global ledger ----------------
    led = pd.DataFrame(ledger)
    q, h = bh_holm(led['p'].values.astype(float))
    led['q_bh'] = q
    led['p_holm'] = h
    led.to_csv(OUT_LEDGER, index=False)
    n_tests = int(np.isfinite(led['p'].values.astype(float)).sum())
    min_p = float(np.nanmin(led['p'].values.astype(float))) if n_tests else np.nan
    min_q = float(np.nanmin(led['q_bh'].values.astype(float))) if n_tests else np.nan
    min_holm = float(np.nanmin(led['p_holm'].values.astype(float))) if n_tests else np.nan
    bh_pass = int((led['q_bh'] <= 0.05).sum())
    holm_pass = int((led['p_holm'] <= 0.05).sum())
    log(f'ledger tests={len(led)} finite_p={n_tests} min_p={min_p:.4g} min_q={min_q:.4g} min_holm={min_holm:.4g} BH_pass={bh_pass} Holm_pass={holm_pass}')

    # ---------------- Gate evaluation & verdict ----------------
    # Primary real-ask cell: F3 T75 V11 nonconference (hypothesis cell) + all; also broader kalshi Nov-Dec 2026.
    # Find ledger rows for primary cells
    def row_by_id(tid):
        r = led[led.test_id == tid]
        return r.iloc[0].to_dict() if len(r) else {}
    primary_id = 'H1_f3_t75_v11_all'
    primary_row = row_by_id(primary_id)
    nonconf_row = row_by_id('H1_f3_t75_v11_nonconf')
    conf_row = row_by_id('H1_f3_t75_v11_conf')
    kalshi_all_row = row_by_id('H1_kalshi_v11_novdec2026')
    kalshi_dec_row = row_by_id('H1_kalshi_v11_dec2026')
    # Gate on F3 T75 V11 all (hypothesis nonconference test is conf contrast; use all row for n/date/ROI because F3 is almost all nonconf)
    # Pre-registered decision: evaluate gate on primary real-ask cell = F3 T75 V11 nonconference (H1_realask_f3_conference) if n>=50 & dates>=15; else fallback all?
    gate_cell_id = 'H1_f3_t75_v11_nonconf'
    gate_row = nonconf_row if nonconf_row.get('n', 0) >= 50 else primary_row
    def safe(v):
        try:
            v = float(v)
            return v if np.isfinite(v) else np.nan
        except Exception:
            return np.nan
    roi_pos = safe(gate_row.get('value')) > 0 if np.isfinite(safe(gate_row.get('value'))) else False
    ci_date_lo = safe(gate_row.get('ci_lo'))
    ci_game_lo = None
    # need game CI lower for primary gate cell: recompute from f3_v11 nonconf if selected
    # compute both CIs for chosen gate df
    gate_res = res_f3_all if gate_cell_id == 'H1_f3_t75_v11_all' else res_f3_non
    ci_date_lo = gate_res['ci_date_lo']; ci_game_lo = gate_res['ci_game_lo']
    # BH/Holm q for gate cell
    gq = safe(gate_row.get('q_bh')); gh = safe(gate_row.get('p_holm'))
    bh_q_le = bool(np.isfinite(gq) and gq <= 0.05)
    holm_le = bool(np.isfinite(gh) and gh <= 0.05)
    n_ge_50 = bool(gate_res['n'] >= 50)
    dates_ge_15 = bool(gate_res['dates'] >= 15)
    ci_date_gt0 = bool(np.isfinite(ci_date_lo) and ci_date_lo > 0)
    ci_game_gt0 = bool(np.isfinite(ci_game_lo) and ci_game_lo > 0)
    beats_close = bool(model_cmp.get('beats_B1_market_close', False))
    beats_mid = bool(model_cmp.get('beats_Kalshi_mid', False))
    folds_consistent = False  # no full-season real-ask folds exist for 2026-27 beyond Nov-Dec; proxy folds direction not ROI
    # proxy fold sign consistency for cushion 10 diff
    fold_diffs = [r for r in season_fold_cells]
    # determine proxy direction: nonconf cover > conf cover in seasons?
    proxy_season_diffs = []
    for season in [2025, 2026, 2027]:
        base = proxy[(proxy.main_line >= 21) & (proxy.season == season)]
        if (base.conf == True).sum() > 0 and (base.conf == False).sum() > 0:
            proxy_season_diffs.append(float(base.loc[base.conf == False, 'cov10'].mean() - base.loc[base.conf == True, 'cov10'].mean()))
    folds_consistent = bool(len(proxy_season_diffs) >= 2 and (np.array(proxy_season_diffs) > 0).all())  # proxy nonconf premium consistency (not real-ask ROI)
    price_placebo_pass = bool(placebo.get('p_placebo_ge_treated', 1.0) <= 0.05) if placebo.get('n', 0) else False
    EDGE = bool(roi_pos and ci_date_gt0 and ci_game_gt0 and bh_q_le and holm_le and n_ge_50 and dates_ge_15 and folds_consistent and beats_close and beats_mid and price_placebo_pass)
    # Deployable fix: replicated calibration/process improvement without ROI proof (e.g., model Brier improvement significant BH<=0.05)
    DEPLOYABLE_FIX = False
    if not EDGE:
        # check if any candidate/model calibration improvement passes BH<=0.05 and Holm<=0.05
        good = led[(led.family.isin(['feature_discovery', 'model_compare'])) & (led.q_bh <= 0.05) & (led.p_holm <= 0.05) & (led.value > 0)]
        DEPLOYABLE_FIX = bool(len(good) > 0)
    # Verdict: if gate fails but adequate real-ask primary (n>=50 dates>=15) -> NO EDGE; if primary real-ask sample missing -> INCONCLUSIVE
    adequate = n_ge_50 and dates_ge_15
    if EDGE:
        verdict = 'EDGE'
    elif DEPLOYABLE_FIX:
        verdict = 'DEPLOYABLE FIX'
    elif adequate:
        verdict = 'NO EDGE'
    else:
        verdict = 'INCONCLUSIVE'

    # ---------------- Assemble metrics JSON ----------------
    # Feature coverage summary
    feat_cov = {
        'proxy_n_main21_cov10': int(len(proxy[proxy.main_line >= 21])),
        'proxy_candidate_coverage': {c: float(proxy.loc[proxy.main_line >= 21, c].notna().mean()) for c in candidates},
        'kalshi_v11_n': int(len(kl_fav)),
        'kalshi_v11_candidate_coverage': {c: float(kl_fav[c].notna().mean()) for c in candidates} if len(kl_fav) else {},
        'f3_t75_v11_n': int(len(f3_v11)),
        'f3_t75_v11_candidate_coverage': {c: float(f3_v11[c].notna().mean()) for c in candidates} if len(f3_v11) else {},
    }
    # F3 quote_time_log + results.jsonl coverage checks
    qtl_cov = con.execute(f"""
        SELECT count(DISTINCT ticker) AS tickers,
               count(DISTINCT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dates,
               count(DISTINCT game_key) AS games
        FROM read_parquet('{QTL}', union_by_name=true)
        WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame
          AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') BETWEEN '2026-12-03' AND '2026-12-26'
    """).df()
    full_qtl = con.execute(f"""
        SELECT count(DISTINCT ticker) AS tickers,
               count(DISTINCT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dates
        FROM read_parquet('{QTL}', union_by_name=true)
        WHERE pregame
          AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') BETWEEN '2026-12-03' AND '2026-12-26'
    """).df()
    resjson = con.execute(f"""
        SELECT ticker, any_value(result) AS result FROM read_json_auto('{RESULTS}')
        WHERE ticker LIKE 'KXNCAAMBSPREAD-%' GROUP BY ticker
    """).df()
    f3res = f3_v11[['ticker', 'y']].merge(resjson, on='ticker', how='left')
    f3res_matched = int(f3res['result'].notna().sum())
    f3res_final = int(f3res['result'].isin(['yes', 'no']).sum())
    f3res_agree = int((f3res.loc[f3res['result'].isin(['yes', 'no']), 'y'].values ==
                       (f3res.loc[f3res['result'].isin(['yes', 'no']), 'result'] == 'yes').astype(float).values).sum())
    by_month = {}
    if len(kl_fav):
        for ym, ggrp in kl_fav.groupby(kl_fav.et_date.str[:7]):
            rr = roi_cell(ggrp, y_col='y', ask_col='ask', label=str(ym))
            by_month[str(ym)] = {k: rr[k] for k in ['n', 'games', 'dates', 'hit', 'ask', 'roi', 'ci_date_lo', 'ci_date_hi', 'p_date']}
    metrics = {
        'study_id': 'FBQ-1000',
        'title': 'Why NCAAB big-favorite alt-spread cushions decayed after conference play',
        'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'verdict': verdict,
        'EDGE': bool(EDGE),
        'DEPLOYABLE_FIX': bool(DEPLOYABLE_FIX),
        'confidence': 'high for NO EDGE on executable real asks; H1 real-ask conference split and KenPom gap branch INCONCLUSIVE (sample/data missing)',
        'strongest_counterargument': 'The early Dec-2026 V11 pocket may be variance from a previously selected rule; real Kalshi alt-spread quotes exist only for Nov-Dec 2026 (conference play starts mostly in January), so conference/nonconference real-ask power is limited and closing-line cover proxies cannot substitute for executable asks.',
        'primary_metrics': {
            'f3_t75_v11_all': res_f3_all,
            'f3_t75_v11_nonconf': res_f3_non,
            'f3_t75_v11_conf': res_f3_conf,
            'f3_t75_v11_nonconf_minus_conf': diff_f3_conf,
            'kalshi_v11_novdec2026': res_kl_all,
            'kalshi_v11_dec2026': res_kl_dec,
            'proxy_main21_cushion10': proxy_cells.get('cushion_10'),
            'gate_cell': gate_cell_id,
            'gate_res': gate_res,
        },
        'gate': {
            'gate_cell': gate_cell_id,
            'roi_positive': bool(roi_pos),
            'ci_date_lower_gt0': bool(ci_date_gt0),
            'ci_game_lower_gt0': bool(ci_game_gt0),
            'bh_q_le_05': bool(bh_q_le),
            'holm_le_05': bool(holm_le),
            'n_ge_50': bool(n_ge_50),
            'dates_ge_15': bool(dates_ge_15),
            'folds_consistent': bool(folds_consistent),
            'proxy_season_nonconf_minus_conf_cov10': proxy_season_diffs,
            'beats_B1_market_close': bool(beats_close),
            'beats_Kalshi_mid': bool(beats_mid),
            'price_matched_placebo_pass': bool(price_placebo_pass),
            'adequate_realask_sample': bool(adequate),
            'EDGE': bool(EDGE),
            'DEPLOYABLE_FIX': bool(DEPLOYABLE_FIX),
            'primary_realask_conf_n': int(len(f3_conf)),
            'primary_realask_conf_dates': int(f3_conf.et_date.nunique()) if len(f3_conf) else 0,
            'primary_kenpom_gap_status': 'INCONCLUSIVE',
        },
        'data_availability': {
            'kenpom_team_ratings_pit': kp_info,
            'kenpom_four_factors_pit': {'min_as_of': kp_info['ff_min_as_of'], 'max_as_of': kp_info['ff_max_as_of']},
            'kenpom_gap_reason': 'PIT snapshots only start as_of_date=2026-12-26 (4 dates), after historical seasons and after pre-holdout Dec 3-26 games; cannot join leak-free before prediction.',
            'f3_coverage': {
                'full_qtl_pregame_precutoff_tickers': int(full_qtl.tickers.iloc[0]),
                'full_qtl_pregame_precutoff_dates': int(full_qtl.dates.iloc[0]),
                'qtl_15plus_dates_23kplus_legs_gate': bool(full_qtl.dates.iloc[0] >= 15 and full_qtl.tickers.iloc[0] >= 23000),
                'cbb_f3_graded_rows': int(len(panel)),
                'cbb_f3_graded_dates': int(panel.et_date.nunique()),
                'qtl_ncaab_spread_precutoff_tickers': int(qtl_cov.tickers.iloc[0]),
                'qtl_ncaab_spread_precutoff_dates': int(qtl_cov.dates.iloc[0]),
                'qtl_ncaab_spread_precutoff_games': int(qtl_cov.games.iloc[0]),
                'results_jsonl_ncaab_spread_tickers': int(len(resjson)),
                'f3_t75_v11_results_matched': f3res_matched,
                'f3_t75_v11_results_finalized': f3res_final,
                'f3_t75_v11_results_agree_with_entry_y': f3res_agree,
                'f3_t75_v11_games': int(f3_v11.game_id.nunique()),
                'f3_t75_v11_dates': int(f3_v11.et_date.nunique()),
            },
            'kalshi_legs_85_95_ncaab_spread_mapped': int(len(sp)),
            'kalshi_legs_note': 'kalshi_legs_85_95.csv.gz NCAAB has only Nov-Dec windows (975 legs in 2025, 16503 in 2026); no Jan-Apr real-ask alt spread legs.',
            'no_synthetic_rows': True,
            'maker_roi_claim': False,
        },
        'f3_v11': {
            'n': int(len(f3_v11)), 'games': int(f3_v11.game_id.nunique()), 'dates': int(f3_v11.et_date.nunique()),
            'conf_n': int(len(f3_conf)), 'nonconf_n': int(len(f3_non)),
            'by_date': f3_v11.groupby('et_date').agg(n=('y', 'size'), hit=('y', 'mean'), ask=('yes_ask', 'mean')).reset_index().to_dict('records') if len(f3_v11) else [],
            'by_band': panel[base_f3].groupby('entry_band').agg(n=('y', 'size'), hit=('y', 'mean'), ask=('yes_ask', 'mean')).reset_index().to_dict('records'),
        },
        'kalshi_v11': {
            'all_n': int(len(kl_fav)), 'all_games': int(kl_fav.game_id.nunique()), 'all_dates': int(kl_fav.et_date.nunique()),
            'dec_n': int(len(kl_fav_dec)), 'dec_games': int(kl_fav_dec.game_id.nunique()), 'dec_dates': int(kl_fav_dec.et_date.nunique()),
            'by_month': by_month,
        },
        'h1_proxy': {
            'cells': {k: {'n_non': v['n_non'], 'n_conf': v['n_conf'],
                          'cover_non': v['cover_non']['val'], 'cover_conf': v['cover_conf']['val'],
                          'diff': v['diff']} for k, v in proxy_cells.items()},
            'season_folds_cushion10': season_fold_cells,
            'phase_table_main21': pivot_proxy.to_dict('records'),
        },
        'h2': {
            'dog_foul_low_threshold': foul_low_thr, 'dog_foul_median_2024_2026': foul_med,
            'kalshi_cells': h2, 'kalshi_did_lowfoul': did,
            'proxy_cells': h2_proxy, 'proxy_did_lowfoul': pdid,
            'n_fav': int(len(kl_fav)), 'n_dog': int(len(kl_dog)),
        },
        'h3': h3,
        'model_comparison': model_cmp,
        'placebo': placebo,
        'feature_discovery': {
            'candidates': candidates, 'coverage': feat_cov['proxy_candidate_coverage'],
            'results': cand_results,
        },
        'multiplicity': {
            'ledger_rows': int(len(led)), 'finite_p_tests': n_tests, 'min_p': min_p, 'min_bh_q': min_q,
            'min_holm_p': min_holm, 'bh_q_le_0.05_count': bh_pass, 'holm_le_0.05_count': holm_pass,
        },
        'artifacts': {
            'report': str(RUN / 'fbq1000_env_ncaab_cushion_conference_transition.md'),
            'metrics_json': str(OUT_JSON),
            'script': str(RUN / 'fbq1000_env_ncaab_cushion_conference_transition.py'),
            'ledger_csv': str(OUT_LEDGER),
            'prereg': str(RUN / 'fbq1000_env_ncaab_cushion_conference_transition_prereg.json'),
            'preds_csv_note': 'temporary OOS preds written then deleted per disk-hygiene rule because verdict is not EDGE/DEPLOYABLE FIX',
        },
        'elapsed_sec': round(time.time() - T0, 1),
    }
    with open(OUT_JSON, 'w') as f:
        json.dump(metrics, f, indent=2, default=str)
    if (not EDGE) and (not DEPLOYABLE_FIX):
        try:
            if OUT_PREDS.exists():
                OUT_PREDS.unlink()
                log(f'deleted non-winner OOS preds dump per disk hygiene: {OUT_PREDS.name}')
        except Exception as e:
            log(f'preds delete error: {e}')
    log(f'wrote metrics JSON -> {OUT_JSON.name}; verdict={verdict}; elapsed={time.time()-T0:.1f}s')
    # compact console summary
    print('SUMMARY:', json.dumps({
        'verdict': verdict,
        'f3_t75_v11_all': {k: res_f3_all[k] for k in ['n', 'games', 'dates', 'hit', 'ask', 'roi', 'ci_date_lo', 'ci_date_hi', 'p_date', 'ci_game_lo', 'ci_game_hi', 'p_game']},
        'f3_t75_v11_nonconf': {k: res_f3_non[k] for k in ['n', 'games', 'dates', 'hit', 'ask', 'roi', 'ci_date_lo', 'ci_date_hi', 'p_date']},
        'f3_conf_n': int(len(f3_conf)),
        'kalshi_v11_all': {k: res_kl_all[k] for k in ['n', 'games', 'dates', 'hit', 'ask', 'roi', 'ci_date_lo', 'ci_date_hi', 'p_date']},
        'proxy_c10_diff': proxy_cells.get('cushion_10', {}).get('diff'),
        'h2_did': did,
        'h3_pairs': h3.get('n_pairs'),
        'model_cmp': {k: model_cmp.get(k) for k in ['beats_B1_market_close', 'beats_Kalshi_mid']},
        'ledger': {'rows': int(len(led)), 'finite_p': n_tests, 'min_q': min_q, 'min_holm': min_holm},
    }, default=str))
    con.close()

if __name__ == '__main__':
    main()
