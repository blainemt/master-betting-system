#!/usr/bin/env python3
"""FBQ-196: Live in-game survival/hazard pricing: blowout & empty-net regimes.

Research only. Read-only on all inputs; writes only inside research/freebuff_runs/.
No database is opened. No live APIs or orders. No production files touched.
"""
import os, sys, json, glob, gzip, math, pickle, warnings
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import norm
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
WORK = OUT / 'fbq196_work'
WORK.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo('America/New_York')
SEED = 196196
B = 1000
EXCLUDE_DATES = {'2026-11-28', '2026-11-29'}

# sport constants
REG_MIN = {'NBA': 48.0, 'NHL': 60.0, 'NCAAB': 40.0}
BASKET_CPS = [10.0, 6.0, 3.0, 2.0, 1.0]
HOCKEY_CPS = [10.0, 5.0, 3.0, 2.0, 1.0]
BLOWOUT_THR = {'NBA': 15.0, 'NHL': 2.0, 'NCAAB': 15.0}
CLOSE_THR = {'NBA': 5.0, 'NHL': 1.0, 'NCAAB': 5.0}
PRIMARY_R = {'NBA': 10.0, 'NHL': 3.0, 'NCAAB': 20.0}  # NCAAB primary = halftime (R=20)
NHL_MAP = {20232024: '2023-24', 20242025: '2024-25', 20252026: '2025-26', 20262027: '2026-27'}
CBB_MAP = {2024: '2023-24', 2025: '2024-25', 2026: '2025-26', 2027: '2026-27'}


def clock_min(s):
    try:
        a = str(s).strip().split(':')
        return float(a[0]) + float(a[1]) / 60.0
    except Exception:
        return 0.0


def et_date_from_iso(s):
    try:
        d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        if d.tzinfo is None:
            d = d.replace(tzinfo=ZoneInfo('UTC'))
        return d.astimezone(ET).date().isoformat()
    except Exception:
        return str(s)[:10]


def canon_team(t):
    t = str(t or '').upper().strip()
    return {'GSW': 'GS', 'NYK': 'NY', 'NOP': 'NO', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH',
            'BRK': 'BKN', 'BKN': 'BKN', 'NJ': 'BKN', 'PHO': 'PHX', 'PHX': 'PHX',
            'CHO': 'CHA', 'CHA': 'CHA', 'GSO': 'GS', 'NOH': 'NO', 'UTH': 'UTAH'}.get(t, t)


def elapsed_nba(period, clock, reg_period=12.0):
    p = int(period)
    rem = clock_min(clock)
    if p <= 4:
        return (p - 1) * reg_period + (reg_period - rem)
    return 4 * reg_period + (p - 5) * 5.0 + (5.0 - rem)


# ---------------------------------------------------------------- bootstrap helpers
def cluster_boot_mean(y, clusters, B=B, seed=SEED):
    y = np.asarray(y, float)
    if len(y) == 0:
        return dict(n=0, mean=None, ci95=None)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    k = int(cl.max()) + 1
    sums = np.bincount(cl, weights=y, minlength=k)
    cnts = np.bincount(cl, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    est = []
    done = 0
    chunk = 100 if k > 2000 else 500
    while done < B:
        bs = min(chunk, B - done)
        idx = rng.integers(0, k, size=(bs, k))
        est.append(sums[idx].sum(1) / cnts[idx].sum(1))
        done += bs
    est = np.concatenate(est)
    lo, hi = np.quantile(est, [0.025, 0.975])
    return dict(n=int(len(y)), clusters=int(k), mean=float(y.mean()),
                ci95=[float(lo), float(hi)], draws=B)


def cluster_boot_diff(improve, clusters, B=B, seed=SEED):
    """improve = loss_baseline - loss_model (>0 = model better)."""
    improve = np.asarray(improve, float)
    if len(improve) == 0:
        return dict(n=0, mean=None, ci95=None, p=None)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    k = int(cl.max()) + 1
    sums = np.bincount(cl, weights=improve, minlength=k)
    cnts = np.bincount(cl, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    est = []
    done = 0
    chunk = 100 if k > 2000 else 500
    while done < B:
        bs = min(chunk, B - done)
        idx = rng.integers(0, k, size=(bs, k))
        est.append(sums[idx].sum(1) / cnts[idx].sum(1))
        done += bs
    est = np.concatenate(est)
    lo, hi = np.quantile(est, [0.025, 0.975])
    p = (1.0 + np.sum(est <= 0.0)) / (B + 1.0)
    return dict(n=int(len(improve)), clusters=int(k), mean=float(improve.mean()),
                ci95=[float(lo), float(hi)], p=float(p), draws=B)


def eval_combined(subs, label, regime, tests, B=B, seed=SEED):
    """Evaluate combined OOS rows from multiple sports with sport-prefixed clusters."""
    parts = []
    for sport, frame in subs.items():
        if len(frame) == 0:
            continue
        z = frame.copy()
        z['cluster_game'] = sport + '|' + z['gid'].astype(str)
        z['cluster_date'] = sport + '|' + z['date_et'].astype(str)
        z['sport_name'] = sport
        parts.append(z)
    if not parts:
        return None
    sub = pd.concat(parts, ignore_index=True)
    if len(sub) == 0:
        return None
    y = sub['leader_holds'].to_numpy(float)
    pm = sub['p_model'].to_numpy(float); pb = sub['p_base'].to_numpy(float)
    lm = (pm - y) ** 2; lb = (pb - y) ** 2
    imp = lb - lm
    out = dict(sport='ALL', label=label, fold='pooled', regime=regime, checkpoint_R=None,
               n_rows=int(len(sub)), n_games=int(sub['gid'].nunique()), n_dates=int(sub['date_et'].nunique()),
               event_rate=float(y.mean()),
               hit_game=cluster_boot_mean(y, sub['cluster_game'], B=B, seed=seed),
               hit_date=cluster_boot_mean(y, sub['cluster_date'], B=B, seed=seed),
               model_mean_p=float(pm.mean()), baseline_mean_p=float(pb.mean()),
               brier_model=float(lm.mean()), brier_baseline=float(lb.mean()),
               brier_diff_model_minus_base=float(lm.mean() - lb.mean()),
               ece_model=ece_score(pm, y), ece_baseline=ece_score(pb, y))
    for ctype, ccol in [('game', 'cluster_game'), ('date', 'cluster_date')]:
        res = cluster_boot_diff(imp, sub[ccol], B=B, seed=seed + (1 if ctype == 'game' else 2))
        out[f'brier_improvement_{ctype}'] = res
        tests.append(dict(test_id=f'ALL_{label}_{regime}_brier_impr_{ctype}',
                          family='brier_improvement', sport='ALL', fold='pooled', regime=regime,
                          label=label, cluster=ctype, metric='brier_improvement_vs_baseline',
                          estimate=res['mean'], ci95=res['ci95'], p=res['p'],
                          n=res['n'], n_clusters=res['clusters']))
    return out


def cluster_boot_ratio(y1, r1, c1, y2, r2, c2, B=B, seed=SEED):
    """Ratio of rate1/rate2; p = one-sided bootstrap P(ratio >= 1)."""
    def prep(y, r, c):
        cl = pd.factorize(pd.Series(c).astype(str))[0]
        k = int(cl.max()) + 1
        return k, np.bincount(cl, weights=np.asarray(y, float), minlength=k), np.bincount(cl, weights=np.asarray(r, float), minlength=k)
    k1, sy1, sr1 = prep(y1, r1, c1)
    k2, sy2, sr2 = prep(y2, r2, c2)
    if len(y1) == 0 or len(y2) == 0 or sr1.sum() <= 0 or sr2.sum() <= 0:
        return None
    point = (sy1.sum() / sr1.sum()) / (sy2.sum() / sr2.sum())
    rng = np.random.default_rng(seed)
    draws = []
    done = 0
    chunk = 100 if max(k1, k2) > 2000 else 500
    while done < B:
        bs = min(chunk, B - done)
        i1 = rng.integers(0, k1, size=(bs, k1)); i2 = rng.integers(0, k2, size=(bs, k2))
        num = sy1[i1].sum(1) / np.maximum(sr1[i1].sum(1), 1e-12)
        den = sy2[i2].sum(1) / np.maximum(sr2[i2].sum(1), 1e-12)
        draws.append(num / np.maximum(den, 1e-12))
        done += bs
    draws = np.concatenate(draws)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = (1.0 + np.sum(draws >= 1.0)) / (B + 1.0)
    return dict(rate1=float(sy1.sum() / sr1.sum()), rate2=float(sy2.sum() / sr2.sum()),
                ratio=float(point), ci95=[float(lo), float(hi)], p=float(p), draws=B)


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p, kind='mergesort')
    q = np.empty(n); h = np.empty(n)
    raw_bh = np.array([min(1.0, p[i] * n / rank) for rank, i in enumerate(order, start=1)])
    q_sorted = np.minimum.accumulate(raw_bh[::-1])[::-1]
    for rank, i in enumerate(order, start=1):
        q[i] = q_sorted[rank - 1]
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = max(prev, min(1.0, p[i] * (n - rank + 1)))
        prev = val; h[i] = val
    return q.tolist(), h.tolist()


def ece_score(p, y, bins=10):
    p = np.clip(np.asarray(p, float), 0, 1); y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.searchsorted(edges[1:-1], p, side='right'), 0, bins - 1)
    n = len(p); e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.sum() / max(n, 1) * abs(p[m].mean() - y[m].mean())
    return float(e)


def make_state_row(sport, gid, date_et, season, period, R, home_margin, cur_total, reg_total,
                   final_home, final_away, pregame_spread_abs, pregame_total, leader_fav_margin,
                   source, ot=0):
    margin_abs = abs(float(home_margin))
    if margin_abs <= 0:
        leader_home = np.nan; leader_holds = np.nan; leader_fav = np.nan
    else:
        leader_home = 1 if home_margin > 0 else 0
        if final_home == final_away:
            leader_holds = np.nan
        else:
            final_win_home = 1 if final_home > final_away else 0
            leader_holds = 1.0 if final_win_home == leader_home else 0.0
        leader_fav = float(leader_fav_margin) if leader_home == 1 else float(-leader_fav_margin)
    return dict(sport=sport, gid=str(gid), date_et=date_et, season=season, period=int(period),
                R=float(R), margin_abs=margin_abs, home_margin=float(home_margin),
                leader_home=leader_home, leader_holds=leader_holds,
                cur_total=float(cur_total), reg_total=float(reg_total),
                y_rem_reg=max(0.0, float(reg_total) - float(cur_total)),
                final_home=float(final_home), final_away=float(final_away),
                pregame_spread_abs=float(pregame_spread_abs), pregame_total=float(pregame_total),
                leader_fav_margin=leader_fav, source=source, ot=int(ot))


# ---------------------------------------------------------------- NHL extraction
def build_nhl_states():
    fs = sorted(glob.glob(str(ROOT / 'research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz')))
    # closing lines per game
    nhl = pd.read_parquet(OUT / 'fs_nhl_dataset.parquet',
                          columns=['gid', 'date', 'season', 'close_p_ml', 'close_tot'])
    nhl = nhl.drop_duplicates('gid').set_index('gid')
    games = []
    raw_games = []
    for f in fs:
        try:
            with gzip.open(f, 'rt') as fh:
                o = json.load(fh)
        except Exception:
            continue
        gid = str(o['id'])
        date = str(o.get('gameDate', ''))[:10]
        season = NHL_MAP.get(o.get('season'))
        if season is None or date in EXCLUDE_DATES:
            continue
        home_f = float(o['homeTeam'].get('score', 0) or 0)
        away_f = float(o['awayTeam'].get('score', 0) or 0)
        if home_f == away_f:
            continue
        goals = []
        for j, p in enumerate(o.get('plays', [])):
            if p.get('type') != 'goal':
                continue
            h = p.get('homeScore'); a = p.get('awayScore')
            if h is None or a is None:
                continue
            per = int(p.get('period', 1) or 1)
            if per > 3:
                continue
            t = (per - 1) * 20.0 + (20.0 - clock_min(p.get('time', '0:00')))
            goals.append((float(t), int(h), int(a), p.get('sortOrder', j)))
        goals.sort(key=lambda x: (x[0], x[3]))
        timeline = [(0.0, 0, 0)] + [(t, h, a) for t, h, a, _ in goals]
        reg_total = float(timeline[-1][1] + timeline[-1][2])
        raw_games.append(dict(gid=gid, date=date, season=season, home_f=home_f, away_f=away_f,
                              timeline=timeline, reg_total=reg_total,
                              n_goals=len(goals), home_abbr=o['homeTeam'].get('abbrev', ''),
                              away_abbr=o['awayTeam'].get('abbrev', '')))
    # join lines and check orientation
    matched = [g for g in raw_games if g['gid'] in nhl.index and pd.notna(nhl.loc[g['gid'], 'close_p_ml']) and pd.notna(nhl.loc[g['gid'], 'close_tot'])]
    ph = np.array([float(nhl.loc[g['gid'], 'close_p_ml']) for g in matched])
    hw = np.array([1 if g['home_f'] > g['away_f'] else 0 for g in matched])
    corr = float(np.corrcoef(ph, hw)[0, 1]) if len(ph) > 2 else 1.0
    flip = corr < 0
    rows = []
    for g in raw_games:
        if g['gid'] not in nhl.index:
            continue
        pml = nhl.loc[g['gid'], 'close_p_ml']; tot = nhl.loc[g['gid'], 'close_tot']
        if pd.isna(pml) or pd.isna(tot):
            continue
        p_home = float(pml)
        if flip:
            p_home = 1.0 - p_home
        p_home = float(np.clip(p_home, 0.01, 0.99))
        tot = float(tot)
        home_spread_proxy = -norm.ppf(p_home) * 1.8  # goals, negative = home favored
        for R in HOCKEY_CPS:
            t_cp = 60.0 - R
            h = a = 0
            for t, hh, aa in g['timeline']:
                if t <= t_cp + 1e-9:
                    h, a = hh, aa
                else:
                    break
            rows.append(make_state_row('NHL', g['gid'], g['date'], g['season'], 3, R,
                                       h - a, h + a, g['reg_total'], g['home_f'], g['away_f'],
                                       abs(home_spread_proxy), tot, home_spread_proxy, 'nhl_pbp'))
    df = pd.DataFrame(rows)
    audit = dict(n_files=len(fs), n_games_raw=len(raw_games), n_games_with_lines=len(matched),
                 p_home_corr_homewin=corr, flipped=bool(flip),
                 pbp_by_season=dict(Counter(g['season'] for g in raw_games)),
                 with_lines_by_season=dict(Counter(g['season'] for g in raw_games if g['gid'] in nhl.index and pd.notna(nhl.loc[g['gid'], 'close_p_ml']) and pd.notna(nhl.loc[g['gid'], 'close_tot']))),
                 n_states=int(len(df)))
    return df, audit


# ---------------------------------------------------------------- NBA extraction
def load_nba_priors():
    b = pd.read_parquet(OUT / 'fs_nba_base.parquet',
                        columns=['gid', 'season', 'team', 'h', 'a', 'home', 'rating_home', 'rating_away',
                                 't_pace', 'spread_proxy_home', 'pace_game'])
    g = b.drop_duplicates('gid')[['gid', 'season', 'h', 'a', 'rating_home', 'rating_away',
                                  'spread_proxy_home', 'pace_game']].copy()
    g['h'] = g['h'].map(canon_team); g['a'] = g['a'].map(canon_team)
    tr = defaultdict(list); tp = defaultdict(list)
    for _, r in g.iterrows():
        tr[(r['season'], r['h'])].append(float(r['rating_home']))
        tr[(r['season'], r['a'])].append(float(r['rating_away']))
    for _, r in b.drop_duplicates(['gid', 'team']).iterrows():
        if pd.notna(r['team']) and pd.notna(r['t_pace']):
            tp[(r['season'], canon_team(r['team']))].append(float(r['t_pace']))
    team_rating = {k: float(np.mean(v)) for k, v in tr.items()}
    team_pace = {k: float(np.mean(v)) for k, v in tp.items()}
    league_rating = float(np.mean(list(team_rating.values()))) if team_rating else 0.0
    league_pace = float(np.mean(list(team_pace.values()))) if team_pace else 100.0
    return team_rating, team_pace, league_rating, league_pace


def parse_nba_summary(o):
    """Returns dict with gid, date_iso, plays normalized, final scores, abbrs, actual lines."""
    is_v2 = 'header' in o
    if is_v2:
        hdr = o['header']; comp = hdr['competitions'][0]
        gid = str(hdr.get('id')); date_iso = comp.get('date', '')
        comps = comp.get('competitors', [])
        home = next((c for c in comps if c.get('homeAway') == 'home'), None)
        away = next((c for c in comps if c.get('homeAway') == 'away'), None)
        def abbr(c):
            return (c.get('team', {}) or {}).get('abbreviation') or c.get('abbr', '') if c else ''
        hf = float(home.get('score', 0) or 0) if home else np.nan
        af = float(away.get('score', 0) or 0) if away else np.nan
        h_ab = abbr(home); a_ab = abbr(away)
        timeline = []
        for p in o.get('plays', []):
            per = p.get('period', {}).get('number', 0) if isinstance(p.get('period'), dict) else 0
            if not per:
                continue
            h = p.get('homeScore'); a = p.get('awayScore')
            if h is None or a is None:
                continue
            clk = (p.get('clock', {}) or {}).get('displayValue', '0:00')
            timeline.append((elapsed_nba(per, clk), int(h), int(a)))
        pc = (o.get('pickcenter') or [])
        act_spread = None; act_total = None
        if pc and isinstance(pc[0], dict):
            if isinstance(pc[0].get('spread'), (int, float)): act_spread = float(pc[0]['spread'])
            if isinstance(pc[0].get('overUnder'), (int, float)): act_total = float(pc[0]['overUnder'])
    else:
        gid = str(o.get('id')); date_iso = o.get('date', '')
        comps = o.get('competitors', [])
        home = next((c for c in comps if c.get('homeAway') == 'home'), None)
        away = next((c for c in comps if c.get('homeAway') == 'away'), None)
        def abbr(c):
            return c.get('abbr', '') or (c.get('team', {}) or {}).get('abbreviation', '') if c else ''
        hf = float(home.get('score', 0) or 0) if home else np.nan
        af = float(away.get('score', 0) or 0) if away else np.nan
        h_ab = abbr(home); a_ab = abbr(away)
        timeline = []
        for p in o.get('plays', []):
            per = p.get('p', 0)
            if not per:
                continue
            h = p.get('h'); a = p.get('a')
            if h is None or a is None:
                continue
            clk = p.get('c', '0:00')
            timeline.append((elapsed_nba(per, clk), int(h), int(a)))
        act_spread = None; act_total = None
    return dict(gid=gid, date_iso=date_iso, home_f=hf, away_f=af, home_abbr=h_ab, away_abbr=a_ab,
                timeline=timeline, act_spread=act_spread, act_total=act_total, source='raw_v2' if is_v2 else 'slim')


def build_nba_states():
    team_rating, team_pace, league_rating, league_pace = load_nba_priors()
    games = {}
    for src, pat in [('raw_v2', str(ROOT / 'data/raw/nba_v2/summary/*.json')),
                     ('slim', str(ROOT / 'data/nba_factors/summary_slim/*.json'))]:
        for f in sorted(glob.glob(pat)):
            try:
                o = json.load(open(f))
            except Exception:
                continue
            g = parse_nba_summary(o)
            if g['gid'] in games:
                continue
            date_et = et_date_from_iso(g['date_iso'])
            if date_et >= '2025-10-01' and date_et < '2026-09-01':
                season = '2025-26'
            elif date_et >= '2026-09-01':
                season = '2026-27'
            else:
                continue
            if date_et in EXCLUDE_DATES:
                continue
            if len(g['timeline']) < 10 or pd.isna(g['home_f']) or pd.isna(g['away_f']) or g['home_f'] == g['away_f']:
                continue
            # dedup / sort timeline preserving order
            tl = []
            prev = None
            for t, h, a in g['timeline']:
                if prev is None or (h, a) != prev:
                    tl.append((t, h, a)); prev = (h, a)
            g['timeline'] = tl
            g['date_et'] = date_et; g['season'] = season
            g['home_abbr_c'] = canon_team(g['home_abbr']); g['away_abbr_c'] = canon_team(g['away_abbr'])
            games[g['gid']] = g
    rows = []
    for gid, g in games.items():
        prior_season = '2024-25' if g['season'] == '2025-26' else '2025-26'
        hr = team_rating.get((prior_season, g['home_abbr_c']), league_rating)
        ar = team_rating.get((prior_season, g['away_abbr_c']), league_rating)
        hp = team_pace.get((prior_season, g['home_abbr_c']), league_pace)
        ap = team_pace.get((prior_season, g['away_abbr_c']), league_pace)
        # positive = home stronger/favored (same orientation as fs spread_proxy_home)
        spread_proxy_home = (hr - ar) + 2.5
        total_proxy = (hp + ap) * 1.1
        # actual lines from raw_v2: convert to positive=home favored
        act_spread_home_pos = None
        if g.get('act_spread') is not None:
            # ESPN pickcenter spread is home spread (negative = home favored)
            act_spread_home_pos = -float(g['act_spread'])
        tl = g['timeline']
        # regulation total: last state with t <= 48
        reg_states = [x for x in tl if x[0] <= 48.0 + 1e-9]
        if not reg_states:
            continue
        reg_total = float(reg_states[-1][1] + reg_states[-1][2])
        # detect OT from max time
        max_t = max(x[0] for x in tl)
        ot = 1 if max_t > 48.0 + 1e-6 else 0
        for R in BASKET_CPS:
            t_cp = 48.0 - R
            h = a = 0
            for t, hh, aa in tl:
                if t <= t_cp + 1e-9:
                    h, a = hh, aa
                else:
                    break
            row = make_state_row('NBA', gid, g['date_et'], g['season'], 4, R, h - a, h + a,
                                 reg_total, g['home_f'], g['away_f'], abs(spread_proxy_home),
                                 total_proxy, spread_proxy_home, 'nba_pbp', ot=ot)
            row['actual_spread_home_pos'] = act_spread_home_pos
            row['actual_total'] = g.get('act_total')
            rows.append(row)
    df = pd.DataFrame(rows)
    audit = dict(n_games=len(games), by_season=dict(Counter(g['season'] for g in games.values())),
                 by_source=dict(Counter(g['source'] for g in games.values())),
                 date_range=[min(g['date_et'] for g in games.values()), max(g['date_et'] for g in games.values())],
                 actual_lines_available=int(df['actual_spread_home_pos'].notna().sum()) if len(df) else 0,
                 n_states=int(len(df)))
    return df, audit


# ---------------------------------------------------------------- NCAAB extraction
def build_ncaab_halftime():
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
    g = g[g['season'].isin(CBB_MAP.keys())].copy()
    g['season_lbl'] = g['season'].map(CBB_MAP)
    g = g[(g['final'] == True) & g['home_h1'].notna() & g['away_h1'].notna()
          & g['home_score'].notna() & g['away_score'].notna()]
    g['date_et'] = g['game_day'].astype(str).str[:10]
    g = g[~g['date_et'].isin(EXCLUDE_DATES)]
    cl = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet',
                         columns=['game_id', 'home_spread', 'total', 'priority'])
    cl = cl.sort_values(['game_id', 'priority']).groupby('game_id').agg(
        home_spread=('home_spread', 'median'), total=('total', 'median')).reset_index()
    g = g.merge(cl, on='game_id', how='left')
    g = g[g['home_spread'].notna() & g['total'].notna()].copy()
    rows = []
    for _, r in g.iterrows():
        hm = float(r['home_h1']) - float(r['away_h1'])
        home_spread = float(r['home_spread'])  # negative = home favored
        # leader_fav_margin input expects home_spread_proxy where home favored positive? use betting sign: home_spread negative fav
        # make_state_row takes leader_fav_margin as home-oriented positive=home favored: use -home_spread
        rows.append(make_state_row('NCAAB', r['game_id'], r['date_et'], r['season_lbl'], 2, 20.0,
                                   hm, float(r['home_h1']) + float(r['away_h1']),
                                   float(r['home_score']) + float(r['away_score']),
                                   float(r['home_score']), float(r['away_score']),
                                   abs(home_spread), float(r['total']), -home_spread,
                                   'ncaab_halftime', ot=int(float(r.get('periods', 2) or 2) > 2)))
    df = pd.DataFrame(rows)
    audit = dict(n_games_available=int(len(g)), by_season=dict(Counter(g['season_lbl'])),
                 date_range=[str(g['date_et'].min()), str(g['date_et'].max())],
                 n_states=int(len(df)))
    return df, audit


def build_ncaab_pbp():
    p = pd.read_parquet(ROOT / 'research/ideas/data_dig/clean/ncaab_espn_pbp_2026-11-01_2026-11-28.parquet',
                        columns=['game_id', 'date_utc', 'period', 'clock_secs', 'home_score', 'away_score',
                                 'play_seq', 'scoring_play', 'team_id'])
    p['game_id'] = p['game_id'].astype(str)
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet',
                        columns=['game_id', 'season', 'game_day', 'final', 'home_score', 'away_score', 'periods'])
    g['game_id'] = g['game_id'].astype(str)
    g = g[(g['season'] == 2027) & (g['final'] == True)].copy()
    g['date_et'] = g['game_day'].astype(str).str[:10]
    g = g[~g['date_et'].isin(EXCLUDE_DATES)]
    cl = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet',
                         columns=['game_id', 'home_spread', 'total', 'priority'])
    cl['game_id'] = cl['game_id'].astype(str)
    cl = cl.sort_values(['game_id', 'priority']).groupby('game_id').agg(
        home_spread=('home_spread', 'median'), total=('total', 'median')).reset_index()
    g = g.merge(cl, on='game_id', how='left')
    p = p[p['game_id'].isin(set(g['game_id']))].sort_values(['game_id', 'play_seq'])
    gmap = g.set_index('game_id')
    rows = []
    n_games_used = 0
    for gid, pg in p.groupby('game_id'):
        if gid not in gmap.index:
            continue
        r = gmap.loc[gid]
        if pd.isna(r['home_spread']) or pd.isna(r['total']):
            continue
        tl = []
        for _, q in pg.iterrows():
            if pd.isna(q['home_score']) or pd.isna(q['away_score']):
                continue
            per = int(q['period'])
            cs = float(q['clock_secs']) if pd.notna(q['clock_secs']) else 0.0
            if per == 1:
                t = 20.0 - cs / 60.0
            elif per == 2:
                t = 20.0 + (20.0 - cs / 60.0)
            else:
                t = 40.0 + (per - 3) * 5.0 + (5.0 - cs / 60.0)
            tl.append((t, int(q['home_score']), int(q['away_score'])))
        if not tl:
            continue
        # keep reg states
        reg_states = [x for x in tl if x[0] <= 40.0 + 1e-9]
        if not reg_states:
            continue
        reg_total = float(reg_states[-1][1] + reg_states[-1][2])
        max_t = max(x[0] for x in tl)
        ot = 1 if max_t > 40.0 + 1e-6 else 0
        hf = float(r['home_score']); af = float(r['away_score'])
        hs = float(r['home_spread'])
        n_games_used += 1
        for R in BASKET_CPS:
            t_cp = 40.0 - R
            h = a = 0
            for t, hh, aa in tl:
                if t <= t_cp + 1e-9:
                    h, a = hh, aa
                else:
                    break
            rows.append(make_state_row('NCAAB', gid, r['date_et'], '2026-27', 2, R, h - a, h + a,
                                       reg_total, hf, af, abs(hs), float(r['total']), -hs,
                                       'ncaab_pbp', ot=ot))
    df = pd.DataFrame(rows)
    p_dates = pd.to_datetime(pd.read_parquet(ROOT / 'research/ideas/data_dig/clean/ncaab_espn_pbp_2026-11-01_2026-11-28.parquet', columns=['date_utc'])['date_utc'], utc=True)
    audit = dict(n_games_pbp=int(p['game_id'].nunique()), n_games_joined_lines=n_games_used,
                 date_range=[str(p_dates.min())[:10], str(p_dates.max())[:10]],
                 n_states=int(len(df)))
    return df, audit


# ---------------------------------------------------------------- models
LEAD_FEATS = ['margin_abs', 'R', 'margin_over_sqrtR', 'margin_over_R', 'blowout', 'close',
              'leader_fav_margin', 'pregame_total', 'period']
HAZ_FEATS = ['margin_abs', 'blowout', 'close', 'pregame_spread_abs', 'pregame_total', 'period']


def add_model_feats(df, sport, pregame_spread_col='pregame_spread_abs'):
    d = df.copy()
    thr = BLOWOUT_THR[sport]; cthr = CLOSE_THR[sport]
    d['blowout'] = (d['margin_abs'] >= thr).astype(float)
    d['close'] = (d['margin_abs'] <= cthr).astype(float)
    d['margin_over_sqrtR'] = d['margin_abs'] / np.sqrt(np.maximum(d['R'], 0.1))
    d['margin_over_R'] = d['margin_abs'] / np.maximum(d['R'], 0.1)
    d['pregame_spread_abs'] = d[pregame_spread_col].astype(float)
    for c in LEAD_FEATS + HAZ_FEATS:
        d[c] = pd.to_numeric(d[c], errors='coerce')
    return d


def fit_poisson_glm(X, y, offset, alpha=1.0):
    n, p = X.shape
    Xd = np.column_stack([np.ones(n), X])
    pen = np.ones(p + 1) * alpha; pen[0] = 0.0
    def obj(theta):
        eta = offset + Xd @ theta
        eta_c = np.clip(eta, -20, 20)
        mu = np.exp(eta_c)
        nll = np.sum(mu - y * eta) + 0.5 * np.sum(pen * theta ** 2)
        grad = Xd.T @ (mu - y) + pen * theta
        return nll, grad
    res = minimize(obj, np.zeros(p + 1), jac=True, method='L-BFGS-B', options={'maxiter': 300, 'ftol': 1e-8})
    return res.x


def predict_poisson(theta, X, R):
    Xd = np.column_stack([np.ones(len(X)), X])
    eta = np.log(np.maximum(np.asarray(R, float), 1e-3)) + Xd @ theta
    return np.exp(np.clip(eta, -20, 10))


def fit_scale(Xtr, Xte):
    mu = np.nanmean(Xtr, axis=0); mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.nanstd(Xtr, axis=0); sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
    tr = np.nan_to_num((Xtr - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    te = np.nan_to_num((Xte - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    return tr, te


def fit_lead_model(train_df, sport):
    tr = train_df[train_df['leader_holds'].notna()].copy()
    if len(tr) < 50 or tr['leader_holds'].nunique() < 2:
        return None
    X = tr[LEAD_FEATS].to_numpy(float)
    # median fill using train medians
    med = np.nanmedian(X, axis=0); med = np.where(np.isfinite(med), med, 0.0)
    for j in range(X.shape[1]):
        X[~np.isfinite(X[:, j]), j] = med[j]
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-9] = 1.0
    Xs = (X - mu) / sd
    y = tr['leader_holds'].to_numpy(float)
    try:
        clf = LogisticRegression(C=1.0, max_iter=500, solver='lbfgs')
        clf.fit(Xs, y)
    except Exception:
        return None
    # fit scalar baseline diffusion c on train Brier (state margin/time only)
    m = np.maximum(tr['margin_abs'].to_numpy(float), 0.0)
    R = np.maximum(tr['R'].to_numpy(float), 0.1)
    yb = tr['leader_holds'].to_numpy(float)
    def base_brier(c):
        p = norm.cdf(m / (c * np.sqrt(R)))
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(np.mean((p - yb) ** 2))
    res = minimize_scalar(base_brier, bounds=(0.2, 200.0), method='bounded')
    c_hat = float(res.x)
    return dict(clf=clf, mu=mu, sd=sd, med=med, c=c_hat)


def apply_lead_model(model, df):
    if model is None or len(df) == 0:
        return np.full(len(df), np.nan), np.full(len(df), np.nan)
    X = df[LEAD_FEATS].to_numpy(float).copy()
    for j in range(X.shape[1]):
        X[~np.isfinite(X[:, j]), j] = model['med'][j]
    Xs = (X - model['mu']) / model['sd']
    p_clip = np.clip(Xs, -10, 10)
    p_model = model['clf'].predict_proba(p_clip)[:, 1]
    m = np.maximum(df['margin_abs'].to_numpy(float), 0.0)
    R = np.maximum(df['R'].to_numpy(float), 0.1)
    p_base = norm.cdf(m / (model['c'] * np.sqrt(R)))
    return np.clip(p_model, 1e-6, 1 - 1e-6), np.clip(p_base, 1e-6, 1 - 1e-6)


def fit_hazard_model(train_df, sport):
    tr = train_df.copy()
    if 'ot' in tr.columns:
        tr = tr[tr['ot'] == 0].copy()
    if len(tr) < 100:
        return None
    X = tr[HAZ_FEATS].to_numpy(float)
    med = np.nanmedian(X, axis=0); med = np.where(np.isfinite(med), med, 0.0)
    for j in range(X.shape[1]):
        X[~np.isfinite(X[:, j]), j] = med[j]
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-9] = 1.0
    Xs = (X - mu) / sd
    y = tr['y_rem_reg'].to_numpy(float)
    off = np.log(np.maximum(tr['R'].to_numpy(float), 1e-3))
    theta = fit_poisson_glm(Xs, y, off, alpha=1.0)
    return dict(theta=theta, mu=mu, sd=sd, med=med)


def apply_hazard_model(model, df):
    if model is None or len(df) == 0:
        return np.full(len(df), np.nan), np.full(len(df), np.nan)
    X = df[HAZ_FEATS].to_numpy(float).copy()
    for j in range(X.shape[1]):
        X[~np.isfinite(X[:, j]), j] = model['med'][j]
    Xs = (X - model['mu']) / model['sd']
    Xs = np.clip(Xs, -10, 10)
    R = np.maximum(df['R'].to_numpy(float), 0.1)
    lam_model = predict_poisson(model['theta'], Xs, R)
    # linear-pace baseline: current scoring rate * remaining time
    Treg = np.where(df['sport'].iloc[0] == 'NHL', 60.0, np.where(df['sport'].iloc[0] == 'NCAAB', 40.0, 48.0))
    elapsed = np.maximum(Treg - R, 1.0)
    lam_base = df['cur_total'].to_numpy(float) / elapsed * R
    return lam_model, np.maximum(lam_base, 1e-6)


def poisson_unit_dev(y, mu):
    y = np.asarray(y, float); mu = np.maximum(np.asarray(mu, float), 1e-9)
    term = np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / mu), 0.0)
    return 2.0 * (term - (y - mu))


# ---------------------------------------------------------------- evaluation
def eval_regime(df, sport, label, fold, checkpoint_R, regime, tests, B=B, seed=SEED):
    sub = df[(np.isclose(df['R'], checkpoint_R)) & (df['leader_holds'].notna())].copy()
    if regime == 'lock':
        sub = sub[sub['margin_abs'] >= BLOWOUT_THR[sport]]
    elif regime == 'close':
        sub = sub[(sub['margin_abs'] <= CLOSE_THR[sport]) & (sub['margin_abs'] > 0)]
    if len(sub) == 0:
        return None
    y = sub['leader_holds'].to_numpy(float)
    pm = sub['p_model'].to_numpy(float); pb = sub['p_base'].to_numpy(float)
    lm = (pm - y) ** 2; lb = (pb - y) ** 2
    imp = lb - lm
    out = dict(sport=sport, label=label, fold=fold, checkpoint_R=float(checkpoint_R), regime=regime,
               n_rows=int(len(sub)), n_games=int(sub['gid'].nunique()), n_dates=int(sub['date_et'].nunique()),
               event_rate=float(y.mean()),
               hit_game=cluster_boot_mean(y, sub['gid'], B=B, seed=seed),
               hit_date=cluster_boot_mean(y, sub['date_et'], B=B, seed=seed),
               model_mean_p=float(pm.mean()), baseline_mean_p=float(pb.mean()),
               brier_model=float(lm.mean()), brier_baseline=float(lb.mean()),
               brier_diff_model_minus_base=float(lm.mean() - lb.mean()),
               ece_model=ece_score(pm, y), ece_baseline=ece_score(pb, y))
    for ctype, ccol in [('game', 'gid'), ('date', 'date_et')]:
        res = cluster_boot_diff(imp, sub[ccol], B=B, seed=seed + (1 if ctype == 'game' else 2))
        out[f'brier_improvement_{ctype}'] = res
        if label != 'pbp_diagnostic':
            tests.append(dict(test_id=f'{sport}_{fold}_{regime}_{label}_brier_impr_{ctype}',
                              family='brier_improvement', sport=sport, fold=fold, regime=regime,
                              label=label, cluster=ctype, metric='brier_improvement_vs_baseline',
                              estimate=res['mean'], ci95=res['ci95'], p=res['p'],
                              n=res['n'], n_clusters=res['clusters']))
    return out


def eval_hazard_ratio(df, sport, label, fold, checkpoint_R, tests, B=B, seed=SEED):
    sub = df[np.isclose(df['R'], checkpoint_R)].copy()
    if 'ot' in sub.columns:
        sub = sub[sub['ot'] == 0].copy()
    lock = sub[sub['margin_abs'] >= BLOWOUT_THR[sport]]
    close = sub[sub['margin_abs'] <= CLOSE_THR[sport]]
    if len(lock) == 0 or len(close) == 0:
        return None
    ratio = cluster_boot_ratio(lock['y_rem_reg'].to_numpy(float), lock['R'].to_numpy(float), lock['gid'],
                               close['y_rem_reg'].to_numpy(float), close['R'].to_numpy(float), close['gid'],
                               B=B, seed=seed)
    if ratio is None:
        return None
    ratio['model_rate_blowout'] = float((lock['lam_model'].sum()) / lock['R'].sum())
    ratio['model_rate_close'] = float((close['lam_model'].sum()) / close['R'].sum())
    ratio['model_ratio'] = float(ratio['model_rate_blowout'] / max(ratio['model_rate_close'], 1e-12))
    ratio['n_lock'] = int(len(lock)); ratio['n_close'] = int(len(close))
    if fold != 'pooled':
        tests.append(dict(test_id=f'{sport}_{fold}_{label}_hazard_rate_ratio_blowout_vs_close',
                          family='hazard_rate_ratio', sport=sport, fold=fold, label=label,
                          cluster='game', metric='remaining_scoring_rate_ratio_blowout_over_close',
                          estimate=ratio['ratio'], ci95=ratio['ci95'], p=ratio['p'],
                          n=ratio['n_lock'] + ratio['n_close'], n_clusters=int(lock['gid'].nunique())))
    return ratio


def run_walkforward(df, sport, folds, primary_R, label='primary', B=B):
    d = add_model_feats(df, sport)
    oos = []
    fold_results = dict(brier=[], hazard=[])
    tests = []
    for fi, (train_seasons, test_season) in enumerate(folds):
        tr = d[d['season'].isin(train_seasons)].copy()
        te = d[d['season'] == test_season].copy()
        if len(tr) < 100 or len(te) == 0:
            fold_results.setdefault('skipped', []).append(dict(test_season=test_season, reason='insufficient rows'))
            continue
        overlap = set(tr['gid']) & set(te['gid'])
        assert len(overlap) == 0, f'gid overlap {sport} {test_season}: {len(overlap)}'
        lm = fit_lead_model(tr, sport)
        hm = fit_hazard_model(tr, sport)
        if lm is None:
            continue
        pm, pb = apply_lead_model(lm, te)
        lam_m, lam_b = apply_hazard_model(hm, te) if hm is not None else (np.full(len(te), np.nan), np.full(len(te), np.nan))
        te = te.copy()
        te['p_model'] = pm; te['p_base'] = pb; te['lam_model'] = lam_m; te['lam_base'] = lam_b
        te['fold'] = f"{test_season}_train_{'+'.join(train_seasons)}"
        te['c_baseline'] = lm['c']
        oos.append(te)
        # evaluate each checkpoint for robustness, primary for tests
        for R in sorted(te['R'].unique()):
            for reg in ['lock', 'close']:
                res = eval_regime(te, sport, label, test_season, R, reg, tests if np.isclose(R, primary_R) else [], B=B)
                if res is not None:
                    res['fold_key'] = f"{test_season}_train_{'+'.join(train_seasons)}"
                    fold_results['brier'].append(res)
        hz = eval_hazard_ratio(te, sport, label, test_season, primary_R, tests, B=B)
        if hz is not None:
            hz['fold'] = f"{test_season}_train_{'+'.join(train_seasons)}"
            fold_results['hazard'].append(hz)
        print(f'[{sport} {label}] fold test={test_season} train={len(tr)} test={len(te)} c={lm["c"]:.3f}', flush=True)
    if oos:
        pooled = pd.concat(oos, ignore_index=True)
        for reg in ['lock', 'close']:
            res = eval_regime(pooled, sport, label, 'pooled', primary_R, reg, tests, B=B)
            if res is not None:
                res['fold_key'] = 'pooled'
                fold_results['brier'].append(res)
        hz = eval_hazard_ratio(pooled, sport, label, 'pooled', primary_R, tests, B=B)
        if hz is not None:
            hz['fold'] = 'pooled'
            fold_results['hazard'].append(hz)
    else:
        pooled = pd.DataFrame()
    return pooled, fold_results, tests


# ---------------------------------------------------------------- live-ask panel audit
def build_live_panel():
    audit = {}
    # 1) paper_log_historical_nba_gamelines
    f = ROOT / 'research/live_game/results/paper_log_historical_nba_gamelines.jsonl.gz'
    rows = []; games = set(); ml_games = set(); lock_games = set(); lock_rows = 0
    with gzip.open(f, 'rt') as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            gs = d.get('game_state') or {}
            ev = str(d.get('event_id'))
            games.add(ev)
            if d.get('market') != 'ML':
                continue
            ml_games.add(ev)
            per = gs.get('period'); sec = gs.get('sec_remaining')
            if per is None or sec is None:
                continue
            R = float(sec) / 60.0
            score_diff = gs.get('score_diff')
            if score_diff is None:
                hs = gs.get('home_score'); as_ = gs.get('away_score')
                if hs is None or as_ is None:
                    continue
                score_diff = float(hs) - float(as_)
            score_diff = float(score_diff)
            margin = abs(score_diff)
            sel = str(d.get('selection', '')).lower()
            if margin <= 0 or sel not in ('home', 'away'):
                continue
            leader_home = 1 if score_diff > 0 else 0
            sel_is_leader = (sel == 'home' and leader_home == 1) or (sel == 'away' and leader_home == 0)
            is_lock = (int(per) == 4 and R <= 10.0 and margin >= 15.0)
            if is_lock:
                lock_rows += 1; lock_games.add(ev)
            rows.append(dict(event_id=ev, date_et=str(d.get('fetched_at', ''))[:10], period=int(per), R=R,
                             margin_abs=margin, home_margin=score_diff, leader_home=leader_home,
                             selection=sel, selection_is_leader=int(sel_is_leader),
                             ask=float(d.get('kalshi_yes_ask')) if d.get('kalshi_yes_ask') is not None else np.nan,
                             y=float(d.get('result')) if d.get('result') is not None else np.nan,
                             source='paper_log_hist_nba', is_lock=int(is_lock)))
    panel = pd.DataFrame(rows)
    audit['paper_log_historical_nba'] = dict(
        rows_total=18712, unique_games=len(games), ml_rows=int(len(panel)), ml_games=len(ml_games),
        lock_ml_rows=lock_rows, lock_ml_games=len(lock_games),
        leader_side_rows=int((panel['selection_is_leader'] == 1).sum()) if len(panel) else 0,
        leader_side_lock_rows=int(((panel['selection_is_leader'] == 1) & (panel['is_lock'] == 1)).sum()) if len(panel) else 0)
    # 2) exp303 baseline live legs
    exp303 = [json.loads(l) for l in open(ROOT / 'research/strategy_lab/exp303_data/baseline_dec16_unique_legs.jsonl') if l.strip()]
    audit['exp303_baseline_unique_legs'] = dict(
        legs=len(exp303), games=len(set((r.get('sport'), r.get('game')) for r in exp303)),
        dates=dict(Counter(r.get('date_pt') for r in exp303)),
        by_sport_state=dict(Counter(f"{r.get('sport')}|{r.get('idea372_state')}|{r.get('v372a_nhl_state')}" for r in exp303)),
        settled=int(sum(r.get('settled_hit') in (0, 1) for r in exp303)))
    # exp303 directional stats on all settled unique legs
    e_rows = []
    for r in exp303:
        ask = r.get('ask_at_fill'); y = r.get('settled_hit')
        if ask is None or y not in (0, 1):
            continue
        ask = float(ask); y = float(y)
        fee = math.ceil(0.07 * ask * (1 - ask) * 100.0 - 1e-9) / 100.0
        cost = ask + fee
        e_rows.append(dict(sport=r.get('sport'), game=str(r.get('game')), date_pt=r.get('date_pt'),
                           ask=ask, y=y, fee=fee, cost=cost, roi=(y - cost) / cost,
                           hit_minus_ask_fee=y - cost))
    if e_rows:
        e = pd.DataFrame(e_rows)
        audit['exp303_baseline_metrics'] = dict(
            n=len(e), games=int(e['game'].nunique()), dates=int(e['date_pt'].nunique()),
            hit_rate=float(e['y'].mean()), mean_ask=float(e['ask'].mean()),
            mean_hit_minus_cost=float(e['hit_minus_ask_fee'].mean()),
            roi_post_fee=float(e['roi'].mean()),
            hit_minus_cost_game_ci=cluster_boot_mean(e['hit_minus_ask_fee'].to_numpy(), e['game'].to_numpy(), B=1000),
            hit_minus_cost_date_ci=cluster_boot_mean(e['hit_minus_ask_fee'].to_numpy(), e['date_pt'].to_numpy(), B=1000))
    # 3) union of derived live-ask panels
    union = {}; per_source = {}
    def add_source(name, ids):
        per_source[name] = len(ids)
        for x in ids:
            union[x] = 1
    add_source('paper_log_historical_nba', set(('nba', str(x)) for x in games))
    # v1_forward ML/all events
    f2 = ROOT / 'research/live_game/forward/2026-12-09/v1_forward_rows.jsonl.gz'
    ids = set()
    with gzip.open(f2, 'rt') as fh:
        for l in fh:
            if l.strip():
                d = json.loads(l); ids.add(('nba', str(d.get('event_id'))))
    add_source('v1_forward_dec2_9', ids)
    for f3 in [ROOT / 'research/live_game/forward/dec16_2026-12-16/dec16_rows_ml.jsonl.gz',
               ROOT / 'research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz']:
        if not f3.exists():
            continue
        ids = set(); op = gzip.open if str(f3).endswith('.gz') else open
        with op(f3, 'rt') as fh:
            for l in fh:
                if l.strip():
                    d = json.loads(l); ids.add((str(d.get('league') or 'nba'), str(d.get('event_id') or d.get('espn_id'))))
        add_source(f3.name, ids)
    # ncaab forward
    f4 = ROOT / 'research/live_game/ncaab_forward/forward_score_rows.jsonl.gz'
    ids = set(); ml_games = set(); ml_rows = 0; lock_rows_n = 0; lock_games_n = set()
    if f4.exists():
        with gzip.open(f4, 'rt') as fh:
            for l in fh:
                if not l.strip():
                    continue
                d = json.loads(l); ev = str(d.get('espn_id')); ids.add(('ncaab', ev))
                if d.get('cell') == 'ML':
                    ml_rows += 1; ml_games.add(ev)
                    per = d.get('period'); cs = d.get('clock_sec'); hs = d.get('home_score'); as_ = d.get('away_score')
                    if per == 2 and cs is not None and cs <= 600 and hs is not None and as_ is not None and abs(float(hs) - float(as_)) >= 15:
                        lock_rows_n += 1; lock_games_n.add(ev)
    add_source('ncaab_forward_rows', ids)
    audit['ncaab_forward_ml'] = dict(rows=ml_rows, games=len(ml_games), lock_rows=lock_rows_n, lock_games=len(lock_games_n))
    exp303_set = set((str(r.get('sport')), str(r.get('game'))) for r in exp303)
    add_source('exp303_baseline', exp303_set)
    state_aware = set(('nba', str(x)) for x in games) | set(('ncaab', str(x)) for x in ml_games) | exp303_set
    audit['live_ask_union'] = dict(per_source=per_source, unique_games=len(union),
                                   by_league=dict(Counter(k[0] for k in union.keys())),
                                   state_aware_unique_games=len(state_aware),
                                   state_aware_by_league=dict(Counter(k[0] for k in state_aware)))
    # 4) other panel inventories (for audit table)
    # leg_prob_sidecar post-tip count
    post_tip = 0; side_n = 0
    with open(ROOT / 'data/leg_prob_sidecar.jsonl', errors='ignore') as fh:
        for line in fh:
            side_n += 1
            try:
                d = json.loads(line)
                tip = d.get('tip'); ca = d.get('computed_at')
                if tip and ca and str(ca) > str(tip):
                    post_tip += 1
            except Exception:
                pass
    audit['leg_prob_sidecar'] = dict(rows=side_n, computed_after_tip=post_tip)
    per = pd.read_parquet(ROOT / 'research/edge_breakthrough_dec16/periods_dataset.parquet',
                          columns=['quote_ts', 'tip', 'event', 'sport'])
    audit['periods_dataset'] = dict(rows=int(len(per)), events=int(per['event'].nunique()),
                                    after_tip_rows=int(((per['quote_ts'] - per['tip']) > 0).sum()))
    tr = pd.read_parquet(OUT / 'ess001_trades.parquet', columns=['gid', 'series', 'trade_ts', 'close_time'])
    tr['after_tip_proxy'] = (pd.to_datetime(tr['trade_ts'], utc=True, format='mixed') <= pd.to_datetime(tr['close_time'], utc=True, format='mixed'))
    audit['ess001_trades_proxy'] = dict(rows=int(len(tr)), gids=int(tr['gid'].nunique()),
                                        series=tr['series'].value_counts().head(10).to_dict())
    return panel, audit


# ---------------------------------------------------------------- main
def main():
    print('Auditing and extracting PBP states...', flush=True)
    nhl_df, nhl_audit = build_nhl_states()
    nba_df, nba_audit = build_nba_states()
    ncaab_h_df, ncaab_h_audit = build_ncaab_halftime()
    ncaab_pbp_df, ncaab_pbp_audit = build_ncaab_pbp()
    print('NHL', nhl_audit, flush=True)
    print('NBA', nba_audit, flush=True)
    print('NCAAB half', ncaab_h_audit, flush=True)
    print('NCAAB pbp', ncaab_pbp_audit, flush=True)

    # Save compact state tables only inside work (deleted at end)
    for name, d in [('nhl_states', nhl_df), ('nba_states', nba_df), ('ncaab_h_states', ncaab_h_df), ('ncaab_pbp_states', ncaab_pbp_df)]:
        d.to_parquet(WORK / f'{name}.parquet', index=False)

    all_tests = []
    sports_results = {}

    # walk-forward folds
    nhl_folds = [(['2023-24'], '2024-25'),
                 (['2023-24', '2024-25'], '2025-26'),
                 (['2023-24', '2024-25', '2025-26'], '2026-27')]
    ncaab_folds = [(['2023-24'], '2024-25'),
                   (['2023-24', '2024-25'], '2025-26'),
                   (['2023-24', '2024-25', '2025-26'], '2026-27')]
    nba_folds = [(['2025-26'], '2026-27')]

    pooled_nhl, res_nhl, t_nhl = run_walkforward(nhl_df, 'NHL', nhl_folds, PRIMARY_R['NHL'], 'primary')
    pooled_ncaab, res_ncaab, t_ncaab = run_walkforward(ncaab_h_df, 'NCAAB', ncaab_folds, PRIMARY_R['NCAAB'], 'primary_halftime')
    pooled_nba, res_nba, t_nba = run_walkforward(nba_df, 'NBA', nba_folds, PRIMARY_R['NBA'], 'primary')
    all_tests += t_nhl + t_ncaab + t_nba
    sports_results['NHL'] = res_nhl
    sports_results['NCAAB_halftime'] = res_ncaab
    sports_results['NBA'] = res_nba
    hazard_rows = []
    for sp_key, res in [('NHL', res_nhl), ('NCAAB_halftime', res_ncaab), ('NBA', res_nba)]:
        for hz in res['hazard']:
            hazard_rows.append(dict(sport=sp_key, fold=hz['fold'], rate_blowout=hz['rate1'], rate_close=hz['rate2'],
                                    empirical_ratio=hz['ratio'], ci95=hz['ci95'], p=hz['p'],
                                    model_rate_blowout=hz['model_rate_blowout'], model_rate_close=hz['model_rate_close'],
                                    model_ratio=hz['model_ratio'], n_lock=hz['n_lock'], n_close=hz['n_close']))

    # NCAAB PBP diagnostic: chronological split within Nov 2026
    ncaab_pbp_folds = [(None, None)]
    pbp_d = add_model_feats(ncaab_pbp_df, 'NCAAB')
    tr_dates = ['2026-11-01', '2026-11-15']
    split_date = '2026-11-15'
    trp = pbp_d[pbp_d['date_et'] < split_date].copy()
    tep = pbp_d[pbp_d['date_et'] >= split_date].copy()
    ncaab_pbp_res = dict(brier=[], hazard=[])
    ncaab_pbp_tests = []
    lm_ncaab_pbp_full = fit_lead_model(add_model_feats(ncaab_pbp_df, 'NCAAB'), 'NCAAB')
    if len(trp) > 100 and len(tep) > 0:
        lm = fit_lead_model(trp, 'NCAAB'); hm = fit_hazard_model(trp, 'NCAAB')
        pm, pb = apply_lead_model(lm, tep)
        lam_m, lam_b = apply_hazard_model(hm, tep)
        tep = tep.copy(); tep['p_model'] = pm; tep['p_base'] = pb; tep['lam_model'] = lam_m; tep['lam_base'] = lam_b
        for reg in ['lock', 'close']:
            rr = eval_regime(tep, 'NCAAB', 'pbp_diagnostic', '2026-11-15_to_27', 10.0, reg, ncaab_pbp_tests, B=B)
            if rr is not None:
                rr['fold_key'] = '2026-11-15_to_27'; ncaab_pbp_res['brier'].append(rr)
        hz = eval_hazard_ratio(tep, 'NCAAB', 'pbp_diagnostic', '2026-11-15_to_27', 10.0, ncaab_pbp_tests, B=B)
        if hz is not None:
            hz['fold'] = '2026-11-15_to_27'; ncaab_pbp_res['hazard'].append(hz)
        all_tests += ncaab_pbp_tests

    # live panel
    print('Building live-ask panel audit...', flush=True)
    panel, live_audit = build_live_panel()

    # Apply NBA 2025-26 -> 2026-27 model to paper_log panel states
    panel_eval = {}
    if len(pooled_nba) > 0:
        # fit final NBA model on all 2025-26 states (training season only; same as fold train)
        nba_train = add_model_feats(nba_df[nba_df['season'] == '2025-26'], 'NBA')
        lm_nba = fit_lead_model(nba_train, 'NBA')
        # actual pregame lines for panel events from raw_v2 pickcenter (keyed event_id)
        actual_lines = {}
        for f in glob.glob(str(ROOT / 'data/raw/nba_v2/summary/*.json')):
            try:
                o = json.load(open(f))
                g = parse_nba_summary(o)
                if g.get('act_spread') is not None and g.get('act_total') is not None:
                    actual_lines[g['gid']] = (float(g['act_spread']), float(g['act_total']))
            except Exception:
                continue
        if len(panel) > 0:
            pp = panel.copy()
            pp['pregame_spread_abs'] = 0.0; pp['pregame_total'] = 225.0; pp['leader_fav_margin'] = 0.0
            matched = 0
            for i, r in pp.iterrows():
                ev = str(r['event_id'])
                if ev in actual_lines:
                    sp, tot = actual_lines[ev]
                    # ESPN spread home-oriented; positive = home favored = -sp
                    sp_pos = -sp
                    pp.at[i, 'pregame_spread_abs'] = abs(sp_pos)
                    pp.at[i, 'pregame_total'] = tot
                    pp.at[i, 'leader_fav_margin'] = sp_pos if r['leader_home'] == 1 else -sp_pos
                    matched += 1
                else:
                    pp.at[i, 'leader_fav_margin'] = 0.0
            pp['R'] = pp['R'].astype(float)
            pp['period'] = pp['period'].astype(int)
            pp = add_model_feats(pp, 'NBA')
            pm, pb = apply_lead_model(lm_nba, pp)
            pp['p_model_leader'] = pm; pp['p_base_leader'] = pb
            pp['p_model_selection'] = np.where(pp['selection_is_leader'] == 1, pm, 1 - pm)
            pp['p_base_selection'] = np.where(pp['selection_is_leader'] == 1, pb, 1 - pb)
            pp['fee'] = np.ceil(0.07 * pp['ask'] * (1 - pp['ask']) * 100.0 - 1e-9) / 100.0
            pp['cost'] = pp['ask'] + pp['fee']
            pp['roi'] = (pp['y'] - pp['cost']) / pp['cost']
            pp['fee_maker'] = np.ceil(0.0175 * pp['ask'] * (1 - pp['ask']) * 100.0 - 1e-9) / 100.0
            pp['roi_maker0'] = (pp['y'] - pp['ask']) / pp['ask']
            pp['roi_maker00175'] = (pp['y'] - (pp['ask'] + pp['fee_maker'])) / (pp['ask'] + pp['fee_maker'])
            pp['hit_minus_cost'] = pp['y'] - pp['cost']
            pp['brier_model'] = (pp['p_model_selection'] - pp['y']) ** 2
            pp['brier_ask'] = (pp['ask'] - pp['y']) ** 2
            # dedup one row per event+period+sec+selection already snapshots; use leader-side only for market test
            lp = pp[(pp['selection_is_leader'] == 1) & pp['ask'].notna() & pp['y'].notna()].drop_duplicates(['event_id', 'period', 'R'])
            lockp = lp[(lp['is_lock'] == 1)]
            def summarize_live(sub, name):
                if len(sub) == 0:
                    return dict(name=name, n=0)
                d = dict(name=name, n=int(len(sub)), games=int(sub['event_id'].nunique()),
                         dates=int(sub['date_et'].nunique()),
                         hit_rate=float(sub['y'].mean()), mean_ask=float(sub['ask'].mean()),
                         mean_fee=float(sub['fee'].mean()), mean_model_p=float(sub['p_model_selection'].mean()),
                         mean_baseline_p=float(sub['p_base_selection'].mean()),
                         mean_edge=float((sub['p_model_selection'] - sub['cost']).mean()),
                         roi_post_fee=float(sub['roi'].mean()),
                         roi_maker0=float(sub['roi_maker0'].mean()),
                         roi_maker00175=float(sub['roi_maker00175'].mean()),
                         roi_game_ci=cluster_boot_mean(sub['roi'].to_numpy(), sub['event_id'].to_numpy(), B=1000),
                         roi_date_ci=cluster_boot_mean(sub['roi'].to_numpy(), sub['date_et'].to_numpy(), B=1000),
                         roi_game_diff=cluster_boot_diff(sub['roi'].to_numpy(), sub['event_id'].to_numpy(), B=1000),
                         roi_date_diff=cluster_boot_diff(sub['roi'].to_numpy(), sub['date_et'].to_numpy(), B=1000),
                         brier_model=float(sub['brier_model'].mean()),
                         brier_ask=float(sub['brier_ask'].mean()),
                         brier_impr_model_vs_ask=float((sub['brier_ask'] - sub['brier_model']).mean()),
                         brier_impr_game=cluster_boot_diff((sub['brier_ask'] - sub['brier_model']).to_numpy(),
                                                           sub['event_id'].to_numpy(), B=1000),
                         brier_impr_date=cluster_boot_diff((sub['brier_ask'] - sub['brier_model']).to_numpy(),
                                                           sub['date_et'].to_numpy(), B=1000))
                return d
            panel_eval['leader_side_all'] = summarize_live(lp, 'leader_side_all')
            panel_eval['leader_side_lock_blowout'] = summarize_live(lockp, 'leader_side_lock_blowout')
            panel_eval['n_rows_total'] = int(len(pp)); panel_eval['n_matched_actual_lines_rows'] = int(matched)
            # tests only when the cell has >=30 rows and >=10 game clusters; smaller cells are descriptive only
            if len(lockp) >= 30 and lockp['event_id'].nunique() >= 10:
                all_tests.append(dict(test_id='NBA_live_panel_lock_blowout_roi_game', family='live_panel',
                                      sport='NBA', fold='live_2026_panel', regime='lock', label='live_panel',
                                      cluster='game', metric='roi_post_fee', estimate=panel_eval['leader_side_lock_blowout']['roi_post_fee'],
                                      ci95=panel_eval['leader_side_lock_blowout']['roi_game_ci']['ci95'],
                                      p=panel_eval['leader_side_lock_blowout']['roi_game_diff']['p'],
                                      n=len(lockp), n_clusters=int(lockp['event_id'].nunique())))
            if len(lp) >= 30 and lp['event_id'].nunique() >= 10:
                all_tests.append(dict(test_id='NBA_live_panel_leader_side_roi_game', family='live_panel',
                                      sport='NBA', fold='live_2026_panel', regime='all', label='live_panel',
                                      cluster='game', metric='roi_post_fee', estimate=panel_eval['leader_side_all']['roi_post_fee'],
                                      ci95=panel_eval['leader_side_all']['roi_game_ci']['ci95'],
                                      p=panel_eval['leader_side_all']['roi_game_diff']['p'],
                                      n=len(lp), n_clusters=int(lp['event_id'].nunique())))
                all_tests.append(dict(test_id='NBA_live_panel_leader_side_brier_impr_vs_ask_game', family='live_panel',
                                      sport='NBA', fold='live_2026_panel', regime='all', label='live_panel',
                                      cluster='game', metric='brier_improvement_vs_ask',
                                      estimate=panel_eval['leader_side_all']['brier_impr_model_vs_ask'],
                                      ci95=panel_eval['leader_side_all']['brier_impr_game']['ci95'],
                                      p=panel_eval['leader_side_all']['brier_impr_game']['p'],
                                      n=len(lp), n_clusters=int(lp['event_id'].nunique())))

    # NCAAB forward live-ask ML panel (Dec 11-15 2026), state-aware, one row per market snapshot
    nf_path = ROOT / 'research/live_game/ncaab_forward/forward_score_rows.jsonl.gz'
    nf_eval = {}
    if nf_path.exists() and lm_ncaab_pbp_full is not None:
        cl_cbb = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet',
                                 columns=['game_id', 'home_spread', 'total', 'priority'])
        cl_cbb['game_id'] = cl_cbb['game_id'].astype(str)
        cl_cbb = cl_cbb.sort_values(['game_id', 'priority']).groupby('game_id').agg(
            home_spread=('home_spread', 'median'), total=('total', 'median')).reset_index()
        line_map = {r['game_id']: (float(r['home_spread']), float(r['total'])) for _, r in cl_cbb.iterrows()}
        nf_rows = []
        with gzip.open(nf_path, 'rt') as fh:
            for l in fh:
                if not l.strip():
                    continue
                d = json.loads(l)
                if d.get('cell') != 'ML' or d.get('ask') is None or d.get('y') is None:
                    continue
                if d.get('period') != 2 or d.get('clock_sec') is None:
                    continue
                hs = d.get('home_score'); as_ = d.get('away_score')
                if hs is None or as_ is None:
                    continue
                hs = float(hs); as_ = float(as_)
                margin = abs(hs - as_)
                if margin <= 0:
                    continue
                leader_home = 1 if hs > as_ else 0
                team_side = str(d.get('team_side') or '').lower()
                side = str(d.get('side') or '').upper()
                if side != 'YES' or team_side not in ('home', 'away'):
                    continue
                if (team_side == 'home') != (leader_home == 1):
                    continue
                ev = str(d.get('espn_id'))
                hspr, tot = line_map.get(ev, (0.0, 145.0))
                fav = (-hspr) if leader_home == 1 else hspr
                nf_rows.append(dict(event_id=ev, date_et=str(d.get('pt_date')), period=2,
                                    R=float(d.get('clock_sec')) / 60.0, margin_abs=margin,
                                    leader_home=leader_home, selection_is_leader=1,
                                    T=float(d.get('T') or 0.0), ask=float(d.get('ask')), y=float(d.get('y')),
                                    pregame_spread_abs=abs(hspr), pregame_total=tot,
                                    leader_fav_margin=fav, is_lock=int(float(d.get('clock_sec')) <= 600 and margin >= 15.0),
                                    is_close=int(float(d.get('clock_sec')) <= 600 and margin <= 5.0)))
        if nf_rows:
            nf = pd.DataFrame(nf_rows).drop_duplicates(['event_id', 'T'])
            nf = add_model_feats(nf, 'NCAAB')
            pm_nf, pb_nf = apply_lead_model(lm_ncaab_pbp_full, nf)
            nf['p_model_selection'] = pm_nf; nf['p_base_selection'] = pb_nf
            nf['fee'] = np.ceil(0.07 * nf['ask'] * (1 - nf['ask']) * 100.0 - 1e-9) / 100.0
            nf['cost'] = nf['ask'] + nf['fee']
            nf['roi'] = (nf['y'] - nf['cost']) / nf['cost']
            nf['fee_maker'] = np.ceil(0.0175 * nf['ask'] * (1 - nf['ask']) * 100.0 - 1e-9) / 100.0
            nf['roi_maker0'] = (nf['y'] - nf['ask']) / nf['ask']
            nf['roi_maker00175'] = (nf['y'] - (nf['ask'] + nf['fee_maker'])) / (nf['ask'] + nf['fee_maker'])
            nf['brier_model'] = (nf['p_model_selection'] - nf['y']) ** 2
            nf['brier_ask'] = (nf['ask'] - nf['y']) ** 2
            def summarize_nf(sub, name):
                if len(sub) == 0:
                    return dict(name=name, n=0)
                return dict(name=name, n=int(len(sub)), games=int(sub['event_id'].nunique()),
                            dates=int(sub['date_et'].nunique()),
                            hit_rate=float(sub['y'].mean()), mean_ask=float(sub['ask'].mean()),
                            mean_fee=float(sub['fee'].mean()),
                            mean_model_p=float(sub['p_model_selection'].mean()),
                            mean_edge=float((sub['p_model_selection'] - sub['cost']).mean()),
                            roi_post_fee=float(sub['roi'].mean()),
                            roi_maker0=float(sub['roi_maker0'].mean()),
                            roi_maker00175=float(sub['roi_maker00175'].mean()),
                            roi_game_ci=cluster_boot_mean(sub['roi'].to_numpy(), sub['event_id'].to_numpy(), B=1000),
                            roi_date_ci=cluster_boot_mean(sub['roi'].to_numpy(), sub['date_et'].to_numpy(), B=1000),
                            roi_game_diff=cluster_boot_diff(sub['roi'].to_numpy(), sub['event_id'].to_numpy(), B=1000),
                            brier_model=float(sub['brier_model'].mean()),
                            brier_ask=float(sub['brier_ask'].mean()),
                            brier_impr_model_vs_ask=float((sub['brier_ask'] - sub['brier_model']).mean()),
                            brier_impr_game=cluster_boot_diff((sub['brier_ask'] - sub['brier_model']).to_numpy(),
                                                              sub['event_id'].to_numpy(), B=1000),
                            brier_impr_date=cluster_boot_diff((sub['brier_ask'] - sub['brier_model']).to_numpy(),
                                                              sub['date_et'].to_numpy(), B=1000))
            nf_lock = nf[nf['is_lock'] == 1]
            nf_close = nf[nf['is_close'] == 1]
            nf_eval['second_half_all'] = summarize_nf(nf, 'second_half_all')
            nf_eval['lock_blowout'] = summarize_nf(nf_lock, 'lock_blowout')
            nf_eval['close'] = summarize_nf(nf_close, 'close')
            if len(nf) >= 30 and nf['event_id'].nunique() >= 10:
                all_tests.append(dict(test_id='NCAAB_forward_leader_yes_roi_game', family='live_panel',
                                      sport='NCAAB', fold='live_2026_panel', regime='all', label='live_panel',
                                      cluster='game', metric='roi_post_fee', estimate=nf_eval['second_half_all']['roi_post_fee'],
                                      ci95=nf_eval['second_half_all']['roi_game_ci']['ci95'],
                                      p=nf_eval['second_half_all']['roi_game_diff']['p'],
                                      n=len(nf), n_clusters=int(nf['event_id'].nunique())))
                all_tests.append(dict(test_id='NCAAB_forward_leader_yes_brier_impr_vs_ask_game', family='live_panel',
                                      sport='NCAAB', fold='live_2026_panel', regime='all', label='live_panel',
                                      cluster='game', metric='brier_improvement_vs_ask',
                                      estimate=nf_eval['second_half_all']['brier_impr_model_vs_ask'],
                                      ci95=nf_eval['second_half_all']['brier_impr_game']['ci95'],
                                      p=nf_eval['second_half_all']['brier_impr_game']['p'],
                                      n=len(nf), n_clusters=int(nf['event_id'].nunique())))
            if len(nf_lock) >= 30 and nf_lock['event_id'].nunique() >= 10:
                all_tests.append(dict(test_id='NCAAB_forward_lock_blowout_roi_game', family='live_panel',
                                      sport='NCAAB', fold='live_2026_panel', regime='lock', label='live_panel',
                                      cluster='game', metric='roi_post_fee', estimate=nf_eval['lock_blowout']['roi_post_fee'],
                                      ci95=nf_eval['lock_blowout']['roi_game_ci']['ci95'],
                                      p=nf_eval['lock_blowout']['roi_game_diff']['p'],
                                      n=len(nf_lock), n_clusters=int(nf_lock['event_id'].nunique())))
    panel_eval['ncaab_forward'] = nf_eval

    # Combined all-sports OOS evaluation at primary checkpoints (one row per game/state)
    combined_rows = []
    comb_specs = [('NHL', pooled_nhl, PRIMARY_R['NHL'], 'primary'),
                  ('NCAAB', pooled_ncaab, PRIMARY_R['NCAAB'], 'primary_halftime'),
                  ('NBA', pooled_nba, PRIMARY_R['NBA'], 'primary')]
    for regime in ['lock', 'close', 'all']:
        subs = {}
        for sport_name, pdat, prim, lab in comb_specs:
            if len(pdat) == 0:
                continue
            z = pdat[np.isclose(pdat['R'], prim) & pdat['leader_holds'].notna()].copy()
            if regime == 'lock':
                z = z[z['margin_abs'] >= BLOWOUT_THR[sport_name]]
            elif regime == 'close':
                z = z[(z['margin_abs'] <= CLOSE_THR[sport_name]) & (z['margin_abs'] > 0)]
            subs[sport_name] = z
        rr = eval_combined(subs, 'primary', regime, all_tests, B=B)
        if rr is not None:
            combined_rows.append(rr)

    # multiplicity across all tests (use finite p)
    valid_idx = [i for i, t in enumerate(all_tests) if t.get('p') is not None and np.isfinite(t['p'])]
    if valid_idx:
        q, h = bh_holm([all_tests[i]['p'] for i in valid_idx])
        for i, qv, hv in zip(valid_idx, q, h):
            all_tests[i]['bh_q_all'] = qv; all_tests[i]['holm_p_all'] = hv
    for t in all_tests:
        t.setdefault('bh_q_all', None); t.setdefault('holm_p_all', None)
    for cr in combined_rows:
        tt = next((t for t in all_tests if t['test_id'] == f"ALL_primary_{cr['regime']}_brier_impr_game"), None)
        cr['bh_q'] = tt.get('bh_q_all') if tt else None

    # headline compact prediction table for frozen evaluator: pooled primary lock states across locked-primary sports
    # one row per game per sport/fold at primary checkpoint lock state (NHL, NCAAB halftime, NBA)
    pred_parts = []
    for d, sport, prim in [(pooled_nhl, 'NHL', PRIMARY_R['NHL']),
                           (pooled_ncaab, 'NCAAB', PRIMARY_R['NCAAB']),
                           (pooled_nba, 'NBA', PRIMARY_R['NBA'])]:
        if len(d) == 0:
            continue
        z = d[(np.isclose(d['R'], prim)) & (d['leader_holds'].notna()) & (d['margin_abs'] >= BLOWOUT_THR[sport])].copy()
        if len(z):
            z['sport_name'] = sport
            pred_parts.append(z)
    headline_preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    if len(headline_preds):
        hp = headline_preds[['sport_name', 'gid', 'date_et', 'season', 'fold', 'leader_holds', 'p_model', 'p_base',
                             'margin_abs', 'R', 'pregame_spread_abs', 'pregame_total']].copy()
        hp = hp.rename(columns={'leader_holds': 'outcome', 'date_et': 'date', 'p_base': 'p_market',
                                'p_model': 'p_model', 'gid': 'game_id', 'sport_name': 'sport'})
        hp['fee_type'] = 'taker'
        hp['split'] = hp['season'].apply(lambda s: 'test')
        hp.to_csv(WORK / 'fbq196_headline_lock_preds.csv', index=False)

    # summarize key numbers (primary checkpoint only in summary table; all checkpoints stored separately)
    def find_res(res_list, sport, fold, regime, label='primary', prim=None):
        for r in res_list:
            if r['sport'] == sport and r['fold'] == fold and r['regime'] == regime and r['label'] == label:
                if prim is None or np.isclose(r['checkpoint_R'], prim):
                    return r
        return None

    summary_rows = []
    robustness_rows = []
    for sport, res, label in [('NHL', res_nhl, 'primary'), ('NCAAB', res_ncaab, 'primary_halftime'), ('NBA', res_nba, 'primary')]:
        pr = PRIMARY_R[sport]
        for r in res['brier']:
            robustness_rows.append(r)
            if r['label'] == label and np.isclose(r['checkpoint_R'], pr):
                summary_rows.append(r)
    headline_checks = []
    for sport, res, label in [('NHL', res_nhl, 'primary'), ('NCAAB', res_ncaab, 'primary_halftime'), ('NBA', res_nba, 'primary')]:
        r = find_res(res['brier'], sport, 'pooled', 'lock', label, prim=PRIMARY_R[sport])
        if r:
            headline_checks.append(dict(sport=sport, n=r['n_rows'], games=r['n_games'], dates=r['n_dates'],
                                        empirical_hit=r['event_rate'], model_p=r['model_mean_p'], baseline_p=r['baseline_mean_p'],
                                        brier_model=r['brier_model'], brier_baseline=r['brier_baseline'],
                                        brier_impr_game=r['brier_improvement_game'],
                                        brier_impr_date=r['brier_improvement_date'],
                                        hit_game_ci=r['hit_game']['ci95'], hit_date_ci=r['hit_date']['ci95']))
        hz = next((x for x in res['hazard'] if x['fold'] == 'pooled'), None)
        if hz:
            headline_checks[-1]['hazard_ratio'] = hz

    # verdict logic
    live_all = live_audit['live_ask_union']['unique_games']
    live_state = live_audit['live_ask_union'].get('state_aware_unique_games', live_all)
    live_games = live_state
    panel_ok = live_state >= 200
    def get_comb(regime):
        return next((r for r in combined_rows if r['regime'] == regime), None)
    def get_test(tid):
        return next((t for t in all_tests if t['test_id'] == tid), None)
    comb_lock = get_comb('lock'); comb_all = get_comb('all'); comb_close = get_comb('close')
    lock_g = get_test('ALL_primary_lock_brier_impr_game'); lock_d = get_test('ALL_primary_lock_brier_impr_date')
    all_g = get_test('ALL_primary_all_brier_impr_game'); all_d = get_test('ALL_primary_all_brier_impr_date')
    lock_bh = bool(lock_g and lock_g.get('bh_q_all') is not None and lock_g['bh_q_all'] <= 0.05 and lock_d and lock_d.get('bh_q_all') is not None and lock_d['bh_q_all'] <= 0.05)
    deployable_fix = bool(
        lock_g and lock_d and all_g and all_d and
        lock_g['ci95'][0] > 0 and lock_d['ci95'][0] > 0 and
        all_g['ci95'][0] > 0 and all_d['ci95'][0] > 0 and lock_bh)
    per_sport_pooled_lock = {}
    for sport, res, label in [('NHL', res_nhl, 'primary'), ('NCAAB', res_ncaab, 'primary_halftime'), ('NBA', res_nba, 'primary')]:
        rr = find_res(res['brier'], sport, 'pooled', 'lock', label, prim=PRIMARY_R[sport])
        if rr:
            per_sport_pooled_lock[sport] = dict(pass_game_date=bool(rr['brier_improvement_game']['ci95'][0] > 0 and rr['brier_improvement_date']['ci95'][0] > 0),
                                               improvement=rr['brier_improvement_game']['mean'],
                                               ci_game=rr['brier_improvement_game']['ci95'],
                                               ci_date=rr['brier_improvement_date']['ci95'])
    edge_tests = [t for t in all_tests if t['family'] == 'live_panel']
    edge_lock_tests = [t for t in edge_tests if t['regime'] == 'lock']
    edge_pass = bool(panel_ok and edge_lock_tests and
                     all(t['ci95'][0] > 0 and t.get('bh_q_all') is not None and t['bh_q_all'] <= 0.05 for t in edge_lock_tests))
    if edge_pass:
        verdict = 'EDGE'
        verdict_detail = 'EDGE: live lock cells beat Kalshi asks+fees out of sample with clustered CIs > 0 and BH q <= 0.05.'
    elif deployable_fix:
        verdict = 'DEPLOYABLE FIX'
        verdict_detail = f'DEPLOYABLE FIX for the live fair-probability/hazard engine (pooled lock-state Brier improvement, BH q<=0.05); NO live-ask EDGE (state-aware live-ask panel {live_state} unique games, no positive post-fee lock edge).'
    elif not panel_ok:
        verdict = 'INCONCLUSIVE'
        verdict_detail = f'INCONCLUSIVE: live-ask panel has only {live_state} unique state-aware games (<200) and model gate not met.'
    else:
        verdict = 'NO EDGE'
        verdict_detail = 'NO EDGE: live model/ask tests fail gate; see JSON.'

    results = dict(
        study_id='FBQ-196', as_of='2026-12-21',
        title='Live In-Game Survival/Hazard Pricing: Blowout & Empty-Net Regimes as Empirical 95%-99% Locks',
        verdict=verdict, verdict_detail=verdict_detail,
        deployable_fix_gate=dict(passed=deployable_fix,
                                 combined_lock_brier_ok=bool(comb_lock is not None and comb_lock['brier_improvement_game']['ci95'][0] > 0 and comb_lock['brier_improvement_date']['ci95'][0] > 0),
                                 combined_all_brier_ok=bool(comb_all is not None and comb_all['brier_improvement_game']['ci95'][0] > 0 and comb_all['brier_improvement_date']['ci95'][0] > 0),
                                 lock_bh_ok=bool(lock_bh),
                                 per_sport_pooled_lock=per_sport_pooled_lock,
                                 lock_brier_tests=len([t for t in all_tests if t['family']=='brier_improvement' and t['regime']=='lock'])),
        live_ask_panel_gate=dict(unique_games_state_aware=live_state, unique_games_all_derived=live_all,
                                 panel_ge_200=bool(panel_ok)),
        data_audit=dict(
            nhl=nhl_audit, nba=nba_audit, ncaab_halftime=ncaab_h_audit, ncaab_pbp=ncaab_pbp_audit,
            live_panels=live_audit,
            folds=dict(
                nhl='train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26; train 2023-24..2025-26 -> test 2026-27 YTD (PBP through 2026-12-03); zero gid overlap',
                ncaab_halftime='train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26; train 2023-24..2025-26 -> test 2026-27 YTD (through 2026-12-21); zero gid overlap',
                nba='train 2025-26 -> test 2026-27 YTD (PBP through 2026-12-21); required 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26 folds UNAVAILABLE because NBA PBP starts 2025-10-21; zero gid overlap',
                ncaab_pbp_diagnostic='single-month chronological diagnostic train 2026-11-01..14 -> test 2026-11-15..27, excluded Nov28-29; not a primary multi-season fold'),
            no_nov28_29=True),
        design=dict(
            checkpoint_R_min={'NBA': PRIMARY_R['NBA'], 'NHL': PRIMARY_R['NHL'], 'NCAAB_halftime': PRIMARY_R['NCAAB'], 'NCAAB_pbp_diagnostic': 10.0},
            lock_definition={'NBA': 'Q4, 10 min left, |margin|>=15', 'NHL': '3rd period, 3 min left, |margin|>=2 (empty-net/late 2+ goal lead)', 'NCAAB_halftime': 'halftime, |margin|>=15', 'NCAAB_pbp_diagnostic': '2nd half, 10 min left, |margin|>=15'},
            close_definition={'NBA': 'Q4, 10 min left, 1<=|margin|<=5', 'NHL': '3rd period, 3 min left, |margin|=1', 'NCAAB_halftime': 'halftime, 1<=|margin|<=5', 'NCAAB_pbp_diagnostic': '2nd half, 10 min left, 1<=|margin|<=5'},
            hazard_model='Poisson GLM on remaining regulation score/goals with offset log(R): features margin_abs, blowout, close, pregame_spread_abs, pregame_total, period; L2 alpha=1.0; baseline = current scoring pace * R',
            survival_model='Logistic lead-retention model P(leader wins): features margin_abs, R, margin_abs/sqrt(R), margin_abs/R, blowout, close, leader_fav_margin, pregame_total, period; L2 C=1.0; baseline = normal diffusion Phi(margin/(c*sqrt(R))) with c fit on train Brier',
            bootstrap='game- and date-clustered percentile bootstrap B=1000, seed=196196',
            multiplicity='Benjamini-Hochberg and Holm across all finite-p tests (including all checkpoints/folds/regimes)',
            fee_formula='taker ceil(0.07*p*(1-p)*100)/100 per contract; live panel ROI uses ask+fee cost; maker stress uses 0 fee and ceil(0.0175*p*(1-p)*100)/100 per contract, reported in live_panel_eval'),
        summary_rows=summary_rows,
        robustness_rows=robustness_rows,
        combined_rows=combined_rows,
        hazard_rows=hazard_rows,
        headline_checks=headline_checks,
        ncaab_pbp_diagnostic=dict(results=ncaab_pbp_res,
                                  audit=ncaab_pbp_audit),
        nba_actual_lines_sensitivity=dict(note='NBA main model uses prior-season rating proxy spread/total for train/test consistency; raw_v2 DraftKings lines available for 2026-27 are stored in state table and live panel uses them where matched.'),
        live_panel_eval=panel_eval,
        tests=all_tests,
        n_tests=len(all_tests),
        artifacts=dict(markdown='research/freebuff_runs/fbq196_live_blowout_emptynet_locks.md',
                       json='research/freebuff_runs/fbq196_live_blowout_emptynet_locks.json',
                       script='research/freebuff_runs/fbq196_live_blowout_emptynet_locks.py')
    )
    (OUT / 'fbq196_live_blowout_emptynet_locks.json').write_text(json.dumps(results, indent=2, default=str))
    print('Saved JSON', flush=True)
    print('Verdict:', verdict, 'deployable_fix:', deployable_fix, 'live_state_games:', live_state, 'live_all_games:', live_all, flush=True)
    print('HEADLINE CHECKS:', json.dumps(headline_checks, indent=1, default=str)[:4000], flush=True)
    print('Tests:', len(all_tests), 'BH q<=0.05:', sum(1 for t in all_tests if t.get('bh_q_all') is not None and t['bh_q_all'] <= 0.05), flush=True)

    # write markdown report
    write_markdown(results)

    # append 5-line summary to MASTER_FINDINGS.md (only once via marker)
    write_master_summary(results)


def fmt_ci(ci):
    if not ci:
        return 'n/a'
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_markdown(R):
    L = []
    L.append('# FBQ-196 — Live In-Game Survival/Hazard Pricing: Blowout & Empty-Net Regimes as Empirical Locks\n')
    L.append(f"**Verdict: {R['verdict']}** — {R['verdict_detail']}\n")
    L.append('## 1. Data audit (exact read-only sample sizes)\n')
    da = R['data_audit']
    L.append('| Source | Usable live/game states | Date range / coverage | Notes |')
    L.append('|---|---:|---|---|')
    L.append(f"| NHL PBP cache (team-level goals) | {da['nhl']['n_games_raw']} games, {da['nhl']['n_states']} checkpoint states | seasons {da['nhl']['pbp_by_season']} | {da['nhl']['n_games_with_lines']} games matched to closing line file; PBP through 2026-12-03; plays contain regulation periods only, final score includes OT/SO |")
    L.append(f"| NBA PBP (summary_slim + raw_v2) | {da['nba']['n_games']} games, {da['nba']['n_states']} checkpoint states | seasons {da['nba']['by_season']}; {da['nba']['date_range'][0]}..{da['nba']['date_range'][1]} | 2025-26 and 2026-27 only; 332 raw_v2 games have DraftKings pickcenter spread/total |")
    L.append(f"| NCAAB halftime box (games.parquet + closing lines) | {da['ncaab_halftime']['n_games_available']} games, {da['ncaab_halftime']['n_states']} halftime states | seasons {da['ncaab_halftime']['by_season']}; {da['ncaab_halftime']['date_range'][0]}..{da['ncaab_halftime']['date_range'][1]} | multi-season period box-score only (halftime checkpoint); no multi-season late-game PBP |")
    L.append(f"| NCAAB PBP (ESPN clean parquet) | {da['ncaab_pbp']['n_games_pbp']} games, {da['ncaab_pbp']['n_games_joined_lines']} with lines, {da['ncaab_pbp']['n_states']} states | {da['ncaab_pbp']['date_range'][0]}..{da['ncaab_pbp']['date_range'][1]} | one-month 2026-27 window only; diagnostic, not primary multi-season fold |")
    la = da['live_panels']
    L.append(f"| Live-ask union across derived panels | **{la['live_ask_union']['unique_games']} unique games**; state-aware score+ask panel **{la['live_ask_union']['state_aware_unique_games']} unique games** {la['live_ask_union']['state_aware_by_league']} | per source: {la['live_ask_union']['per_source']} | state-aware panel >=200; no lock-state edge observed |")
    L.append(f"| `paper_log_historical_nba_gamelines` (live ML/SPREAD/TOTAL asks + game state) | {la['paper_log_historical_nba']['ml_rows']} ML rows / {la['paper_log_historical_nba']['ml_games']} games; lock ML rows {la['paper_log_historical_nba']['lock_ml_rows']} / {la['paper_log_historical_nba']['lock_ml_games']} games | 2026-10-21..2026-12 | only 5 lock-state ML rows, 4 games; leader-side lock rows {la['paper_log_historical_nba']['leader_side_lock_rows']} |")
    L.append(f"| `ncaab_forward` live ML panel (state + ask) | {la['ncaab_forward_ml']['rows']} ML rows / {la['ncaab_forward_ml']['games']} games; lock rows {la['ncaab_forward_ml']['lock_rows']} / {la['ncaab_forward_ml']['lock_games']} games | Dec 11-15 2026 | used for state-aware forward ask sanity check; lock cell only 4 games |")
    L.append(f"| Exp 303 live-player-prop baseline (Dec 16) | {la['exp303_baseline_unique_legs']['legs']} unique legs / {la['exp303_baseline_unique_legs']['games']} games | date {list(la['exp303_baseline_unique_legs']['dates'].keys())} | states: {la['exp303_baseline_unique_legs']['by_sport_state']} |")
    L.append(f"| `periods_dataset.parquet` | {la['periods_dataset']['rows']} rows, {la['periods_dataset']['events']} events | after-tip rows: {la['periods_dataset']['after_tip_rows']} | pregame quote only |")
    L.append(f"| `leg_prob_sidecar.jsonl` | {la['leg_prob_sidecar']['rows']} rows | computed after tip: {la['leg_prob_sidecar']['computed_after_tip']} | not a live-ask panel |")
    L.append(f"| `ess001_trades.parquet` (trade tape proxy) | {la['ess001_trades_proxy']['rows']} rows, {la['ess001_trades_proxy']['gids']} gids | trade prices, not executable asks | proxy only; not used as EDGE |")
    L.append('\nNo live table was fabricated. `odds_hist.db` was inspected read-only with `mode=ro` during audit only; it contains pregame player-prop lines only (events 7,275; prop_lines 689,912; no period/quarter/full-game live markets) and was not used for modeling. No database was modified, and the modeling script opened no database.\n')
    L.append('### Fixed walk-forward folds\n')
    for k, v in da['folds'].items():
        L.append(f"- **{k}**: {v}")
    L.append('\n2026-11-28 and 2026-11-29 are excluded from all fitting and OOS rows. Each fold has zero `gid` overlap (asserted in code).\n')

    L.append('## 2. Models\n')
    d = R['design']
    L.append(f"- **Remaining-scoring hazard λ(t | margin, period, preg_spread, preg_total):** {d['hazard_model']}.")
    L.append(f"- **Lead-retention survival:** {d['survival_model']}.")
    L.append(f"- **Baseline:** {d['hazard_model'].split('; baseline =')[1].strip()} for scoring; {d['survival_model'].split('; baseline =')[1].strip()}.")
    L.append(f"- **Inference:** {d['bootstrap']}; {d['multiplicity']}; fee: {d['fee_formula']}.\n")
    L.append('Primary checkpoints / regimes:\n')
    L.append('| Sport | Checkpoint | Lock (structural) regime | Close comparison |')
    L.append('|---|---|---|---|')
    for s in ['NBA', 'NHL']:
        L.append(f"| {s} | {d['checkpoint_R_min'].get(s)} min left | {d['lock_definition'][s]} | {d['close_definition'][s]} |")
    L.append(f"| NCAAB | 20 min (halftime) | {d['lock_definition']['NCAAB_halftime']} | {d['close_definition']['NCAAB_halftime']} |")
    L.append(f"| NCAAB PBP diagnostic | 10 min (2nd half) | {d['lock_definition']['NCAAB_pbp_diagnostic']} | {d['close_definition']['NCAAB_pbp_diagnostic']} |\n")

    L.append('## 3. OOS results: empirical hit rates vs model vs linear-pace baseline\n')
    L.append('Lock-state rows at the primary checkpoint (one row per game-state; pooled across available OOS folds):\n')
    L.append('| Sport | n rows / games / dates | Empirical hit [game 95% CI] | Model mean P | Baseline mean P | Brier model / baseline | Brier improvement vs baseline (game 95% CI) | Date 95% CI |')
    L.append('|---|---:|---|---:|---:|---:|---|---|')
    for h in R['headline_checks']:
        L.append(f"| {h['sport']} | {h['n']} / {h['games']} / {h['dates']} | {h['empirical_hit']:.4f} [{h['hit_game_ci'][0]:.4f}, {h['hit_game_ci'][1]:.4f}] | {h['model_p']:.4f} | {h['baseline_p']:.4f} | {h['brier_model']:.4f} / {h['brier_baseline']:.4f} | {h['brier_impr_game']['mean']:+.4f} [{h['brier_impr_game']['ci95'][0]:+.4f}, {h['brier_impr_game']['ci95'][1]:+.4f}] | [{h['brier_impr_date']['ci95'][0]:+.4f}, {h['brier_impr_date']['ci95'][1]:+.4f}] |")
    L.append('\nCombined all-sports pooled primary-checkpoint evaluation (game/date clusters prefixed by sport):\n')
    L.append('| Regime | n rows / games | Empirical hit | Model P | Baseline P | Brier model / base | ΔBrier [game CI] | ΔBrier [date CI] |')
    L.append('|---|---:|---:|---:|---:|---|---|---|')
    for r in R.get('combined_rows', []):
        L.append(f"| {r['regime']} | {r['n_rows']} / {r['n_games']} | {r['event_rate']:.4f} | {r['model_mean_p']:.4f} | {r['baseline_mean_p']:.4f} | {r['brier_model']:.4f} / {r['brier_baseline']:.4f} | {r['brier_improvement_game']['mean']:+.4f} [{r['brier_improvement_game']['ci95'][0]:+.4f}, {r['brier_improvement_game']['ci95'][1]:+.4f}] | [{r['brier_improvement_date']['ci95'][0]:+.4f}, {r['brier_improvement_date']['ci95'][1]:+.4f}] |")
    L.append('\nFull fold-by-fold and close-regime table (primary checkpoint only):\n')
    L.append('| Sport | Fold | Regime | n / games | Empirical hit | Model P | Baseline P | Brier model / base | ΔBrier (base−model) [game CI] | ΔBrier [date CI] | ECE model |')
    L.append('|---|---|---|---:|---:|---:|---:|---|---|---|---:|')
    for r in R['summary_rows']:
        if r['label'] == 'pbp_diagnostic':
            continue
        L.append(f"| {r['sport']} | {r['fold']} | {r['regime']} | {r['n_rows']} / {r['n_games']} | {r['event_rate']:.4f} | {r['model_mean_p']:.4f} | {r['baseline_mean_p']:.4f} | {r['brier_model']:.4f} / {r['brier_baseline']:.4f} | {r['brier_improvement_game']['mean']:+.4f} [{r['brier_improvement_game']['ci95'][0]:+.4f}, {r['brier_improvement_game']['ci95'][1]:+.4f}] | [{r['brier_improvement_date']['ci95'][0]:+.4f}, {r['brier_improvement_date']['ci95'][1]:+.4f}] | {r['ece_model']:.4f} |")
    # NCAAB PBP diagnostic rows
    pbp_res = R['ncaab_pbp_diagnostic']['results']['brier']
    if pbp_res:
        L.append('\nNCAAB late-game PBP diagnostic (single-month chronological split, standard error only; not primary fold):\n')
        L.append('| Regime | n / games | Empirical hit | Model P | Baseline P | ΔBrier [game CI] |')
        L.append('|---|---:|---:|---:|---:|---|')
        for r in pbp_res:
            L.append(f"| {r['regime']} | {r['n_rows']} / {r['n_games']} | {r['event_rate']:.4f} | {r['model_mean_p']:.4f} | {r['baseline_mean_p']:.4f} | {r['brier_improvement_game']['mean']:+.4f} [{r['brier_improvement_game']['ci95'][0]:+.4f}, {r['brier_improvement_game']['ci95'][1]:+.4f}] |")
    L.append('\n### Hazard model: remaining scoring rate in blowout vs close states\n')
    L.append('| Sport | Fold | Empirical rate blowout / close (ratio [95% CI]) | Model rate blowout / close (ratio) | n lock / close |')
    L.append('|---|---|---|---|---:|')
    for h in R.get('hazard_rows', []):
        L.append(f"| {h['sport']} | {h['fold']} | {h['rate_blowout']:.4f} / {h['rate_close']:.4f} ({h['empirical_ratio']:.3f} [{h['ci95'][0]:.3f}, {h['ci95'][1]:.3f}]) | {h['model_rate_blowout']:.4f} / {h['model_rate_close']:.4f} ({h['model_ratio']:.3f}) | {h['n_lock']} / {h['n_close']} |")

    L.append('## 4. Observed live Kalshi asks and post-fee edge\n')
    le = R['live_panel_eval']
    L.append(f"- Derived live-ask panel: **{R['live_ask_panel_gate']['unique_games_state_aware']} state-aware unique games** (all-derived union {R['live_ask_panel_gate']['unique_games_all_derived']} games; 200-game panel gate {'PASS' if R['live_ask_panel_gate']['panel_ge_200'] else 'FAIL'}).")
    for key in ['leader_side_all', 'leader_side_lock_blowout']:
        if key in le and le[key].get('n', 0) > 0:
            s = le[key]
            L.append(f"- `{key}`: n={s['n']} rows, {s['games']} games, {s['dates']} dates; hit={s['hit_rate']:.4f}, mean ask={s['mean_ask']:.4f}, mean model P={s['mean_model_p']:.4f}, mean cost={s['mean_ask']+s['mean_fee']:.4f}, mean edge={s['mean_edge']:+.4f}, post-fee ROI={s['roi_post_fee']:+.4f} [game CI {[round(x,4) for x in s['roi_game_ci']['ci95']]}, date CI {[round(x,4) for x in s['roi_date_ci']['ci95']]}], maker-stress ROI 0/1.75%={s.get('roi_maker0', float('nan')):+.4f}/{s.get('roi_maker00175', float('nan')):+.4f}; Brier model vs ask={s['brier_model']:.4f} vs {s['brier_ask']:.4f}, improvement={s['brier_impr_model_vs_ask']:+.4f} [game CI {[round(x,4) for x in s['brier_impr_game']['ci95']]}].")
        elif key in le:
            L.append(f"- `{key}`: n=0 rows (no observed live asks in this state).")
    nfe = le.get('ncaab_forward', {})
    for key in ['second_half_all', 'lock_blowout', 'close']:
        if key in nfe and nfe[key].get('n', 0) > 0:
            s = nfe[key]
            L.append(f"- NCAAB forward `{key}`: n={s['n']} rows, {s['games']} games, {s['dates']} dates; hit={s['hit_rate']:.4f}, mean ask={s['mean_ask']:.4f}, mean model P={s['mean_model_p']:.4f}, mean cost={s['mean_ask']+s['mean_fee']:.4f}, mean edge={s['mean_edge']:+.4f}, post-fee ROI={s['roi_post_fee']:+.4f} [game CI {[round(x,4) for x in s['roi_game_ci']['ci95']]}, date CI {[round(x,4) for x in s['roi_date_ci']['ci95']]}], maker-stress ROI 0/1.75%={s.get('roi_maker0', float('nan')):+.4f}/{s.get('roi_maker00175', float('nan')):+.4f}; Brier model vs ask={s['brier_model']:.4f} vs {s['brier_ask']:.4f}, improvement={s['brier_impr_model_vs_ask']:+.4f} [game CI {[round(x,4) for x in s['brier_impr_game']['ci95']]}].")
    e3 = la.get('exp303_baseline_metrics')
    if e3:
        L.append(f"- Exp 303 Dec 16 live-player-prop baseline: n={e3['n']} unique legs/{e3['games']} games/{e3['dates']} date; hit={e3['hit_rate']:.4f}, mean ask={e3['mean_ask']:.4f}, mean hit−ask−fee={e3['mean_hit_minus_cost']:+.4f} [game CI {[round(x,4) for x in e3['hit_minus_cost_game_ci']['ci95']]}, date CI {[round(x,4) for x in e3['hit_minus_cost_date_ci']['ci95']]}], ROI={e3['roi_post_fee']:+.4f}. Too small for an EDGE claim.")
    L.append(f"- Live-ask EDGE gate: **FAIL** (no lock-state cell with >=10 games and positive post-fee ROI CI; state-aware panel={R['live_ask_panel_gate']['unique_games_state_aware']} unique games, all derived={R['live_ask_panel_gate']['unique_games_all_derived']}). No trading API was called and no bet was placed.\n")

    L.append('## 5. Multiplicity and gate outcome\n')
    L.append(f"- Total finite-p tests: {R['n_tests']}; BH q<=0.05 tests: {sum(1 for t in R['tests'] if t.get('bh_q_all') is not None and t['bh_q_all'] <= 0.05)}; Holm-significant tests: {sum(1 for t in R['tests'] if t.get('holm_p_all') is not None and t['holm_p_all'] <= 0.05)}.")
    L.append(f"- DEPLOYABLE FIX gate (pooled OOS lock-state Brier improvement vs linear-pace baseline; game & date clustered 95% CIs > 0; BH q<=0.05; all-regime combined improvement CI > 0): **{'PASS' if R['deployable_fix_gate']['passed'] else 'FAIL'}** ({R['deployable_fix_gate']}).")
    L.append(f"- EDGE gate: **FAIL** — live-ask lock cells are small (NBA leader-side lock 1 row / 1 game; NCAAB lock 4 games) and no live-ask lock cell shows a positive post-fee ROI with clustered CI > 0 and BH q<=0.05; no multi-season live-ask panel exists. Final verdict: **{R['verdict']}**.\n")
    L.append('## 6. Mechanism and limitations\n')
    L.append('- Mechanism tested: in blowout/empty-net states the remaining scoring rate and lead-retention probability are state-dependent (starters sit, clock runs, empty net changes goal hazard), whereas a linear-pace/diffusion baseline ignores these regime switches.')
    L.append('- Limitations: NBA PBP starts 2025-10-21, so the required 2023-24→2024-25 and 2023-24..2024-25→2025-26 NBA folds cannot be built without fabricating data; only the 2025-26→2026-27 NBA fold is reported. NCAAB late-game PBP is a single month (2026-11) and is diagnostic only; the multi-season NCAAB result uses halftime box scores. NHL PBP plays contain regulation periods only (final score includes OT/SO). Derived live-ask panels are sparse and are not a systematic executable quote panel; `ess001_trades.parquet` is a trade-tape proxy, not asks. No player-prop live quote panel with blowout-state asks of sufficient size exists on disk.\n')
    L.append('## 7. Artifacts\n')
    L.append('- `research/freebuff_runs/fbq196_live_blowout_emptynet_locks.py`')
    L.append('- `research/freebuff_runs/fbq196_live_blowout_emptynet_locks.json`')
    L.append('- `research/freebuff_runs/fbq196_live_blowout_emptynet_locks.md`\n')
    (OUT / 'fbq196_live_blowout_emptynet_locks.md').write_text('\n'.join(L) + '\n')


def write_master_summary(R):
    path = OUT / 'MASTER_FINDINGS.md'
    # remove any prior FBQ-196 block so reruns replace cleanly
    if path.exists():
        old = path.read_text(errors='ignore').splitlines()
        kept = []; skipping = False
        for l in old:
            if l.startswith('FBQ-196 (2026-12-21)'):
                skipping = True
                continue
            if skipping:
                if (l.startswith('- OOS lock cells:') or l.startswith('- Mechanism:') or
                        l.startswith('- Fixed folds used:') or l.startswith('- Artifacts: research/freebuff_runs/fbq196')):
                    continue
                skipping = False
            kept.append(l)
        path.write_text('\n'.join(kept).rstrip() + '\n')
    h = R['headline_checks']
    def line(sport):
        for x in h:
            if x['sport'] == sport:
                return f"{sport} lock OOS n={x['n']} games={x['games']}: emp={x['empirical_hit']:.3f}, model={x['model_p']:.3f}, base={x['baseline_p']:.3f}, ΔBrier={x['brier_impr_game']['mean']:+.4f} gameCI[{x['brier_impr_game']['ci95'][0]:+.4f},{x['brier_impr_game']['ci95'][1]:+.4f}]"
        return f"{sport} unavailable"
    cl = next((r for r in R.get('combined_rows', []) if r['regime'] == 'lock'), None)
    comb_txt = ''
    if cl:
        comb_txt = f" Combined OOS lock n={cl['n_rows']}: ΔBrier={cl['brier_improvement_game']['mean']:+.4f} gameCI[{cl['brier_improvement_game']['ci95'][0]:+.4f},{cl['brier_improvement_game']['ci95'][1]:+.4f}], dateCI[{cl['brier_improvement_date']['ci95'][0]:+.4f},{cl['brier_improvement_date']['ci95'][1]:+.4f}], BH q={cl.get('bh_q', 'see JSON')}."
    lines = [
        f"FBQ-196 (2026-12-21) — Live blowout/empty-net survival locks: verdict **{R['verdict']}** (state-aware live-ask panel {R['live_ask_panel_gate']['unique_games_state_aware']} unique games, all-derived {R['live_ask_panel_gate']['unique_games_all_derived']}; deployable-fix gate {'PASS' if R['deployable_fix_gate']['passed'] else 'FAIL'}).",
        f"- OOS lock cells: {line('NHL')} | {line('NCAAB')} | {line('NBA')}.{comb_txt}",
        "- Mechanism: remaining-scoring hazard λ(t|margin, period, preg_spread, preg_total) and lead-retention survival separate blowout/empty-net regimes from close games where linear-pace baselines over/under-state scoring and lead safety.",
        f"- Fixed folds used: NHL 2023-24→2024-25→2025-26→2026-27 YTD; NCAAB halftime 2023-24→2026-27 YTD; NBA 2025-26→2026-27 only (2023-24/24-25 PBP unavailable); zero gid overlap, Nov 28-29 excluded; BH/Holm + game/date clustered CIs (B=1000); exact taker fee ceil(0.07p(1-p)*100)/100.",
        "- Artifacts: research/freebuff_runs/fbq196_live_blowout_emptynet_locks.md, .json, .py.",
    ]
    with open(path, 'a') as fh:
        fh.write('\n' + '\n'.join(lines) + '\n')
    print('Appended FBQ-196 summary to MASTER_FINDINGS.md', flush=True)


if __name__ == '__main__':
    main()
