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
            if F[c].dtype == object or F[c].dtype == bool:
                T[c] = T[c].astype(object)
                T.loc[F.index, c] = F[c].astype(object)
            else:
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
            if F[c].dtype == object or F[c].dtype == bool:
                T[c] = T[c].astype(object)
                T.loc[F.index, c] = F[c].astype(object)
            else:
                T.loc[F.index, c] = F[c]
    return T


# ---------------- pregame spread / total (blowout risk) ----------------
NBA_NICK = {'hawks':'ATL','celtics':'BOS','nets':'BKN','hornets':'CHA','bulls':'CHI','cavaliers':'CLE','mavericks':'DAL','nuggets':'DEN','pistons':'DET',
 'warriors':'GSW','rockets':'HOU','pacers':'IND','clippers':'LAC','lakers':'LAL','grizzlies':'MEM','heat':'MIA','bucks':'MIL','timberwolves':'MIN',
 'pelicans':'NOP','knicks':'NYK','thunder':'OKC','magic':'ORL','76ers':'PHI','suns':'PHX','blazers':'POR','kings':'SAC','spurs':'SAS','raptors':'TOR','jazz':'UTA','wizards':'WAS'}
NHL_NICK = {'ducks':'ANA','bruins':'BOS','sabres':'BUF','flames':'CGY','hurricanes':'CAR','blackhawks':'CHI','avalanche':'COL','jackets':'CBJ','stars':'DAL',
 'wings':'DET','oilers':'EDM','panthers':'FLA','kings':'LA','wild':'MIN','canadiens':'MTL','predators':'NSH','devils':'NJD','islanders':'NYI','rangers':'NYR',
 'senators':'OTT','flyers':'PHI','penguins':'PIT','sharks':'SJ','kraken':'SEA','blues':'STL','lightning':'TBL','leafs':'TOR','mammoth':'UTA','canucks':'VAN','knights':'VGK','capitals':'WSH','jets':'WPG'}

def nick(team, table):
    t = str(team).lower()
    for k, v in table.items():
        if k in t: return v
    return None

def attach_spreads(T):
    recs = []
    try:
        S = pd.read_parquet(find('close_spreads.parquet'))
        for _, r in S.iterrows():
            tab = NBA_NICK if r.sport == 'NBA' else NHL_NICK if r.sport == 'NHL' else None
            if tab is None: continue
            h = nick(r.home_team, tab); a = nick(r.away_team, tab)
            if h and a:
                recs.append({'sport': r.sport, 'date': r.date_et, 'home': h, 'away': a, 'abs_spread': abs(r.home_spread), 'home_spread': r.home_spread, 'total_line': r.total_line, 'src': 'odds_close'})
    except Exception:
        pass
    try:
        P = pd.read_parquet(find('pbp_games.parquet'))
        for _, r in P.iterrows():
            if pd.notna(r.spread_abs):
                recs.append({'sport': 'NBA', 'date': r.date_et, 'home': None, 'away': None, 't1': r.t1, 't2': r.t2, 'abs_spread': r.spread_abs, 'total_line': r.total_line, 'src': 'pbp_games'})
    except Exception:
        pass
    try:
        for l in open(find('legs_context.jsonl')):
            r = json.loads(l)
            f = r.get('feat') or {}
            if f.get('spread') is None: continue
            if str(r.get('date')) > MAXD: continue
            parts = str(r.get('ticker', '')).split('-')
            if len(parts) < 2: continue
            sp = 'NBA' if r.get('sport') == 'nba' else 'NHL' if r.get('sport') == 'nhl' else None
            if sp is None: continue
            recs.append({'sport': sp, 'date': r['date'], 'game': parts[1], 'abs_spread': abs(float(f['spread'])), 'total_line': f.get('game_total'), 'src': 'legs_context'})
    except Exception:
        pass
    T['abs_spread'] = np.nan; T['total_line'] = np.nan; T['spread_src'] = None
    by_game = {}; by_teams = {}
    for r in recs:
        if r.get('game'):
            by_game.setdefault((r['sport'], r['game']), r)
        elif r.get('home'):
            by_teams.setdefault((r['sport'], r['date'], frozenset([r['home'], r['away']])), r)
        elif r.get('t1'):
            by_teams.setdefault((r['sport'], r['date'], frozenset([r['t1'], r['t2']])), r)
    for idx, r in T.iterrows():
        if r.sport not in ('NBA', 'NHL'): continue
        hit = by_game.get((r.sport, r.game))
        if hit is None:
            ts = team_codes_from_game(r.game)
            cands = []
            for L1 in (2, 3):
                a, b = ts[:L1], ts[L1:]
                if b: cands.append(frozenset([a, b]))
            for d in (r.game_date, (pd.Timestamp(r.game_date) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'), (pd.Timestamp(r.game_date) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')):
                for c in cands:
                    hit = by_teams.get((r.sport, d, c))
                    if hit: break
                if hit: break
        if hit:
            T.at[idx, 'abs_spread'] = hit['abs_spread']; T.at[idx, 'total_line'] = hit.get('total_line'); T.at[idx, 'spread_src'] = hit['src']
    return T

def game_margins(T):
    """Diagnostic postgame margins from legs_all fields (anatomy only)."""
    T['pg_margin'] = pd.to_numeric(T.la_game_margin_abs, errors='coerce')
    gm = T.groupby('game_key').pg_margin.transform('max')
    T['pg_margin'] = T.pg_margin.fillna(gm)
    return T

def prep(features=True):
    T = load_real()
    if features:
        T = attach_nba(T)
        T = attach_nhl(T)
        T = attach_spreads(T)
        T = game_margins(T)
    assert T.game_date.max() <= MAXD
    return T

def hp(D, thr=0.80, pregame=True):
    X = D[(D.ask >= thr)]
    if pregame: X = X[X.pregame]
    return X.copy()


# ======================= TRACK 1: bust anatomy =======================
def summ(D):
    if len(D) == 0: return {'n': 0}
    priced = D[D.ask.notna()]
    out = {'n': int(len(D)), 'games': int(D.game_key.nunique()), 'dates': int(D.game_date.nunique()),
           'hit_rate': float(D.hit.mean()), 'bust_rate': float(D.bust.mean()),
           'mean_ask': float(priced.ask.mean()) if len(priced) else None,
           'gap_hit_minus_ask': float((priced.hit - priced.ask).mean()) if len(priced) else None,
           'roi_net': float(priced.roi.mean()) if len(priced) else None}
    if len(priced) >= 3:
        g = cluster_mean_t((priced.hit - priced.ask).values, priced.game_key.values)
        d = cluster_mean_t((priced.hit - priced.ask).values, priced.game_date.values)
        out['gap_t_game'] = g['t']; out['gap_t_date'] = d['t']; out['gap_p_game'] = g['p']
    return out

def group_table(D, cols):
    res = []
    for k, g in D.groupby(cols, dropna=False):
        k = k if isinstance(k, tuple) else (k,)
        row = {c: (None if (isinstance(v, float) and np.isnan(v)) else str(v)) for c, v in zip(cols, k)}
        row.update(summ(g)); res.append(row)
    return res

def bust_class(r):
    """Diagnostic postgame classification of a bust (uses same-game outcomes; anatomy only)."""
    if r.bust == 0: return None
    pgm = r.get('pg_min', np.nan); mm = r.get('min_mean10', np.nan)
    if r.sport in ('NBA', 'NHL') and r.is_prop:
        if pd.notna(pgm) and (pgm == 0 or bool(r.get('pg_dnp', False))):
            return 'dnp_or_zero_minutes'
        if pd.notna(pgm) and pd.notna(mm) and mm > 0 and pgm < 0.70 * mm:
            if pd.notna(r.pg_margin) and r.pg_margin >= 18:
                return 'minutes_drop_in_blowout'
            return 'minutes_drop_other'
        if pd.notna(pgm):
            if pd.notna(r.pg_margin) and r.pg_margin >= 18:
                return 'normal_minutes_blowout_game'
            return 'normal_minutes_variance'
        if pd.notna(r.la_minutes):
            return 'la_minutes_recorded_unclassified'
        return 'no_postgame_minutes'
    # non-props / other sports: closeness to line
    ev = r.expiration_value
    try:
        v = float(ev)
        if pd.notna(r.line) and abs(v - r.line) <= 1:
            return 'near_line_0_1'
    except Exception:
        pass
    if pd.notna(r.pg_margin) and r.pg_margin >= 18:
        return 'blowout_game'
    return 'other_or_unknown'

def track1(shard, T):
    res = {'track': 1}
    D = distinct(T)
    H = hp(D, 0.80, pregame=False)
    cfg = {
        0: ('NBA', None), 1: ('NHL', None), 2: ('NFL', None), 3: ('NCAAB', None), 4: ('NCAAF', None), 5: ('ALL', None),
        6: ('ALL', 'timing'), 7: ('NBA', 'anatomy'), 8: ('NHL', 'anatomy'), 9: ('ALL', 'reuse'),
    }[shard]
    sport, mode = cfg
    if sport != 'ALL':
        H = H[H.sport == sport]
    res['scope'] = {'sport': sport, 'mode': mode, 'ask_min': 0.80, 'distinct_legs': True}
    res['overall'] = summ(H)
    res['overall_pregame_only'] = summ(H[H.pregame])
    res['overall_in_game_only'] = summ(H[~H.pregame])
    res['by_band'] = group_table(H, ['band'])
    res['by_sport'] = group_table(H, ['sport'])
    res['by_market'] = group_table(H, ['sport', 'mtype', 'side'])
    res['by_prot'] = group_table(H, ['sport', 'prot', 'side'])
    res['by_timing'] = group_table(H, ['timing'])
    res['by_month'] = group_table(H, ['sport'])
    H2 = H.copy(); H2['month'] = H2.game_date.str[:7]
    res['by_month'] = group_table(H2, ['month'])
    res['by_side'] = group_table(H, ['side'])
    # occurrence-weighted (ticket legs) view
    TO = T[(T.ask >= 0.80)]
    if sport != 'ALL': TO = TO[TO.sport == sport]
    res['occurrence_weighted'] = summ(TO)
    # bust share by ticket reuse
    busts = H[H.bust == 1]
    occ = T.groupby('leg_key').size().rename('n_tickets')
    Hb = H.merge(occ, left_on='leg_key', right_index=True, how='left')
    res['bust_ticket_occurrences'] = int(Hb.loc[Hb.bust == 1, 'n_tickets'].sum())
    res['all_ticket_occurrences'] = int(Hb.n_tickets.sum())
    if mode in ('anatomy', None) and sport in ('NBA', 'NHL', 'ALL'):
        Hc = H.copy()
        Hc['bust_class'] = Hc.apply(bust_class, axis=1)
        bc = Hc[Hc.bust == 1].bust_class.value_counts().to_dict()
        nb = int((Hc.bust == 1).sum())
        res['bust_classes_diagnostic'] = {k: {'busts': int(v), 'share_of_busts': float(v / nb) if nb else None} for k, v in bc.items()}
        res['bust_classes_by_side'] = group_table(Hc[Hc.bust == 1].assign(one=1), ['side', 'bust_class'])
        # feature coverage
        res['feature_coverage'] = {c: float(Hc[c].notna().mean()) if c in Hc else 0.0 for c in ['pid', 'min_mean10', 'min_sd10', 'abs_spread', 'pg_min', 'inj_flag', 'cushion', 'prior_side_rate10']}
        # pregame risk factor association with bust (pregame features only)
        Hp = Hc[Hc.pregame].copy()
        assoc = []
        tests = []
        if 'min_sd10' in Hp:
            tests += [('min_sd10_top_quartile', 'min_sd10', 'hi'), ('min_mean10_bottom_quartile', 'min_mean10', 'lo'),
                      ('pct_low_min10_pos', 'pct_low_min10', 'pos'), ('min_trend_bottom_quartile', 'min_trend', 'lo'),
                      ('starter_rate10_lt_0.5', 'starter_rate10', 'lt05'), ('rest_days_ge_3', 'rest_days', 'ge3'),
                      ('rest_days_le_1', 'rest_days', 'le1'), ('cushion_bottom_quartile', 'cushion', 'lo'),
                      ('prior_side_rate10_lt_0.8', 'prior_side_rate10', 'lt08'), ('abs_spread_ge_8', 'abs_spread', 'ge8'),
                      ('abs_spread_ge_10', 'abs_spread', 'ge10'), ('inj_flag', 'inj_flag', 'pos'), ('n_prior_lt_10', 'n_prior', 'lt10')]
        for name, col, how in tests:
            if col not in Hp: continue
            X = Hp[Hp[col].notna()]
            if len(X) < 30: 
                assoc.append({'factor': name, 'n': int(len(X)), 'note': 'insufficient coverage'}); continue
            v = X[col].astype(float)
            if how == 'hi': f = v >= v.quantile(0.75)
            elif how == 'lo': f = v <= v.quantile(0.25)
            elif how == 'pos': f = v > 0
            elif how == 'lt05': f = v < 0.5
            elif how == 'ge3': f = v >= 3
            elif how == 'le1': f = v <= 1
            elif how == 'ge8': f = v >= 8
            elif how == 'ge10': f = v >= 10
            elif how == 'lt08': f = v < 0.8
            elif how == 'lt10': f = v < 10
            if f.sum() < 5 or (~f).sum() < 5:
                assoc.append({'factor': name, 'n': int(len(X)), 'n_flag': int(f.sum()), 'note': 'too few flagged'}); continue
            dg = cluster_diff_t(X.bust.values, f.astype(float).values, X.game_key.values)
            dd = cluster_diff_t(X.bust.values, f.astype(float).values, X.game_date.values)
            ex = cluster_diff_t((X.bust - (1 - X.ask)).values, f.astype(float).values, X.game_key.values)
            assoc.append({'factor': name, 'n': int(len(X)), 'n_flag': int(f.sum()), 'bust_rate_flag': float(X.bust[f].mean()),
                          'bust_rate_unflag': float(X.bust[~f].mean()), 'ask_flag': float(X.ask[f].mean()), 'ask_unflag': float(X.ask[~f].mean()),
                          'bust_diff': dg['diff'], 't_game': dg['t'], 'p_game': dg['p'], 't_date': dd['t'],
                          'excess_bust_vs_ask_diff': ex['diff'], 'excess_t_game': ex['t'],
                          'roi_flag': float(X.roi[f].mean()), 'roi_unflag': float(X.roi[~f].mean())})
        res['pregame_factor_associations'] = assoc
        # blowout diagnostic: realized margin vs pregame spread
        if 'pg_margin' in Hc:
            X = Hc[Hc.pg_margin.notna()]
            res['diagnostic_blowout_margin'] = group_table(X.assign(mb=pd.cut(X.pg_margin, [-1, 5, 10, 17, 24, 100]).astype(str)), ['mb'])
        if 'pg_min' in Hc and 'min_mean10' in Hc:
            X = Hc[Hc.pg_min.notna() & Hc.min_mean10.notna() & (Hc.min_mean10 > 0)].copy()
            X['mr'] = X.pg_min / X.min_mean10
            res['diagnostic_minutes_ratio'] = group_table(X.assign(mrb=pd.cut(X.mr, [-0.01, 0.01, 0.7, 0.9, 1.1, 10]).astype(str)), ['mrb'])
    if mode == 'reuse':
        Hb['reuse_bucket'] = pd.cut(Hb.n_tickets, [0, 1, 2, 4, 8, 1000]).astype(str)
        res['by_reuse'] = group_table(Hb, ['reuse_bucket'])
        # share of bust occurrences from most reused legs
        bo = Hb[Hb.bust == 1].sort_values('n_tickets', ascending=False)
        tot = bo.n_tickets.sum()
        res['top10_reused_bust_legs_share_of_bust_occurrences'] = float(bo.n_tickets.head(10).sum() / tot) if tot else None
        res['top_reused_bust_legs'] = bo[['leg_key', 'sport', 'ask', 'n_tickets', 'game_date']].head(15).to_dict('records')
    return res


# ======================= TRACK 2: pregame bust-risk models & vetoes =======================
REAL_FEATS = ['ask', 'line', 'min_mean10', 'min_sd10', 'min_trend', 'min_min5', 'pct_low_min10', 'starter_rate10', 'rest_days',
              'cushion', 'prior_side_rate10', 'prior_zero_rate10', 'stat_sd10', 'abs_spread', 'total_line', 'n_prior', 'inj_flag']

def design(D, feats, cats=('side', 'mtype', 'sport')):
    X = pd.DataFrame(index=D.index)
    for f in feats:
        X[f] = pd.to_numeric(D[f], errors='coerce') if f in D else np.nan
    X['side_yes'] = (D.side == 'yes').astype(float)
    X['prot'] = D.prot.astype(float) if 'prot' in D else 0.0
    for c in cats:
        if c in D and D[c].nunique() > 1:
            dm = pd.get_dummies(D[c].astype(str), prefix=c).astype(float)
            X = pd.concat([X, dm], axis=1)
    X = X.loc[:, ~X.columns.duplicated()]
    return X

def make_model(kind, seed=0):
    from sklearn.pipeline import make_pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    if kind == 'logit':
        return make_pipeline(SimpleImputer(strategy='median', add_indicator=True), StandardScaler(), LogisticRegression(C=0.3, max_iter=2000))
    if kind == 'logit_l1':
        return make_pipeline(SimpleImputer(strategy='median', add_indicator=True), StandardScaler(), LogisticRegression(C=0.1, penalty='l1', solver='liblinear', max_iter=2000))
    if kind == 'hgb':
        return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=30, l2_regularization=1.0, random_state=seed)
    if kind == 'rf':
        return make_pipeline(SimpleImputer(strategy='median', add_indicator=True), RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=20, random_state=seed, n_jobs=2))
    raise ValueError(kind)

def walk_forward(D, feats, kind, min_train_dates=4, cats=('side', 'mtype', 'sport'), target='bust'):
    """Expanding walk-forward by date: train on dates < d, predict date d. Returns OOS predictions."""
    D = D.sort_values('game_date').copy()
    dates = sorted(D.game_date.unique())
    X = design(D, feats, cats)
    y = D[target].astype(int).values
    pred = pd.Series(np.nan, index=D.index)
    base = pd.Series(np.nan, index=D.index)
    for i, d in enumerate(dates):
        if i < min_train_dates: continue
        tr = (D.game_date < d).values; te = (D.game_date == d).values
        if tr.sum() < 80 or y[tr].sum() < 8 or len(set(y[tr])) < 2: continue
        mdl = make_model(kind)
        cols = [c for c in X.columns if X.loc[tr, c].notna().any()]
        mdl.fit(X.loc[tr, cols].values, y[tr])
        pred.loc[te] = mdl.predict_proba(X.loc[te, cols].values)[:, 1]
        base.loc[te] = y[tr].mean()
    D['p_bust'] = pred; D['p_base'] = base
    return D[D.p_bust.notna()].copy()

def auc(y, p):
    from sklearn.metrics import roc_auc_score
    try:
        return float(roc_auc_score(y, p)) if len(set(y)) > 1 else None
    except Exception:
        return None

def veto_eval(P, fracs=(0.05, 0.10, 0.15, 0.20), score='p_bust', label=''):
    """Within each OOS date, veto the top-fraction highest predicted bust risk (threshold from prior OOS dates'
    score distribution when available, else within-date rank). Evaluate kept vs all."""
    out = []
    P = P.sort_values('game_date').copy()
    dates = sorted(P.game_date.unique())
    for f in fracs:
        keep = pd.Series(True, index=P.index)
        for i, d in enumerate(dates):
            prior = P[P.game_date < d]
            cur = P[P.game_date == d]
            if len(prior) >= 50:
                thr = prior[score].quantile(1 - f)
            else:
                thr = cur[score].quantile(1 - f)
            keep.loc[cur.index] = cur[score] <= thr
        K = P[keep]; V = P[~keep]
        if len(K) < 10 or len(V) < 3: continue
        # per-leg improvement: ROI difference kept - all ; use diff of means with clusters via regression on keep flag
        d_roi_g = cluster_diff_t(P.roi.values, keep.astype(float).values, P.game_key.values)
        d_roi_d = cluster_diff_t(P.roi.values, keep.astype(float).values, P.game_date.values)
        d_b_g = cluster_diff_t(P.bust.values, keep.astype(float).values, P.game_key.values)
        d_b_d = cluster_diff_t(P.bust.values, keep.astype(float).values, P.game_date.values)
        brier_all = float(np.mean((P.hit - P.ask) ** 2)); 
        ll = lambda h, p: float(-np.mean(h * np.log(np.clip(p, 1e-4, 1 - 1e-4)) + (1 - h) * np.log(1 - np.clip(p, 1e-4, 1 - 1e-4))))
        out.append({'label': label, 'veto_frac': f, 'n_oos': int(len(P)), 'n_kept': int(len(K)), 'n_vetoed': int(len(V)),
                    'games_kept': int(K.game_key.nunique()), 'dates_kept': int(K.game_date.nunique()),
                    'roi_all': float(P.roi.mean()), 'roi_kept': float(K.roi.mean()), 'roi_vetoed': float(V.roi.mean()),
                    'bust_all': float(P.bust.mean()), 'bust_kept': float(K.bust.mean()), 'bust_vetoed': float(V.bust.mean()),
                    'ask_all': float(P.ask.mean()), 'ask_kept': float(K.ask.mean()), 'ask_vetoed': float(V.ask.mean()),
                    'hit_kept': float(K.hit.mean()),
                    'roi_kept_minus_all': d_roi_g['diff'], 'roi_t_game': d_roi_g['t'], 'roi_p_game': d_roi_g['p'], 'roi_t_date': d_roi_d['t'], 'roi_p_date': d_roi_d['p'],
                    'bust_kept_minus_all': d_b_g['diff'], 'bust_t_game': d_b_g['t'], 'bust_p_game': d_b_g['p'], 'bust_t_date': d_b_d['t'],
                    'brier_ask_all': brier_all, 'brier_ask_kept': float(np.mean((K.hit - K.ask) ** 2)),
                    'logloss_ask_all': ll(P.hit.values, P.ask.values), 'logloss_ask_kept': ll(K.hit.values, K.ask.values)})
    return out

def model_quality(P):
    from sklearn.metrics import brier_score_loss
    q = {'n_oos': int(len(P)), 'auc_model': auc(P.bust.values, P.p_bust.values), 'auc_ask': auc(P.bust.values, (1 - P.ask).values),
         'brier_model': float(np.mean((P.bust - P.p_bust) ** 2)), 'brier_ask': float(np.mean((P.bust - (1 - P.ask)) ** 2)),
         'dates': int(P.game_date.nunique()), 'games': int(P.game_key.nunique()), 'date_min': P.game_date.min(), 'date_max': P.game_date.max()}
    # does model add over ask? logistic of bust ~ ask + p_bust not needed; compare brier
    q['brier_model_minus_ask'] = q['brier_model'] - q['brier_ask']
    return q

def perm_importance(D, feats, kind, cats=('side', 'mtype', 'sport')):
    from sklearn.inspection import permutation_importance
    D = D.sort_values('game_date')
    dates = sorted(D.game_date.unique())
    cut = dates[int(len(dates) * 0.7)]
    tr = D[D.game_date < cut]; te = D[D.game_date >= cut]
    if len(tr) < 100 or len(te) < 40: return None
    X = design(D, feats, cats)
    cols = [c for c in X.columns if X.loc[tr.index, c].notna().any()]
    mdl = make_model(kind); mdl.fit(X.loc[tr.index, cols].values, tr.bust.values)
    pi = permutation_importance(mdl, X.loc[te.index, cols].values, te.bust.values, scoring='roc_auc', n_repeats=10, random_state=0)
    return sorted([{'feature': c, 'auc_drop': float(m), 'sd': float(s)} for c, m, s in zip(cols, pi.importances_mean, pi.importances_std)], key=lambda r: -r['auc_drop'])

RULES = {
    'R_min_sd_hi': lambda X: X.min_sd10 >= X.min_sd10.quantile(0.75),
    'R_min_mean_lo': lambda X: X.min_mean10 <= X.min_mean10.quantile(0.25),
    'R_low_min_games': lambda X: X.pct_low_min10 > 0.1,
    'R_min_trend_down': lambda X: X.min_trend <= -3,
    'R_bench': lambda X: X.starter_rate10 < 0.5,
    'R_blowout_spread8': lambda X: X.abs_spread >= 8,
    'R_blowout_spread10': lambda X: X.abs_spread >= 10,
    'R_thin_cushion': lambda X: X.cushion <= X.cushion.quantile(0.25),
    'R_prior_side_lt_0.8': lambda X: X.prior_side_rate10 < 0.8,
    'R_injury_flag': lambda X: X.inj_flag > 0,
    'R_b2b_or_short_rest': lambda X: X.rest_days <= 1,
    'R_long_rest': lambda X: X.rest_days >= 3,
    'R_ask_low_band': lambda X: X.ask < 0.85,
    'R_yes_side': lambda X: X.side == 'yes',
    'R_bench_and_yes': lambda X: (X.starter_rate10 < 0.5) & (X.side == 'yes'),
    'R_volatile_and_blowout': lambda X: (X.min_sd10 >= X.min_sd10.quantile(0.75)) & (X.abs_spread >= 8),
}

def rule_eval(P, rules=RULES):
    """Rule vetoes: thresholds that are quantile-based are computed on prior dates only (expanding)."""
    out = []
    P = P.sort_values('game_date').copy()
    dates = sorted(P.game_date.unique())
    for name, fn in rules.items():
        flag = pd.Series(False, index=P.index); valid = pd.Series(True, index=P.index)
        for d in dates:
            prior = P[P.game_date < d]; cur = P[P.game_date == d]
            ref = pd.concat([prior, cur]) if len(prior) >= 30 else cur
            try:
                # compute quantile on prior only by temporarily evaluating on ref then slicing
                f_ref = fn(ref)
                f_cur = f_ref.loc[cur.index]
            except Exception:
                f_cur = pd.Series(False, index=cur.index)
            flag.loc[cur.index] = f_cur.fillna(False).astype(bool).values
        if flag.sum() < 5 or (~flag).sum() < 10:
            out.append({'rule': name, 'n_flag': int(flag.sum()), 'note': 'too few flagged'}); continue
        keep = ~flag
        K = P[keep]; V = P[flag]
        d_roi_g = cluster_diff_t(P.roi.values, keep.astype(float).values, P.game_key.values)
        d_roi_d = cluster_diff_t(P.roi.values, keep.astype(float).values, P.game_date.values)
        d_b_g = cluster_diff_t(P.bust.values, flag.astype(float).values, P.game_key.values)
        d_b_d = cluster_diff_t(P.bust.values, flag.astype(float).values, P.game_date.values)
        out.append({'rule': name, 'n': int(len(P)), 'n_flag': int(flag.sum()), 'veto_share': float(flag.mean()),
                    'bust_flag': float(V.bust.mean()), 'bust_unflag': float(K.bust.mean()), 'ask_flag': float(V.ask.mean()), 'ask_unflag': float(K.ask.mean()),
                    'roi_all': float(P.roi.mean()), 'roi_kept': float(K.roi.mean()), 'roi_flag': float(V.roi.mean()),
                    'roi_kept_minus_all': d_roi_g['diff'], 'roi_t_game': d_roi_g['t'], 'roi_p_game': d_roi_g['p'], 'roi_t_date': d_roi_d['t'], 'roi_p_date': d_roi_d['p'],
                    'bust_flag_minus_unflag': d_b_g['diff'], 'bust_t_game': d_b_g['t'], 'bust_p_game': d_b_g['p'], 'bust_t_date': d_b_d['t'],
                    'games_kept': int(K.game_key.nunique()), 'dates_kept': int(K.game_date.nunique())})
    return out

def real_scope(D, scope):
    X = hp(distinct(D), 0.80, pregame=True)
    if scope == 'NBA': X = X[X.sport == 'NBA']
    elif scope == 'NHL': X = X[X.sport == 'NHL']
    elif scope == 'NFL': X = X[X.sport == 'NFL']
    elif scope == 'NCAAB': X = X[X.sport == 'NCAAB']
    elif scope == 'NBA_NHL': X = X[X.sport.isin(['NBA', 'NHL'])]
    elif scope == 'NBA_YES': X = X[(X.sport == 'NBA') & (X.side == 'yes')]
    elif scope == 'NBA_NO': X = X[(X.sport == 'NBA') & (X.side == 'no')]
    elif scope == 'POOLED': X = X[X.sport.isin(['NBA', 'NHL', 'NFL', 'NCAAB', 'NCAAF'])]
    return X.copy()

def track2(shard, T):
    cfg = {
        10: ('NBA', 'logit'), 11: ('NBA', 'hgb'), 12: ('NBA', 'rf'), 13: ('NBA', 'logit_l1'),
        14: ('NHL', 'logit'), 15: ('NHL', 'hgb'), 16: ('NFL', 'logit'), 17: ('NCAAB', 'logit'),
        18: ('NBA_NHL', 'hgb'), 19: ('POOLED', 'hgb'), 20: ('NBA_YES', 'hgb'), 21: ('NBA_NO', 'hgb'),
        22: ('NBA', 'rules'), 23: ('NHL', 'rules'), 24: ('POOLED', 'rules'),
    }[shard]
    scope, kind = cfg
    X = real_scope(T, scope)
    res = {'track': 2, 'scope': scope, 'model': kind, 'n_scope': int(len(X)), 'date_min': X.game_date.min() if len(X) else None, 'date_max': X.game_date.max() if len(X) else None,
           'feature_coverage': {c: float(X[c].notna().mean()) if c in X else 0.0 for c in REAL_FEATS}}
    if len(X) < 120:
        res['note'] = 'insufficient rows'; return res
    if kind == 'rules':
        res['rules'] = rule_eval(X)
        return res
    feats = [f for f in REAL_FEATS if f in X and X[f].notna().mean() > 0.05]
    res['features_used'] = feats
    P = walk_forward(X, feats, kind, min_train_dates=4)
    if len(P) < 50:
        res['note'] = 'insufficient OOS rows'; return res
    res['quality'] = model_quality(P)
    res['vetoes'] = veto_eval(P, label=f'{scope}|{kind}')
    # ask-only baseline veto: veto lowest asks
    P2 = P.copy(); P2['neg_ask'] = -P2.ask
    res['baseline_veto_lowest_ask'] = veto_eval(P2, score='neg_ask', label=f'{scope}|lowest_ask')
    try:
        res['perm_importance'] = perm_importance(X, feats, kind)
    except Exception as e:
        res['perm_importance_error'] = str(e)
    res['oos_by_band'] = group_table(P, ['band'])
    # decile table
    P = P.copy(); P['risk_decile'] = pd.qcut(P.p_bust.rank(method='first'), 5, labels=False)
    res['risk_quintiles'] = group_table(P, ['risk_decile'])
    P[['leg_key', 'sport', 'game_date', 'game_key', 'side', 'ask', 'hit', 'bust', 'roi', 'p_bust']].to_csv(OUT / f'oos_preds_shard{shard:03d}.csv', index=False)
    return res


# ======================= TRACK 3: correlated busts across tickets =======================
def ticket_tables(T, pregame_only=True, hp_only=False):
    X = T.copy()
    if pregame_only: X = X[X.pregame]
    if hp_only: X = X[X.ask >= 0.80]
    return X

def pair_stats(X, relation_fn, max_pairs_per_ticket=4000, seed=0):
    """Collect leg pairs within tickets by relation; dedupe identical leg pairs across tickets."""
    rng = np.random.default_rng(seed)
    seen = {}
    for combo, g in X.groupby('combo'):
        g = g.drop_duplicates('leg_key')
        n = len(g)
        if n < 2: continue
        recs = g[['leg_key', 'game_key', 'leg_team', 'player_key', 'mtype', 'sport', 'side', 'bust', 'ask', 'game_date', 'hit']].to_dict('records')
        idx = [(i, j) for i in range(n) for j in range(i + 1, n)]
        if len(idx) > max_pairs_per_ticket:
            idx = [idx[k] for k in rng.choice(len(idx), max_pairs_per_ticket, replace=False)]
        for i, j in idx:
            a, b = recs[i], recs[j]
            rel = relation_fn(a, b)
            key = tuple(sorted([a['leg_key'], b['leg_key']]))
            if (rel, key) in seen: continue
            seen[(rel, key)] = (a, b)
    rows = []
    for (rel, key), (a, b) in seen.items():
        rows.append({'relation': rel, 'bust_a': a['bust'], 'bust_b': b['bust'], 'ask_a': a['ask'], 'ask_b': b['ask'],
                     'game': a['game_key'] if a['game_key'] == b['game_key'] else a['game_key'] + '/' + b['game_key'],
                     'date': max(a['game_date'], b['game_date']), 'sport_a': a['sport'], 'sport_b': b['sport']})
    return pd.DataFrame(rows)

def relation_basic(a, b):
    if a['player_key'] and a['player_key'] == b['player_key']:
        return 'same_player'
    if a['game_key'] == b['game_key']:
        if a['leg_team'] and b['leg_team'] and a['leg_team'] == b['leg_team']:
            return 'same_game_same_team'
        if a['leg_team'] and b['leg_team']:
            return 'same_game_opp_team'
        return 'same_game_team_unknown'
    if a['sport'] == b['sport'] and a['game_date'] == b['game_date']:
        return 'same_sport_same_slate_diff_game'
    if a['sport'] != b['sport']:
        return 'cross_sport'
    return 'same_sport_diff_slate'

def relation_stat(a, b):
    base = relation_basic(a, b)
    if base.startswith('same_game') or base == 'same_player':
        same_stat = a['mtype'] == b['mtype']
        same_side = a['side'] == b['side']
        return base + ('|same_stat' if same_stat else '|diff_stat') + ('|same_side' if same_side else '|opp_side')
    return base

def corr_summary(P):
    out = []
    for rel, g in P.groupby('relation'):
        n = len(g)
        if n < 5: continue
        ba = g.bust_a.values.astype(float); bb = g.bust_b.values.astype(float)
        pa = ba.mean(); pb = bb.mean()
        # symmetric
        allb = np.concatenate([ba, bb]); pbar = allb.mean()
        both = ((ba == 1) & (bb == 1)).mean()
        phi = np.corrcoef(ba, bb)[0, 1] if ba.std() > 0 and bb.std() > 0 else np.nan
        # conditional lift
        cond_num = (ba.sum() + bb.sum())
        lift = (2 * ((ba == 1) & (bb == 1)).sum() / cond_num) / pbar if cond_num > 0 and pbar > 0 else np.nan
        # co-bust excess with clustering by game
        prod = ba * bb
        ex = cluster_mean_t(prod - pbar ** 2, g.game.values)
        # joint survival vs independence
        surv = ((ba == 0) & (bb == 0)).mean(); surv_ind = (1 - pa) * (1 - pb)
        out.append({'relation': rel, 'pairs': int(n), 'games': int(g.game.nunique()), 'dates': int(g.date.nunique()),
                    'p_bust': float(pbar), 'p_both_bust': float(both), 'p_both_bust_indep': float(pbar ** 2),
                    'phi': float(phi) if np.isfinite(phi) else None, 'cond_bust_lift': float(lift) if np.isfinite(lift) else None,
                    'pair_survival': float(surv), 'pair_survival_indep': float(surv_ind),
                    'survival_ratio': float(surv / surv_ind) if surv_ind > 0 else None,
                    'cobust_excess': ex['mean'], 'cobust_excess_t_game': ex['t'], 'cobust_excess_p_game': ex['p']})
    return out

def ticket_level(X):
    rows = []
    for combo, g in X.groupby('combo'):
        g = g.drop_duplicates('leg_key')
        priced = g[g.ask.notna()]
        n = len(g)
        if n < 2: continue
        gc = g.game_key.value_counts(); pc = g.player_key.dropna().value_counts(); tc = g.leg_team.dropna().value_counts()
        rows.append({'combo': combo, 'tag': g.tag.iloc[0], 'date': g.game_date.min(), 'n_legs': n, 'n_bust': int(g.bust.sum()),
                     'won': bool(g.bust.sum() == 0), 'indep_market': float(np.prod(priced.ask)) if len(priced) == n else np.nan,
                     'max_legs_game': int(gc.max()), 'max_legs_player': int(pc.max()) if len(pc) else 0, 'max_legs_team': int(tc.max()) if len(tc) else 0,
                     'n_games': int(g.game_key.nunique()), 'n_sports': int(g.sport.nunique()), 'sports': ','.join(sorted(set(g.sport))),
                     'share_priced': float(len(priced) / n), 'mean_ask': float(priced.ask.mean()) if len(priced) else np.nan,
                     'stake': g.stake.iloc[0], 'pnl': g.ticket_pnl.iloc[0], 'ticket_result': g.ticket_result.iloc[0]})
    return pd.DataFrame(rows)

def rfq_haircut_fn():
    try:
        m = pd.read_parquet(find('rfq_mult_rows.parquet'))
        m = m[m.slate_date.astype(str) <= MAXD]
        r = m.filled_allin_mult / m.posted_mult
        m = m[np.isfinite(r) & (r > 0)].copy(); m['ratio'] = r[np.isfinite(r) & (r > 0)]
        bands = [0, 50, 100, 250, 500, 1000, 1e12]
        med = {}
        for i in range(len(bands) - 1):
            s = m[(m.posted_mult > bands[i]) & (m.posted_mult <= bands[i + 1])].ratio
            med[i] = float(s.median()) if len(s) else float(m.ratio.median())
        def f(mult):
            for i in range(len(bands) - 1):
                if bands[i] < mult <= bands[i + 1]: return med[i]
            return float(m.ratio.median())
        return f, {'bands': bands, 'median_ratio_by_band': med, 'overall_median': float(m.ratio.median()), 'n': int(len(m))}
    except Exception as e:
        return (lambda mult: 0.60), {'error': str(e)}

def ticket_summary(K):
    K = K[K.indep_market.notna()]
    if len(K) == 0: return {'tickets': 0}
    ex = cluster_mean_t((K.won.astype(float) - K.indep_market).values, K.date.values)
    return {'tickets': int(len(K)), 'dates': int(K.date.nunique()), 'realized_win_rate': float(K.won.mean()),
            'indep_market_expected': float(K.indep_market.mean()),
            'ratio_realized_to_indep': float(K.won.mean() / K.indep_market.mean()) if K.indep_market.mean() > 0 else None,
            'mean_legs': float(K.n_legs.mean()), 'realized_minus_indep': ex['mean'], 't_date': ex['t'],
            'bust_count_mean': float(K.n_bust.mean()), 'share_multi_bust': float((K.n_bust >= 2).mean()),
            'share_lost_by_exactly_one': float((K.n_bust == 1).mean())}

def cap_sim(X, haircut):
    """Apply ticket-construction caps by dropping legs (in original leg order) that violate caps."""
    caps = []
    for mg in (1, 2, 3, 99):
        for mt in (1, 2, 99):
            for mp in (1, 99):
                caps.append({'max_per_game': mg, 'max_per_team': mt, 'max_per_player': mp})
    caps.append({'max_per_game': 2, 'max_per_team': 1, 'max_per_player': 1})
    caps.append({'drop_same_player_multi': True})
    caps.append({'drop_same_game_clusters_keep_highest_ask': True})
    out = []
    groups = {c: g.drop_duplicates('leg_key').sort_values('leg_idx') for c, g in X.groupby('combo')}
    for cap in caps:
        rows = []
        for combo, g in groups.items():
            keep = []
            cg = {}; ct = {}; cp = {}
            if cap.get('drop_same_game_clusters_keep_highest_ask'):
                gg = g.sort_values('ask', ascending=False).drop_duplicates('game_key').sort_values('leg_idx')
                kept = gg
            else:
                for _, r in g.iterrows():
                    if cap.get('drop_same_player_multi'):
                        if r.player_key and cp.get(r.player_key, 0) >= 1: continue
                    else:
                        if cg.get(r.game_key, 0) >= cap['max_per_game']: continue
                        if r.leg_team and ct.get(r.leg_team, 0) >= cap['max_per_team']: continue
                        if r.player_key and cp.get(r.player_key, 0) >= cap['max_per_player']: continue
                    keep.append(r)
                    cg[r.game_key] = cg.get(r.game_key, 0) + 1
                    if r.leg_team: ct[r.leg_team] = ct.get(r.leg_team, 0) + 1
                    if r.player_key: cp[r.player_key] = cp.get(r.player_key, 0) + 1
                kept = pd.DataFrame(keep)
            if len(kept) < 2: continue
            priced = kept[kept.ask.notna()]
            if len(priced) != len(kept): continue
            imp = float(np.prod(kept.ask)); mult = 1 / imp if imp > 0 else np.nan
            rows.append({'combo': combo, 'date': kept.game_date.min(), 'n_legs': len(kept), 'n_orig': len(g), 'won': bool(kept.bust.sum() == 0),
                         'indep_market': imp, 'mult': mult, 'haircut': haircut(mult) if np.isfinite(mult) else np.nan,
                         'n_bust': int(kept.bust.sum())})
        R = pd.DataFrame(rows)
        if len(R) == 0: continue
        ev_posted = float((R.won / R.indep_market).mean() - 1)
        ev_fill = float((R.won * R.haircut / R.indep_market).mean() - 1)
        s = ticket_summary(R)
        s.update({'cap': cap, 'legs_retained_share': float(R.n_legs.sum() / R.n_orig.sum()), 'mean_mult': float(R.mult.mean()),
                  'ev_at_posted_market_price': ev_posted, 'ev_after_rfq_haircut': ev_fill})
        out.append(s)
    return out

def slate_systemic(X):
    """Same-slate systemic busts: per sport-date bust rate dispersion vs binomial expectation."""
    D = distinct(X[X.ask >= 0.80])
    rows = []
    for (sp, d), g in D.groupby(['sport', 'game_date']):
        if len(g) < 10: continue
        rows.append({'sport': sp, 'date': d, 'n': int(len(g)), 'bust_rate': float(g.bust.mean()), 'exp_bust': float((1 - g.ask).mean()),
                     'games': int(g.game_key.nunique())})
    S = pd.DataFrame(rows)
    res = {'sport_dates': rows}
    if len(S):
        disp = []
        for sp, g in S.groupby('sport'):
            if len(g) < 3: continue
            obs = float(np.average((g.bust_rate - g.exp_bust) ** 2, weights=g.n))
            exp = float(np.average(g.exp_bust * (1 - g.exp_bust) / g.n, weights=g.n))
            disp.append({'sport': sp, 'sport_dates': int(len(g)), 'dispersion_ratio_obs_over_binom': obs / exp if exp > 0 else None,
                         'worst_dates': g.assign(excess=g.bust_rate - g.exp_bust).sort_values('excess', ascending=False)[['date', 'n', 'bust_rate', 'exp_bust']].head(3).to_dict('records')})
        res['dispersion'] = disp
    return res

def track3(shard, T):
    res = {'track': 3}
    haircut, hinfo = rfq_haircut_fn()
    res['rfq_haircut'] = hinfo
    if shard == 25:
        X = ticket_tables(T, True, False); res['scope'] = 'pregame tickets, all asks'
    elif shard == 26:
        X = ticket_tables(T, False, False); X = X[~X.pregame]; res['scope'] = 'in-game tickets only (diagnostic)'
    elif shard == 31:
        X = ticket_tables(T, True, False); X = X[X.game_date >= '2026-12-01']; res['scope'] = 'pregame tickets Dec 1-26'
    else:
        X = ticket_tables(T, True, True); res['scope'] = 'pregame tickets, legs ask>=0.80'
    res['ticket_leg_rows'] = int(len(X)); res['tickets'] = int(X.combo.nunique())
    if shard in (25, 26, 27, 31):
        P = pair_stats(X, relation_basic)
        res['pairwise_basic'] = corr_summary(P) if len(P) else []
        P2 = pair_stats(X, relation_stat)
        res['pairwise_stat_side'] = corr_summary(P2) if len(P2) else []
    if shard in (27, 28, 31):
        K = ticket_level(X)
        res['ticket_level_all'] = ticket_summary(K)
        if len(K):
            K['legs_bucket'] = pd.cut(K.n_legs, [1, 5, 10, 20, 35, 200]).astype(str)
            K['maxgame_bucket'] = pd.cut(K.max_legs_game, [0, 1, 2, 3, 5, 200]).astype(str)
            K['maxplayer_bucket'] = pd.cut(K.max_legs_player, [-1, 1, 2, 100]).astype(str)
            res['ticket_by_legs'] = {b: ticket_summary(g) for b, g in K.groupby('legs_bucket')}
            res['ticket_by_max_legs_game'] = {b: ticket_summary(g) for b, g in K.groupby('maxgame_bucket')}
            res['ticket_by_max_legs_player'] = {b: ticket_summary(g) for b, g in K.groupby('maxplayer_bucket')}
            res['ticket_by_sports'] = {b: ticket_summary(g) for b, g in K.groupby('n_sports')}
            # bust count distribution vs Poisson-binomial approx (independent, per-leg market bust prob)
            res['multi_bust_share'] = float((K.n_bust >= 2).mean())
            K.to_csv(OUT / f'tickets_shard{shard:03d}.csv', index=False)
    if shard in (28, 29, 31):
        res['cap_simulations'] = cap_sim(X, haircut)
    if shard in (30, 31):
        res['slate_systemic'] = slate_systemic(X)
    return res


# ======================= TRACK 4: Dec 26 / Dec 1-26 expanding-window stress test =======================
def expanding_scores(X, feats, kind, start_date, cats=('side', 'mtype', 'sport')):
    """For each date d >= start_date, fit on dates < d and score date d. Also compute prior-score quantile thresholds."""
    D = X.sort_values('game_date').copy()
    Xd = design(D, feats, cats)
    y = D.bust.astype(int).values
    D['p_bust'] = np.nan
    thr = {}
    for d in sorted(D.game_date.unique()):
        if d < start_date: continue
        tr = (D.game_date < d).values; te = (D.game_date == d).values
        if tr.sum() < 80 or y[tr].sum() < 8: continue
        mdl = make_model(kind)
        cols = [c for c in Xd.columns if Xd.loc[tr, c].notna().any()]
        mdl.fit(Xd.loc[tr, cols].values, y[tr])
        D.loc[te, 'p_bust'] = mdl.predict_proba(Xd.loc[te, cols].values)[:, 1]
        ptr = mdl.predict_proba(Xd.loc[tr, cols].values)[:, 1]
        thr[d] = {f: float(np.quantile(ptr, 1 - f)) for f in (0.05, 0.10, 0.15, 0.20)}
    return D, thr

def stress(T, shard):
    res = {'track': 4}
    scope = {32: 'POOLED', 33: 'NBA', 34: 'POOLED', 35: 'POOLED', 36: 'NHL', 37: 'POOLED'}[shard]
    kind = {32: 'hgb', 33: 'hgb', 34: 'logit', 35: 'hgb', 36: 'logit', 37: 'rf'}[shard]
    X = real_scope(T, scope)
    res.update({'scope': scope, 'model': kind, 'n_scope': int(len(X))})
    feats = [f for f in REAL_FEATS if f in X and X[f].notna().mean() > 0.05]
    start = '2026-12-08'
    D, thr = expanding_scores(X, feats, kind, start)
    E = D[D.p_bust.notna()].copy()
    res['oos_dates'] = sorted(E.game_date.unique().tolist())
    res['quality_expanding'] = model_quality(E) if len(E) > 20 else None
    def eval_slice(S, label):
        out = {'label': label, 'n': int(len(S)), 'bust_rate': float(S.bust.mean()) if len(S) else None,
               'mean_ask': float(S.ask.mean()) if len(S) else None, 'roi': float(S.roi.mean()) if len(S) else None}
        if len(S) == 0: return out
        out['auc'] = auc(S.bust.values, S.p_bust.values)
        for f in (0.05, 0.10, 0.15, 0.20):
            veto = pd.Series([p > thr.get(d, {}).get(f, np.inf) for p, d in zip(S.p_bust, S.game_date)], index=S.index)
            V = S[veto]; K = S[~veto]
            out[f'veto_{int(f*100)}'] = {'n_vetoed': int(len(V)), 'busts_vetoed': int(V.bust.sum()), 'busts_total': int(S.bust.sum()),
                                         'share_of_busts_caught': float(V.bust.sum() / S.bust.sum()) if S.bust.sum() else None,
                                         'veto_precision': float(V.bust.mean()) if len(V) else None,
                                         'roi_kept': float(K.roi.mean()) if len(K) else None, 'roi_all': float(S.roi.mean()),
                                         'bust_rate_kept': float(K.bust.mean()) if len(K) else None}
        # risk percentile of busts vs hits (within slice)
        if S.bust.sum() and (S.bust == 0).sum():
            rk = S.p_bust.rank(pct=True)
            out['mean_risk_pct_busts'] = float(rk[S.bust == 1].mean()); out['mean_risk_pct_hits'] = float(rk[S.bust == 0].mean())
        return out
    res['dec26_pregame'] = eval_slice(E[E.game_date == '2026-12-26'], 'Dec 26 pregame distinct high-prob legs')
    res['dec01_26_expanding'] = eval_slice(E, 'Dec 8-26 expanding OOS')
    # Dec 26 bust list with risk percentile
    S = E[E.game_date == '2026-12-26'].copy()
    if len(S):
        S['risk_pct'] = S.p_bust.rank(pct=True)
        cols = [c for c in ['leg_key', 'sport', 'side', 'mtype', 'ask', 'hit', 'p_bust', 'risk_pct', 'timing', 'min_sd10', 'min_mean10', 'abs_spread', 'cushion', 'starter_rate10'] if c in S]
        res['dec26_busts'] = S[S.bust == 1].sort_values('risk_pct', ascending=False)[cols].to_dict('records')
    # rules fitted? rules evaluated on Dec 26 with thresholds from prior dates
    rules_out = []
    for name, fn in RULES.items():
        try:
            prior = X[X.game_date < '2026-12-26']
            ref = pd.concat([prior, S]) if len(S) else prior
            f_ref = fn(ref)
            if len(S) == 0: break
            fl = f_ref.loc[S.index].fillna(False).astype(bool)
            rules_out.append({'rule': name, 'n_flag_dec26': int(fl.sum()), 'busts_flagged': int(S.bust[fl].sum()), 'busts_total': int(S.bust.sum()),
                              'share_busts_caught': float(S.bust[fl].sum() / S.bust.sum()) if S.bust.sum() else None})
        except Exception as e:
            rules_out.append({'rule': name, 'error': str(e)})
    res['dec26_rule_checklist'] = rules_out
    # ticket-level: Dec 26 tickets, would correlation caps have saved any?
    if shard in (34, 35, 37):
        haircut, hinfo = rfq_haircut_fn()
        for lbl, sel in (('dec26', T.game_date == '2026-12-26'), ('dec01_26', T.game_date >= '2026-12-01')):
            Xt = T[sel & T.pregame & (T.ask >= 0.80)]
            K = ticket_level(Xt)
            r = {'ticket_summary': ticket_summary(K)}
            # bust concentration: legs that busted and their ticket counts
            b = Xt[Xt.bust == 1].groupby('leg_key').agg(n=('combo', 'nunique'), sport=('sport', 'first'), ask=('ask', 'first')).sort_values('n', ascending=False)
            r['distinct_bust_legs'] = int(len(b)); r['bust_occurrences'] = int(b.n.sum())
            r['top_bust_legs'] = b.head(10).reset_index().to_dict('records')
            # tickets lost by exactly one leg / multi
            if len(K):
                r['lost_by_one'] = int((K.n_bust == 1).sum()); r['lost_by_multi'] = int((K.n_bust >= 2).sum()); r['won'] = int(K.won.sum())
            # cap sims
            r['caps'] = [{k: c[k] for k in c if k in ('cap', 'tickets', 'realized_win_rate', 'indep_market_expected', 'ratio_realized_to_indep', 'legs_retained_share', 'ev_after_rfq_haircut')} for c in cap_sim(Xt, haircut)]
            # model veto applied at ticket level: drop legs vetoed at 10%/20% using expanding scores
            for f in (0.10, 0.20):
                veto_keys = set(E[[p > thr.get(d, {}).get(f, np.inf) for p, d in zip(E.p_bust, E.game_date)]].leg_key)
                rows = []
                for combo, g in Xt.groupby('combo'):
                    g = g.drop_duplicates('leg_key')
                    k = g[~g.leg_key.isin(veto_keys)]
                    if len(k) < 2 or k.ask.isna().any(): continue
                    rows.append({'won_before': bool(g.bust.sum() == 0), 'won_after': bool(k.bust.sum() == 0), 'legs_before': len(g), 'legs_after': len(k),
                                 'imp_after': float(np.prod(k.ask)), 'imp_before': float(np.prod(g.ask))})
                R = pd.DataFrame(rows)
                if len(R):
                    r[f'model_veto_{int(f*100)}_ticket'] = {'tickets': int(len(R)), 'win_before': float(R.won_before.mean()), 'win_after': float(R.won_after.mean()),
                        'legs_retained': float(R.legs_after.sum() / R.legs_before.sum()),
                        'indep_before': float(R.imp_before.mean()), 'indep_after': float(R.imp_after.mean()),
                        'tickets_saved': int(((~R.won_before) & R.won_after).sum())}
            res[f'ticket_stress_{lbl}'] = r
    # counterfactual root causes from postmortem (Dec 26) for comparison
    try:
        cf = [json.loads(l) for l in open(find('counterfactuals_2026-12-26.jsonl'))]
        rc = pd.Series([c.get('root_cause') for c in cf if c.get('platform') == 'kalshi']).value_counts().to_dict()
        res['postmortem_dec26_root_causes'] = rc
    except Exception as e:
        res['postmortem_error'] = str(e)
    return res

# ======================= TRACK 2b: historical pregame bust models (proxy prices) & transfer =======================
HIST_FEATS = ['ask', 'line', 'alt_dist', 'f_mean', 'f_sd', 'f_z', 'f_min_mean', 'f_min_sd', 'f_pct_min24', 'f_pct_min20', 'f_prior_over', 'f_rest_days',
              'f_b2b', 'f_three_in_four', 'f_travel', 'f_tz', 'f_opp_b2b', 'f_pace', 'f_dvp', 'f_blowout', 'f_blowout_rate', 'f_n_prior', 'f_prior_miss',
              'f_line_vs_modal', 'f_ewm5_usage', 'f_spread', 'f_total', 'f_abs_spread', 'f_toi', 'f_toi_trend', 'f_p_model', 'f_p_market']

def track_hist(shard):
    res = {'track': '2b_historical'}
    H = pd.read_parquet(find('hist_highprob_legs.parquet'))
    H['date'] = H.date.astype(str).str[:10]
    assert H.date.max() <= MAXD
    cfg = {38: ('NBA', 'hgb', None), 39: ('NBA', 'logit', None), 40: ('NFL', 'hgb', None), 41: ('NHL', 'logit', None)}
    if shard in cfg:
        sport, kind, _ = cfg[shard]
        X = H[(H.sport == sport) & (H.ask >= 0.80)].copy()
        X['game_date'] = X.date; X['game_key'] = X.gid.astype(str); X['bust'] = 1 - X.hit.astype(int); X['hit'] = X.hit.astype(int)
        X['roi'] = roi_vec(X.hit.values, X.ask.values)
        X['prot'] = False
        res.update({'sport': sport, 'model': kind, 'n': int(len(X)), 'price_source': X.price_source.value_counts().to_dict(),
                    'note': 'historical prices are sportsbook/translated proxy prices, not Kalshi asks'})
        if len(X) > 300000:
            X = X.sample(300000, random_state=0)
        feats = [f for f in HIST_FEATS if f in X and X[f].notna().mean() > 0.05]
        res['features_used'] = feats
        # walk-forward by month blocks to limit fits
        X = X.sort_values('game_date')
        X['month'] = X.game_date.str[:7]
        months = sorted(X.month.unique())
        Xd = design(X, feats, cats=('side', 'market'))
        preds = pd.Series(np.nan, index=X.index)
        for i, m in enumerate(months):
            if i < 2: continue
            tr = (X.month < m).values; te = (X.month == m).values
            mdl = make_model(kind)
            cols = [c for c in Xd.columns if Xd.loc[tr, c].notna().any()]
            mdl.fit(Xd.loc[tr, cols].values, X.bust.values[tr])
            preds.loc[te] = mdl.predict_proba(Xd.loc[te, cols].values)[:, 1]
        X['p_bust'] = preds
        P = X[X.p_bust.notna()].copy()
        res['quality'] = model_quality(P)
        # veto by within-month rank
        out = []
        for f in (0.05, 0.10, 0.20):
            thr = P.groupby('month').p_bust.transform(lambda s: s.quantile(1 - f))
            keep = P.p_bust <= thr
            dg = cluster_diff_t(P.roi.values, keep.astype(float).values, P.game_key.values)
            dd = cluster_diff_t(P.roi.values, keep.astype(float).values, P.game_date.values)
            bg = cluster_diff_t(P.bust.values, keep.astype(float).values, P.game_key.values)
            out.append({'veto_frac': f, 'n_oos': int(len(P)), 'roi_all': float(P.roi.mean()), 'roi_kept': float(P.roi[keep].mean()),
                        'roi_vetoed': float(P.roi[~keep].mean()), 'bust_all': float(P.bust.mean()), 'bust_kept': float(P.bust[keep].mean()),
                        'bust_vetoed': float(P.bust[~keep].mean()), 'roi_kept_minus_all': dg['diff'], 'roi_t_game': dg['t'], 'roi_p_game': dg['p'],
                        'roi_t_date': dd['t'], 'bust_kept_minus_all': bg['diff'], 'bust_t_game': bg['t']})
        res['vetoes'] = out
        try:
            res['perm_importance'] = perm_importance(X, feats, kind, cats=('side', 'market'))
        except Exception as e:
            res['perm_importance_error'] = str(e)
        return res
    # shard 42: transfer check on forward Kalshi legs (real Kalshi asks, NBA/NHL/NCAAB shadow, <= Dec 16)
    F = pd.read_parquet(find('forward_kalshi_legs.parquet'))
    F['date'] = F.date.astype(str).str[:10]
    assert F.date.max() <= MAXD
    F = F[(F.ask >= 0.80) & F.hit.notna()].copy()
    F['game_date'] = F.date; F['game_key'] = F.gid.astype(str); F['hit'] = F.hit.astype(int); F['bust'] = 1 - F.hit
    F['roi'] = roi_vec(F.hit.values, F.ask.values); F['prot'] = False
    res['forward_by_sport'] = group_table(F, ['sport'])
    res['forward_by_sport_band'] = group_table(F, ['sport', 'band']) if 'band' in F else None
    F['band'] = F.ask.map(band)
    res['forward_by_sport_band'] = group_table(F, ['sport', 'band'])
    # simple ask-band x model disagreement: f_p_model vs ask
    if 'f_p_model' in F:
        F['model_minus_ask'] = F.f_p_model - F.ask
        F['disagree_bucket'] = pd.cut(F.model_minus_ask, [-1, -0.05, -0.02, 0.02, 0.05, 1]).astype(str)
        res['forward_by_model_minus_ask'] = group_table(F, ['sport', 'disagree_bucket'])
        out = []
        for sp, g in F.groupby('sport'):
            if len(g) < 100: continue
            flag = g.model_minus_ask <= -0.03
            if flag.sum() < 5: continue
            keep = ~flag
            dg = cluster_diff_t(g.roi.values, keep.astype(float).values, g.game_key.values)
            dd = cluster_diff_t(g.roi.values, keep.astype(float).values, g.game_date.values)
            out.append({'sport': sp, 'rule': 'veto f_p_model <= ask - 0.03', 'n': int(len(g)), 'n_flag': int(flag.sum()),
                        'roi_all': float(g.roi.mean()), 'roi_kept': float(g.roi[keep].mean()), 'roi_flag': float(g.roi[flag].mean()),
                        'bust_flag': float(g.bust[flag].mean()), 'bust_unflag': float(g.bust[keep].mean()),
                        'roi_kept_minus_all': dg['diff'], 'roi_t_game': dg['t'], 'roi_p_game': dg['p'], 'roi_t_date': dd['t'], 'roi_p_date': dd['p']})
        res['forward_model_disagreement_veto'] = out
    return res

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--shard', type=int, required=True)
    a = ap.parse_args()
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    res = {'shard': a.shard}
    try:
        if a.shard >= 38:
            res.update(track_hist(a.shard))
        else:
            T = prep(features=True)
            res['data'] = {'ticket_leg_rows': int(len(T)), 'max_date': T.game_date.max(), 'min_date': T.game_date.min(),
                           'timing': T.timing.value_counts().to_dict(),
                           'nba_pid_coverage': float(T.loc[(T.sport == 'NBA') & T.is_prop, 'pid'].notna().mean()),
                           'nhl_pid_coverage': float(T.loc[(T.sport == 'NHL') & T.is_prop, 'pid'].notna().mean()),
                           'spread_coverage_nba': float(T.loc[T.sport == 'NBA', 'abs_spread'].notna().mean()),
                           'spread_coverage_nhl': float(T.loc[T.sport == 'NHL', 'abs_spread'].notna().mean())}
            if a.shard <= 9: res.update(track1(a.shard, T))
            elif a.shard <= 24: res.update(track2(a.shard, T))
            elif a.shard <= 31: res.update(track3(a.shard, T))
            else: res.update(stress(T, a.shard))
        res['status'] = 'ok'
    except Exception as e:
        res['status'] = 'error'; res['error'] = repr(e); res['traceback'] = traceback.format_exc()
    res['seconds'] = time.time() - t0
    with open(OUT / 'result.json', 'w') as f:
        json.dump(res, f, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    print(json.dumps({'shard': a.shard, 'status': res['status'], 'seconds': res['seconds'], 'error': res.get('error')}))

if __name__ == '__main__':
    main()
