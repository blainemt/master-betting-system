#!/usr/bin/env python3
"""AFL-5 worker: Kalshi high-probability leg bust anatomy, pregame bust prediction,
correlated ticket busts, and Dec 26 expanding-window stress test.
Research only. Hard cutoff: every row must have game date <= 2026-12-26."""
import argparse, json, math, os, re, sys, time, traceback, unicodedata, warnings
from pathlib import Path
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
MAXD = '2026-12-26'
FEE = 0.07
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']

def find(name):
    hits = sorted(IN.rglob(name))
    if not hits:
        raise FileNotFoundError(name)
    return hits[0]

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = s.split(':')[0]
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'[^a-z ]', '', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()

def fee(p):
    return FEE * p * (1 - p)

def roi_vec(hit, ask):
    cost = ask + fee(ask)
    return (hit - cost) / cost

def band(a):
    if pd.isna(a): return 'unpriced'
    if a < 0.80: return '<0.80'
    if a < 0.85: return '0.80-0.85'
    if a < 0.90: return '0.85-0.90'
    if a < 0.95: return '0.90-0.95'
    return '0.95+'

def mtype(series, is_prop):
    s = (series or '').replace('PROT', '')
    for k in ('TEAMTOTAL', 'RECYDS', 'RSHYDS', 'PASSYDS', 'SPREAD', 'TOTAL', 'STOCK', 'GOAL', 'PTS', 'REB', 'AST', '3PT', 'PRA', 'STL', 'BLK', 'TD', 'REC', 'GAME'):
        if s.endswith(k):
            return k
    return s

def cluster_mean_t(x, clusters):
    x = np.asarray(x, float); c = np.asarray(clusters)
    ok = np.isfinite(x)
    x = x[ok]; c = c[ok]
    n = len(x)
    base = {'n': int(n), 'mean': float(np.mean(x)) if n else None, 't': None, 'se': None, 'p': None, 'clusters': int(len(set(c)))}
    if n < 3: return base
    m = x.mean()
    s = pd.DataFrame({'r': x - m, 'c': c}).groupby('c').r.sum().values
    G = len(s)
    if G < 2: return base
    var = (s ** 2).sum() * G / (G - 1) / n ** 2
    se = math.sqrt(var) if var > 0 else 0.0
    if se <= 1e-12 or np.std(x) <= 1e-12:
        base.update({'degenerate': True, 'clusters': int(G)}); return base
    t = m / se
    from scipy import stats
    p = 2 * stats.t.sf(abs(t), df=G - 1)
    base.update({'t': float(t), 'se': float(se), 'p': float(p), 'clusters': int(G)})
    return base

def cluster_diff_t(y, grp, clusters):
    y = np.asarray(y, float); g = np.asarray(grp, float); c = np.asarray(clusters)
    ok = np.isfinite(y) & np.isfinite(g)
    y, g, c = y[ok], g[ok], c[ok]
    n = len(y)
    if n < 6 or g.sum() < 2 or (1 - g).sum() < 2:
        return {'n': int(n), 'diff': None, 't': None, 'p': None}
    X = np.column_stack([np.ones(n), g])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    XtXi = np.linalg.pinv(X.T @ X)
    S = pd.DataFrame({'c': c, 's0': X[:, 0] * e, 's1': X[:, 1] * e}).groupby('c')[['s0', 's1']].sum().values
    G = len(S)
    V = XtXi @ (S.T @ S) @ XtXi * (G / max(G - 1, 1))
    se = math.sqrt(V[1, 1]) if V[1, 1] > 0 else 0.0
    if se <= 1e-12:
        return {'n': int(n), 'diff': float(beta[1]), 't': None, 'p': None, 'degenerate': True, 'clusters': int(G)}
    t = beta[1] / se
    from scipy import stats
    p = 2 * stats.t.sf(abs(t), df=max(G - 1, 1))
    return {'n': int(n), 'n_grp': int(g.sum()), 'diff': float(beta[1]), 'se': float(se), 't': float(t), 'p': float(p), 'clusters': int(G)}

def team_codes_from_game(g):
    s = re.sub(r'^\d\d[A-Z]{3}\d\d', '', g or '')
    return re.sub(r'^\d{4}', '', s)

def load_real():
    T = pd.read_parquet(find('ticket_legs.parquet'))
    assert T.game_date.max() <= MAXD, 'cutoff violation ticket_legs ' + str(T.game_date.max())
    T = T[T.sport.isin(CORE)].copy()
    T = T[T.outcome.isin(['hit', 'miss'])].copy()
    T['hit'] = (T.outcome == 'hit').astype(int)
    T['bust'] = 1 - T.hit
    T['ask'] = pd.to_numeric(T.ask, errors='coerce')
    T['band'] = T.ask.map(band)
    T['mtype'] = [mtype(s, p) for s, p in zip(T.series, T.is_prop)]
    T['game_key'] = T.sport + ':' + T.game.fillna('')
    T['leg_key'] = T.market_ticker + '|' + T.side
    def leg_team(r):
        ts = team_codes_from_game(r.game)
        if r.is_prop and isinstance(r.pcode, str):
            for L in (3, 2, 4):
                if ts.startswith(r.pcode[:L]) or ts.endswith(r.pcode[:L]):
                    return r.pcode[:L]
            return r.pcode[:3]
        if isinstance(r.team, str) and r.team: return r.team
        return None
    T['leg_team'] = T.apply(leg_team, axis=1)
    T['player_key'] = np.where(T.is_prop, T.sport + ':' + T.pcode.fillna(''), None)
    T['roi'] = np.where(T.ask.notna(), roi_vec(T.hit.values, T.ask.fillna(0.5).values), np.nan)
    T['pregame'] = T.timing != 'in_game'
    def inj_flag(s):
        if not isinstance(s, str) or not s: return np.nan
        sl = s.lower()
        if 'no injury feed' in sl: return np.nan
        txt = re.sub(r'not listed', '', sl)
        bad = ['questionable', 'doubtful', 'out', 'gtd', 'game time decision', 'probable', 'day-to-day', 'injured']
        return float(any(re.search(r'\b' + b + r'\b', txt) for b in bad))
    T['inj_flag'] = T.injury_at_entry.map(inj_flag)
    return T

def distinct(T):
    return T.sort_values(['game_date', 'combo']).drop_duplicates('leg_key').copy()

def attach_nba(T):
    H = pd.read_parquet(find('nba_box_history.parquet'))
    H['pid'] = H.pid.astype(str)
    nm = pd.read_parquet(find('nba_pid_names.parquet'))
    name2pid = nm.groupby('nname').pid.agg(lambda s: s.iloc[0] if s.nunique() == 1 else None).dropna().to_dict()
    nba = T[(T.sport == 'NBA') & T.is_prop].copy()
    nba['pid_name'] = nba.player.map(lambda p: name2pid.get(norm(p)) if isinstance(p, str) else None)
    known = nba[nba.player_id.notna() | nba.pid_name.notna()].copy()
    known['pid'] = known.player_id.fillna(known.pid_name).astype(str)
    pc = known.groupby('pcode').pid.agg(lambda s: s.mode().iloc[0]).to_dict()
    nba['pid'] = nba.player_id.fillna(nba.pid_name).fillna(nba.pcode.map(pc))
    def code_of(n):
        parts = norm(n).split()
        if len(parts) < 2: return None
        return parts[0][0] + ''.join(parts[1:])
    nm2 = nm.copy(); nm2['code'] = nm2.name.map(code_of)
    cmap = nm2.dropna(subset=['code']).groupby('code').pid.agg(lambda s: s.iloc[0] if s.nunique() == 1 else None).dropna().to_dict()
    def pc_code(p):
        if not isinstance(p, str): return None
        s = re.sub(r'\d+$', '', p)
        return s[3:].lower() if len(s) > 3 else None
    miss = nba.pid.isna()
    nba.loc[miss, 'pid'] = nba.loc[miss, 'pcode'].map(lambda p: cmap.get(pc_code(p)))
    T['pid'] = None
    T.loc[nba.index, 'pid'] = nba.pid.astype(object)
    groups = {pid: g.sort_values('date_et') for pid, g in H.groupby('pid')}
    rows = []
    for idx, r in nba.iterrows():
        pid = nba.at[idx, 'pid']
        if pid is None or (isinstance(pid, float) and np.isnan(pid)): continue
        g = groups.get(str(pid))
        if g is None: continue
        prior = g[g.date_et < r.game_date]
        pl = prior[prior['min'].fillna(0) > 0]
        same = g[g.date_et == r.game_date]
        out = {'idx': idx}
        if len(same):
            s0 = same.iloc[0]
            out['pg_min'] = float(s0['min']) if pd.notna(s0['min']) else 0.0
            out['pg_dnp'] = bool(pd.notna(s0['dnp']) and s0['dnp']) or float(s0['min'] or 0) == 0
            for st in ('pts', 'reb', 'ast', 'tpm'):
                out['pg_' + st] = float(s0[st]) if pd.notna(s0[st]) else np.nan
            if all(pd.notna(s0[x]) for x in ('pts', 'reb', 'ast')):
                out['pg_pra'] = float(s0.pts + s0.reb + s0.ast)
        if len(pl) >= 3:
            mins = pl['min'].astype(float).values
            m10 = mins[-10:]; m5 = mins[-5:]; m3 = mins[-3:]; prev = mins[-15:-5]
            out.update({'n_prior': len(pl), 'min_mean10': float(m10.mean()), 'min_sd10': float(m10.std()), 'min_mean5': float(m5.mean()),
                        'min_last': float(mins[-1]), 'min_trend': float(m3.mean() - (prev.mean() if len(prev) else m10.mean())),
                        'min_min5': float(m5.min()), 'pct_low_min10': float((m10 < 20).mean()),
                        'starter_rate10': float(pl.starter.fillna(False).astype(float).values[-10:].mean()),
                        'rest_days': float((pd.Timestamp(r.game_date) - pd.Timestamp(pl.date_et.iloc[-1])).days)})
            st = {'PTS': 'pts', 'REB': 'reb', 'AST': 'ast', '3PT': 'tpm'}.get(r.mtype)
            if r.mtype == 'PRA':
                arr = (pl.pts + pl.reb + pl.ast).astype(float).values
            elif st:
                arr = pl[st].astype(float).values
            else:
                arr = None
            if arr is not None and pd.notna(r.line):
                a10 = arr[-10:]
                out['stat_mean10'] = float(a10.mean()); out['stat_sd10'] = float(a10.std())
                if r.side == 'yes':
                    out['prior_side_rate10'] = float((a10 >= r.line).mean())
                    out['cushion'] = float((a10.mean() - r.line) / (a10.std() + 1e-6))
                else:
                    out['prior_side_rate10'] = float((a10 < r.line).mean())
                    out['cushion'] = float((r.line - a10.mean()) / (a10.std() + 1e-6))
                out['prior_zero_rate10'] = float((a10 == 0).mean())
        rows.append(out)
    if rows:
        F = pd.DataFrame(rows).set_index('idx')
        for c in F.columns:
            if c not in T.columns: T[c] = np.nan
            T.loc[F.index, c] = F[c]
    return T

def attach_nhl(T):
    H = pd.read_parquet(find('nhl_box_history.parquet'))
    H['pid'] = H.pid.astype(str)
    H['date'] = H.date.astype(str).str[:10]
    def akey(n):
        if not isinstance(n, str): return None
        parts = norm(n.replace('.', '. ')).split()
        if len(parts) < 2: return None
        return parts[0][0] + ' ' + ' '.join(parts[1:])
    H['k'] = H.name.map(akey)
    tk = H.dropna(subset=['k']).groupby(['team', 'k']).pid.agg(lambda s: s.iloc[0] if s.nunique() == 1 else None).dropna().to_dict()
    kk = H.dropna(subset=['k']).groupby('k').pid.agg(lambda s: s.iloc[0] if s.nunique() == 1 else None).dropna().to_dict()
    nhl = T[(T.sport == 'NHL') & T.is_prop].copy()
    def pc_team(r):
        ts = team_codes_from_game(r.game)
        if isinstance(r.pcode, str):
            for L in (3, 2):
                if ts.startswith(r.pcode[:L]) or ts.endswith(r.pcode[:L]): return r.pcode[:L]
        return None
    pids = []
    for idx, r in nhl.iterrows():
        pid = r.player_id if isinstance(r.player_id, str) else None
        if pid is None and isinstance(r.player, str):
            parts = norm(r.player).split()
            if len(parts) >= 2:
                k = parts[0][0] + ' ' + ' '.join(parts[1:])
                pid = tk.get((pc_team(r), k)) or kk.get(k)
        pids.append(pid)
    nhl['pid0'] = pids
    known = nhl[nhl.pid0.notna()]
    pc = known.groupby('pcode').pid0.agg(lambda s: s.mode().iloc[0]).to_dict()
    nhl['pid'] = nhl.pid0.fillna(nhl.pcode.map(pc))
    T.loc[nhl.index, 'pid'] = nhl.pid.astype(object)
    groups = {pid: g.sort_values('date') for pid, g in H.groupby('pid')}
    rows = []
    for idx, r in nhl.iterrows():
        pid = nhl.at[idx, 'pid']
        if pid is None or (isinstance(pid, float) and np.isnan(pid)): continue
        g = groups.get(str(pid))
        if g is None: continue
        prior = g[(g.date < r.game_date) & (g.cur_toi.fillna(0) > 0)]
        same = g[g.date == r.game_date]
        out = {'idx': idx}
        if len(same):
            s0 = same.iloc[0]
            out['pg_min'] = float(s0.cur_toi) if pd.notna(s0.cur_toi) else 0.0
            out['pg_dnp'] = bool((s0.cur_toi or 0) == 0)
            out['pg_pts'] = float(s0.y_points) if pd.notna(s0.y_points) else np.nan
        if len(prior) >= 3:
            toi = prior.cur_toi.astype(float).values
            t10 = toi[-10:]; t5 = toi[-5:]; t3 = toi[-3:]; prev = toi[-15:-5]
            out.update({'n_prior': len(prior), 'min_mean10': float(t10.mean()), 'min_sd10': float(t10.std()), 'min_mean5': float(t5.mean()),
                        'min_last': float(toi[-1]), 'min_trend': float(t3.mean() - (prev.mean() if len(prev) else t10.mean())),
                        'min_min5': float(t5.min()), 'pct_low_min10': float((t10 < 12).mean()),
                        'rest_days': float((pd.Timestamp(r.game_date) - pd.Timestamp(prior.date.iloc[-1])).days)})
            col = {'PTS': 'y_points', 'GOAL': 'y_goals', 'AST': 'y_assists'}.get(r.mtype)
            if col and pd.notna(r.line):
                a10 = prior[col].astype(float).values[-10:]
                out['stat_mean10'] = float(np.nanmean(a10)); out['stat_sd10'] = float(np.nanstd(a10))
                if r.side == 'yes':
                    out['prior_side_rate10'] = float(np.nanmean(a10 >= r.line))
                    out['cushion'] = float((np.nanmean(a10) - r.line) / (np.nanstd(a10) + 1e-6))
                else:
                    out['prior_side_rate10'] = float(np.nanmean(a10 < r.line))
                    out['cushion'] = float((r.line - np.nanmean(a10)) / (np.nanstd(a10) + 1e-6))
                out['prior_zero_rate10'] = float(np.nanmean(a10 == 0))
        rows.append(out)
    if rows:
        F = pd.DataFrame(rows).set_index('idx')
        for c in F.columns:
            if c not in T.columns: T[c] = np.nan
            T.loc[F.index, c] = F[c]
    return T
