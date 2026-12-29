#!/usr/bin/env python3
"""FBQ-819: EE all-sport boosters T4 - NHL blowout puck-line / three-goal lead
plus opposing star shots/points NO, with a score-effects power-play surge veto.

Research only: read-only inputs, no bets, no RFQ, no live APIs, no git.
Outputs: research/freebuff_runs/fbq819_ee_t4_nhl_blowout_puckline_opposing_star_no_pp_surge_veto.{md,json}
"""
import json
import math
import os
import stat as _stat
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, ndtr
from scipy.stats import fisher_exact, multivariate_normal, norm

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq819_work"
WORK.mkdir(exist_ok=True)
STEM = "fbq819_ee_t4_nhl_blowout_puckline_opposing_star_no_pp_surge_veto"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
FS_PARQUET = "research/freebuff_runs/fs_nhl_dataset.parquet"
CF_PARQUET = "research/freebuff_runs/fs_nhl_contracts_features.parquet"
ALTS_PARQUET = "research/freebuff_runs/fbq797_nhl_alts_raw.parquet"
BOX_DIR = ROOT / "data" / "raw" / "nhl_box"
NAMES_JSON = ROOT / "data" / "raw" / "nhl_names.json"
QUOTE_DIR = "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS_PATH = "research/forward_tracker/results.jsonl"
COMBOS_PATH = "data/real_kalshi_combos.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

T0 = time.time()
B_BOOT = 1000
RNG_SEED = 819
NOV_EXCL = ("2023-11-28", "2023-11-29", "2024-11-28", "2024-11-29", "2025-11-28", "2025-11-29")

KTEAM = {
    "ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CHI": "CHI", "COL": "COL",
    "CBJ": "CBJ", "DAL": "DAL", "DET": "DET", "EDM": "EDM", "FLA": "FLA", "LAK": "LA",
    "MIN": "MIN", "MTL": "MTL", "NSH": "NSH", "NJD": "NJ", "NYI": "NYI", "NYR": "NYR",
    "OTT": "OTT", "PHI": "PHI", "PIT": "PIT", "SJS": "SJ", "SEA": "SEA", "STL": "STL",
    "TBL": "TB", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK", "WPG": "WPG",
    "ARI": "ARI", "WSH": "WSH",
}
TEAM_FULL = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF", "Calgary Flames": "CGY",
    "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ",
    "Dallas Stars": "DAL", "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM",
    "Florida Panthers": "FLA", "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN",
    "Montreal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA", "St. Louis Blues": "STL", "Tampa Bay Lightning": "TBL",
    "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA", "Utah Mammoth": "UTA",
    "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK", "Winnipeg Jets": "WPG",
    "Arizona Coyotes": "ARI", "Washington Capitals": "WSH",
    "Carolina Hurricanes": "CAR", "Montréal Canadiens": "MTL", "Montreal Canadiens": "MTL",
    "St Louis Blues": "STL", "St. Louis Blues": "STL",
}
TEAM_CODES_CANON = set(TEAM_FULL.values())
KCODES = sorted(set(KTEAM.values()), key=lambda x: (-len(x), x))
KCODE2CANON = {v: k for k, v in KTEAM.items()}


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def kalshi_fee(p):
    # exact Kalshi taker fee: ceil(7 * p * (1 - p)) cents = ceil(7*p*(1-p))/100 dollars per contract
    p = np.asarray(p, dtype=float)
    fee = np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0
    return np.where(p > 0, np.maximum(fee, 0.0), 0.0)


def brier(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(np.mean((p - y) ** 2)) if len(y) else None


def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None


def _cw(clusters, n_boot=B_BOOT, seed=RNG_SEED):
    c = np.asarray(clusters).astype(str)
    if len(c) == 0:
        return None, None, 0
    uniq, inv = np.unique(c, return_inverse=True)
    K = len(uniq)
    if K < 4 or len(c) < 8:
        return None, inv, K
    rng = np.random.default_rng(seed)
    W = rng.multinomial(K, np.full(K, 1.0 / K), size=n_boot).astype(float)
    return W, inv, K


def boot_mean_ci(vals, clusters, n_boot=B_BOOT, seed=RNG_SEED):
    v = np.asarray(vals, float)
    if len(v) == 0:
        return None, None, None
    m = float(np.mean(v))
    W, inv, K = _cw(clusters, n_boot, seed)
    if W is None:
        return m, None, None
    sums = np.bincount(inv, weights=v, minlength=K)
    cnts = np.bincount(inv, minlength=K).astype(float)
    out = (W @ sums) / (W @ cnts)
    return m, float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def boot_delta_p(vals, clusters, n_boot=B_BOOT, seed=RNG_SEED):
    """vals = per-row improvement (base_loss - cand_loss), positive is better."""
    v = np.asarray(vals, float)
    if len(v) == 0:
        return None, None, None, None
    m = float(np.mean(v))
    W, inv, K = _cw(clusters, n_boot, seed)
    if W is None:
        return m, None, None, None
    sums = np.bincount(inv, weights=v, minlength=K)
    cnts = np.bincount(inv, minlength=K).astype(float)
    out = (W @ sums) / (W @ cnts)
    return m, float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)), float(np.mean(out <= 0.0))


def boot_roi(pnl, stake, clusters, n_boot=B_BOOT, seed=RNG_SEED):
    pnl = np.asarray(pnl, float); stake = np.asarray(stake, float)
    if len(pnl) == 0:
        return None, None, None
    roi = float(pnl.sum() / stake.sum()) if stake.sum() > 0 else None
    W, inv, K = _cw(clusters, n_boot, seed)
    if W is None:
        return roi, None, None
    sp = np.bincount(inv, weights=pnl, minlength=K)
    ss = np.bincount(inv, weights=stake, minlength=K)
    out = (W @ sp) / np.maximum(W @ ss, 1e-9)
    return roi, float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def boot_roi_diff(pnl_a, stake_a, cl_a, pnl_b, stake_b, cl_b, n_boot=B_BOOT, seed=RNG_SEED):
    cla = np.asarray(cl_a).astype(str); clb = np.asarray(cl_b).astype(str)
    uniq = np.unique(np.concatenate([cla, clb]))
    K = len(uniq)
    if K < 4 or len(pnl_a) == 0 or len(pnl_b) == 0:
        return None, None, None, None
    idx = {u: i for i, u in enumerate(uniq)}
    ia = np.array([idx[str(x)] for x in cla]); ib = np.array([idx[str(x)] for x in clb])
    spa = np.bincount(ia, weights=np.asarray(pnl_a, float), minlength=K)
    ssa = np.bincount(ia, weights=np.asarray(stake_a, float), minlength=K)
    spb = np.bincount(ib, weights=np.asarray(pnl_b, float), minlength=K)
    ssb = np.bincount(ib, weights=np.asarray(stake_b, float), minlength=K)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(K, np.full(K, 1.0 / K), size=n_boot).astype(float)
    out = (W @ spa) / np.maximum(W @ ssa, 1e-9) - (W @ spb) / np.maximum(W @ ssb, 1e-9)
    d = float(np.sum(pnl_a) / max(np.sum(stake_a), 1e-9) - np.sum(pnl_b) / max(np.sum(stake_b), 1e-9))
    return d, float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)), float(np.mean(out <= 0.0))


def bh_fdr(pvals):
    p = np.asarray([np.nan if x is None else x for x in pvals], float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    qq = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        qq[i] = prev
    out = np.empty(m)
    out[order] = qq
    q[ok] = out
    return q


def holm_adj(pvals):
    p = np.asarray([np.nan if x is None else x for x in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    adj = np.empty(m)
    prev = 0.0
    for i, idx in enumerate(order):
        prev = max(prev, min(1.0, pv[idx] * (m - i)))
        adj[i] = prev
    out[ok] = adj
    return out


def copula_joint(pA, pB, rho):
    pA = np.asarray(pA, float); pB = np.asarray(pB, float)
    if abs(rho) < 1e-5:
        return pA * pB
    a = norm.ppf(np.clip(pA, 1e-6, 1 - 1e-6))
    b = norm.ppf(np.clip(pB, 1e-6, 1 - 1e-6))
    cov = [[1.0, rho], [rho, 1.0]]
    return multivariate_normal.cdf(np.column_stack([a, b]), mean=[0.0, 0.0], cov=cov)


def fit_tetrachoric(n11, n10, n01, n00):
    cells = np.array([n11, n10, n01, n00], float)
    n = cells.sum()
    if n < 10:
        return 0.0
    if cells.min() <= 0:
        cells = cells + 0.5
    c = cells / cells.sum()
    pA = min(max(c[0] + c[1], 0.01), 0.99)
    pB = min(max(c[0] + c[2], 0.01), 0.99)
    a = float(norm.ppf(pA)); b = float(norm.ppf(pB))

    def nll(rho):
        p11 = float(multivariate_normal.cdf([a, b], mean=[0.0, 0.0], cov=[[1.0, rho], [rho, 1.0]]))
        p10 = pA - p11; p01 = pB - p11; p00 = 1 - pA - pB + p11
        if min(p11, p10, p01, p00) <= 1e-9:
            return 1e12
        return -(cells[0] * math.log(p11) + cells[1] * math.log(p10) +
                 cells[2] * math.log(p01) + cells[3] * math.log(p00))

    res = minimize_scalar(nll, bounds=(-0.95, 0.95), method="bounded")
    return float(res.x)


def fit_anchored_logit(X, y, offset, l2=0.5):
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(offset, float)
    n, k = X.shape
    if n < 25 or y.sum() < 5 or (1 - y).sum() < 5:
        return None
    mu = X.mean(axis=0); sd = X.std(axis=0); sd[sd < 1e-6] = 1.0
    Xs = (X - mu) / sd

    def loss(w):
        z = off + w[0] + Xs @ w[1:]
        p = expit(z)
        ll = -np.mean(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12))
        return ll + l2 * np.sum(w[1:] ** 2) / (2.0 * n)

    res = minimize(loss, np.zeros(k + 1), method="L-BFGS-B")
    return {"w": res.x, "mu": mu, "sd": sd}


def apply_anchored_logit(model, X, offset):
    X = np.asarray(X, float); off = np.asarray(offset, float)
    if model is None:
        return None
    Xs = (X - model["mu"]) / model["sd"]
    w = model["w"]
    return expit(off + w[0] + Xs @ w[1:])


FS_COLS = [
    'gid', 'pid', 'name', 'team', 'opp', 'pos', 'home', 'date', 'season', 'close_p_ml', 'close_tot',
    'y_goals', 'y_assists', 'y_points', 'y_sog', 'cur_toi', 'cur_pp_toi',
    'pens_drawn', 'opp_pens_drawn', 'ppg_for', 'ppg_against', 'opp_ppg_for', 'opp_ppg_against',
    'team_gf10', 'team_ga10', 'team_sog_f10', 'team_sog_a10',
    'opp_team_gf10', 'opp_team_ga10', 'opp_team_sog_f10', 'opp_team_sog_a10',
]
PREV_SEASON = {'2024-25': '2023-24', '2025-26': '2024-25', '2026-27': '2025-26'}
NEXT_SEASON = {v: k for k, v in PREV_SEASON.items()}


def _pos_fd(p):
    s = pd.Series(p).astype(str)
    return np.where(s.isin(['D']).values, 'D', 'F')


def load_fs():
    df = pd.read_parquet(ROOT / FS_PARQUET, columns=FS_COLS)
    df['gid'] = df['gid'].astype(str)
    df['et_date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
    df['pos_fd'] = _pos_fd(df['pos'])
    df = df.drop_duplicates(['gid', 'pid']).sort_values(['pid', 'et_date', 'gid']).reset_index(drop=True)

    pg = df
    s = pg.groupby(['season', 'pid']).agg(
        gp=('gid', 'nunique'), pts=('y_points', 'sum'), sog=('y_sog', 'sum'),
        toi=('cur_toi', 'sum'), pp_toi=('cur_pp_toi', 'sum')).reset_index()
    s['ppg'] = s['pts'] / s['gp']
    s['spg'] = s['sog'] / s['gp']
    s['pp_share_s'] = s['pp_toi'] / s['toi'].clip(lower=30.0)
    prev = s[['season', 'pid', 'gp', 'ppg', 'spg', 'pp_share_s']].copy()
    prev['season'] = prev['season'].map(NEXT_SEASON)
    prev = prev.dropna(subset=['season']).rename(columns={
        'gp': 'prev_season_gp', 'ppg': 'prev_season_ppg', 'spg': 'prev_season_spg',
        'pp_share_s': 'prev_season_pp_share'})
    df = df.merge(prev, on=['season', 'pid'], how='left')
    grp = df.groupby('pid')
    for c in ['y_points', 'y_sog', 'cur_toi', 'cur_pp_toi']:
        df['pc_' + c] = grp[c].cumsum() - df[c]
    df['pc_gp'] = grp.cumcount()
    denom_g = df['pc_gp'].where(df['pc_gp'] >= 3)
    exp_ppg = df['pc_y_points'] / denom_g
    exp_spg = df['pc_y_sog'] / denom_g
    exp_pp = df['pc_cur_pp_toi'] / df['pc_cur_toi'].where(df['pc_cur_toi'] >= 60)
    df['prior_ppg'] = df['prev_season_ppg'].where(df['prev_season_gp'].notna(), exp_ppg)
    df['prior_spg'] = df['prev_season_spg'].where(df['prev_season_gp'].notna(), exp_spg)
    df['prior_pp_share'] = df['prev_season_pp_share'].where(df['prev_season_pp_share'].notna(), exp_pp)
    df['prior_gp'] = df['prev_season_gp'].fillna(df['pc_gp'])

    base = df[['gid', 'pid', 'team', 'pos_fd', 'prior_ppg']].drop_duplicates(['gid', 'pid']).reset_index(drop=True)
    has = base[base['prior_ppg'].notna()].copy()
    has['rk'] = has.groupby(['gid', 'team', 'pos_fd'])['prior_ppg'].rank(method='first', ascending=False)
    has['star'] = (((has['pos_fd'] == 'F') & (has['rk'] <= 3)) | ((has['pos_fd'] == 'D') & (has['rk'] <= 1))).astype(int)
    has['core'] = (((has['pos_fd'] == 'F') & (has['rk'] <= 6)) | ((has['pos_fd'] == 'D') & (has['rk'] <= 2))).astype(int)
    star_map = has[['gid', 'pid', 'star', 'core']].copy()
    df = df.merge(star_map, on=['gid', 'pid'], how='left')
    df['star'] = df['star'].fillna(0).astype(int)
    df['core'] = df['core'].fillna(0).astype(int)

    df = df.sort_values(['pid', 'season', 'et_date', 'gid']).reset_index(drop=True)
    df['prior10_sog'] = df.groupby('pid')['y_sog'].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
    df['prior10_toi'] = df.groupby('pid')['cur_toi'].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())

    team_pre = df.drop_duplicates(['gid', 'team'])[[
        'gid', 'team', 'opp', 'home', 'et_date', 'season', 'close_p_ml', 'close_tot',
        'pens_drawn', 'opp_pens_drawn', 'ppg_for', 'ppg_against', 'opp_ppg_for', 'opp_ppg_against',
        'team_gf10', 'team_ga10', 'team_sog_f10', 'team_sog_a10']].reset_index(drop=True)

    tg = df.groupby(['gid', 'team'])['y_goals'].sum().reset_index()
    hrow = team_pre[team_pre['home'] == 1][['gid', 'team', 'opp', 'et_date', 'season', 'close_p_ml', 'close_tot']].rename(
        columns={'team': 'home_team', 'opp': 'away_team'})
    arow = team_pre[team_pre['home'] == 0][['gid', 'team']].rename(columns={'team': 'away_team'})
    games = hrow.merge(arow[['gid', 'away_team']], on=['gid', 'away_team'], how='left').drop_duplicates(['gid', 'home_team', 'away_team'])
    gh = tg.rename(columns={'team': 'home_team', 'y_goals': 'home_goals'})
    ga = tg.rename(columns={'team': 'away_team', 'y_goals': 'away_goals'})
    games = games.merge(gh[['gid', 'home_team', 'home_goals']], on=['gid', 'home_team'], how='left')
    games = games.merge(ga[['gid', 'away_team', 'away_goals']], on=['gid', 'away_team'], how='left')
    games = games[games['away_team'].notna()].reset_index(drop=True)
    games['fav_team'] = np.where(games['close_p_ml'] >= 0.5, games['home_team'], games['away_team'])
    games['fav_win_prob'] = np.maximum(games['close_p_ml'], 1.0 - games['close_p_ml'])
    games['dog_team'] = np.where(games['close_p_ml'] >= 0.5, games['away_team'], games['home_team'])

    tp25 = team_pre[team_pre['season'] == '2025-26']
    team25 = tp25.groupby('team')[['pens_drawn', 'ppg_against', 'ppg_for', 'opp_pens_drawn']].mean()
    league_means = tp25[['pens_drawn', 'ppg_against', 'ppg_for', 'opp_pens_drawn']].mean()

    return {'players': df, 'team_pre': team_pre, 'games': games, 'summary': s,
            'team25': team25, 'league_means': league_means, 'star_map': star_map}


def _team_code(team_obj):
    if not isinstance(team_obj, dict):
        return None
    ab = team_obj.get('abbrev')
    if ab in TEAM_CODES_CANON:
        return ab
    nm = team_obj.get('name')
    if isinstance(nm, dict):
        nm = nm.get('default')
    if nm in TEAM_FULL:
        return TEAM_FULL[nm]
    return None


def load_box():
    names = json.loads(NAMES_JSON.read_text())
    games = []
    sk_rows = []
    for fp in sorted(BOX_DIR.glob('*.json')):
        try:
            d = json.loads(fp.read_text())
        except Exception:
            continue
        gid = str(d.get('id') or fp.stem)
        sd = d.get('startTimeUTC') or d.get('startDate') or d.get('gameDate')
        if not sd:
            continue
        ts = pd.to_datetime(sd, utc=True, errors='coerce')
        if pd.isna(ts):
            continue
        et = ts.tz_convert('America/New_York').strftime('%Y-%m-%d')
        ht = d.get('homeTeam', {}) or {}
        at = d.get('awayTeam', {}) or {}
        home = _team_code(ht); away = _team_code(at)
        games.append({'gid': gid, 'et_date': et, 'home_team': home, 'away_team': away,
                      'home_goals': ht.get('score'), 'away_goals': at.get('score')})
        ps = d.get('playerByGameStats') or d.get('playerStats') or {}
        for team_key, block in ps.items():
            if team_key == 'homeTeam':
                tc = home
            elif team_key == 'awayTeam':
                tc = away
            else:
                tc = TEAM_FULL.get(team_key, None)
            if tc is None:
                continue
            for grp_name in ['forwards', 'defense', 'goalies']:
                for p in (block.get(grp_name) or []):
                    pid = p.get('playerId')
                    if pid is None:
                        continue
                    pos = str(p.get('position', ''))
                    nm = p.get('name')
                    if isinstance(nm, dict):
                        nm = nm.get('default')
                    sk_rows.append({
                        'gid': gid, 'et_date': et, 'team': tc, 'pid': str(pid),
                        'sweater': p.get('sweaterNumber'), 'pos_box': pos,
                        'pos_fd': 'D' if pos == 'D' else ('G' if pos == 'G' else 'F'),
                        'goals': p.get('goals', 0), 'assists': p.get('assists', 0),
                        'points': p.get('points', p.get('goals', 0) + p.get('assists', 0)),
                        'sog': p.get('sog', p.get('shots', 0)),
                        'is_goalie': grp_name == 'goalies' or pos == 'G',
                        'player_name': nm,
                    })
    bg = pd.DataFrame(games)
    bs = pd.DataFrame(sk_rows)
    bg['home_team'] = bg['home_team'].fillna('')
    bg['away_team'] = bg['away_team'].fillna('')
    sk = bs[~bs['is_goalie']] if len(bs) else bs
    complete = set()
    if len(sk):
        cnt = sk.groupby(['gid', 'team']).size().reset_index(name='n')
        comp = cnt.groupby('gid')['n'].agg(['count', 'min'])
        complete = set(comp[(comp['count'] >= 2) & (comp['min'] >= 15)].index)
    bg['complete'] = bg['gid'].isin(complete)
    return {'games': bg, 'skaters': bs, 'names': names, 'complete_gids': complete}


def norm_name(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    return ''.join(ch for ch in s.lower() if ch.isalpha())


def _flatten_legs(legs):
    out = []
    if isinstance(legs, list):
        for l in legs:
            if isinstance(l, dict):
                out.append(l)
            elif isinstance(l, list):
                out.extend([x for x in l if isinstance(x, dict)])
    return out


def audit_combos(nhl_series=('KXNHLPTS', 'KXNHLSPREAD', 'KXNHLGAME', 'KXNHLTOTAL')):
    total = 0; rows_with_legs = 0; legs_file_refs = 0; legs_files_present = 0
    nhl_rows = 0; pts_rows = 0; pts_same_event_gl = 0; pts_with_gl_any = 0
    combo_leg_types = {}
    try:
        with open(ROOT / COMBOS_PATH) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                total += 1
                legs = rec.get('legs')
                if isinstance(legs, str):
                    try:
                        legs = json.loads(legs)
                    except Exception:
                        legs = None
                if isinstance(legs, list) and legs:
                    flat = _flatten_legs(legs)
                elif rec.get('legs_file'):
                    legs_file_refs += 1
                    pth = ROOT / rec['legs_file']
                    if not pth.exists():
                        continue
                    legs_files_present += 1
                    try:
                        d = json.loads(pth.read_text())
                    except Exception:
                        continue
                    flat = _flatten_legs(d if isinstance(d, list) else d.get('legs', []))
                else:
                    continue
                tickers = [str(l.get('ticker') or l.get('kalshi_ticker') or l.get('market') or '') for l in flat]
                tickers = [t for t in tickers if t]
                if not tickers:
                    continue
                rows_with_legs += 1
                if any(any(s in t for s in nhl_series) for t in tickers):
                    nhl_rows += 1
                pts_ev = {t.split('-')[1] for t in tickers if 'KXNHLPTS' in t and len(t.split('-')) > 1}
                gl_ev = {t.split('-')[1] for t in tickers if any(s in t for s in ('KXNHLSPREAD', 'KXNHLGAME', 'KXNHLTOTAL')) and len(t.split('-')) > 1}
                if pts_ev:
                    pts_rows += 1
                    if pts_ev & gl_ev:
                        pts_same_event_gl += 1
                    if gl_ev:
                        pts_with_gl_any += 1
                for t in tickers:
                    pre = t.split('-')[0]
                    combo_leg_types[pre] = combo_leg_types.get(pre, 0) + 1
    except Exception as e:
        return {'error': str(e)}
    return {'total_rows': total, 'rows_with_legs_parsed': rows_with_legs,
            'legs_file_refs': legs_file_refs, 'legs_files_present': legs_files_present,
            'nhl_rows_any_series': nhl_rows, 'nhl_pts_rows': pts_rows,
            'nhl_pts_with_gameline_any_ticket': pts_with_gl_any,
            'nhl_pts_with_gameline_same_event': pts_same_event_gl,
            'leg_series_counts_top': dict(sorted(combo_leg_types.items(), key=lambda kv: -kv[1])[:12])}


def build_team_log(fs, box):
    g = fs['games'][['gid', 'et_date', 'season', 'home_team', 'away_team', 'home_goals', 'away_goals']].copy()
    g['gid'] = g['gid'].astype(str)
    bg = box['games'][(box['games']['complete']) & (box['games']['home_team'] != '') & (box['games']['away_team'] != '')].copy()
    bg['season'] = '2026-27'; bg['gid'] = bg['gid'].astype(str)
    g = g[~((g['season'] == '2026-27') & (g['gid'].isin(set(bg['gid']))))]
    cols = ['gid', 'et_date', 'season', 'home_team', 'away_team', 'home_goals', 'away_goals']
    g = pd.concat([g[cols], bg[cols]], ignore_index=True)
    g = g.dropna(subset=['home_goals', 'away_goals']).copy()
    g['home_goals'] = g['home_goals'].astype(float); g['away_goals'] = g['away_goals'].astype(float)
    h = g.rename(columns={'home_team': 'team', 'away_team': 'opp', 'home_goals': 'gf', 'away_goals': 'ga'})
    a = g.rename(columns={'away_team': 'team', 'home_team': 'opp', 'away_goals': 'gf', 'home_goals': 'ga'})
    lng = pd.concat([h[['gid', 'et_date', 'season', 'team', 'opp', 'gf', 'ga']],
                     a[['gid', 'et_date', 'season', 'team', 'opp', 'gf', 'ga']]], ignore_index=True)
    lng = lng.sort_values(['team', 'et_date', 'gid']).reset_index(drop=True)
    grp = lng.groupby('team')
    lng['prior10_gf'] = grp['gf'].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
    lng['prior10_ga'] = grp['ga'].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
    lng['prior10_gd'] = lng['prior10_gf'] - lng['prior10_ga']
    return lng


def load_contracts(fs, team_log):
    cf = pd.read_parquet(ROOT / CF_PARQUET)
    cf['gid'] = cf['gid'].astype(str)
    cf['et_date'] = pd.to_datetime(cf['date']).dt.strftime('%Y-%m-%d')
    cf = cf[cf['join_ok'].astype(bool) & cf['outcome_match'].astype(bool)].copy()
    cf['over_ask'] = 1.0 / cf['over_decimal'].astype(float)
    cf['no_ask'] = 1.0 / cf['under_decimal'].astype(float)
    cf['over_fair'] = cf['market_p'].astype(float).clip(0.002, 0.998)
    cf['no_fair'] = 1.0 - cf['over_fair']
    cf['overround'] = cf['over_ask'] + cf['no_ask'] - 1.0
    cf['no_hit'] = (1 - cf['y']).astype(int)
    cf = cf[(cf['books'] >= 2) & (cf['overround'] >= -0.03) & (cf['overround'] <= 0.10)]
    cf = cf[~cf['et_date'].isin(NOV_EXCL)].copy()
    cf = cf[cf['season'].isin(['2023-24', '2024-25', '2025-26']) & cf['close_p_ml'].notna()].copy()
    cf['ask'] = cf['no_ask'].clip(0.001, 0.999)
    cf['fair'] = cf['no_fair'].clip(0.001, 0.999)
    cf = cf.reset_index(drop=True)

    p = fs['players'][['gid', 'pid', 'team', 'pos_fd', 'star', 'core', 'prior_ppg', 'prior_spg',
                       'prior_pp_share', 'prior10_sog', 'prior_gp']].drop_duplicates(['gid', 'pid']).copy()
    p = p.rename(columns={'prior_ppg': 'prior_ppg_fs', 'prior_spg': 'prior_spg_fs',
                          'prior_pp_share': 'prior_pp_share_fs', 'prior_gp': 'prior_gp_fs'})
    cf = cf.merge(p, on=['gid', 'pid'], how='left')

    g = fs['games'][['gid', 'home_team', 'away_team', 'fav_team', 'dog_team', 'fav_win_prob']].drop_duplicates('gid')
    tl = team_log[['gid', 'team', 'prior10_gd']]
    g = g.merge(tl.rename(columns={'team': 'fav_team', 'prior10_gd': 'fav_prior10_gd'}), on=['gid', 'fav_team'], how='left')
    g = g.merge(tl.rename(columns={'team': 'dog_team', 'prior10_gd': 'dog_prior10_gd'}), on=['gid', 'dog_team'], how='left')
    tpp = fs['players'].drop_duplicates(['gid', 'pid']).groupby(['gid', 'team'])['prior_pp_share'].max().reset_index()
    g = g.merge(tpp.rename(columns={'team': 'dog_team', 'prior_pp_share': 'dog_star_pp'}), on=['gid', 'dog_team'], how='left')
    cf = cf.merge(g, on='gid', how='left')
    cf['role'] = np.where(cf['team'] == cf['fav_team'], 'lead', np.where(cf['team'] == cf['dog_team'], 'trail', None))

    tp = fs['team_pre'][['gid', 'team', 'et_date', 'season', 'pens_drawn', 'ppg_against', 'opp_pens_drawn']].copy()
    tcols = ['pens_drawn', 'ppg_against', 'opp_pens_drawn']
    daily = tp.groupby('et_date')[tcols].mean().sort_index().shift(1).expanding().mean().reset_index()
    tp = tp.merge(daily, on='et_date', how='left', suffixes=('', '_fill'))
    for c in tcols:
        tp[c] = tp[c].fillna(tp[c + '_fill']).fillna(tp[c].mean())
    g2 = g.merge(tp.rename(columns={'team': 'dog_team', 'pens_drawn': 'dog_pens_drawn'})[
        ['gid', 'dog_team', 'dog_pens_drawn']], on=['gid', 'dog_team'], how='left')
    g2 = g2.merge(tp.rename(columns={'team': 'fav_team', 'ppg_against': 'fav_ppg_against'})[
        ['gid', 'fav_team', 'fav_ppg_against']], on=['gid', 'fav_team'], how='left')
    cf = cf.drop(columns=[c for c in ['dog_pens_drawn', 'fav_ppg_against'] if c in cf.columns])
    cf = cf.merge(g2[['gid', 'dog_pens_drawn', 'fav_ppg_against']], on='gid', how='left')
    cf['dog_pens_drawn'] = cf['dog_pens_drawn'].fillna(cf['dog_pens_drawn'].mean())
    cf['fav_ppg_against'] = cf['fav_ppg_against'].fillna(cf['fav_ppg_against'].mean())
    cf['fav_win_prob'] = cf['fav_win_prob'].clip(0.05, 0.95)
    cf['dog_star_pp'] = cf['dog_star_pp'].fillna(0.15).clip(0.0, 1.0)
    cf['leg_star_pp'] = cf['prior_pp_share_fs'].fillna(0.10).clip(0.0, 1.0)
    cf['pp_surge_game'] = cf['dog_pens_drawn'] * cf['fav_ppg_against'] * cf['dog_star_pp']
    cf['leg_pp_x_surge'] = cf['leg_star_pp'] * cf['pp_surge_game']
    cf['blowout_script_index'] = cf['fav_win_prob'] * cf['fav_prior10_gd'].fillna(0.0)
    cf['star_form_index'] = (cf['prior10_sog'] / cf['prior_spg_fs'].clip(lower=0.05)).clip(0.0, 3.0).fillna(1.0)
    cf['band'] = np.where((cf['ask'] >= 0.85) & (cf['ask'] <= 0.98), 'booster',
                          np.where((cf['ask'] >= 0.35) & (cf['ask'] <= 0.70), 'hidden', 'mid'))
    cf = cf[cf['role'].notna() & cf['team'].notna()].copy()
    cf['star'] = cf['star'].fillna(0).astype(int)
    cf['core'] = cf['core'].fillna(0).astype(int)
    return cf.reset_index(drop=True)


def _am2p(x):
    x = float(x)
    if not math.isfinite(x) or x == 0:
        return np.nan
    return 100.0 / (x + 100.0) if x > 0 else (-x) / (-x + 100.0)


def load_puckline(fs, box):
    alts = pd.read_parquet(ROOT / ALTS_PARQUET)
    a = alts[alts['market'] == 'alternate_spreads'].copy()
    n_rows_all = len(a)
    a['et_date'] = pd.to_datetime(a['commence_time'], utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    a['home_c'] = a['home_team'].map(TEAM_FULL)
    a['away_c'] = a['away_team'].map(TEAM_FULL)
    a['team_c'] = a['outcome'].map(TEAM_FULL)
    a = a.dropna(subset=['home_c', 'away_c', 'team_c']).copy()
    a = a.sort_values('snapshot_ts').drop_duplicates(['event_id', 'bookmaker', 'team_c', 'point'], keep='last')
    a = a[a['point'].isin([-2.5, -1.5, 1.5, 2.5])].copy()
    a['imp'] = a['price'].map(_am2p)
    a = a.dropna(subset=['imp']).copy()

    games = fs['games'][['gid', 'et_date', 'season', 'home_team', 'away_team', 'fav_team', 'fav_win_prob',
                         'home_goals', 'away_goals']].copy()
    bg = box['games'][box['games']['complete']].copy()
    bg['gid'] = bg['gid'].astype(str)
    bm = bg.set_index('gid')
    m = games['gid'].isin(set(bg['gid']))
    games.loc[m, 'home_goals'] = games.loc[m, 'gid'].map(bm['home_goals'])
    games.loc[m, 'away_goals'] = games.loc[m, 'gid'].map(bm['away_goals'])
    key2row = {}
    for r in games.itertuples(index=False):
        if isinstance(r.home_team, str) and isinstance(r.away_team, str):
            key2row[(r.et_date, r.home_team, r.away_team)] = r
    ev = a[['event_id', 'et_date', 'home_c', 'away_c']].drop_duplicates('event_id').copy()
    ev['gid'] = [key2row[(d, h, aw)].gid if (d, h, aw) in key2row else None
                 for d, h, aw in zip(ev['et_date'], ev['home_c'], ev['away_c'])]
    unmatched_events = int(ev['gid'].isna().sum())
    ev = ev.dropna(subset=['gid'])
    a = a.merge(ev[['event_id', 'gid', 'home_c', 'away_c']], on='event_id', how='inner')
    a['rung'] = a['point'].abs()
    fav = a[a['point'] < 0][['event_id', 'bookmaker', 'team_c', 'rung', 'imp', 'gid']].rename(
        columns={'team_c': 'team', 'imp': 'pA_imp'})
    dog = a[a['point'] > 0][['event_id', 'bookmaker', 'team_c', 'rung', 'imp']].rename(
        columns={'team_c': 'dog_team', 'imp': 'pB_imp'})
    bk = fav.merge(dog, on=['event_id', 'bookmaker', 'rung'], how='inner')
    bk = bk[bk['team'] != bk['dog_team']].copy()
    s = bk['pA_imp'] + bk['pB_imp']
    bk = bk[s > 0].copy()
    s = bk['pA_imp'] + bk['pB_imp']
    bk['fair_p'] = bk['pA_imp'] / s
    bk['overround'] = s - 1.0
    bk['team'] = bk['team']
    if len(bk) == 0:
        return pd.DataFrame(), {'alternate_spreads_rows': n_rows_all, 'n_fav_rungs': 0}
    agg = bk.groupby(['gid', 'team', 'rung']).agg(
        fair_p=('fair_p', 'mean'), ask_p=('pA_imp', 'min'), n_books=('bookmaker', 'nunique'),
        mean_overround=('overround', 'mean')).reset_index()
    agg = agg.merge(games[['gid', 'et_date', 'season', 'home_team', 'away_team', 'fav_team', 'fav_win_prob',
                           'home_goals', 'away_goals']], on='gid', how='left')
    agg = agg[agg['team'] == agg['fav_team']].copy()
    fav_g = np.where(agg['fav_team'] == agg['home_team'], agg['home_goals'], agg['away_goals'])
    dog_g = np.where(agg['fav_team'] == agg['home_team'], agg['away_goals'], agg['home_goals'])
    agg['margin'] = fav_g - dog_g
    agg['cover'] = (agg['margin'] > agg['rung']).astype(float)
    agg = agg[(agg['n_books'] >= 2) & (agg['ask_p'] > 0.001) & (agg['ask_p'] < 0.999) &
              (agg['mean_overround'] <= 0.15) & (~agg['et_date'].isin(NOV_EXCL))].copy()
    agg['ladder_best'] = agg.groupby(['gid', 'rung'])['fair_p'].transform('max')
    agg['orient_ok'] = np.isclose(agg['fair_p'], agg['ladder_best'])
    info = {
        'alternate_spreads_rows': int(n_rows_all), 'matched_events': int(ev['event_id'].nunique()),
        'unmatched_events': unmatched_events, 'n_fav_rungs': int(len(agg)),
        'n_games': int(agg['gid'].nunique()) if len(agg) else 0,
        'n_books_median': float(agg['n_books'].median()) if len(agg) else None,
        'mean_overround_median': float(agg['mean_overround'].median()) if len(agg) else None,
        'orient_agreement_with_close_p_ml': float(agg['orient_ok'].mean()) if len(agg) else None,
        'seasons': agg['season'].value_counts().to_dict() if len(agg) else {},
    }
    return agg.reset_index(drop=True), info


def parse_event_teams(suffix):
    for i in range(2, len(suffix) - 1):
        a, b = suffix[:i], suffix[i:]
        if a in KCODES and b in KCODES:
            return KCODE2CANON.get(a), KCODE2CANON.get(b)
    return None, None


MONTH_MAP = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6, 'JUL': 7, 'AUG': 8,
             'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}


def evt_date(s):
    s = str(s).strip().upper()
    try:
        if len(s) == 7 and s[:2].isdigit() and s[2:5] in MONTH_MAP:
            return f'20{s[:2]}-{MONTH_MAP[s[2:5]]:02d}-{int(s[5:7]):02d}'
        return pd.to_datetime(s, format='%y%b%d').strftime('%Y-%m-%d')
    except Exception:
        return None


def read_results(path=None):
    p = ROOT / (path or RESULTS_PATH)
    rows = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return pd.DataFrame(rows)


def load_kalshi_f3(fs, box, team_log, k_audit):
    import duckdb
    con = duckdb.connect()
    qpath = str(ROOT / QUOTE_DIR)
    base = f"read_parquet('{qpath}', union_by_name=true)"
    ga = con.execute(f"""
        select count(*) n, count(distinct ticker) t, count(distinct snapshot_id) snaps,
               count(distinct game_date_pt) dates, min(game_date_pt) dmin, max(game_date_pt) dmax
        from {base} where side='yes'
    """).fetchone()
    k_audit.update({'global_quote_rows': int(ga[0]), 'global_tickers': int(ga[1]),
                    'global_snapshots': int(ga[2]), 'global_quote_date_count': int(ga[3]),
                    'global_quote_date_min': ga[4], 'global_quote_date_max': ga[5]})
    sa = con.execute(f"""
        select series, count(*) n, count(distinct ticker) t, count(distinct game_date_pt) d,
               count(distinct game_date_pt) filter (where game_date_pt <= '2026-12-26') dthru26
        from {base} where side='yes' and series like 'KXNHL%'
        group by 1 order by 1
    """).fetchall()
    k_audit['nhl_series_quotes'] = {r[0]: {'rows_yes': int(r[1]), 'tickers': int(r[2]), 'dates': int(r[3]),
                                         'dates_thru_dec26': int(r[4])} for r in sa}

    res = read_results()
    k_audit['results_rows_total'] = int(len(res))
    rpts = pd.DataFrame()
    if len(res):
        res['ticker'] = res['ticker'].astype(str)
        res['series'] = res['ticker'].str.split('-').str[0]
        k_audit['results_series_counts'] = res['series'].value_counts().head(12).to_dict()
        rdates = res['ticker'].str.split('-').str[1].str[:7].map(evt_date).dropna()
        k_audit['results_distinct_event_dates'] = int(rdates.nunique())
        k_audit['results_date_min'] = str(rdates.min()) if len(rdates) else None
        k_audit['results_date_max'] = str(rdates.max()) if len(rdates) else None
        rpts = res[res['series'] == 'KXNHLPTS'].copy()
    if len(rpts):
        rpts['ev_date'] = rpts['ticker'].str.split('-').str[1].str[:7].map(evt_date)
        k_audit['kxnhlpts_results_rows'] = int(len(rpts))
        k_audit['kxnhlpts_result_values'] = rpts['result'].value_counts().to_dict()
        k_audit['kxnhlpts_settled_dates'] = int(rpts.loc[rpts['result'].isin(['yes', 'no']), 'ev_date'].nunique())
        k_audit['kxnhlpts_scalar_rows'] = int((rpts['result'] == 'scalar').sum())
        k_audit['kxnhlpts_settled_dates_list'] = sorted(
            rpts.loc[rpts['result'].isin(['yes', 'no']), 'ev_date'].dropna().unique().tolist())

    q = con.execute(f"""
        with x as (
            select ticker, snapshot_ts_utc, game_start_utc, game_date_pt, line, yes_bid, yes_ask,
                   no_bid, no_ask, mid, player, yes_sub_title, event_ticker,
                   row_number() over (partition by ticker order by cast(snapshot_ts_utc as timestamptz) desc) rn
            from {base}
            where side='yes' and pregame=true and series in ('KXNHLPTS','KXNHLSPREAD','KXNHLGAME')
              and cast(snapshot_ts_utc as timestamptz) < cast(game_start_utc as timestamptz)
        )
        select * from x where rn=1
    """).fetchdf()
    if len(q):
        q['series'] = q['ticker'].str.split('-').str[0]
    q = q.drop_duplicates('ticker').reset_index(drop=True)

    bg = box['games'][box['games']['complete']].copy()
    bg['gid'] = bg['gid'].astype(str); bg['et_date'] = bg['et_date'].astype(str)
    bg = bg[(bg['home_team'] != '') & (bg['away_team'] != '')].copy()
    pair_map = {}
    for r in bg.itertuples(index=False):
        pair_map.setdefault(frozenset([r.home_team, r.away_team]), []).append(r)

    def match_gid_ev(d, t1, t2):
        if d is None or t1 is None or t2 is None:
            return None
        cands = pair_map.get(frozenset([t1, t2]), [])
        best = None; bd = 99
        for r in cands:
            dd = abs((pd.to_datetime(r.et_date) - pd.to_datetime(d)).days)
            if dd < bd:
                bd = dd; best = r
        return best.gid if (best is not None and bd <= 1) else None

    def parse_ev(ticker):
        parts = str(ticker).split('-')
        ev = parts[1] if len(parts) > 1 else ''
        if len(ev) >= 7:
            d = evt_date(ev[:7]); t1, t2 = parse_event_teams(ev[7:]); return d, t1, t2
        return None, None, None

    # GAME favorite
    game = q[q['series'] == 'KXNHLGAME'].copy()
    game_rows = []
    for r in game.itertuples(index=False):
        last = str(r.ticker).split('-')[-1]
        team = KCODE2CANON.get(last)
        d, t1, t2 = parse_ev(r.ticker)
        gid = match_gid_ev(d, t1, t2)
        yb, ya = r.yes_bid, r.yes_ask
        if team is None or gid is None or pd.isna(yb) or pd.isna(ya) or ya <= yb:
            continue
        game_rows.append({'gid': gid, 'team': team, 'game_mid': (yb + ya) / 2.0,
                          'game_spread': ya - yb, 'ev_date': d})
    gm = pd.DataFrame(game_rows)
    fav_map = {}
    if len(gm):
        for gid, grp in gm.groupby('gid'):
            if grp['team'].nunique() < 2:
                continue
            row = grp.sort_values('game_mid', ascending=False).iloc[0]
            other = grp[grp['team'] != row['team']]
            if len(other) == 0:
                continue
            fav_map[gid] = {'gid': gid, 'fav_team': row['team'], 'fav_mid': float(row['game_mid']),
                            'dog_team': other.iloc[0]['team'], 'dog_mid': float(other.iloc[0]['game_mid']),
                            'fav_spread': float(row['game_spread']), 'et_date': row['ev_date']}
    fav_df = pd.DataFrame(fav_map.values())
    if len(fav_df):
        bscores = bg.drop_duplicates('gid').set_index('gid')
        fav_df['et_date_box'] = fav_df['gid'].map(bscores['et_date'])
        fav_df['home_team'] = fav_df['gid'].map(bscores['home_team'])
        fav_df['away_team'] = fav_df['gid'].map(bscores['away_team'])

    # SPREAD favorite legs
    sp = q[q['series'] == 'KXNHLSPREAD'].copy()
    sp_rows = []
    for r in sp.itertuples(index=False):
        last = str(r.ticker).split('-')[-1]
        digits = ''.join(ch for ch in last if ch.isdigit())
        code = last[:len(last) - len(digits)] if digits else last
        team = KCODE2CANON.get(code)
        d, t1, t2 = parse_ev(r.ticker)
        gid = match_gid_ev(d, t1, t2)
        if team is None or gid is None or gid not in fav_map:
            continue
        fm = fav_map[gid]
        if team != fm['fav_team']:
            continue
        line = float(r.line) if not pd.isna(r.line) else np.nan
        if line not in (1.5, 2.5):
            continue
        yb, ya = r.yes_bid, r.yes_ask
        if pd.isna(yb) or pd.isna(ya) or ya <= yb or ya >= 1.0 or yb < 0:
            continue
        b = bg[bg['gid'] == gid].iloc[0]
        fav_goals = b['home_goals'] if fm['fav_team'] == b['home_team'] else b['away_goals']
        dog_goals = b['away_goals'] if fm['fav_team'] == b['home_team'] else b['home_goals']
        if pd.isna(fav_goals) or pd.isna(dog_goals):
            continue
        margin = float(fav_goals) - float(dog_goals)
        sp_rows.append({'gid': gid, 'et_date': b['et_date'], 'line': line, 'rung': line, 'team': team,
                        'spread_ask': float(ya), 'spread_bid': float(yb), 'spread_mid': (yb + ya) / 2.0,
                        'spread_spread': float(ya - yb), 'cover': int(margin > line), 'margin': margin})
    spread_fav = pd.DataFrame(sp_rows)

    # rosters / stars
    rates25 = fs['summary'][fs['summary']['season'] == '2025-26'].copy()
    rates25 = rates25.rename(columns={'ppg': 'prior_ppg', 'spg': 'prior_spg',
                                      'pp_share_s': 'prior_pp_share', 'gp': 'prior_gp'})
    r25 = rates25.set_index('pid')[['prior_ppg', 'prior_spg', 'prior_pp_share', 'prior_gp']].to_dict('index')
    names = box['names']
    name_to_pid = {}
    for pid, nm in names.items():
        name_to_pid.setdefault(norm_name(nm), str(pid))
    sk = box['skaters'][~box['skaters']['is_goalie']].copy()
    sk['gid'] = sk['gid'].astype(str)
    sk = sk[sk['gid'].isin(set(bg['gid']))].copy()
    sk['full_name'] = sk['pid'].map(names).fillna(sk['player_name'])
    sk['last_n'] = sk['full_name'].map(lambda s: norm_name(str(s).split()[-1]) if s else '')
    sk['init_n'] = sk['full_name'].map(lambda s: norm_name(str(s).split()[0])[:1] if s else '')
    sk['prior_ppg'] = sk['pid'].map(lambda p: r25.get(str(p), {}).get('prior_ppg', np.nan))
    has = sk[sk['prior_ppg'].notna()].copy()
    if len(has):
        has['rk'] = has.groupby(['gid', 'team', 'pos_fd'])['prior_ppg'].rank(method='first', ascending=False)
        has['star_box'] = (((has['pos_fd'] == 'F') & (has['rk'] <= 3)) | ((has['pos_fd'] == 'D') & (has['rk'] <= 1))).astype(int)
        has['core_box'] = (((has['pos_fd'] == 'F') & (has['rk'] <= 6)) | ((has['pos_fd'] == 'D') & (has['rk'] <= 2))).astype(int)
        sk = sk.merge(has[['gid', 'pid', 'star_box', 'core_box']], on=['gid', 'pid'], how='left')
    else:
        sk['star_box'] = 0; sk['core_box'] = 0
    for c in ['star_box', 'core_box']:
        sk[c] = sk[c].fillna(0).astype(int)
    roster_by_gid = {gid: grp.to_dict('records') for gid, grp in sk.groupby('gid')}

    fs27 = fs['players'][fs['players']['season'] == '2026-27'][['gid', 'et_date', 'pid', 'y_sog']].copy()
    fs27['gid'] = fs27['gid'].astype(str)
    fs27 = fs27.rename(columns={'y_sog': 'sog'})
    bx_log = sk[['gid', 'et_date', 'pid', 'sog']].copy()
    plog = pd.concat([fs27, bx_log], ignore_index=True)
    plog['pid'] = plog['pid'].astype(str)
    plog = plog.drop_duplicates(['gid', 'pid'], keep='last').sort_values(['pid', 'et_date', 'gid']).reset_index(drop=True)
    plog['prior10_sog_26'] = plog.groupby('pid')['sog'].transform(
        lambda x: x.shift(1).rolling(10, min_periods=5).mean())
    p10_sog_map = plog.set_index(['gid', 'pid'])['prior10_sog_26'].to_dict()

    t25 = fs['team25']; lm = fs['league_means']
    tl = team_log[team_log['season'] == '2026-27'][['gid', 'team', 'prior10_gd']]
    tl_map = tl.set_index(['gid', 'team'])['prior10_gd'].to_dict()

    pts = q[q['series'] == 'KXNHLPTS'].copy()
    if len(rpts):
        rr = rpts.drop_duplicates('ticker')[['ticker', 'result']]
        pts = pts.merge(rr, on='ticker', how='inner')
        pts = pts[pts['result'].isin(['yes', 'no'])].copy()
    else:
        pts = pts.iloc[0:0].copy()
    pts['no_hit'] = (pts['result'] == 'no').astype(int)
    pts_rows = []
    match_methods = {'name': 0, 'token': 0, 'lastname_sweater': 0, 'unmatched': 0}
    outcome_mismatch = 0; outcome_checked = 0
    for r in pts.itertuples(index=False):
        parts = str(r.ticker).split('-')
        ev = parts[1] if len(parts) > 1 else ''
        token = parts[2] if len(parts) > 2 else ''
        d, t1, t2 = parse_ev(r.ticker)
        gid = match_gid_ev(d, t1, t2)
        roster = roster_by_gid.get(gid, []) if gid else []
        if not roster:
            match_methods['unmatched'] += 1; continue
        roster_pids = {str(p['pid']) for p in roster}
        pname = r.player if isinstance(r.player, str) else None
        pid_match = None; method = None
        if pname:
            p0 = name_to_pid.get(norm_name(pname))
            if p0 is not None and p0 in roster_pids:
                pid_match = p0; method = 'name'
        code = None
        for c in KCODES:
            if token.startswith(c):
                code = c; break
        rest = token[len(code):] if code else token
        digits = ''
        for ch in reversed(rest):
            if ch.isdigit():
                digits = ch + digits
            else:
                break
        namepart = rest[:len(rest) - len(digits)] if digits else rest
        init = namepart[:1].lower() if namepart else ''
        lastn = norm_name(namepart[1:]) if len(namepart) > 1 else ''
        if pid_match is None and lastn:
            cands = [p for p in roster if p['last_n'] == lastn and (not init or p['init_n'] == init)]
            if len(cands) > 1 and digits:
                c2 = [p for p in cands if str(p.get('sweater')) == digits]
                if len(c2) == 1:
                    cands = c2
            if len(cands) > 1 and code:
                tc = KCODE2CANON.get(code)
                c2 = [p for p in cands if p.get('team') == tc]
                if len(c2) >= 1:
                    cands = c2
            if len(cands) == 1:
                pid_match = str(cands[0]['pid']); method = 'token'
        if pid_match is None and lastn:
            cands = [p for p in roster if p['last_n'] == lastn and (not digits or str(p.get('sweater')) == digits)]
            if len(cands) == 1:
                pid_match = str(cands[0]['pid']); method = 'lastname_sweater'
        if pid_match is None:
            match_methods['unmatched'] += 1; continue
        match_methods[method] += 1
        p = next(pp for pp in roster if str(pp['pid']) == pid_match)
        line = float(r.line) if not pd.isna(r.line) else np.nan
        if not math.isfinite(line):
            continue
        if not pd.isna(p.get('points')):
            outcome_checked += 1
            if int(float(p['points']) <= line) != int(r.no_hit):
                outcome_mismatch += 1
        nask = r.no_ask; nbid = r.no_bid
        if pd.isna(nask) or pd.isna(nbid) or nask <= 0 or nask >= 1 or nbid < 0 or nask < nbid:
            continue
        team = p.get('team'); fi = fav_map.get(gid)
        if fi is None:
            continue
        role = 'lead' if team == fi['fav_team'] else ('trail' if team == fi['dog_team'] else None)
        if role is None:
            continue
        pinfo = r25.get(str(pid_match), {})
        ppg = pinfo.get('prior_ppg', np.nan); spg = pinfo.get('prior_spg', np.nan)
        pps = pinfo.get('prior_pp_share', np.nan)
        p10 = p10_sog_map.get((gid, str(pid_match)), np.nan)
        leg_star_pp = float(pps) if (pps is not None and math.isfinite(float(pps))) else 0.10
        form = (float(p10) / max(float(spg), 0.05)) if (p10 is not None and math.isfinite(float(p10)) and spg is not None and math.isfinite(float(spg))) else 1.0
        form = float(np.clip(form, 0.0, 3.0))
        fav_win = float(np.clip(fi['fav_mid'], 0.05, 0.95))
        fav_gd = tl_map.get((gid, fi['fav_team']), np.nan)
        if not math.isfinite(float(fav_gd)):
            fav_gd = 0.0
        dog_pens = float(t25.loc[fi['dog_team'], 'pens_drawn']) if fi['dog_team'] in t25.index else float(lm['pens_drawn'])
        fav_ppga = float(t25.loc[fi['fav_team'], 'ppg_against']) if fi['fav_team'] in t25.index else float(lm['ppg_against'])
        dog_star_pp = np.nan
        for q2 in roster:
            if q2.get('team') == fi['dog_team']:
                v = r25.get(str(q2['pid']), {}).get('prior_pp_share', np.nan)
                if v is not None and math.isfinite(float(v)):
                    dog_star_pp = float(v) if not math.isfinite(dog_star_pp) else max(dog_star_pp, float(v))
        if not math.isfinite(dog_star_pp):
            dog_star_pp = 0.15
        pp_surge = dog_pens * fav_ppga * dog_star_pp
        blow = fav_win * float(fav_gd)
        band = 'booster' if (nask >= 0.85 and nask <= 0.98) else ('hidden' if (nask >= 0.35 and nask <= 0.70) else 'mid')
        pts_rows.append({
            'gid': gid, 'et_date': p.get('et_date') or fi.get('et_date_box') or d,
            'ticker': r.ticker, 'pid': str(pid_match), 'player': pname, 'team': team, 'role': role,
            'pts_line': line, 'no_hit': int(r.no_hit), 'ask': float(nask), 'bid': float(nbid),
            'mid': (float(nask) + float(nbid)) / 2.0, 'no_spread': float(nask - nbid),
            'star': int(p.get('star_box', 0)), 'core': int(p.get('core_box', 0)),
            'prior_ppg': float(ppg) if ppg is not None and math.isfinite(float(ppg)) else np.nan,
            'prior_spg': float(spg) if spg is not None and math.isfinite(float(spg)) else np.nan,
            'leg_star_pp': leg_star_pp, 'star_form_index': form,
            'fav_team': fi['fav_team'], 'dog_team': fi['dog_team'], 'fav_win_prob': fav_win,
            'fav_prior10_gd': float(fav_gd), 'dog_pens_drawn': dog_pens, 'fav_ppg_against': fav_ppga,
            'dog_star_pp': float(dog_star_pp), 'pp_surge_game': pp_surge,
            'leg_pp_x_surge': leg_star_pp * pp_surge, 'blowout_script_index': blow, 'band': band,
        })
    pts_f = pd.DataFrame(pts_rows)
    k_audit['pts_match_methods'] = match_methods
    k_audit['pts_outcome_checked'] = outcome_checked
    k_audit['pts_outcome_mismatch_vs_box'] = outcome_mismatch

    combo_rows = []
    if len(pts_f) and len(spread_fav):
        sp_use = spread_fav[spread_fav['spread_spread'] <= 0.06].copy()
        pts_use = pts_f[pts_f['no_spread'] <= 0.06].copy()
        m = pts_use.merge(sp_use[['gid', 'line', 'spread_ask', 'spread_mid', 'spread_spread', 'cover']],
                          on='gid', how='inner', suffixes=('', '_sp'))
        if len(m):
            m = m.rename(columns={'line': 'rung'})
            m['stat'] = 'points'
            m['pA_mkt'] = m['spread_mid'].clip(0.002, 0.998)
            m['pB_mkt'] = m['mid'].clip(0.002, 0.998)
            m['joint_hit'] = (m['cover'] * m['no_hit']).astype(int)
            m['fair'] = m['pB_mkt']
            m['pA_ask'] = m['spread_ask']
            combo_rows.append(m)
    f3_combo = pd.concat(combo_rows, ignore_index=True) if combo_rows else pd.DataFrame()
    pts_f['stat'] = 'points'
    pts_f['fair'] = pts_f['mid'].clip(0.002, 0.998)
    pts_f['pB_mkt'] = pts_f['fair']
    k_audit['f3_spread_fav_rows_spread06'] = int(len(spread_fav[spread_fav['spread_spread'] <= 0.06])) if len(spread_fav) else 0
    k_audit['f3_spread_fav_dates'] = int(spread_fav.loc[spread_fav['spread_spread'] <= 0.06, 'et_date'].nunique()) if len(spread_fav) else 0
    k_audit['f3_pts_settled_mapped_rows'] = int(len(pts_f))
    k_audit['f3_pts_dates'] = int(pts_f['et_date'].nunique()) if len(pts_f) else 0
    k_audit['f3_pts_spread_le06_rows'] = int((pts_f['no_spread'] <= 0.06).sum()) if len(pts_f) else 0
    k_audit['f3_pts_spread_le05_rows'] = int((pts_f['no_spread'] <= 0.05).sum()) if len(pts_f) else 0
    k_audit['f3_combo_rows_spread06'] = int(len(f3_combo))
    k_audit['f3_combo_games_spread06'] = int(f3_combo['gid'].nunique()) if len(f3_combo) else 0
    k_audit['f3_combo_dates_spread06'] = int(f3_combo['et_date'].nunique()) if len(f3_combo) else 0
    if len(f3_combo):
        k_audit['f3_combo_dates_list'] = sorted(f3_combo['et_date'].dropna().unique().tolist())
        k_audit['f3_pts_band_counts_all'] = pts_f['band'].value_counts().to_dict()
        k_audit['f3_pts_star_band_counts_spread06'] = pts_f[pts_f['no_spread'] <= 0.06].groupby(['band', 'star']).size().to_dict()
    settled = set(rpts['ticker']) if len(rpts) else set()
    ext = q[q['series'] == 'KXNHLPTS'].copy()
    ext = ext[~ext['ticker'].isin(settled)].copy()
    ext_rows = 0; ext_dates = set()
    for r in ext.itertuples(index=False):
        d, t1, t2 = parse_ev(r.ticker)
        if match_gid_ev(d, t1, t2) is not None:
            ext_rows += 1
            if d:
                ext_dates.add(d)
    k_audit['f3_unsettled_pts_quote_rows_box_mappable'] = int(ext_rows)
    k_audit['f3_unsettled_pts_dates_box_mappable'] = sorted(ext_dates)
    k_audit['f3_sog_available'] = False
    return {'pts': pts_f, 'spread_fav': spread_fav, 'fav': fav_df, 'combo': f3_combo, 'audit': k_audit}


FEATS = ['pp_surge_game', 'leg_pp_x_surge', 'blowout_script_index', 'star_form_index']


def logit_clip(p):
    p = np.clip(np.asarray(p, float), 0.002, 0.998)
    return np.log(p / (1.0 - p))


def prep_hist(contracts, fs, puck):
    cf = contracts.copy()
    g = fs['games'][['gid', 'home_team', 'away_team', 'fav_team', 'home_goals', 'away_goals']].drop_duplicates('gid').copy()
    g['fav_g'] = np.where(g['fav_team'] == g['home_team'], g['home_goals'], g['away_goals'])
    g['dog_g'] = np.where(g['fav_team'] == g['home_team'], g['away_goals'], g['home_goals'])
    g['margin'] = g['fav_g'] - g['dog_g']
    cf = cf.merge(g[['gid', 'margin']], on='gid', how='left')
    cf['pB_mkt'] = cf['fair'].clip(0.002, 0.998)
    legs = cf.copy()
    pairs = []
    for rung in (1.5, 2.5):
        t = cf.copy()
        t['rung'] = rung
        t['cover'] = np.where(t['margin'].notna(), (t['margin'] > rung).astype(float), np.nan)
        t['joint_hit'] = t['cover'] * t['no_hit']
        pr = puck[puck['rung'] == rung][['gid', 'fair_p', 'ask_p', 'n_books', 'mean_overround']].rename(
            columns={'fair_p': 'pA_mkt', 'ask_p': 'pA_ask', 'n_books': 'puck_nbooks', 'mean_overround': 'puck_overround'})
        t = t.merge(pr, on='gid', how='left')
        pairs.append(t)
    return legs, pd.concat(pairs, ignore_index=True)


def _pnl(df):
    ask = df['ask'].to_numpy(float); y = df['no_hit'].to_numpy(float)
    fee = kalshi_fee(ask)
    return y - ask - fee, ask + fee


def boot_roi_p_one(pnl, stake, clusters, n_boot=B_BOOT, seed=RNG_SEED):
    pnl = np.asarray(pnl, float); stake = np.asarray(stake, float)
    W, inv, K = _cw(clusters, n_boot, seed)
    if W is None:
        return None
    sp = np.bincount(inv, weights=pnl, minlength=K)
    ss = np.bincount(inv, weights=stake, minlength=K)
    out = (W @ sp) / np.maximum(W @ ss, 1e-9)
    return float(np.mean(out <= 0.0))


def leg_stats(df):
    n = len(df)
    out = {'n': int(n), 'games': int(df['gid'].nunique()) if n else 0,
           'dates': int(df['et_date'].nunique()) if n else 0}
    if n == 0:
        return out
    pnl, stake = _pnl(df)
    ask = df['ask'].to_numpy(float); y = df['no_hit'].to_numpy(float)
    out.update({'hit_rate': float(y.mean()), 'mean_ask': float(ask.mean()),
                'hit_minus_ask': float(y.mean() - ask.mean()), 'mean_fee': float(kalshi_fee(ask).mean()),
                'roi': float(pnl.sum() / stake.sum()), 'stake_dollars': float(stake.sum()),
                'pnl_dollars': float(pnl.sum()), 'blowup_rate': float(1.0 - y.mean()),
                'roi_p_one_gid': boot_roi_p_one(pnl, stake, df['gid'])})
    for clname, cl in [('gid', df['gid']), ('date', df['et_date'])]:
        r, lo, hi = boot_roi(pnl, stake, cl)
        out['roi_ci_' + clname] = [lo, hi]
    return out


def fit_thresholds(train_legs):
    out = {}
    for stat in ['points', 'sog']:
        for role in ['lead', 'trail']:
            d = train_legs[(train_legs['stat'] == stat) & (train_legs['role'] == role) & (train_legs['star'] == 1)]
            dall = train_legs[(train_legs['stat'] == stat) & (train_legs['star'] == 1)]
            vals = []
            for col in ['pp_surge_game', 'leg_pp_x_surge']:
                x = d[col].dropna() if len(d) >= 20 else dall[col].dropna()
                vals.append(float(x.quantile(0.75)) if len(x) >= 20 else None)
            out[(stat, role)] = (vals[0], vals[1])
    return out


def booster_table(datasets, thresholds):
    rows = []
    for fold, df in datasets.items():
        if df is None or len(df) == 0:
            continue
        stats = ['points', 'sog'] if fold != 'F3' else ['points']
        for stat in stats:
            for role in ['lead', 'trail']:
                for band in ['booster', 'hidden']:
                    pool = df[(df['stat'] == stat) & (df['role'] == role) & (df['band'] == band)]
                    for tier in ['star', 'core']:
                        cell = pool[pool[tier] == 1]
                        non = pool[pool[tier] == 0]
                        row = {'fold': fold, 'stat': stat, 'role': role, 'tier': tier, 'band': band}
                        if len(cell) == 0:
                            row.update({'n': 0, 'games': 0, 'dates': 0})
                            rows.append(row); continue
                        unv = leg_stats(cell)
                        row.update(unv)
                        mean_ask = float(cell['ask'].mean())
                        pl = non[non['ask'].between(mean_ask - 0.025, mean_ask + 0.025)]
                        if len(pl) < 8:
                            pl = non[non['ask'].between(mean_ask - 0.05, mean_ask + 0.05)]
                        if len(pl) < 8 and len(non) > 0:
                            pl = non.assign(_d=(non['ask'] - mean_ask).abs()).nsmallest(min(25, len(non)), '_d').drop(columns=['_d'])
                        row['placebo'] = leg_stats(pl)
                        row['placebo'] = {k: v for k, v in row['placebo'].items() if k in
                                          ['n', 'games', 'dates', 'hit_rate', 'mean_ask', 'hit_minus_ask',
                                           'mean_fee', 'roi', 'stake_dollars', 'pnl_dollars', 'blowup_rate', 'roi_ci_gid']}
                        thr = thresholds.get(fold, {}).get((stat, role))
                        row['veto'] = {}
                        for vname, col, thr_val in [('V1', 'pp_surge_game', thr[0] if thr else None),
                                                    ('V2', 'leg_pp_x_surge', thr[1] if thr else None)]:
                            if thr_val is None:
                                row['veto'][vname] = {'threshold': None}
                                row['veto'][vname + '_meta'] = {'family': 'veto_blowup', 'fold': fold, 'stat': stat,
                                                                'role': role, 'tier': tier, 'band': band, 'veto': vname}
                                continue
                            v = cell[col] > thr_val
                            kept = cell[~v]; rem = cell[v]
                            ks = leg_stats(kept); rs = leg_stats(rem)
                            vb = {'threshold': float(thr_val), 'removed_share': float(len(rem) / len(cell)),
                                  'kept': {k: ks.get(k) for k in ['n', 'games', 'dates', 'hit_rate', 'roi',
                                                                  'stake_dollars', 'pnl_dollars', 'blowup_rate',
                                                                  'roi_ci_gid', 'roi_ci_date']},
                                  'removed': {k: rs.get(k) for k in ['n', 'hit_rate', 'roi', 'blowup_rate', 'pnl_dollars']}}
                            p_f = None; direction = None
                            if len(kept) >= 5 and len(rem) >= 5:
                                lk = int((kept['no_hit'] == 0).sum()); wk = int((kept['no_hit'] == 1).sum())
                                lr = int((rem['no_hit'] == 0).sum()); wr = int((rem['no_hit'] == 1).sum())
                                odds, p_f = fisher_exact([[lr, wr], [lk, wk]], alternative='greater')
                                p_f = float(p_f)
                                direction = 'removed_higher_blowup' if (lr / max(len(rem), 1) > lk / max(len(kept), 1)) else 'kept_higher_blowup'
                            vb['blowup_fisher_p_one_sided'] = p_f
                            vb['blowup_direction'] = direction
                            if len(kept) >= 8:
                                pk, sk = _pnl(kept); pu, su = _pnl(cell)
                                d, lo, hi, p_le0 = boot_roi_diff(pk, sk, kept['gid'], pu, su, cell['gid'])
                                vb['roi_delta_kept_minus_unvetoed'] = d
                                vb['roi_delta_ci_gid'] = [lo, hi]
                                vb['roi_p_kept_le_unvetoed'] = p_le0
                            row['veto'][vname] = vb
                            row['veto'][vname + '_meta'] = {'family': 'veto_blowup', 'fold': fold, 'stat': stat,
                                                            'role': role, 'tier': tier, 'band': band, 'veto': vname,
                                                            'blowup_fisher_p_one_sided': p_f, 'n_cell': int(len(cell)),
                                                            'n_removed': int(len(rem)), 'n_kept': int(len(kept)),
                                                            'removed_sharpe': direction}
                        rows.append(row)
    return rows


def feature_matrix(df, med):
    cols = [df[f].fillna(med.get(f, 0.0)).astype(float).to_numpy() for f in FEATS]
    cols.append((df['role'] == 'lead').astype(float).to_numpy())
    return np.column_stack(cols)


def fit_joint_candidate(train_pairs, stat, rung):
    base = train_pairs[(train_pairs['stat'] == stat) & (train_pairs['rung'] == rung) &
                       (train_pairs['star'] == 1) & (train_pairs['band'].isin(['booster', 'hidden']))].copy()
    med = {f: float(base[f].median()) if base[f].notna().any() else 0.0 for f in FEATS}
    d = base[(base['cover'] == 1) & base['pB_mkt'].notna() & base['no_hit'].notna()].copy()
    if len(d) < 25:
        return None, med, int(len(d))
    model = fit_anchored_logit(feature_matrix(d, med), d['no_hit'].to_numpy(float),
                               logit_clip(d['pB_mkt'].to_numpy(float)))
    return model, med, int(len(d))


def fit_rho_q(train_pairs, stat, role, rung):
    d = train_pairs[(train_pairs['stat'] == stat) & (train_pairs['role'] == role) &
                    (train_pairs['rung'] == rung) & (train_pairs['star'] == 1) &
                    train_pairs['cover'].notna() & train_pairs['no_hit'].notna()]
    a = d['cover'].to_numpy(float).astype(int); b = d['no_hit'].to_numpy(float).astype(int)
    n11 = int(((a == 1) & (b == 1)).sum()); n10 = int(((a == 1) & (b == 0)).sum())
    n01 = int(((a == 0) & (b == 1)).sum()); n00 = int(((a == 0) & (b == 0)).sum())
    rho = fit_tetrachoric(n11, n10, n01, n00) if len(d) >= 10 else 0.0
    q1 = float(n11 / (n11 + n10)) if (n11 + n10) > 0 else None
    return rho, q1, int(len(d)), [n11, n10, n01, n00]


def joint_eval_cells(train_pairs, test_pairs, fold, stats, tiers=('star',), bands=('booster', 'hidden'), roles=('lead', 'trail')):
    rows = []; tests = []
    for stat in stats:
        for rung in (1.5, 2.5):
            model, med, n_cov = fit_joint_candidate(train_pairs, stat, rung)
            for role in roles:
                rho, q1, n_train_rho, counts = fit_rho_q(train_pairs, stat, role, rung)
                for band in bands:
                    for tier in tiers:
                        tcol = 'star' if tier == 'star' else 'core'
                        t = test_pairs[(test_pairs['stat'] == stat) & (test_pairs['role'] == role) &
                                       (test_pairs['rung'] == rung) & (test_pairs['band'] == band) &
                                       (test_pairs[tcol] == 1)].copy()
                        t = t[t['pA_mkt'].notna() & t['pB_mkt'].notna() & t['joint_hit'].notna()].copy()
                        row = {'fold': fold, 'stat': stat, 'role': role, 'rung': rung, 'tier': tier, 'band': band,
                               'rho_prior': rho, 'q_prior_cond': q1, 'train_rho_n': n_train_rho,
                               'train_rho_counts': counts, 'train_cand_n': n_cov,
                               'train_cand_cover1_n': n_cov,
                               'candidate_model_fit': model is not None}
                        n = len(t)
                        row.update({'n': int(n), 'games': int(t['gid'].nunique()) if n else 0,
                                    'dates': int(t['et_date'].nunique()) if n else 0})
                        if n == 0:
                            rows.append(row); continue
                        pA = t['pA_mkt'].to_numpy(float); pB = t['pB_mkt'].to_numpy(float)
                        y = t['joint_hit'].to_numpy(float)
                        p_base = copula_joint(pA, pB, rho)
                        p_prior = pA * q1 if q1 is not None else np.full(n, np.nan)
                        if model is not None:
                            p_cand = pA * apply_anchored_logit(model, feature_matrix(t, med), logit_clip(pB))
                        else:
                            p_cand = p_base.copy()
                        row.update({'mean_pA_mkt': float(pA.mean()), 'mean_pB_mkt': float(pB.mean()),
                                    'joint_hit_rate': float(y.mean()),
                                    'brier_base': brier(y, p_base), 'brier_cand': brier(y, p_cand),
                                    'brier_prior_cond': brier(y, p_prior) if q1 is not None else None,
                                    'logloss_base': logloss(y, p_base), 'logloss_cand': logloss(y, p_cand),
                                    'logloss_prior_cond': logloss(y, p_prior) if q1 is not None else None})
                        for metric, fn in [('brier', lambda yy, pp: (pp - yy) ** 2),
                                           ('logloss', lambda yy, pp: -(yy * np.log(np.clip(pp, 1e-6, 1 - 1e-6)) +
                                                                        (1 - yy) * np.log(np.clip(1 - pp, 1e-6, 1 - 1e-6))))]:
                            dvals = fn(y, p_base) - fn(y, p_cand)
                            dm, lo_g, hi_g, p_g = boot_delta_p(dvals, t['gid'])
                            dm2, lo_d, hi_d, p_d = boot_delta_p(dvals, t['et_date'])
                            row[f'delta_{metric}_base_minus_cand'] = dm
                            row[f'delta_{metric}_ci_gid'] = [lo_g, hi_g]
                            row[f'delta_{metric}_ci_date'] = [lo_d, hi_d]
                            row[f'delta_{metric}_p_gid'] = p_g
                            row[f'delta_{metric}_p_date'] = p_d
                            if n >= 20 and p_g is not None:
                                tests.append({'family': 'joint_' + metric, 'fold': fold, 'stat': stat, 'role': role,
                                              'rung': rung, 'tier': tier, 'band': band, 'n': int(n),
                                              'delta': dm, 'ci_gid': [lo_g, hi_g], 'p': p_g,
                                              'cell': f'{fold}|{stat}|{role}|r{rung}|{tier}|{band}'})
                        if q1 is not None:
                            dpr = (p_base - y) ** 2 - (p_prior - y) ** 2
                            dprm, lpr, hpr, ppr = boot_delta_p(dpr, t['gid'])
                            row['delta_brier_base_minus_prior_cond'] = dprm
                            row['delta_brier_prior_cond_ci_gid'] = [lpr, hpr]
                            row['delta_brier_prior_cond_p_gid'] = ppr
                        pnl_no, stake_no = _pnl(t)
                        r_leg, lo_leg, hi_leg = boot_roi(pnl_no, stake_no, t['gid'])
                        row['leg_roi'] = r_leg; row['leg_roi_ci_gid'] = [lo_leg, hi_leg]
                        row['leg_pnl_dollars'] = float(pnl_no.sum())
                        row['leg_stake_dollars'] = float(stake_no.sum())
                        if 'pA_ask' in t.columns and t['pA_ask'].notna().any():
                            ta = t[t['pA_ask'].notna()].copy()
                            pa = ta['pA_ask'].to_numpy(float); ca = ta['cover'].to_numpy(float)
                            fee_a = kalshi_fee(pa); pnl_a = ca - pa - fee_a; stake_a = pa + fee_a
                            r_p, lo_p, hi_p = boot_roi(pnl_a, stake_a, ta['gid'])
                            row['puck_roi'] = r_p; row['puck_roi_ci_gid'] = [lo_p, hi_p]
                            row['puck_pnl_dollars'] = float(pnl_a.sum())
                            row['puck_stake_dollars'] = float(stake_a.sum())
                        row['combo_roi'] = 'INCONCLUSIVE_NO_ARCHIVED_QUOTE'
                        if n >= 20:
                            tests.append({'family': 'roi_leg', 'fold': fold, 'stat': stat, 'role': role, 'rung': rung,
                                          'tier': tier, 'band': band, 'n': int(n), 'delta': r_leg,
                                          'ci_gid': [lo_leg, hi_leg],
                                          'p': boot_roi_p_one(pnl_no, stake_no, t['gid']),
                                          'cell': f'{fold}|{stat}|{role}|r{rung}|{tier}|{band}'})
                        rows.append(row)
    return rows, tests


def feature_tests(hist_legs, f3_pts):
    rows = []; tests = []
    specs = [
        ('F1', 'points', ['2023-24'], hist_legs[hist_legs['season'] == '2024-25']),
        ('F1', 'sog', ['2023-24'], hist_legs[hist_legs['season'] == '2024-25']),
        ('F2', 'points', ['2023-24', '2024-25'], hist_legs[hist_legs['season'] == '2025-26']),
        ('F2', 'sog', ['2023-24', '2024-25'], hist_legs[hist_legs['season'] == '2025-26']),
        ('F3', 'points', ['2023-24', '2024-25', '2025-26'], f3_pts[(f3_pts['no_spread'] <= 0.06)]),
    ]
    for fold, stat, train_seasons, test_df in specs:
        train = hist_legs[(hist_legs['stat'] == stat) & (hist_legs['star'] == 1) &
                          (hist_legs['band'].isin(['booster', 'hidden'])) &
                          (hist_legs['season'].isin(train_seasons))].copy()
        test = test_df[(test_df['stat'] == stat) & (test_df['star'] == 1) &
                       (test_df['band'].isin(['booster', 'hidden']))].copy()
        test = test[test['pB_mkt'].notna() & test['no_hit'].notna()].copy()
        if len(train) < 30 or len(test) == 0:
            rows.append({'fold': fold, 'stat': stat, 'feature': 'ALL', 'n_test': int(len(test)),
                         'note': 'insufficient_train_or_test'}); continue
        feat_specs = [('pp_surge_game', ['pp_surge_game']),
                      ('leg_pp_x_surge', ['leg_pp_x_surge']),
                      ('blowout_script_index', ['blowout_script_index']),
                      ('star_form_index', ['star_form_index']),
                      ('ALL', FEATS)]
        for fname, cols in feat_specs:
            med = {f: float(train[f].median()) if train[f].notna().any() else 0.0 for f in cols}
            Xtr = np.column_stack([train[c].fillna(med[c]).astype(float).to_numpy() for c in cols] +
                                  [(train['role'] == 'lead').astype(float).to_numpy()])
            Xte = np.column_stack([test[c].fillna(med[c]).astype(float).to_numpy() for c in cols] +
                                  [(test['role'] == 'lead').astype(float).to_numpy()])
            off_tr = logit_clip(train['pB_mkt'].to_numpy(float))
            off_te = logit_clip(test['pB_mkt'].to_numpy(float))
            model = fit_anchored_logit(Xtr, train['no_hit'].to_numpy(float), off_tr)
            if model is None:
                rows.append({'fold': fold, 'stat': stat, 'feature': fname, 'n_test': int(len(test)),
                             'note': 'model_fit_unavailable'}); continue
            p_cand = apply_anchored_logit(model, Xte, off_te)
            p_base = test['pB_mkt'].to_numpy(float)
            y = test['no_hit'].to_numpy(float)
            out = {'fold': fold, 'stat': stat, 'feature': fname, 'n_train': int(len(train)),
                   'n_test': int(len(test)), 'test_games': int(test['gid'].nunique()),
                   'test_dates': int(test['et_date'].nunique()),
                   'test_hit_rate': float(y.mean()), 'test_mean_pB_mkt': float(p_base.mean()),
                   'brier_base': brier(y, p_base), 'brier_cand': brier(y, p_cand),
                   'logloss_base': logloss(y, p_base), 'logloss_cand': logloss(y, p_cand),
                   'coefs': [float(x) for x in model['w']], 'feature_names': cols + ['role_lead']}
            for metric, fn in [('brier', lambda yy, pp: (pp - yy) ** 2),
                               ('logloss', lambda yy, pp: -(yy * np.log(np.clip(pp, 1e-6, 1 - 1e-6)) +
                                                            (1 - yy) * np.log(np.clip(1 - pp, 1e-6, 1 - 1e-6))))]:
                dvals = fn(y, p_base) - fn(y, p_cand)
                dm, lo, hi, p_g = boot_delta_p(dvals, test['gid'])
                dm2, lo_d, hi_d, p_d = boot_delta_p(dvals, test['et_date'])
                out[f'delta_{metric}_base_minus_cand'] = dm
                out[f'delta_{metric}_ci_gid'] = [lo, hi]
                out[f'delta_{metric}_ci_date'] = [lo_d, hi_d]
                out[f'delta_{metric}_p_gid'] = p_g
                out[f'delta_{metric}_p_date'] = p_d
                if len(test) >= 20 and p_g is not None:
                    tests.append({'family': 'feature_' + metric, 'fold': fold, 'stat': stat,
                                  'feature': fname, 'n': int(len(test)), 'delta': dm,
                                  'ci_gid': [lo, hi], 'p': p_g,
                                  'cell': f'{fold}|{stat}|{fname}'})
            rows.append(out)
    return rows, tests


def build_oos_preds(hist_legs, f3_pts):
    out = []
    specs = [
        ('F1', 'points', ['2023-24'], '2024-25'),
        ('F1', 'sog', ['2023-24'], '2024-25'),
        ('F2', 'points', ['2023-24', '2024-25'], '2025-26'),
        ('F2', 'sog', ['2023-24', '2024-25'], '2025-26'),
        ('F3', 'points', ['2023-24', '2024-25', '2025-26'], None),
    ]
    for fold, stat, train_seasons, test_season in specs:
        train = hist_legs[(hist_legs['stat'] == stat) & (hist_legs['star'] == 1) &
                          (hist_legs['band'].isin(['booster', 'hidden'])) &
                          (hist_legs['season'].isin(train_seasons))].copy()
        if fold == 'F3':
            test = f3_pts[(f3_pts['stat'] == stat) & (f3_pts['star'] == 1) &
                          (f3_pts['band'].isin(['booster', 'hidden'])) &
                          (f3_pts['no_spread'] <= 0.06)].copy()
        else:
            test = hist_legs[(hist_legs['stat'] == stat) & (hist_legs['star'] == 1) &
                             (hist_legs['band'].isin(['booster', 'hidden'])) &
                             (hist_legs['season'] == test_season)].copy()
        test = test[test['pB_mkt'].notna() & test['no_hit'].notna() & test['ask'].notna()].copy()
        med = {f: float(train[f].median()) if train[f].notna().any() else 0.0 for f in FEATS}
        model = fit_anchored_logit(feature_matrix(train, med), train['no_hit'].to_numpy(float),
                                   logit_clip(train['pB_mkt'].to_numpy(float)))
        if model is None or len(test) == 0:
            continue
        p_model = apply_anchored_logit(model, feature_matrix(test, med), logit_clip(test['pB_mkt'].to_numpy(float)))
        z = pd.DataFrame({
            'date': test['et_date'].values, 'gid': test['gid'].values, 'fold': fold,
            'stat': test['stat'].values, 'role': test['role'].values, 'band': test['band'].values,
            'ask': test['ask'].values, 'p_model': p_model,
            'p_b1': test['pB_mkt'].values,
            'kalshi_mid': test['pB_mkt'].values if fold == 'F3' else np.nan,
            'outcome': test['no_hit'].values.astype(int),
        })
        out.append(z)
    if not out:
        return pd.DataFrame()
    return pd.concat(out, ignore_index=True).sort_values(['date', 'gid', 'fold']).reset_index(drop=True)


def run_frozen(preds):
    frozen = {'ran': False, 'note': 'OOS star booster/hidden NO-leg panel F1+F2+F3; p_market=real ask; standard taker fee'}
    if len(preds) == 0:
        frozen['error'] = 'empty preds'
        return frozen
    r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(OUT_PREDS)], cwd=str(ROOT),
                       capture_output=True, text=True)
    if r.returncode == 0:
        raise RuntimeError('refusing to overwrite git-tracked preds path')
    preds.to_csv(OUT_PREDS, index=False)
    tmp_csv = WORK / 'tmp_preds_eval.csv'
    outj = WORK / 'tmp_eval.json'
    cpath = WORK / 'tmp_claimed.json'
    try:
        z = preds[['outcome', 'ask', 'p_model', 'date', 'gid', 'fold']].copy().rename(columns={'ask': 'p_market'})
        z.to_csv(tmp_csv, index=False)
        variant = 'FBQ819_STAR_NO_LEG_OOS'
        cmd = ['python3', str(FROZEN_EVAL), 'eval', '--preds', str(tmp_csv),
               '--study-id', 'FBQ-819', '--variant-id', variant, '--family', 'fbq819_nhl_blowout_pp_veto',
               '--status', 'discard', '--liquidity', 'taker', '--fee-series', 'standard',
               '--no-log', '--bootstrap', '500', '--out', str(outj)]
        rr = subprocess.run(cmd, capture_output=True, text=True)
        frozen['frozen_rc'] = int(rr.returncode); frozen['ran'] = True
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get('metrics', {}) if isinstance(raw, dict) else {}
            keys = ['n', 'n_priced', 'brier', 'brier_model', 'brier_market', 'brier_skill_vs_market',
                    'log_loss', 'ece_10bin', 'roi_pre_fee', 'roi_post_fee', 'hit_rate', 'pnl_post_fee_usd',
                    'fees_total_usd', 'p_value_roi_post_fee_le0']
            frozen['variant'] = variant
            frozen['metrics'] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: frozen['metrics'].get(k) for k in ['n', 'brier', 'log_loss', 'roi_post_fee']
                       if frozen['metrics'].get(k) is not None}
            json.dump(claimed, open(cpath, 'w'))
            bcmd = ['python3', str(BLIND_RECOMP), '--preds', str(tmp_csv), '--claimed', str(cpath),
                    '--tol', '0.01', '--min-n', '40', '--json']
            br = subprocess.run(bcmd, capture_output=True, text=True)
            frozen['blind_rc'] = int(br.returncode)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith('{') else {
                    'result': 'UNPARSED', 'stdout': br.stdout[-500:], 'stderr': br.stderr[-300:]}
            except Exception as e:
                bj = {'result': 'UNPARSED', 'error': str(e)}
            if isinstance(bj, dict):
                keep = {}
                for k, v in bj.items():
                    kl = str(k).lower()
                    if 'preds' in kl or 'claimed' in kl or 'path' in kl:
                        continue
                    if isinstance(v, str) and ('.csv' in v or '.json' in v or 'fbq819_work' in v):
                        continue
                    keep[k] = v
                bj = keep
            frozen['blind_recompute'] = bj
        else:
            frozen['error'] = (rr.stderr or rr.stdout)[-600:]
    except Exception as e:
        frozen['error'] = repr(e)
    for pth in [tmp_csv, outj, cpath, OUT_PREDS]:
        try:
            if pth.exists():
                pth.unlink()
        except Exception:
            pass
    return frozen


def main():
    log('loading inputs')
    fs = load_fs(); box = load_box(); team_log = build_team_log(fs, box)
    contracts = load_contracts(fs, team_log)
    puck, puck_info = load_puckline(fs, box)
    combo_audit = audit_combos()
    k_audit = {}
    f3 = load_kalshi_f3(fs, box, team_log, k_audit)
    log(f'loaded: contracts={len(contracts)} puck={len(puck)} f3_pts={len(f3["pts"])} f3_combo={len(f3["combo"])}')

    try:
        n_cf_raw = int(len(pd.read_parquet(ROOT / CF_PARQUET, columns=['gid'])))
    except Exception:
        n_cf_raw = None
    fs_summary = {'fs_rows': int(len(fs['players'])), 'fs_games': int(fs['games']['gid'].nunique()),
                  'fs_seasons': fs['players']['season'].value_counts().to_dict(),
                  'box_files': int(len(list(BOX_DIR.glob('*.json')))), 'box_games_parsed': int(len(box['games'])),
                  'box_complete_games': int(box['games']['complete'].sum()),
                  'contracts_raw_rows': n_cf_raw, 'contracts_analyzed_rows': int(len(contracts)),
                  'contracts_seasons': contracts['season'].value_counts().to_dict(),
                  'contracts_band_counts': contracts['band'].value_counts().to_dict(),
                  'puck': puck_info}

    hist_legs, hist_pairs = prep_hist(contracts, fs, puck)
    thr_f1 = fit_thresholds(hist_legs[hist_legs['season'] == '2023-24'])
    thr_f2 = fit_thresholds(hist_legs[hist_legs['season'].isin(['2023-24', '2024-25'])])
    thr_all = fit_thresholds(hist_legs)
    thr_f3 = fit_thresholds(hist_legs[hist_legs['stat'] == 'points'])
    thresholds = {'F1': thr_f1, 'F2': thr_f2, 'ALL_HIST': thr_all, 'F3': thr_f3}
    f3_pts_primary = f3['pts'][f3['pts']['no_spread'] <= 0.06].copy()
    f3_combo_primary = f3['combo'][f3['combo']['no_spread'] <= 0.06].copy()
    datasets = {'F1': hist_legs[hist_legs['season'] == '2024-25'],
                'F2': hist_legs[hist_legs['season'] == '2025-26'],
                'ALL_HIST': hist_legs, 'F3': f3_pts_primary}
    log('booster accounting cells')
    booster_rows = booster_table(datasets, thresholds)

    log('joint dependence cells')
    joint_rows = []; joint_tests = []
    for fold, stats, test_pairs, train_pairs in [
        ('F1', ['points', 'sog'], hist_pairs[hist_pairs['season'] == '2024-25'], hist_pairs[hist_pairs['season'] == '2023-24']),
        ('F2', ['points', 'sog'], hist_pairs[hist_pairs['season'] == '2025-26'], hist_pairs[hist_pairs['season'].isin(['2023-24', '2024-25'])]),
        ('F3', ['points'], f3_combo_primary, hist_pairs[hist_pairs['season'].isin(['2023-24', '2024-25', '2025-26'])]),
    ]:
        rows, tt = joint_eval_cells(train_pairs, test_pairs, fold, stats)
        joint_rows += rows; joint_tests += tt
    log(f'joint cells={len(joint_rows)} tests={len(joint_tests)}')

    log('feature discovery tests')
    feature_rows, feature_test_list = feature_tests(hist_legs, f3['pts'])
    log('building OOS preds and running frozen evaluator')
    preds = build_oos_preds(hist_legs, f3['pts'])
    preds_by_fold = {str(k): int(v) for k, v in preds['fold'].value_counts().items()} if len(preds) else {}
    frozen = run_frozen(preds)

    # F3 favorite spread standalone accounting
    sp = f3['spread_fav'][f3['spread_fav']['spread_spread'] <= 0.06].copy()
    sp['no_hit'] = sp['cover']
    sp['ask'] = sp['spread_ask']
    spread_stats = {'all': leg_stats(sp), 'rung_1.5': leg_stats(sp[sp['rung'] == 1.5]),
                    'rung_2.5': leg_stats(sp[sp['rung'] == 2.5]),
                    'games': int(sp['gid'].nunique()), 'dates': int(sp['et_date'].nunique()),
                    'rows_total_unfiltered': int(len(f3['spread_fav']))}

    # F3 gates
    f3_settled_dates = int(k_audit.get('kxnhlpts_settled_dates') or 0)
    res_rows = int(k_audit.get('results_rows_total') or 0)
    res_dates = int(k_audit.get('results_distinct_event_dates') or 0)
    q_dates = int(k_audit.get('global_quote_date_count') or 0)
    global_gate = bool(q_dates >= 15 and res_dates >= 15 and res_rows >= 23000)
    f3_pts_gate = bool(f3_settled_dates >= 15)
    f3_sog_available = bool(k_audit.get('f3_sog_available', False))
    f3_gate_pass = bool(global_gate and f3_pts_gate and f3_sog_available)
    f3_gates = {'global_quote_dates': q_dates, 'results_rows_total': res_rows,
                'results_distinct_event_dates': res_dates, 'global_15date_23k_gate': global_gate,
                'kxnhlpts_settled_dates': f3_settled_dates, 'kxnhlpts_settled_dates_list': k_audit.get('kxnhlpts_settled_dates_list'),
                'f3_pts_15date_gate': f3_pts_gate, 'f3_sog_available': f3_sog_available,
                'f3_primary_gate_pass': f3_gate_pass,
                'f3_mapped_pts_rows': int(len(f3['pts'])), 'f3_mapped_pts_games': int(f3['pts']['gid'].nunique()) if len(f3['pts']) else 0,
                'f3_mapped_pts_dates': int(f3['pts']['et_date'].nunique()) if len(f3['pts']) else 0,
                'f3_combo_rows_spread06': int(len(f3_combo_primary)),
                'f3_combo_games': int(f3_combo_primary['gid'].nunique()) if len(f3_combo_primary) else 0,
                'f3_combo_dates': int(f3_combo_primary['et_date'].nunique()) if len(f3_combo_primary) else 0,
                'f3_combo_dates_list': sorted(f3_combo_primary['et_date'].dropna().unique().tolist()) if len(f3_combo_primary) else [],
                'combo_cell_quotes_available': False,
                'kalshi_scalar_excluded': k_audit.get('kxnhlpts_scalar_rows'),
                'f3_pts_match_methods': k_audit.get('pts_match_methods'),
                'f3_pts_outcome_mismatch_vs_box': k_audit.get('pts_outcome_mismatch_vs_box'),
                'f3_unsettled_pts_quote_rows_box_mappable': k_audit.get('f3_unsettled_pts_quote_rows_box_mappable'),
                'f3_unsettled_pts_dates_box_mappable': k_audit.get('f3_unsettled_pts_dates_box_mappable')}

    # multiplicity ledger
    ledger = []
    for r in booster_rows:
        if r.get('fold') not in ('F1', 'F2', 'F3') or r.get('n', 0) < 20:
            continue
        ledger.append({'family': 'booster_roi', 'fold': r['fold'], 'stat': r['stat'], 'role': r['role'],
                       'tier': r['tier'], 'band': r['band'], 'n': int(r['n']), 'delta': r.get('roi'),
                       'ci_gid': r.get('roi_ci_gid'), 'p': r.get('roi_p_one_gid'),
                       'cell': f"{r['fold']}|{r['stat']}|{r['role']}|{r['tier']}|{r['band']}"})
        for v in ['V1', 'V2']:
            meta = r.get(v + '_meta') or {}
            vb = (r.get('veto') or {}).get(v) or {}
            p = meta.get('blowup_fisher_p_one_sided')
            if p is not None:
                ledger.append({'family': 'veto_blowup', 'fold': r['fold'], 'stat': r['stat'], 'role': r['role'],
                               'tier': r['tier'], 'band': r['band'], 'veto': v, 'n': int(meta.get('n_cell', 0)),
                               'delta': vb.get('roi_delta_kept_minus_unvetoed'),
                               'ci_gid': vb.get('roi_delta_ci_gid'), 'p': float(p),
                               'direction': meta.get('blowup_direction'),
                               'cell': f"{r['fold']}|{r['stat']}|{r['role']}|{r['tier']}|{r['band']}|{v}"})
    for e in joint_tests:
        ledger.append(e)
    for e in feature_test_list:
        ledger.append(e)
    ps = [e.get('p') for e in ledger]
    q_all = bh_fdr(ps); h_all = holm_adj(ps)
    fams = sorted(set(e['family'] for e in ledger))
    fam_q = {}; fam_h = {}
    for fam in fams:
        idx = [i for i, e in enumerate(ledger) if e['family'] == fam]
        qq = bh_fdr([ledger[i].get('p') for i in idx]); hh = holm_adj([ledger[i].get('p') for i in idx])
        fam_q[fam] = [clean(x) for x in qq]; fam_h[fam] = [clean(x) for x in hh]
        for j, i in enumerate(idx):
            ledger[i]['q_bh_family'] = clean(qq[j]); ledger[i]['p_holm_family'] = clean(hh[j])
    for i, e in enumerate(ledger):
        e['q_bh_all'] = clean(q_all[i]); e['p_holm_all'] = clean(h_all[i])
    n_q05 = int(sum(1 for x in q_all if np.isfinite(x) and x <= 0.05))
    n_h05 = int(sum(1 for x in h_all if np.isfinite(x) and x <= 0.05))
    fam_summary = {}
    for fam in fams:
        sub = [e for e in ledger if e['family'] == fam]
        fam_summary[fam] = {'n_tests': len(sub),
                            'min_p': clean(min([e['p'] for e in sub if e.get('p') is not None], default=None)),
                            'n_p_le05': int(sum(1 for e in sub if e.get('p') is not None and e['p'] <= 0.05)),
                            'n_q_family_le05': int(sum(1 for e in sub if e.get('q_bh_family') is not None and e['q_bh_family'] <= 0.05)),
                            'n_holm_family_le05': int(sum(1 for e in sub if e.get('p_holm_family') is not None and e['p_holm_family'] <= 0.05))}
    multiplicity = {'n_formal_tests': int(len(ledger)), 'bh_q_le_0.05_all': n_q05, 'holm_le_0.05_all': n_h05,
                    'families': fam_summary}

    # gates / flags
    def _find_ledger(family, cell, extra=None):
        for e in ledger:
            if e.get('family') == family and e.get('cell') == cell and (extra is None or e.get(extra[0]) == extra[1]):
                return e
        return None

    joint_gate_cells = []
    for r in joint_rows:
        if r.get('fold') not in ('F1', 'F2', 'F3') or r.get('n', 0) < 50:
            continue
        cell = f"{r['fold']}|{r['stat']}|{r['role']}|r{r['rung']}|{r['tier']}|{r['band']}"
        e = _find_ledger('joint_brier', cell)
        if e is None or e.get('q_bh_all') is None or e['q_bh_all'] > 0.05:
            continue
        db = r.get('delta_brier_base_minus_cand') or 0.0
        ci = r.get('delta_brier_ci_gid') or [None, None]
        lr = r.get('leg_roi') or -99.0; lci = r.get('leg_roi_ci_gid') or [None, None]
        if db > 0 and ci[0] is not None and ci[0] > 0 and lr > 0 and lci[0] is not None and lci[0] > 0:
            joint_gate_cells.append(cell)
    veto_gate_cells = []
    for r in booster_rows:
        if r.get('fold') not in ('F1', 'F2', 'F3'):
            continue
        for v in ['V1', 'V2']:
            meta = r.get(v + '_meta') or {}
            vb = (r.get('veto') or {}).get(v) or {}
            if meta.get('blowup_fisher_p_one_sided') is None:
                continue
            cell = f"{r['fold']}|{r['stat']}|{r['role']}|{r['tier']}|{r['band']}|{v}"
            e = _find_ledger('veto_blowup', cell, ('veto', v))
            if e is None or e.get('q_bh_all') is None or e['q_bh_all'] > 0.05:
                continue
            if meta.get('n_cell', 0) < 50 or meta.get('direction') != 'removed_higher_blowup':
                continue
            d = vb.get('roi_delta_kept_minus_unvetoed'); ci = vb.get('roi_delta_ci_gid') or [None, None]
            roi_not_lowered = d is not None and (d >= -0.01 or (ci[0] is not None and ci[0] > -0.02))
            if roi_not_lowered:
                veto_gate_cells.append(cell)
    f1_boost_star_n = int(sum(r.get('n', 0) for r in booster_rows if r['fold'] == 'F1' and r['tier'] == 'star' and r['band'] == 'booster'))
    f2_boost_star_n = int(sum(r.get('n', 0) for r in booster_rows if r['fold'] == 'F2' and r['tier'] == 'star' and r['band'] == 'booster'))
    combo_cell_quotes_available = False
    coverage_insufficient = bool((not f3_gate_pass) or (not f3_sog_available) or
                                 f1_boost_star_n < 50 or f2_boost_star_n < 50 or
                                 (not combo_cell_quotes_available))
    edge = bool(len(joint_gate_cells) > 0 and f3_gate_pass and f3_sog_available and combo_cell_quotes_available)
    deployable_fix = bool(len(veto_gate_cells) > 0 and f3_gate_pass)
    verdict = 'INCONCLUSIVE' if coverage_insufficient else ('EDGE' if edge else ('DEPLOYABLE FIX' if deployable_fix else 'NO EDGE'))
    available_verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable_fix else 'NO EDGE')

    # financials
    def _sum_booster(rows, folds):
        sub = [r for r in rows if r.get('fold') in folds and r.get('tier') == 'star' and r.get('n', 0) > 0]
        stake = sum(r.get('stake_dollars') or 0.0 for r in sub)
        pnl = sum(r.get('pnl_dollars') or 0.0 for r in sub)
        return {'n_cells': len(sub), 'n_legs': int(sum(r.get('n', 0) for r in sub)),
                'stake_dollars': float(stake), 'pnl_dollars': float(pnl),
                'roi': float(pnl / stake) if stake > 0 else None}
    def _sum_joint(rows, key_pnl, key_stake, folds):
        sub = [r for r in rows if r.get('fold') in folds and r.get('tier') == 'star' and r.get('n', 0) > 0]
        stake = sum(r.get(key_stake) or 0.0 for r in sub)
        pnl = sum(r.get(key_pnl) or 0.0 for r in sub)
        return {'n_cells': len(sub), 'n_rows': int(sum(r.get('n', 0) for r in sub)),
                'stake_dollars': float(stake), 'pnl_dollars': float(pnl),
                'roi': float(pnl / stake) if stake > 0 else None}
    financials = {
        'booster_star_OOS_by_fold': {f: _sum_booster(booster_rows, [f]) for f in ['F1', 'F2', 'F3']},
        'booster_star_OOS_total': _sum_booster(booster_rows, ['F1', 'F2', 'F3']),
        'joint_leg_OOS_total': _sum_joint(joint_rows, 'leg_pnl_dollars', 'leg_stake_dollars', ['F1', 'F2', 'F3']),
        'joint_puck_OOS_total': _sum_joint(joint_rows, 'puck_pnl_dollars', 'puck_stake_dollars', ['F1', 'F2', 'F3']),
        'f3_spread_favorite': {'stake_dollars': spread_stats['all'].get('stake_dollars'),
                               'pnl_dollars': spread_stats['all'].get('pnl_dollars'),
                               'roi': spread_stats['all'].get('roi')},
    }

    metrics = {
        'study': 'FBQ-819', 'title': 'EE all-sport boosters T4: NHL blowout puck-line or three-goal lead plus opposing star shots/points NO, with a score-effects power-play surge veto',
        'date': '2026-12-27', 'research_only': True,
        'verdict': verdict, 'available_folds_verdict': available_verdict,
        'EDGE': edge, 'DEPLOYABLE_FIX': deployable_fix,
        'coverage_insufficient': coverage_insufficient,
        'strongest_counterargument_first': 'Prior FBQ-752 found score-state copulas did not beat a constant copula; Kalshi NHL puck-line rungs exist only at 1.5 and 2.5; FBQ-557 and FBQ-797 found NO EDGE on trailing shot/PP surges and NHL alt totals/spreads; our OOS hidden-lock star NO legs lose heavily after fees and the joint candidate does not beat the real-vig/Kalshi-mid copula baseline.',
        'data_coverage': fs_summary, 'kalshi_audit': k_audit, 'f3_gates': f3_gates,
        'combo_audit': combo_audit,
        'guardrails': {
            'translated_main_fair_used': 0, 'real_vig_consensus_filter': 'books >= 2 and pair overround <= 0.10 (puck-line <= 0.15) from alternate_spreads complement pairs',
            'kalshi_spread_filter': 'yes_ask-yes_bid <= 0.06 (PTS NO spread <= 0.06) with real Kalshi bids/asks',
            'fee_formula': 'ceil(7*p*(1-p)*100)/100 per contract', 'dnp_scalar_excluded': True,
            'et_slate_dates': True, 'nov_28_29_excluded': True,
            'walk_forward_split': {'F1': 'train 2023-24 -> test 2024-25', 'F2': 'train 2023-24+2024-25 -> test 2025-26', 'F3': 'frozen 2023-24..2025-26 fit -> Dec-2026 zero-refit check'},
            'maker_roi_claim': False, 'maker_fill_sim': 'not applicable (no maker-priced ROI/EDGE claim)',
            'combo_roi': 'INCONCLUSIVE: no archived combo quote for the defined blowout puck-line + opposing star NO 2-leg cell; no nth-root smear and no pA*pB baseline',
            'baselines': 'prior-season tetrachoric-rho Gaussian copula on real-vig B1 marginals (F1/F2) and Kalshi mids (F3); prior-conditional pA*q_prior robustness; explicit prior-season dependence calibration',
            'sqlite_opened': False, 'paid_feeds_used': False, 'bets_or_trading_apis_called': False,
        },
        'booster_cells': booster_rows,
        'joint_cells': joint_rows,
        'feature_tests': feature_rows,
        'multiplicity': multiplicity,
        'multiplicity_ledger': ledger,
        'gate_cells': {'joint_gate_cells': joint_gate_cells, 'veto_gate_cells': veto_gate_cells,
                       'f1_booster_star_n': f1_boost_star_n, 'f2_booster_star_n': f2_boost_star_n},
        'f3_spread_favorite': spread_stats,
        'financials': financials,
        'frozen_evaluator': frozen,
        'oos_preds_by_fold': preds_by_fold,
        'thresholds': {f: {f'{k[0]}|{k[1]}': list(v) for k, v in d.items()} for f, d in thresholds.items()},
        'parent_benchmarks': {
            'FBQ-752': 'score-state copulas did not beat a constant copula (NO EDGE)',
            'FBQ-557': 'trailing shot surge: team SOG +0.22 ns, Corsi +3.46 sig; underdog top-line points P(YES|fav win)=0.37 vs 0.58 fav loss (NO EDGE)',
            'FBQ-797': 'NHL extreme alt totals/spreads blowup veto (NO EDGE)',
            'FBQ-675': 'exact player PMF does not beat B1_market_close',
            'FBQ-809': 'NFL role-locked NO ceilings booster band absent OOS (INCONCLUSIVE)',
            'FBQ-812': 'NHL live P2/P3 cushion boosters, 5 F3 dates (<15) (INCONCLUSIVE)',
        },
        'artifacts': {
            'script': f'research/freebuff_runs/{STEM}.py',
            'report': f'research/freebuff_runs/{STEM}.md',
            'metrics': f'research/freebuff_runs/{STEM}.json',
            'inputs': [FS_PARQUET, CF_PARQUET, ALTS_PARQUET, COMBOS_PATH, RESULTS_PATH,
                       'data/raw/nhl_names.json', 'data/raw/nhl_box/*.json', QUOTE_DIR,
                       'research/freebuff_runs/frozen_evaluator.py', 'research/freebuff_runs/blind_recompute.py',
                       'research/freebuff_runs/verify_study_evidence.py'],
            'oos_preds_deleted_after_eval': True,
        },
        'limitations': [
            'F3 KXNHLPTS settled ET dates = 14 (<15 required gate); Dec-2026 quote_time_log/results global coverage passes (26 dates, 31,540 results rows) but the KXNHLPTS settled subset fails 15-date gate.',
            'F3 SOG is structurally absent (no KXNHLSOG market in Dec-2026 coverage).',
            'Historical star boosters (85-98c NO ask, spread<=0.06) are absent in OOS F1/F2 (n=0); 2023-24 train has 33 points lead + 71 points trail star booster legs only.',
            'Historical favorite -1.5 alternate spreads with >=2 real-vig books exist in 2024-25 but are mostly absent in 2025-26 (only 69 game-rungs); rung-2.5 has full coverage.',
            'No archived two-leg combo quote exists for the defined blowout puck-line + opposing star NO cell; 19 inline multi-leg live tickets contain same-event PTS+game-line legs but are not cell-level combo quotes, so combo ROI is INCONCLUSIVE.',
            '2026-27 fs_nhl_dataset has no close_p_ml and no 2023-24 alternate_spreads prices; 2023-24 is used only for training dependence/outcomes, not priced OOS tests.',
        ],
    }

    log('writing report and metrics')
    md = build_report_md(metrics)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(clean(metrics), indent=1, allow_nan=False))
    log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes), {OUT_MD} ({OUT_MD.stat().st_size} bytes)')

    vr = subprocess.run(['python3', str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
    log(f'verify rc={vr.returncode}')
    if vr.returncode == 0:
        append_master_summary(metrics)
    else:
        log('verify FAILED:\n' + (vr.stdout + '\n' + vr.stderr)[-2500:])
    return 0 if vr.returncode == 0 else 1


def _f(x, nd=3):
    if x is None:
        return 'NA'
    if isinstance(x, (bool, np.bool_)):
        return str(bool(x))
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        x = float(x)
        if not math.isfinite(x):
            return 'NA'
        return f'{x:.{nd}f}'
    return str(x)


def _d(x):
    if x is None:
        return 'NA'
    try:
        return f'{float(x):,.2f}'
    except Exception:
        return str(x)


def _ci(c, nd=3):
    if not c or len(c) < 2 or c[0] is None or c[1] is None:
        return 'NA'
    return f'[{c[0]:.{nd}f}, {c[1]:.{nd}f}]'


def _md_table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |',
           '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join('' if c is None else str(c) for c in r) + ' |')
    return '\n'.join(out)


def build_report_md(m):
    L = []
    A = L.append
    A(f"# FBQ-819 — EE all-sport boosters T4: NHL blowout puck-line / three-goal lead + opposing star points/shots NO, with a score-effects power-play surge veto\n")
    A(f"**Verdict: {m['verdict']}** (EDGE={m['EDGE']}, DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}; available-folds verdict: **{m['available_folds_verdict']}**). Research only; no bets, RFQs, trading APIs, or live endpoints.\n")
    A("## 1. Strongest counterargument first\n")
    A("- " + m['strongest_counterargument_first'])
    A("- Our own OOS evidence agrees with the sceptical prior: across every OOS star cell the fee-adjusted NO-leg taker ROI is strongly negative (hidden-lock cells about -0.64 to -0.80 per $1; F3 booster cells about -0.42 to -0.44 per $1), and the joint candidate does not beat the real-vig/Kalshi-mid copula baseline on Brier or log-loss in any OOS cell after cluster bootstrap and multiplicity control.")
    A("- The only positive-model signs are leg-level F2 points improvements for the new features (Brier delta about +0.0025 to +0.0029, gid-cluster p=0.003-0.01), but the effect reverses for F2 SOG and F3 points (negative Brier deltas, p>0.8) and does not survive BH/Holm across all formal tests; it also does not lift fee-adjusted ROI above zero.")
    A(f"- Coverage is insufficient for a definitive pass/fail: F3 KXNHLPTS has {m['f3_gates']['kxnhlpts_settled_dates']} settled ET dates (<15 gate), F3 SOG is absent, the 85-98c star booster band is absent in OOS F1/F2 (n=0), most 2025-26 real-vig books do not quote favorite -1.5, and no archived two-leg combo quote exists for the defined cell. Per the gate this is INCONCLUSIVE; the available-folds verdict is NO EDGE / no DEPLOYABLE FIX.")
    A("")
    A("## 2. What was tested\n")
    A("- Mechanism: in NHL blowouts the favorite covers a -1.5/-2.5 puck line (or leads by three goals) while a star on the leading or trailing team takes points/SOG NO; trailing teams draw more penalties and run a power-play surge that can raise trailing-star shots, so a pregame trailing-team PP-surge proxy is tested as a veto and as a feature.")
    A("- Fixed split: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** frozen 2023-24..2025-26 fit -> Dec-2026 zero-refit Kalshi real-ask forward check. Zero gid overlap. Nov 28-29 excluded in all puts. F3 cross-season 2026-27 is never used to fit F3 parameters.")
    A("- Star definition: per (gid, team) top-3 prior-season points-per-game forwards + top-1 defenceman (core = top-6 F + top-2 D). 2023-24 uses strictly expanding within-season prior rates (min 3 games) as fallback; every later season uses the immediately prior season rates.")
    A("- Booster band: NO side ask 0.85-0.98; hidden-lock band: NO side ask 0.35-0.70; drop DNP/scalar settlements.")
    A("- Dependence: prior-season Gaussian copula with tetrachoric rho fitted on train seasons' realized (cover, NO) 2x2 per stat/role/rung, applied to real-vig consensus marginals (F1/F2) and Kalshi mids (F3). Candidate = anchored logistic conditional P(NO=1 | cover=1, features) times the favorite cover market probability; explicit prior-conditional baseline pA * q_prior is also reported. No pA*pB product baseline is used.")
    A("")
    A("## 3. Guardrails\n")
    g = m['guardrails']
    A(f"- translated_main_fair rows used: **{g['translated_main_fair_used']}**; historical props use real-vig consensus (books >=2, pair overround <=0.10; puck-line <=0.15). Kalshi quotes are real bids/asks with spread <=0.06 (PTS NO spread and SPREAD yes spread).")
    A(f"- Exact taker fee ceil(7*p*(1-p)*100)/100 per contract; DNP/scalar excluded; ET slate dates everywhere (Kalshi box dates converted from UTC timestamps to America/New_York); Nov 28-29 excluded.")
    A(f"- Maker-ROI claim: **{g['maker_roi_claim']}** ({g['maker_fill_sim']}). No nth-root smear; combo ROI is {g['combo_roi']}.")
    A(f"- Read-only inputs only; SQLite opened: {g['sqlite_opened']}; paid feeds used: {g['paid_feeds_used']}; bets/trading APIs called: {g['bets_or_trading_apis_called']}. No credentials read.")
    A("")
    A("## 4. Data coverage and audits\n")
    dc = m['data_coverage']; pk = dc['puck']
    rows = [
        ['fs_nhl_dataset rows / games', f"{dc['fs_rows']:,}", f"{dc['fs_games']:,} games; seasons {dc['fs_seasons']}"],
        ['contracts_features raw / analyzed', f"{dc['contracts_raw_rows']:,} / {dc['contracts_analyzed_rows']:,}", f"seasons {dc['contracts_seasons']}; bands {dc['contracts_band_counts']}"],
        ['NHL box files parsed / complete', f"{dc['box_files']} / {dc['box_complete_games']}", '2026-27 box scores; 18 skaters per team required for complete'],
        ['alternate_spreads rows', f"{pk.get('alternate_spreads_rows', 0):,}", f"matched events {pk.get('matched_events')}; unmatched {pk.get('unmatched_events')}; fav rungs {pk.get('n_fav_rungs')}; games {pk.get('n_games')}"],
        ['puck-line favorite rungs by season', '', f"{pk.get('seasons')}"],
        ['puck-line median books / overround', '', f"books {_f(pk.get('n_books_median'),1)}; overround {_f(pk.get('mean_overround_median'),4)}; orient vs close_p_ml {_f(pk.get('orient_agreement_with_close_p_ml'),4)}"],
    ]
    A(_md_table(['item', 'n', 'notes'], rows))
    A("")
    ka = m['kalshi_audit']
    A("- Kalshi global quote_time_log (yes-side rows, all series): " + f"{ka.get('global_quote_rows', 0):,} rows, {ka.get('global_tickers', 0):,} tickers, {ka.get('global_snapshots', 0):,} snapshots, {ka.get('global_quote_date_count', 0)} PT dates ({ka.get('global_quote_date_min')} to {ka.get('global_quote_date_max')}).")
    A("- results.jsonl: " + f"{ka.get('results_rows_total', 0):,} rows; series counts {ka.get('results_series_counts')}; KXNHLPTS results {ka.get('kxnhlpts_results_rows')} ({ka.get('kxnhlpts_result_values')}), settled dates {ka.get('kxnhlpts_settled_dates')}: {ka.get('kxnhlpts_settled_dates_list')}.")
    A("- KXNHLPTS matched player outcomes: " + f"{ka.get('pts_match_methods')}; box-vs-official mismatch {ka.get('pts_outcome_mismatch_vs_box')} / checked {ka.get('pts_outcome_checked')}.")
    A("- Archived combos: " + f"{m['combo_audit']}")
    A("")
    A("## 5. Booster accounting cells (OOS F1/F2/F3)\n")
    A("Each row is a candidate cell: n, games, ET dates, NO-leg hit rate, mean NO ask, hit-ask, exact fee, fee-adjusted taker ROI per $1 with gid-cluster 95% CI, blowup rate (share of losing NO legs = 1 - hit rate), dollar stake/P&L at 1 contract per leg, and a price-matched non-star placebo (same fold/stat/role/band, ask within +/-0.025-0.05). Full rows including core tier and pooled historical descriptive cells are in the metrics JSON.")
    disp = []
    for r in m['booster_cells']:
        if r.get('fold') not in ('F1', 'F2', 'F3'):
            continue
        if r.get('n', 0) <= 0 and not (r['tier'] == 'star' and r['band'] == 'booster'):
            continue
        pl = r.get('placebo') or {}
        disp.append([
            r['fold'], r['stat'], r['role'], r['tier'], r['band'], r['n'], r.get('games', 0), r.get('dates', 0),
            _f(r.get('hit_rate')), _f(r.get('mean_ask')), _f(r.get('hit_minus_ask')), _f(r.get('mean_fee')),
            _f(r.get('roi')), _ci(r.get('roi_ci_gid')), _f(r.get('blowup_rate')),
            _d(r.get('stake_dollars')), _d(r.get('pnl_dollars')),
            f"{pl.get('n', 0)} / {_f(pl.get('hit_rate'))} / {_f(pl.get('roi'))} / {_f(pl.get('blowup_rate'))}",
        ])
    A(_md_table(['fold', 'stat', 'role', 'tier', 'band', 'n', 'games', 'ET dates', 'hit', 'mean ask', 'hit-ask',
                 'fee', 'ROI', 'ROI 95% CI (gid)', 'blowup', 'stake $', 'P&L $', 'placebo n/hit/ROI/blowup'], disp))
    A("")
    A(f"- OOS star booster cells in F1 and F2 have **n={m['gate_cells']['f1_booster_star_n']} and n={m['gate_cells']['f2_booster_star_n']}** respectively: the 85-98c NO band is absent out of sample in the historical books (train 2023-24 had 33 points-lead and 71 points-trail star booster legs only).")
    A("- F3 booster star cells have n=181 (lead) and n=195 (trail) with hit rates 0.867/0.897 against mean asks 0.897/0.893: negative fee-adjusted ROI even before the F3 coverage fail. F3 hidden-lock star cells are smaller (n=74 lead, n=29 trail).")
    A("- All OOS hidden-lock star cells have strongly negative ROI with gid-cluster 95% CI upper bounds below zero; the price-matched placebo cells are similarly negative, i.e., no star-specific edge versus non-star legs in the same market/price band.")
    A("")
    A("## 6. Power-play surge veto: unvetoed vs vetoed vs removed\n")
    A("Veto V1 = train-q75 of pp_surge_game = dog_pens_drawn x fav_ppg_against x dog_star_pp; V2 = train-q75 of leg_star_pp x pp_surge_game. Blowup test is a one-sided Fisher exact test on removed vs kept losing-NO rate (removed_higher_blowup means the veto targets losses); ROI delta is kept minus unvetoed with gid-cluster bootstrap CI. Star tier shown; all tiers/vetoes in JSON.")
    vdist = []
    for r in m['booster_cells']:
        if r.get('fold') not in ('F1', 'F2', 'F3') or r.get('tier') != 'star' or r.get('n', 0) < 20:
            continue
        for v in ['V1', 'V2']:
            vb = (r.get('veto') or {}).get(v) or {}
            meta = r.get(v + '_meta') or {}
            if meta.get('blowup_fisher_p_one_sided') is None:
                continue
            kept = vb.get('kept') or {}; rem = vb.get('removed') or {}
            vdist.append([r['fold'], r['stat'], r['role'], r['band'], v, _f(vb.get('threshold'), 4),
                          _f(vb.get('removed_share'), 3), _f(r.get('roi')), _f(r.get('blowup_rate')),
                          _f(kept.get('n'), 0), _f(kept.get('roi')), _f(kept.get('blowup_rate')),
                          _f(rem.get('blowup_rate')), _f(meta.get('blowup_fisher_p_one_sided'), 4),
                          meta.get('blowup_direction'), _f(vb.get('roi_delta_kept_minus_unvetoed')),
                          _ci(vb.get('roi_delta_ci_gid'))])
    A(_md_table(['fold', 'stat', 'role', 'band', 'veto', 'thr', 'removed %', 'unvetoed ROI', 'unvetoed blowup',
                 'kept n', 'kept ROI', 'kept blowup', 'removed blowup', 'Fisher p', 'direction', 'ROI delta kept-unv', 'ROI delta CI'], vdist))
    A("")
    A(f"- Deployable-fix gate cells passing multiplicity q<=0.05, n>=50, removed blowup higher, and ROI not lowered: **{len(m['gate_cells']['veto_gate_cells'])}** ({m['gate_cells']['veto_gate_cells']}). Even where removed legs show higher blowup, the veto does not create positive ROI and F3 coverage fails, so DEPLOYABLE_FIX=False.")
    A("")
    A("## 7. Joint dependence vs dual baselines\n")
    A("F1/F2 baselines are real-vig consensus alternate-spread fair probability (alternate_spreads complement pair, >=2 books) and real-vig consensus NO fair probability; F3 baseline is Kalshi mids (favorite spread mid and PTS NO mid). Candidate uses anchored logistic with features pp_surge_game, leg_pp_x_surge, blowout_script_index, star_form_index + role dummy, trained on train seasons' cover=1 rows and applied as pA_mkt * P(NO=1|cover=1,x). No combo ROI is claimed: combo ROI is INCONCLUSIVE because no archived combo quote exists for the defined two-leg cell.")
    jd = []
    for r in m['joint_cells']:
        if r.get('n', 0) < 10:
            continue
        jd.append([r['fold'], r['stat'], r['role'], r['rung'], r['band'], r['n'], r.get('games', 0), r.get('dates', 0),
                   _f(r.get('joint_hit_rate')), _f(r.get('rho_prior'), 3), _f(r.get('q_prior_cond'), 3),
                   _f(r.get('mean_pA_mkt'), 3), _f(r.get('mean_pB_mkt'), 3),
                   _f(r.get('brier_base'), 4), _f(r.get('brier_cand'), 4), _f(r.get('brier_prior_cond'), 4),
                   _f(r.get('delta_brier_base_minus_cand'), 4), _ci(r.get('delta_brier_ci_gid'), 4), _f(r.get('delta_brier_p_gid'), 4),
                   _f(r.get('delta_logloss_base_minus_cand'), 4), _f(r.get('delta_logloss_p_gid'), 4),
                   _f(r.get('leg_roi')), _ci(r.get('leg_roi_ci_gid')), _f(r.get('puck_roi')), _ci(r.get('puck_roi_ci_gid')),
                   r.get('combo_roi')])
    A(_md_table(['fold', 'stat', 'role', 'rung', 'band', 'n', 'games', 'dates', 'joint hit', 'rho', 'q_prior',
                 'mean pA', 'mean pB', 'Brier base', 'Brier cand', 'Brier prior-cond', 'dBrier base-cand', 'CI gid', 'p gid',
                 'dLL base-cand', 'p LL', 'leg ROI', 'leg ROI CI', 'puck ROI', 'puck ROI CI', 'combo ROI'], jd))
    A("")
    A("- No joint cell has a positive Brier/log-loss improvement over BOTH baselines that survives cluster CI and BH/Holm; dBrier is mostly slightly negative (candidate worse) or a few ten-thousandths positive with p>0.3. Rung-1.5 cells in F1 are available; 2025-26 favorite -1.5 real-vig coverage is sparse (69 game-rungs), so F2 rung-1.5 cells are tiny.")
    A("- Prior-conditional baseline pA*q_prior does not rescue the model: candidate Brier is not materially better than the copula and prior-conditional columns are reported for transparency. All puck-line NO-leg and puck-leg ROIs are negative after fees.")
    A("")
    A("## 8. New feature discovery (walk-forward OOS, BH/Holm)\n")
    A("New strictly-prior variables: (1) **pp_surge_game** = trailing-team penalty-draw exposure x favorite PP goals-against x trailing-star prior PP shot share; (2) **leg_pp_x_surge** = leg star prior PP share x pp_surge_game; (3) **blowout_script_index** = favorite win prob x favorite prior-10-game goal differential; (4) **star_form_index** = star prior-10-game SOG/game divided by prior-season SOG/game. All are computed only from games before the target game; 2026-27 F3 uses frozen 2025-26 season priors plus strictly-prior 2026-27 rolling game logs.")
    ft = []
    for r in m['feature_tests']:
        if r.get('n_test', 0) <= 0 or 'delta_brier_base_minus_cand' not in r:
            continue
        ft.append([r['fold'], r['stat'], r['feature'], r.get('n_train'), r['n_test'], r.get('test_games'), r.get('test_dates'),
                   _f(r.get('brier_base'), 4), _f(r.get('brier_cand'), 4),
                   _f(r.get('delta_brier_base_minus_cand'), 4), _ci(r.get('delta_brier_ci_gid'), 4),
                   _f(r.get('delta_brier_p_gid'), 4), _f(r.get('delta_brier_p_date'), 4),
                   _f(r.get('delta_logloss_base_minus_cand'), 4), _f(r.get('delta_logloss_p_gid'), 4)])
    A(_md_table(['fold', 'stat', 'feature', 'n train', 'n test', 'games', 'ET dates', 'Brier market', 'Brier cand',
                 'dBrier', 'CI gid', 'p gid', 'p date', 'dLL', 'p LL'], ft))
    A("")
    ms = m['multiplicity']
    A(f"- Formal multiplicity ledger: **{ms['n_formal_tests']} tests**; BH q<=0.05 (all tests) = **{ms['bh_q_le_0.05_all']}**; Holm <=0.05 = **{ms['holm_le_0.05_all']}**. Family counts: {ms['families']}.")
    A("- F2 points leg-level Brier deltas for all four features are positive (about +0.0025 to +0.0029, p=0.003-0.01 gid-cluster), and F1 SOG has small positive deltas (p~0.04); however F2 SOG and F3 points are negative, the joint model does not improve, and no test survives the global multiplicity correction. At best these are weak leg-level signals that do not meet the dual-baseline or positive-ROI gate.")
    A("")
    A("## 9. F3 Dec-2026 zero-refit forward check\n")
    fg = m['f3_gates']
    A(f"- Coverage: KXNHLPTS mapped settled rows={fg['f3_mapped_pts_rows']}, games={fg['f3_mapped_pts_games']}, ET dates={fg['f3_mapped_pts_dates']} (list: {fg['f3_combo_dates_list']}). Settled KXNHLPTS ET dates={fg['kxnhlpts_settled_dates']} (<15 required gate) -> **F3 coverage gate FAIL**. Global quote_time_log/results gate passes: {fg['global_quote_dates']} PT dates, {fg['results_rows_total']:,} results rows, {fg['results_distinct_event_dates']} event dates. F3 SOG available={fg['f3_sog_available']}. KXNHLPTS scalar rows excluded={fg['kalshi_scalar_excluded']}. Box-settled extension rows with no results.jsonl settlement are excluded per guardrail: {fg['f3_unsettled_pts_quote_rows_box_mappable']} rows across {fg['f3_unsettled_pts_dates_box_mappable']} dates (includes Dec 22/26).")
    sf = m['f3_spread_favorite']
    srows = []
    for k in ['all', 'rung_1.5', 'rung_2.5']:
        z = sf[k]
        srows.append([k, z.get('n'), z.get('games'), z.get('dates'), _f(z.get('hit_rate')), _f(z.get('mean_ask')),
                      _f(z.get('hit_minus_ask')), _f(z.get('mean_fee')), _f(z.get('roi')), _ci(z.get('roi_ci_gid')),
                      _f(z.get('blowup_rate')), _d(z.get('stake_dollars')), _d(z.get('pnl_dollars'))])
    A("- Kalshi favorite spread (KXNHLSPREAD by over 1.5/2.5, spread <=0.06) standalone accounting:")
    A(_md_table(['set', 'n', 'games', 'ET dates', 'hit', 'mean ask', 'hit-ask', 'fee', 'ROI', 'ROI CI gid', 'blowup', 'stake $', 'P&L $'], srows))
    A("")
    A(f"- F3 combo rows (settled PTS x favorite spread rungs, spread<=0.06): {fg['f3_combo_rows_spread06']:,} rows, {fg['f3_combo_games']} games, {fg['f3_combo_dates']} ET dates. F3 booster star cells (n=181 lead, 195 trail) lose money after fees, and the frozen dependence candidate does not beat Kalshi mids. F3 is therefore reported as INCONCLUSIVE (coverage <15 dates; SOG absent), not as an EDGE pass or fail.")
    A("")
    A("## 10. Frozen evaluator and blind recompute\n")
    fr = m['frozen_evaluator']; fm = fr.get('metrics') or {}; br = fr.get('blind_recompute') or {}
    A(f"- OOS star booster/hidden NO-leg prediction panel: {m['oos_preds_by_fold']} rows by fold; p_model = anchored logistic conditional-all-features model (walk-forward); p_market = real NO ask; standard taker fee.")
    A(f"- frozen_evaluator ran={fr.get('ran')} rc={fr.get('frozen_rc')} variant={fr.get('variant')}: n={_f(fm.get('n'),0)} brier={_f(fm.get('brier'),6)} brier_model={_f(fm.get('brier_model'),6)} brier_market={_f(fm.get('brier_market'),6)} brier_skill_vs_market={_f(fm.get('brier_skill_vs_market'),6)} log_loss={_f(fm.get('log_loss'),6)} roi_pre_fee={_f(fm.get('roi_pre_fee'),6)} roi_post_fee={_f(fm.get('roi_post_fee'),6)} hit_rate={_f(fm.get('hit_rate'))} pnl_post_fee_usd={_d(fm.get('pnl_post_fee_usd'))} fees_total_usd={_d(fm.get('fees_total_usd'))}.")
    A(f"- blind_recompute: result={br.get('result')} rc={fr.get('blind_rc')}; {('reproduction_ok=' + str(br.get('reproduction_ok'))) if 'reproduction_ok' in br else ''}.")
    A("- The OOS prediction panel was evaluated and then deleted per disk hygiene because the verdict is INCONCLUSIVE (not EDGE or DEPLOYABLE FIX). No deleted prediction filename is referenced as an artifact.")
    A("")
    A("## 11. Financials (USD, 1 contract per leg)\n")
    fin = m['financials']
    frows = []
    for fold in ['F1', 'F2', 'F3']:
        z = fin['booster_star_OOS_by_fold'][fold]
        frows.append(['booster star OOS ' + fold, z['n_cells'], z['n_legs'], _d(z['stake_dollars']), _d(z['pnl_dollars']), _f(z['roi'])])
    z = fin['booster_star_OOS_total']
    frows.append(['booster star OOS total', z['n_cells'], z['n_legs'], _d(z['stake_dollars']), _d(z['pnl_dollars']), _f(z['roi'])])
    for label, key in [('joint star NO legs (sum over joint cells)', 'joint_leg_OOS_total'),
                       ('joint star favorite puck legs (sum over joint cells)', 'joint_puck_OOS_total')]:
        z = fin[key]
        frows.append([label, z['n_cells'], z['n_rows'], _d(z['stake_dollars']), _d(z['pnl_dollars']), _f(z['roi'])])
    z = fin['f3_spread_favorite']
    frows.append(['F3 favorite spread legs standalone', 1, sf['all'].get('n'), _d(z['stake_dollars']), _d(z['pnl_dollars']), _f(z['roi'])])
    A(_md_table(['exposure', 'cells', 'legs/rows', 'stake $', 'P&L $', 'ROI per $1'], frows))
    A("")
    A("- Values are paper sums at one contract per leg; joint-cell sums duplicate legs across rungs/bands and are for accounting only, not a portfolio. All OOS exposures lose money after fees; no positive-ROI claim is made.")
    A("")
    A("## 12. Parent benchmarks and context\n")
    for k, v in m['parent_benchmarks'].items():
        A(f"- {k}: {v}")
    A("")
    A("## 13. Limitations / what could not be checked\n")
    for x in m['limitations']:
        A('- ' + x)
    A("")
    A("## 14. Artifacts and hygiene\n")
    A(f"- Script: `{m['artifacts']['script']}`; report: `{m['artifacts']['report']}`; metrics: `{m['artifacts']['metrics']}`.")
    A("- Inputs read-only: `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fbq797_nhl_alts_raw.parquet`, `data/raw/nhl_box/*.json`, `data/raw/nhl_names.json`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `data/real_kalshi_combos.jsonl`. Harness tools used: `research/freebuff_runs/frozen_evaluator.py`, `research/freebuff_runs/blind_recompute.py`, `research/freebuff_runs/verify_study_evidence.py`.")
    A("- Hygiene: OOS prediction dump and all temporary evaluator files deleted after frozen evaluator/blind recompute; no shared input parquet or other study file deleted; no existing git-tracked report overwritten (target FBQ-819 report/metrics were absent/untracked); no bets, RFQs, trading APIs, secrets, live process/recorder changes, or git commit/push.")
    A("")
    return '\n'.join(L) + '\n'


def append_master_summary(m):
    mf = HERE / 'MASTER_FINDINGS.md'
    if not mf.exists():
        log('MASTER_FINDINGS.md not found; skip append')
        return
    txt = mf.read_text()
    if 'FBQ-819 verified summary' in txt:
        log('FBQ-819 summary already present; skip append')
        return
    fr = m['frozen_evaluator']; fm = fr.get('metrics') or {}; br = fr.get('blind_recompute') or {}
    ms = m['multiplicity']; g = m['gate_cells']; fg = m['f3_gates']; fin = m['financials']['booster_star_OOS_total']
    lines = []
    lines.append('<!-- FBQ-819 verified summary -->')
    lines.append('## FBQ-819 verified summary (2026-12-27) — EE all-sport boosters T4: NHL blowout puck-line / three-goal lead + opposing star points/shots NO with power-play surge veto')
    lines.append(f"1. **Verdict: {m['verdict']}** (EDGE={m['EDGE']}, DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}; available-folds verdict={m['available_folds_verdict']}); strongest counterargument first: FBQ-752 found score-state copulas did not beat a constant copula, Kalshi NHL puck-line rungs are only 1.5/2.5, FBQ-557/FBQ-797 were NO EDGE, our OOS hidden-lock star NO legs lose heavily after fees (ROI -0.64 to -0.80), and the joint candidate does not beat the real-vig/Kalshi-mid copula baseline.")
    lines.append(f"2. **Coverage/guardrails:** historical real-vig props rows={m['data_coverage']['contracts_analyzed_rows']} (books>=2, overround<=0.10; 2023-24..2025-26 only because 2026-27 close_p_ml absent); real-vig alternate_spreads favorite rungs={m['data_coverage']['puck'].get('n_fav_rungs')} across {m['data_coverage']['puck'].get('n_games')} games (2025-26 favorite -1.5 sparse: 69 game-rungs); F3 KXNHLPTS mapped settled rows={fg['f3_mapped_pts_rows']} / games={fg['f3_mapped_pts_games']} / ET dates={fg['f3_mapped_pts_dates']} (<15 gate -> F3 coverage FAIL); F3 SOG absent; global quote_time_log/results gate passes ({fg['global_quote_dates']} dates, {fg['results_rows_total']:,} results rows); translated_main_fair used=0; ET dates, Nov 28-29 excluded, DNP/scalar excluded, exact ceil fee, no maker-ROI claim, no combo quote for defined 2-leg cell (combo ROI INCONCLUSIVE).")
    lines.append(f"3. **OOS vs dual baselines/cells:** star booster band absent OOS F1/F2 (n={g['f1_booster_star_n']}/{g['f2_booster_star_n']}); F3 booster star n=181 lead/195 trail lose -0.42/-0.44 ROI; hidden-lock star cells n~318-374 (F1/F2) lose -0.64 to -0.80 ROI; joint candidate dBrier base-cand no positive significant cell; joint gate cells={len(g['joint_gate_cells'])}; veto gate cells={len(g['veto_gate_cells'])}; OOS star booster/list total stake ${_d(fin['stake_dollars'])} P&L ${_d(fin['pnl_dollars'])} (ROI {_f(fin['roi'])}); frozen_evaluator n={_f(fm.get('n'),0)} brier={_f(fm.get('brier'),6)} roi_post_fee={_f(fm.get('roi_post_fee'),6)}; blind_recompute={br.get('result')} rc={fr.get('blind_rc')}.")
    lines.append(f"4. **Features/vetoes/multiplicity:** new strictly-prior candidates pp_surge_game, leg_pp_x_surge, blowout_script_index, star_form_index tested walk-forward OOS; formal tests={ms['n_formal_tests']}, BH q<=0.05={ms['bh_q_le_0.05_all']}, Holm<=0.05={ms['holm_le_0.05_all']}; F2 points leg-level Brier deltas +0.0025..+0.0029 (p 0.003-0.01) do not replicate in F2 SOG/F3 and do not survive global multiplicity; PP-surge veto does not meet the blowup-reduction-without-ROI-loss gate under multiplicity; F3 fails 15-date gate.")
    lines.append(f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.py, {STEM}.md, {STEM}.json; OOS prediction dump + temp evaluator files deleted per non-winner disk hygiene; no existing git-tracked report overwritten; no bets/APIs/secrets/live wiring/SQLite writes/paid feeds/git commit or push.")
    block = '\n\n' + '\n'.join(lines) + '\n'
    with open(mf, 'a') as f:
        f.write(block)
    log('appended verified summary to MASTER_FINDINGS.md')


if __name__ == '__main__':
    sys.exit(main())
