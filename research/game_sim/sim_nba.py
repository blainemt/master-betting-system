#!/usr/bin/env python3
"""NBA quarter game-script simulator + walk-forward / F3 / 1Q-1H evaluation."""
import os, json, math, time
import numpy as np
import pandas as pd
from sim_common import (log, calib_metrics, roi_cells, bh_qvalues, save_json,
                        parse_team_suffix, auc_score)

# Kalshi code -> ESPN abbr used in raw box/summary data
K2E = {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}
E2K = {v: k for k, v in K2E.items()}
BETAS = {'pts': (0.16, 0.05), 'reb': (0.07, 0.09), 'ast': (0.12, 0.11), 'tpm': (0.14, 0.07)}
MK_MAP = {'prop_points': 'pts', 'prop_rebounds': 'reb', 'prop_assists': 'ast', 'prop_threes': 'tpm'}
LEAGUE_MEAN = {'pts': 11.0, 'reb': 4.3, 'ast': 2.8, 'tpm': 1.3}
LEAGUE_SD = {'pts': 6.5, 'reb': 3.3, 'ast': 2.2, 'tpm': 1.15}

def norm_team(x):
    if pd.isna(x):
        return x
    x = str(x).upper()
    inv = {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}
    return inv.get(x, x)

def load_nba(stage):
    hist_tg = pd.read_parquet(f"{stage}/nba_hist_team_games.parquet")
    hist_tg['date'] = pd.to_datetime(hist_tg['date'])
    for c in ['team', 'opponent', 'opp', 'team']:
        if c in hist_tg.columns:
            hist_tg[c] = hist_tg[c].map(norm_team)
    if 'opp' not in hist_tg.columns:
        hist_tg['opp'] = hist_tg['opponent']
    hist_tg = hist_tg[hist_tg.season != '2026-27'].copy()
    hist_tg['home'] = hist_tg['home'].astype(float)
    hist_tg['q1_opp_pts'] = hist_tg['q1_opp_pts']
    hist_tg['game_id'] = hist_tg['game_id'].astype(str)

    ng = pd.read_parquet(f"{stage}/nba_2627_games.parquet").copy()
    ng['date_et'] = pd.to_datetime(ng['date_et'])
    ng['game_id'] = ng['gid'].astype(str)
    ng['team'] = ng['home'].map(norm_team); ng['opp'] = ng['away'].map(norm_team)
    home_rows = pd.DataFrame({
        'game_id': ng.game_id, 'team': ng.team, 'date': ng.date_et, 'opp': ng.opp,
        'home': 1.0, 'team_pts': ng.home_score, 'opp_pts': ng.away_score,
        'q1_team_pts': ng.q1_home, 'q1_opp_pts': ng.q1_away,
        'q2_team_pts': ng.q2_home, 'q3_team_pts': ng.q3_home, 'q4_team_pts': ng.q4_home,
        'season': '2026-27', 'home_score': ng.home_score, 'away_score': ng.away_score,
        'home_team': ng.home.map(norm_team), 'away_team': ng.away.map(norm_team)})
    away_rows = pd.DataFrame({
        'game_id': ng.game_id, 'team': ng.away.map(norm_team), 'date': ng.date_et, 'opp': ng.home.map(norm_team),
        'home': 0.0, 'team_pts': ng.away_score, 'opp_pts': ng.home_score,
        'q1_team_pts': ng.q1_away, 'q1_opp_pts': ng.q1_home,
        'q2_team_pts': ng.q2_away, 'q3_team_pts': ng.q3_away, 'q4_team_pts': ng.q4_away,
        'season': '2026-27', 'home_score': ng.home_score, 'away_score': ng.away_score,
        'home_team': ng.home.map(norm_team), 'away_team': ng.away.map(norm_team)})
    tg26 = pd.concat([home_rows, away_rows], ignore_index=True).dropna(subset=['team_pts', 'opp_pts'])
    cols = ['game_id', 'team', 'date', 'opp', 'home', 'team_pts', 'opp_pts', 'q1_team_pts', 'q1_opp_pts',
            'q2_team_pts', 'q3_team_pts', 'q4_team_pts', 'season']
    for c in cols:
        if c not in hist_tg.columns:
            hist_tg[c] = np.nan
    tg = pd.concat([hist_tg[cols], tg26[cols]], ignore_index=True)
    tg = tg.dropna(subset=['team_pts', 'opp_pts']).copy()
    tg['date'] = pd.to_datetime(tg['date'])
    # prior rolling ratings within season/team
    tg = tg.sort_values(['season', 'team', 'date', 'game_id']).reset_index(drop=True)
    for col, name in [('team_pts', 'prior_pts'), ('opp_pts', 'prior_opp')]:
        s = tg.groupby(['season', 'team'], sort=False)[col].shift(1)
        roll_mean = s.groupby([tg['season'], tg['team']]).transform(lambda x: x.rolling(10, min_periods=1).mean())
        roll_cnt = s.groupby([tg['season'], tg['team']]).transform(lambda x: x.rolling(10, min_periods=1).count())
        tg[name + '_raw'] = roll_mean
        tg[name + '_n'] = roll_cnt.fillna(0)
    mu_prior = 112.0; w = 5.0
    tg['off'] = (tg['prior_pts_raw'].fillna(mu_prior) * tg['prior_pts_n'] + mu_prior * w) / (tg['prior_pts_n'] + w)
    tg['def'] = (tg['prior_opp_raw'].fillna(mu_prior) * tg['prior_opp_n'] + mu_prior * w) / (tg['prior_opp_n'] + w)
    # merge opponent ratings
    r = tg[['game_id', 'team', 'off', 'def']].rename(columns={'team': 'opp', 'off': 'off_opp', 'def': 'def_opp'})
    tg = tg.merge(r, on=['game_id', 'opp'], how='left')
    # ensure at least one prior game info; fill missing ratings with mu_prior
    tg['off'] = tg['off'].fillna(mu_prior); tg['def'] = tg['def'].fillna(mu_prior)
    tg['off_opp'] = tg['off_opp'].fillna(mu_prior); tg['def_opp'] = tg['def_opp'].fillna(mu_prior)

    hist_q1 = pd.read_parquet(f"{stage}/nba_q1_player.parquet")
    hist_q1['date'] = pd.to_datetime(hist_q1['date'])
    hist_q1['team'] = hist_q1['team'].map(norm_team); hist_q1['opponent'] = hist_q1['opponent'].map(norm_team)
    for c in ['points', 'rebounds', 'assists', 'full_points', 'full_rebounds', 'full_minutes', 'q1_minutes']:
        hist_q1[c] = pd.to_numeric(hist_q1[c], errors='coerce')
    hist_legs = pd.read_parquet(f"{stage}/nba_hist_legs.parquet")
    hist_legs['date'] = pd.to_datetime(hist_legs['date'])
    hist_legs['team'] = hist_legs['team'].map(norm_team); hist_legs['opponent'] = hist_legs['opponent'].map(norm_team)
    hist_legs['gid'] = hist_legs['gid'].astype(str)
    f3_props = pd.read_parquet(f"{stage}/nba_f3_props.parquet")
    f3_props['game_id'] = f3_props['game_id'].astype(str)
    f3_props['team'] = f3_props['team'].map(norm_team)
    f3_game = pd.read_parquet(f"{stage}/f3_game_legs.parquet")
    f3_game_nba = f3_game[f3_game.sport == 'NBA'].copy()
    f3_game_nba['game_id'] = f3_game_nba['game_id'].astype(str)
    periods = pd.read_parquet(f"{stage}/nba_periods_legs.parquet")
    box = pd.read_parquet(f"{stage}/nba_2627_players.parquet").copy()
    box['date'] = pd.to_datetime(box['date_et']); box['gid'] = box['gid'].astype(str)
    box['team'] = box['team'].map(norm_team)
    pbp = pd.read_parquet(f"{stage}/nba_2627_pbp_q1h1.parquet").copy(); pbp['gid'] = pbp['gid'].astype(str)
    q1map = pd.read_parquet(f"{stage}/nba_q1_player_map.parquet").copy()
    q1map['game_id'] = q1map['game_id'].astype(str)
    return dict(tg=tg, hist_tg=hist_tg, tg26=tg26, ng=ng, hist_q1=hist_q1, hist_legs=hist_legs,
                f3_props=f3_props, f3_game=f3_game_nba, periods=periods, box=box, pbp=pbp, q1map=q1map)

def fit_game_params(train_tg):
    tr = train_tg.dropna(subset=['team_pts', 'off', 'def_opp']).copy()
    mu = float(tr.team_pts.mean())
    X = np.column_stack([tr.off.to_numpy(float) - mu, tr.def_opp.to_numpy(float) - mu, tr.home.to_numpy(float)])
    y = tr.team_pts.to_numpy(float) - mu
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = mu + X @ coef
    res = tr.team_pts.to_numpy(float) - pred
    sd_team = float(np.std(res))
    # correlation of home/away residuals in the same game (pace coupling)
    tmp = pd.DataFrame({'game_id': tr.game_id.to_numpy(), 'team': tr.team.to_numpy(),
                        'home': tr.home.to_numpy(float), 'res': res})
    h = tmp[tmp.home == 1].set_index('game_id')['res']
    a = tmp[tmp.home == 0].set_index('game_id')['res']
    j = pd.concat([h.rename('h'), a.rename('a')], axis=1).dropna()
    corr = float(j['h'].corr(j['a'])) if len(j) > 5 else 0.05
    a_pace = float(math.sqrt(max(0.0, min(0.5, corr))))
    # quarter share dispersion from q1 share
    q = tr.dropna(subset=['q1_team_pts']).copy()
    if len(q) > 30:
        q["team_pts"] = q["team_pts"].astype(float)
        q["q1_team_pts"] = q["q1_team_pts"].astype(float)
        share = q['q1_team_pts'] / q['team_pts'].clip(lower=40)
        v = float(share.var())
        alpha_q = 0.1875 / v - 1.0 if v > 0.0002 else 50.0
        alpha_q = float(np.clip(alpha_q, 12.0, 150.0))
    else:
        alpha_q = 50.0
    return {'mu': mu, 'c_off': float(coef[0]), 'c_def': float(coef[1]), 'c_home': float(coef[2]),
            'sd_team': sd_team, 'a_pace': a_pace, 'resid_corr': corr, 'alpha_q': alpha_q}

def exp_scores(row, params):
    mu = params['mu']
    exp = (mu + params['c_off'] * (row['off'] - mu) + params['c_def'] * (row['def_opp'] - mu)
           + params['c_home'] * row['home'])
    return float(exp)

def sim_game_paths(rng, N, exp_h, exp_a, params):
    sd = params['sd_team']; a = params['a_pace']; alpha = params['alpha_q']
    zp = rng.standard_normal(N); zh = rng.standard_normal(N); za = rng.standard_normal(N)
    b = math.sqrt(max(0.0, 1.0 - a * a))
    tot_h = np.maximum(exp_h + sd * (a * zp + b * zh), 55.0)
    tot_a = np.maximum(exp_a + sd * (a * zp + b * za), 55.0)
    sh_h = rng.dirichlet([alpha] * 4, size=N)
    sh_a = rng.dirichlet([alpha] * 4, size=N)
    qh = np.rint(tot_h[:, None] * sh_h)
    qa = np.rint(tot_a[:, None] * sh_a)
    H = qh.sum(1); A = qa.sum(1)
    ot_h = np.zeros(N); ot_a = np.zeros(N)
    ties = H == A
    guard = 0
    while ties.any() and guard < 10:
        k = int(ties.sum())
        add_h = np.rint(rng.normal(11.0, 4.0, k)); add_a = np.rint(rng.normal(11.0, 4.0, k))
        idx = np.where(ties)[0]
        ot_h[idx] += add_h; ot_a[idx] += add_a
        H[idx] += add_h; A[idx] += add_a
        ties = H == A; guard += 1
    H = np.maximum(H, A + (H > A) * 0)  # no-op safeguard
    margin = H - A
    q1h = qh[:, 0]; q1a = qa[:, 0]
    h1h = qh[:, 0] + qh[:, 1]; h1a = qa[:, 0] + qa[:, 1]
    m3 = qh[:, :3].sum(1) - qa[:, :3].sum(1)
    m4 = margin - m3
    return {'H': H, 'A': A, 'total': H + A, 'margin': margin, 'q1_home': q1h, 'q1_away': q1a,
            'q1_total': q1h + q1a, 'q1_margin': q1h - q1a,
            'h1_home': h1h, 'h1_away': h1a, 'h1_total': h1h + h1a, 'h1_margin': h1h - h1a,
            'm3': m3, 'm4': m4, 'zp': zp, 'z_home': (H - exp_h) / max(sd, 1e-6),
            'z_away': (A - exp_a) / max(sd, 1e-6)}

def get_game_sim(data, rng, N, params, season=None, gid=None):
    tg = data['tg']
    if season is not None:
        sub = tg[(tg.season == season) & (tg.game_id == gid)]
        hrow = sub[sub.home == 1].iloc[0]; arow = sub[sub.home == 0].iloc[0]
    else:
        sub = tg[tg.game_id == gid]
        hrow = sub[sub.home == 1].iloc[0]; arow = sub[sub.home == 0].iloc[0]
    eh = exp_scores(hrow, params); ea = exp_scores(arow, params)
    path = sim_game_paths(rng, N, eh, ea, params)
    path['exp_h'] = eh; path['exp_a'] = ea; path['row_home'] = hrow; path['row_away'] = arow
    path['home_team'] = hrow['team']; path['away_team'] = arow['team']
    path['game_id'] = gid
    return path

def fit_blowout(tg, q1, train_seasons):
    q = q1[(q1.season.isin(train_seasons)) & (q1.valid_game == 1) & (q1.full_minutes.between(5, 44))].copy()
    q['game_id'] = q['game_id'].astype(str)
    # final team margin from tg (team perspective)
    tm = tg[tg.season.isin(train_seasons)][['game_id', 'team', 'margin']].drop_duplicates(['game_id', 'team'])
    tm['game_id'] = tm['game_id'].astype(str)
    q = q.merge(tm, on=['game_id', 'team'], how='left', suffixes=('', '_tg'))
    if 'margin' not in q.columns:
        q['margin'] = q.get('margin_tg')
    elif 'margin_tg' in q.columns:
        q['margin'] = q['margin'].fillna(q['margin_tg'])
    q = q.dropna(subset=['margin', 'full_minutes'])
    q['abs_m'] = q['margin'].abs()
    base = q.groupby('player_id')['full_minutes'].transform('mean')
    q['ratio'] = q['full_minutes'] / base.clip(lower=4)
    out = {}
    for is_st, name in [(1, 'starter'), (0, 'bench')]:
        s = q[q.starter == is_st]
        if len(s) < 50:
            out[name] = {'T': 18.0, 'k': 0.008 if is_st else 0.003, 'n': int(len(s))}
            continue
        best = None
        for T in np.arange(10, 27, 2):
            x = np.maximum(0, s['abs_m'].to_numpy(float) - T)
            y = s['ratio'].to_numpy(float) - 1.0
            if is_st:
                k = float(max(0.0, min(0.05, -np.sum(x * y) / max(np.sum(x * x), 1e-9))))
                pred = -k * x
            else:
                k = float(max(0.0, min(0.03, np.sum(x * y) / max(np.sum(x * x), 1e-9))))
                pred = k * x
            sse = float(np.sum((y - pred) ** 2))
            if best is None or sse < best[0]:
                best = (sse, float(T), k)
        out[name] = {'T': best[1], 'k': best[2], 'n': int(len(s))}
    return out

def blow_factor(path, is_home, starter_flag, blow):
    m = path['margin'] if is_home else -path['margin']
    abs_m = np.maximum(np.abs(path['m3'] if is_home else -path['m3']), np.abs(m))
    if starter_flag >= 0.5:
        b = blow['starter']
        return np.clip(1.0 - b['k'] * np.maximum(0.0, abs_m - b['T']), 0.40, 1.0)
    else:
        b = blow['bench']
        return np.clip(1.0 + b['k'] * np.maximum(0.0, abs_m - b['T']), 1.0, 1.35)

def var_ratio_from_legs(train_legs):
    d = train_legs[(train_legs.side == 'YES') & train_legs.f_mean.notna() & train_legs.f_sd.notna()
                   & train_legs.actual.notna() & (train_legs.f_sd > 0)]
    out = {}
    for mkt, g in d.groupby('market'):
        r = float(np.mean((g.actual - g.f_mean) ** 2) / max(np.mean(g.f_sd ** 2), 1e-9))
        out[mkt] = float(np.clip(r, 0.45, 2.5))
    for mkt in ['pts', 'reb', 'ast', 'tpm']:
        out.setdefault(mkt, 1.0)
    return out

def simulate_player_stat(rng, N, path, m, sd, min_mean, min_sd, starter_flag, blow, mkt,
                         is_home, vr_scale, team_is_home=True):
    if not np.isfinite(m) or not np.isfinite(sd) or sd <= 0:
        return None
    b_s, b_p = BETAS.get(mkt, (0.12, 0.05))
    f_blow = blow_factor(path, team_is_home, starter_flag, blow)
    sigma_min = float(np.clip((min_sd / max(min_mean, 1.0)) if (np.isfinite(min_sd) and np.isfinite(min_mean) and min_mean > 0) else 0.12, 0.0, 0.35))
    zmin = rng.normal(0, sigma_min, N)
    min_factor = np.clip(f_blow * (1.0 + zmin), 0.25, 1.5)
    if team_is_home:
        z_score = path['z_home']; zp = path['zp']
    else:
        z_score = path['z_away']; zp = path['zp']
    shared = min_factor * (1.0 + b_s * z_score + b_p * zp)
    mean_adj = m * shared
    total_sd = sd * math.sqrt(vr_scale)
    shared_var = (m * b_s) ** 2 + (m * b_p) ** 2 + (0.15 * m * sigma_min) ** 2
    resid_sd = math.sqrt(max(total_sd ** 2 - shared_var, (0.28 * total_sd) ** 2))
    X = mean_adj + rng.normal(0, 1, N) * resid_sd * np.sqrt(np.clip(min_factor, 0.25, 1.3))
    return X

def add_pair(acc, fam, actual_joint, sim_joint, sim_ind, mkt_ind):
    r = acc.setdefault(fam, {'n': 0, 'actual': 0.0, 'sim': 0.0, 'sim_ind': 0.0, 'mkt_ind': 0.0})
    r['n'] += 1; r['actual'] += float(actual_joint); r['sim'] += float(sim_joint)
    r['sim_ind'] += float(sim_ind); r['mkt_ind'] += float(mkt_ind)

def pair_summary(acc):
    out = {}
    for fam, r in acc.items():
        if r['n'] == 0: continue
        n = r['n']
        out[fam] = {'n_pairs': n, 'actual_joint': r['actual'] / n, 'sim_joint': r['sim'] / n,
                    'sim_independent': r['sim_ind'] / n, 'market_independent': r['mkt_ind'] / n,
                    'sim_lift_vs_indep': (r['sim'] / n) / max(r['sim_ind'] / n, 1e-9),
                    'actual_lift_vs_market': (r['actual'] / n) / max(r['mkt_ind'] / n, 1e-9),
                    'sim_minus_market_product': (r['sim'] - r['mkt_ind']) / n,
                    'actual_minus_sim': (r['actual'] - r['sim']) / n}
    return out

def make_hist_pairs(entries, acc, rng):
    """entries: list of dicts for YES main legs: player, market, team, X, line, hit, fair, p."""
    if len(entries) < 2:
        return
    fams = {}
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            a = entries[i]; b = entries[j]
            if a['team'] != b['team']:
                continue
            if a['player'] == b['player']:
                if a['market'] != b['market']:
                    fam = 'same_player_multi'
                else:
                    continue
            else:
                if {a['market'], b['market']} == {'ast', 'pts'}:
                    fam = 'same_team_ast_pts'
                elif a['market'] == 'pts' and b['market'] == 'pts':
                    fam = 'same_team_pts_pts'
                else:
                    fam = 'same_team_other'
            fams.setdefault(fam, []).append((a, b))
    for fam, pairs in fams.items():
        if len(pairs) > 12:
            sel = rng.choice(len(pairs), size=12, replace=False)
            pairs = [pairs[k] for k in sel]
        for a, b in pairs:
            actual_joint = float(a['hit'] * b['hit'])
            sim_joint = float(np.mean((a['X'] > a['line']) & (b['X'] > b['line'])))
            sim_ind = float(a['p'] * b['p'])
            mkt_ind = float(a['fair'] * b['fair'])
            add_pair(acc, fam, actual_joint, sim_joint, sim_ind, mkt_ind)

def eval_nba_hist_fold(data, fold, train_seasons, test_season, N, rng, max_games=None):
    tg = data['tg']; hist_legs = data['hist_legs']; q1 = data['hist_q1']
    params = fit_game_params(tg[tg.season.isin(train_seasons)])
    blow = fit_blowout(tg, q1, train_seasons)
    vr = var_ratio_from_legs(hist_legs[hist_legs.season.isin(train_seasons)])
    test_legs = hist_legs[(hist_legs.season == test_season) & hist_legs.f_mean.notna()
                          & hist_legs.f_sd.notna() & (hist_legs.f_sd > 0) & hist_legs.actual.notna()].copy()
    # team calibration grids (centered lines)
    team_pts_records = []  # (p, y, family)
    q1_pts_records = []
    p_sim = np.full(len(test_legs), np.nan)
    pair_acc = {}
    test_tg = tg[tg.season == test_season]
    gids = list(test_tg.game_id.unique())
    if max_games:
        gids = gids[:max_games]
    legs_by_gid = {k: v for k, v in test_legs.groupby('gid').indices.items()}
    n_sim_games = 0
    for gid in gids:
        try:
            path = get_game_sim(data, rng, N, params, season=test_season, gid=gid)
        except Exception:
            continue
        n_sim_games += 1
        # team grids
        mu = params['mu']; exp_tot = path['exp_h'] + path['exp_a']; sd = params['sd_team']
        actual_total = path['row_home']['team_pts'] + path['row_home']['opp_pts']
        for off in np.array([-24, -16, -10, -6, -2, 2, 6, 10, 16, 24], dtype=float):
            line = exp_tot + off
            p = float(np.mean(path['total'] > line))
            team_pts_records.append((p, float(actual_total > line), 'total'))
        actual_q1 = path['row_home'].get('q1_team_pts', np.nan) + path['row_home'].get('q1_opp_pts', np.nan)
        if np.isfinite(actual_q1):
            exp_q1 = exp_tot / 4.0
            for off in np.array([-14, -10, -6, -3, 0, 3, 6, 10, 14], dtype=float):
                line = exp_q1 + off
                p = float(np.mean(path['q1_total'] > line))
                q1_pts_records.append((p, float(actual_q1 > line), 'q1_total'))
        if gid not in legs_by_gid:
            continue
        idx = legs_by_gid[gid]
        sub = test_legs.iloc[idx].copy()
        Xmap = {}
        for (pkey, mkt), grp in sub.groupby(['player_key', 'market'], sort=False):
            r0 = grp.iloc[0]
            team_is_home = int(r0['home']) == 1
            X = simulate_player_stat(rng, N, path, float(r0.f_mean), float(r0.f_sd),
                                     float(r0.f_min_mean) if pd.notna(r0.f_min_mean) else np.nan,
                                     float(r0.f_min_sd) if pd.notna(r0.f_min_sd) else np.nan,
                                     float(r0.starter) if pd.notna(r0.starter) else 0.5, blow,
                                     mkt, team_is_home, vr.get(mkt, 1.0), team_is_home)
            if X is None:
                continue
            lines = np.unique(grp['line'].dropna().to_numpy(float))
            p_over = np.array([float(np.mean(X > l)) for l in lines])
            line_to_p = dict(zip(lines, p_over))
            vals = grp['line'].map(line_to_p).to_numpy(float)
            side_yes = (grp['side'].astype(str).str.upper() == 'YES').to_numpy()
            pside = np.where(side_yes, vals, 1.0 - vals)
            p_sim[idx[grp.index.get_indexer(grp.index)]] = pside  # placeholder replaced below
            # safer positional mapping using sub.index -> global position
            pos = test_legs.index.get_indexer(grp.index)
            p_sim[pos] = pside
            # store main YES leg for pair simulation
            yes = grp[grp.side.astype(str).str.upper() == 'YES'].copy()
            if len(yes) > 0:
                if (yes.alt_dist == 0).any():
                    yy = yes[yes.alt_dist == 0].iloc[0]
                elif yes.alt_dist.notna().any():
                    yy = yes.loc[yes.alt_dist.abs().idxmin()]
                else:
                    yy = yes.iloc[0]
                Xmap[(pkey, mkt)] = {'player': pkey, 'market': mkt, 'team': r0['team'], 'X': X,
                                     'line': float(yy.line), 'hit': float(yy.hit),
                                     'fair': float(yy.fair) if pd.notna(yy.fair) else 0.5,
                                     'p': float(np.mean(X > float(yy.line)))}
        if Xmap:
            entries = list(Xmap.values())
            make_hist_pairs(entries, pair_acc, rng)
    test_legs['p_sim'] = p_sim
    ev = test_legs[np.isfinite(test_legs.p_sim)].copy()
    out = {'fold': fold, 'train_seasons': list(train_seasons), 'test_season': test_season,
           'n_games_simulated': n_sim_games, 'params': params, 'blowout': blow, 'var_ratio': vr,
           'props_coverage': float(np.isfinite(p_sim).mean()) if len(p_sim) else 0.0,
           'props_n': int(len(ev)), 'props_dates': int(ev.date.nunique()) if len(ev) else 0,
           'props_calib': {}, 'pairs': pair_summary(pair_acc)}
    for mname, pcol in [('sim', 'p_sim'), ('leg_model_market_fair', 'fair')]:
        if len(ev) and ev[pcol].notna().any():
            out['props_calib'][mname] = calib_metrics(ev['hit'], ev[pcol])
            out['props_calib'][mname + '_by_market'] = {
                m: calib_metrics(g['hit'], g[pcol]) for m, g in ev.groupby('market')}
    # team calibration tables
    for key, recs in [('team_total', team_pts_records), ('q1_total', q1_pts_records)]:
        if recs:
            arr = pd.DataFrame(recs, columns=['p', 'y', 'fam'])
            out[key + '_calib'] = calib_metrics(arr.y, arr.p)
        else:
            out[key + '_calib'] = {'n': 0}
    return out, ev

def eval_nba_hist(data, N, rng, max_games=None):
    folds = [('F1', ['2023-24'], '2024-25'), ('F2', ['2023-24', '2024-25'], '2025-26')]
    res = {'folds': [], 'roi_cells': []}
    for fold, tr, te in folds:
        t0 = time.time()
        o, ev = eval_nba_hist_fold(data, fold, tr, te, N, rng, max_games=max_games)
        # historical consensus_main has real-vig fair but ask==fair synthetic; NO ROI claim.
        log('NBA hist', fold, 'done', round(time.time() - t0, 1), 's', 'n', o['props_n'], 'cov', round(o['props_coverage'], 3))
        res['folds'].append(o)
    return res

def build_box_features(box):
    b = box.sort_values(['name_key', 'date', 'gid']).reset_index(drop=True)
    b['played'] = (b['minutes'].fillna(0) > 0).astype(float)
    g = b.groupby('name_key', sort=False)
    out = pd.DataFrame({'name_key': b['name_key'], 'gid': b['gid'], 'date': b['date']})
    for stat, col in [('pts', 'pts'), ('reb', 'reb'), ('ast', 'ast'), ('tpm', 'tpm'), ('mins', 'minutes')]:
        s = b[col].where(b['played'] > 0).astype(float)
        out[stat + '_mean'] = g[col].shift(1) if False else s.groupby(b['name_key']).shift(1).groupby(b['name_key']).transform(lambda x: x.rolling(10, min_periods=1).mean())
        out[stat + '_sd'] = s.groupby(b['name_key']).shift(1).groupby(b['name_key']).transform(lambda x: x.rolling(10, min_periods=2).std())
        out[stat + '_n'] = s.groupby(b['name_key']).shift(1).groupby(b['name_key']).transform(lambda x: x.rolling(10, min_periods=1).count())
    out['start_rate'] = b.groupby('name_key')['starter'].shift(1).groupby(b['name_key']).transform(lambda x: x.rolling(10, min_periods=1).mean())
    out['team'] = b['team']
    return out

def shrink_features(feat, stat):
    league_m = {'pts': 11.0, 'reb': 4.3, 'ast': 2.8, 'tpm': 1.3, 'mins': 24.0}[stat]
    league_s = {'pts': 6.5, 'reb': 3.3, 'ast': 2.2, 'tpm': 1.15, 'mins': 7.0}[stat]
    n = feat[stat + '_n'].fillna(0).clip(upper=10)
    w = 4.0
    m = (feat[stat + '_mean'].fillna(league_m) * n + w * league_m) / (n + w)
    sd = feat[stat + '_sd'].fillna(league_s)
    sd = (sd * n + w * league_s) / (n + w)
    return m, np.maximum(sd, 0.35 * league_s)

def eval_nba_f3(data, N, rng, max_games=None):
    tg = data['tg']; props = data['f3_props'].copy()
    # pregame player features from raw box (prior games strictly earlier)
    feat = build_box_features(data['box'])
    feat = feat.rename(columns={'gid': 'game_id'})
    props = props.merge(feat, on=['player_key', 'game_id'] if 'player_key' in feat.columns else ['name_key', 'game_id'],
                        how='left', suffixes=('', '_feat'))
    # build_box_features uses name_key; nba props has player_key == name_key from earlier check
    if 'pts_mean' not in props.columns:
        feat2 = feat.rename(columns={'name_key': 'player_key'})
        props = data['f3_props'].copy()
        props['game_id'] = props['game_id'].astype(str)
        props['team'] = props['team'].map(norm_team)
        props = props.merge(feat2, on=['player_key', 'game_id'], how='left', suffixes=('', '_feat'))
    # if duplicate team columns, keep props team
    props = props.loc[:, ~props.columns.duplicated()]
    params = fit_game_params(tg[tg.season.isin(['2023-24', '2024-25', '2025-26'])])
    blow = fit_blowout(tg, data['hist_q1'], ['2023-24', '2024-25', '2025-26'])
    vr = var_ratio_from_legs(data['hist_legs'][data['hist_legs'].season.isin(['2023-24', '2024-25', '2025-26'])])
    # prior features per row
    mk_map = MK_MAP
    for raw, short in mk_map.items():
        pass
    lines = np.full(len(props), np.nan)
    for short in ['pts', 'reb', 'ast', 'tpm']:
        m, sd = shrink_features(props, short)
        props[f'fmean_{short}'] = m; props[f'fsd_{short}'] = sd
    mm, msd = shrink_features(props, 'mins')
    props['fmin_mean'] = mm; props['fmin_sd'] = msd
    props['start_rate'] = props['start_rate'].fillna(0.5)
    props['market_short'] = props['market_type'].map(mk_map)
    # group by game
    gids = list(props['game_id'].unique())
    if max_games:
        gids = gids[:max_games]
    p_sim = np.full(len(props), np.nan)
    pair_acc = {}
    n_games = 0
    game_info = []
    # index positions helper
    props = props.reset_index(drop=True)
    by_gid = {k: v.index.to_numpy() for k, v in props.groupby('game_id')}
    X_store = {}
    for gid in gids:
        idx = by_gid.get(gid)
        if idx is None or len(idx) == 0:
            continue
        try:
            path = get_game_sim(data, rng, N, params, gid=gid)
        except Exception:
            continue
        n_games += 1
        game_info.append((gid, path['home_team'], path['away_team'], float(path['exp_h']), float(path['exp_a'])))
        sub = props.iloc[idx]
        Xmap_game = {}
        for (pkey, short), grp in sub.groupby(['player_key', 'market_short'], sort=False):
            r0 = grp.iloc[0]
            mval = float(r0[f'fmean_{short}']); sdval = float(r0[f'fsd_{short}'])
            team_is_home = norm_team(r0['team']) == path['home_team']
            st_rate = float(r0['start_rate']) if pd.notna(r0['start_rate']) else 0.5
            # blend starter/bench blowout factors via prior start rate
            if st_rate >= 0.5:
                fbl = blow_factor(path, team_is_home, 1.0, blow)
            else:
                fbl = blow_factor(path, team_is_home, 0.0, blow)
            # temporarily replicate simulate_player_stat body to use custom blow factor and team side
            if not np.isfinite(mval) or not np.isfinite(sdval) or sdval <= 0:
                continue
            b_s, b_p = BETAS.get(short, (0.12, 0.05))
            sigma_min = float(np.clip(float(r0['fmin_sd']) / max(float(r0['fmin_mean']), 1.0), 0.0, 0.35))
            min_factor = np.clip(fbl * (1.0 + rng.normal(0, sigma_min, N)), 0.25, 1.5)
            z_score = path['z_home'] if team_is_home else path['z_away']
            shared = min_factor * (1.0 + b_s * z_score + b_p * path['zp'])
            mean_adj = mval * shared
            total_sd = sdval * math.sqrt(vr.get(short, 1.0))
            shared_var = (mval * b_s) ** 2 + (mval * b_p) ** 2 + (0.15 * mval * sigma_min) ** 2
            resid_sd = math.sqrt(max(total_sd ** 2 - shared_var, (0.28 * total_sd) ** 2))
            X = mean_adj + rng.normal(0, 1, N) * resid_sd * np.sqrt(np.clip(min_factor, 0.25, 1.3))
            # probabilities for unique lines in this group
            lns = np.unique(grp['line'].dropna().to_numpy(float))
            p_over = np.array([float(np.mean(X > l)) for l in lns])
            l2p = dict(zip(lns, p_over))
            vals = grp['line'].map(l2p).to_numpy(float)
            side_yes = (grp['side'].astype(str).str.lower() == 'yes').to_numpy()
            pside = np.where(side_yes, vals, 1.0 - vals)
            p_sim[grp.index.to_numpy()] = pside
            # main line for pairs = yes-side line with ask mid closest 0.5
            yes = grp[grp.side.astype(str).str.lower() == 'yes'].copy()
            if len(yes) > 0:
                yes['mid'] = (yes['ask'] + yes['bid']) / 2.0
                ky = yes.iloc[(yes['mid'] - 0.5).abs().argmin()]
                l_main = float(ky['line'])
                Xmap_game[(pkey, short)] = {
                    'player': pkey, 'market': short, 'team': norm_team(r0['team']), 'X': X,
                    'line': l_main, 'hit': float(ky['hit']), 'fair': float((ky['ask'] + ky['bid']) / 2.0),
                    'p': float(np.mean(X > l_main))}
        if Xmap_game:
            make_hist_pairs(list(Xmap_game.values()), pair_acc, rng)
    props['p_sim'] = p_sim
    props['market_mid'] = (props['ask'] + props['bid']) / 2.0
    ev = props[np.isfinite(props['p_sim']) & props['hit'].notna()].copy()
    ev['mkt_p_side'] = np.where(ev['side'].str.lower() == 'yes', ev['market_mid'], 1.0 - ev['market_mid'])
    # note: for NO side, market_mid of NO row is already side-specific (ask/bid are side-specific)
    ev['mkt_p_side'] = ev['market_mid']
    out = {'n_games': n_games, 'n_legs': int(len(ev)), 'coverage': float(np.isfinite(p_sim).mean()) if len(p_sim) else 0.0,
           'dates': int(ev.game_date_pt.nunique()) if len(ev) else 0,
           'params': params, 'blowout': blow, 'var_ratio': vr,
           'calib': {}, 'by_market': {}, 'pairs': pair_summary(pair_acc),
           'roi_cells': []}
    for name, col in [('sim', 'p_sim'), ('current_model', 'model_p'), ('market_mid', 'market_mid')]:
        if ev[col].notna().sum() > 10:
            out['calib'][name] = calib_metrics(ev['hit'], ev[col])
            out['by_market'][name] = {m: calib_metrics(g['hit'], g[col]) for m, g in ev.groupby('market_type')}
    # ROI cells: sim vs current model, by market and pooled
    rc = []
    for mname, col in [('sim', 'p_sim'), ('current_model', 'model_p')]:
        if ev[col].notna().sum() == 0: continue
        for mkt, g in ev.groupby('market_type'):
            rc += roi_cells(g, col, 'ask', 'hit', 'game_date_pt', edges=(0.03, 0.05, 0.08, 0.12),
                            p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)), label=f'{mname}|{mkt}')
        rc += roi_cells(ev, col, 'ask', 'hit', 'game_date_pt', edges=(0.03, 0.05, 0.08, 0.12),
                        p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)), label=f'{mname}|all')
    out['roi_cells'] = bh_qvalues(rc)
    # shared latent diagnostics: correlation of simulated team total with actual team total / residual
    if game_info:
        gi = pd.DataFrame(game_info, columns=['game_id', 'home_team', 'away_team', 'exp_h', 'exp_a'])
        gi['actual_total'] = gi.apply(lambda r: float(data['ng'].loc[data['ng'].gid.astype(str) == r.game_id, ['home_score', 'away_score']].sum(axis=1).iloc[0]) if (data['ng'].gid.astype(str) == r.game_id).any() else np.nan, axis=1)
        gi['exp_total'] = gi.exp_h + gi.exp_a
        out['f3_game_expected_total_bias'] = float((gi.actual_total - gi.exp_total).mean()) if gi.actual_total.notna().any() else None
        out['f3_game_actual_vs_sim_sd_ratio'] = float((gi.actual_total - gi.exp_total).std() / max(params['sd_team'] * math.sqrt(2), 1e-6)) if gi.actual_total.notna().sum() > 2 else None
    return out, ev

def game_leg_p_yes(row, path, home_team, away_team):
    mt = row['market_type']
    if mt == 'total':
        return float(np.mean(path['total'] > float(row['line'])))
    code = str(row.get('yes_sub_title', ''))
    # derive team code from ticker suffix after last '-'
    tick = str(row['ticker'])
    suf = tick.split('-')[-1]
    tcode, _ = parse_team_suffix(suf, [E2K.get(home_team, home_team), E2K.get(away_team, away_team),
                                       home_team, away_team])
    team = None
    if tcode is not None:
        tc = K2E.get(tcode, tcode)
        if tc == home_team: team = 'home'
        elif tc == away_team: team = 'away'
    if team is None:
        # try text from yes_sub_title
        low = code.lower()
        return np.nan
    if mt == 'moneyline':
        return float(np.mean((path['H'] > path['A']) if team == 'home' else (path['A'] > path['H'])))
    if mt == 'spread':
        tm = (path['H'] - path['A']) if team == 'home' else (path['A'] - path['H'])
        return float(np.mean(tm > float(row['line'])))
    return np.nan

def eval_nba_f3_game(data, N, rng, max_games=None):
    gl = data['f3_game'].copy()
    gl['game_id'] = gl['game_id'].astype(str)
    tg = data['tg']; tg26 = tg[tg.season == '2026-27']
    params = fit_game_params(tg[tg.season.isin(['2023-24', '2024-25', '2025-26'])])
    gids = [g for g in gl.game_id.unique() if (tg26.game_id == g).any()]
    if max_games: gids = gids[:max_games]
    p_yes = {}
    paths = {}
    for gid in gids:
        sub = tg26[tg26.game_id == gid]
        if len(sub) < 2: continue
        try:
            path = get_game_sim(data, rng, N, params, gid=gid)
            paths[gid] = path
            p_yes[gid] = {}
        except Exception:
            continue
    for i, row in gl.iterrows():
        gid = row['game_id']
        if gid not in paths: continue
        p = game_leg_p_yes(row, paths[gid], paths[gid]['home_team'], paths[gid]['away_team'])
        p_yes[gid][i] = p
    psim = np.full(len(gl), np.nan)
    for i, row in gl.iterrows():
        gid = row['game_id']
        if gid not in p_yes: continue
        py = p_yes[gid].get(i, np.nan)
        if not np.isfinite(py): continue
        psim[i] = py if str(row['side']).lower() == 'yes' else 1.0 - py
    gl['p_sim'] = psim
    gl['market_mid'] = (gl['ask'] + gl['bid']) / 2.0
    ev = gl[np.isfinite(gl.p_sim) & gl.hit.notna()].copy()
    out = {'n_legs': int(len(ev)), 'n_games': len(paths), 'dates': int(ev.game_date_pt.nunique()) if len(ev) else 0,
           'calib': {}, 'by_market': {}, 'roi_cells': [], 'params': params}
    for name, col in [('sim', 'p_sim'), ('market_mid', 'market_mid')]:
        out['calib'][name] = calib_metrics(ev['hit'], ev[col])
        out['by_market'][name] = {m: calib_metrics(g['hit'], g[col]) for m, g in ev.groupby('market_type')}
    rc = []
    for mkt, g in ev.groupby('market_type'):
        rc += roi_cells(g, 'p_sim', 'ask', 'hit', 'game_date_pt', edges=(0.03, 0.05, 0.08, 0.12),
                        p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)), label=f'sim|{mkt}')
    rc += roi_cells(ev, 'p_sim', 'ask', 'hit', 'game_date_pt', edges=(0.03, 0.05, 0.08, 0.12),
                    p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)), label='sim|all')
    out['roi_cells'] = bh_qvalues(rc)
    # floor calibration (both sides all legs)
    out['floor_calib'] = calib_metrics(ev['hit'], ev['p_sim'])
    return out, ev

def period_p_yes(row, path, period, event_away, event_home, home_team, away_team):
    if period == '1Q':
        a_score, h_score = path['q1_away'], path['q1_home']
    elif period == '1H':
        a_score, h_score = path['h1_away'], path['h1_home']
    else:
        return np.nan
    mt = row['mtype']
    if mt == 'TOTAL':
        return float(np.mean((a_score + h_score) > float(row['strike'])))
    suf = str(row['suffix'])
    codes = [event_away, event_home]
    tcode, _ = parse_team_suffix(suf, codes)
    if mt == 'SPREAD':
        if tcode == event_away:
            m = a_score - h_score
        elif tcode == event_home:
            m = h_score - a_score
        else:
            return np.nan
        return float(np.mean(m > float(row['strike'])))
    if mt == 'WINNER':
        if tcode == 'TIE':
            return float(np.mean(h_score == a_score))
        if tcode == event_away:
            return float(np.mean(a_score > h_score))
        if tcode == event_home:
            return float(np.mean(h_score > a_score))
        return np.nan
    if mt == 'TEAMTOTAL':
        if tcode == event_away:
            return float(np.mean(a_score > float(row['strike'])))
        if tcode == event_home:
            return float(np.mean(h_score > float(row['strike'])))
        return np.nan
    return np.nan

def eval_nba_periods(data, N, rng, max_games=None):
    per = data['periods'].copy()
    ng = data['ng']
    params = fit_game_params(data['tg'][data['tg'].season.isin(['2023-24', '2024-25', '2025-26'])])
    # event key mapping from 2026-27 games
    ev_map = {}
    for r in ng.itertuples(index=False):
        d = pd.Timestamp(r.date_et)
        away = E2K.get(r.away, r.away); home = E2K.get(r.home, r.home)
        key = d.strftime('%y%b%d').upper() + away + home
        ev_map[key] = str(r.gid)
    per['ev_key'] = per['gid'].astype(str)
    per['game_id'] = per['ev_key'].map(ev_map)
    cov = float(per['game_id'].notna().mean())
    gids = [g for g in per['game_id'].dropna().unique()]
    paths = {}
    for gid in gids:
        try:
            paths[gid] = get_game_sim(data, rng, N, params, gid=gid)
        except Exception:
            continue
    psim = np.full(len(per), np.nan)
    for i, row in per.iterrows():
        gid = row['game_id']
        if pd.isna(gid) or gid not in paths: continue
        path = paths[gid]
        ev = str(row['ev_key'])
        # parse event away/home codes from event key: last letters; use matched game aliases
        ht = path['home_team']; at = path['away_team']
        event_home = E2K.get(ht, ht); event_away = E2K.get(at, at)
        py = period_p_yes(row, path, row['period'], event_away, event_home, ht, at)
        if not np.isfinite(py): continue
        psim[i] = py if str(row['side']).upper() == 'YES' else 1.0 - py
    per['p_sim'] = psim
    per['market_mid'] = (per['bid_s'] + per['ask_s']) / 2.0
    ev = per[np.isfinite(per.p_sim) & per.hit.notna()].copy()
    out = {'coverage_event_map': cov, 'n_legs': int(len(ev)), 'n_events': int(per.loc[per.game_id.notna(), 'ev_key'].nunique()),
           'dates': int(ev.gamedate.nunique()) if len(ev) else 0, 'calib': {}, 'by_period_mtype': {},
           'by_period': {}, 'roi_cells': []}
    for name, col in [('sim', 'p_sim'), ('market_mid', 'market_mid')]:
        out['calib'][name] = calib_metrics(ev['hit'], ev[col])
        out['by_period_mtype'][name] = {f'{p}|{m}': calib_metrics(g['hit'], g[col])
                                        for (p, m), g in ev.groupby(['period', 'mtype'])}
        out['by_period'][name] = {p: calib_metrics(g['hit'], g[col]) for p, g in ev.groupby('period')}
    rc = []
    for (period, mkt), g in ev.groupby(['period', 'mtype']):
        rc += roi_cells(g, 'p_sim', 'ask_s', 'hit', 'gamedate', edges=(0.03, 0.05, 0.08, 0.12),
                        p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)), label=f'sim|{period}|{mkt}')
    for period, g in ev.groupby('period'):
        rc += roi_cells(g, 'p_sim', 'ask_s', 'hit', 'gamedate', edges=(0.03, 0.05, 0.08, 0.12),
                        p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)), label=f'sim|{period}|all')
    out['roi_cells'] = bh_qvalues(rc)
    out['floor_calib'] = calib_metrics(ev['hit'], ev['p_sim'])
    return out, ev

def expected_margin_hist(data, season, team, gid):
    m = data['tg'][(data['tg'].season == season) & (data['tg'].game_id.astype(str) == str(gid)) & (data['tg'].team == team)]
    if len(m) == 0: return np.nan
    return float(m.iloc[0].margin if 'margin' in m.columns else (m.iloc[0].team_pts - m.iloc[0].opp_pts))

def add_hist_margins(data):
    tg = data['tg']
    if 'margin' not in tg.columns:
        tg['margin'] = tg['team_pts'] - tg['opp_pts']
    else:
        tg['margin'] = tg['margin'].fillna(tg['team_pts'] - tg['opp_pts'])

def q1_share_constants(data):
    q = data['hist_q1']
    q = q[(q.valid_game == 1) & (q.full_minutes > 0)]
    share_pts = float((q['points'].sum() / max(q['full_points'].sum(), 1)))
    share_reb = float((q['rebounds'].sum() / max(q['full_rebounds'].sum(), 1)))
    # residual sd ratios
    s = q.dropna(subset=['points', 'full_points', 'points_projection'])
    if len(s) > 100:
        rq = (s['points'] - s['points_q10'].fillna(s['points'])).std()
        rf = (s['full_points'] - s['full_points'].fillna(s['full_points'])).std()
        sd_ratio_q1 = float(rq / max(rf, 1e-6))
    else:
        sd_ratio_q1 = 0.68
    sd_ratio_q1 = float(np.clip(sd_ratio_q1, 0.4, 0.9))
    return {'share_pts': share_pts, 'share_reb': share_reb, 'sd_ratio_q1': sd_ratio_q1,
            'share_ast': 0.24, 'share_h1': 0.52, 'sd_ratio_h1': 0.74}

def eval_nba_q1_hist_floors(data, max_rows=None):
    """Historical player_q1 (2023-26): compare full-game vs Q1 high-prob floors; walk-forward."""
    q = data['hist_q1'].copy()
    q['game_id'] = q['game_id'].astype(str)
    add_hist_margins(data)
    tg = data['tg']
    margins = tg[['game_id', 'team', 'margin']].drop_duplicates(['game_id', 'team'])
    q = q.merge(margins, on=['game_id', 'team'], how='left', suffixes=('', '_tg'))
    if 'margin' not in q.columns:
        q['margin'] = q.get('margin_tg')
    elif 'margin_tg' in q.columns:
        q['margin'] = q['margin'].fillna(q['margin_tg'])
    q['abs_margin'] = q['margin'].abs()
    consts = q1_share_constants(data)
    zgrid = np.array([-2.0, -1.8, -1.6, -1.45, -1.3, -1.1, -0.9, -0.6, -0.3, 0.0])
    folds = [('F1', ['2023-24'], '2024-25'), ('F2', ['2023-24', '2024-25'], '2025-26')]
    out = {'folds': [], 'constants': consts}
    for fold, tr_s, te_s in folds:
        tr = q[q.season.isin(tr_s) & (q.valid_game == 1) & (q.full_minutes > 0)].copy()
        te = q[(q.season == te_s) & (q.valid_game == 1) & (q.full_minutes > 0)].copy()
        if max_rows:
            te = te.head(max_rows)
        fold_res = {'fold': fold, 'test_season': te_s, 'n_player_games': int(len(te)), 'stats': {}}
        for stat, full_col, q1_col, proj_col, q10_col in [
                ('pts', 'full_points', 'points', 'points_projection', 'points_q10'),
                ('reb', 'full_rebounds', 'rebounds', 'rebounds_projection', 'rebounds_q10')]:
            # train full model
            trf = tr.dropna(subset=[full_col, proj_col])
            Xf = np.column_stack([np.ones(len(trf)), trf[proj_col].to_numpy(float)])
            bf, *_ = np.linalg.lstsq(Xf, trf[full_col].to_numpy(float), rcond=None)
            res_f = trf[full_col].to_numpy(float) - Xf @ bf
            sdf = float(np.std(res_f))
            # train Q1 model
            trq = tr.dropna(subset=[q1_col, q10_col, proj_col])
            Xq = np.column_stack([np.ones(len(trq)), trq[q10_col].to_numpy(float), trq[proj_col].to_numpy(float)])
            bq, *_ = np.linalg.lstsq(Xq, trq[q1_col].to_numpy(float), rcond=None)
            res_q = trq[q1_col].to_numpy(float) - Xq @ bq
            sdq = float(np.std(res_q))
            # test
            tf = te.dropna(subset=[full_col, proj_col])
            tq = te.dropna(subset=[q1_col, q10_col, proj_col])
            # use common rows for fair comparison
            common = te.dropna(subset=[full_col, q1_col, proj_col, q10_col]).copy()
            y_f = common[full_col].to_numpy(float)
            y_q = common[q1_col].to_numpy(float)
            mu_f = bf[0] + bf[1] * common[proj_col].to_numpy(float)
            mu_q = bq[0] + bq[1] * common[q10_col].to_numpy(float) + bq[2] * common[proj_col].to_numpy(float)
            recs = []
            for name, y, mu, sd in [('full', y_f, mu_f, sdf), ('q1', y_q, mu_q, sdq)]:
                for z in zgrid:
                    line = mu + z * sd
                    p = 1.0 - 0.5 * (1.0 + math.erf((line - mu) / (sd * math.sqrt(2.0)))) if False else 0.5 * math.erfc((line - mu) / (sd * math.sqrt(2.0)))
                    p = 0.5 * math.erfc((line - mu) / (sd * math.sqrt(2.0)))  # P(X > line)
                    yhat = (y > line).astype(float)
                    recs.append(pd.DataFrame({'p': p, 'y': yhat, 'model': name}))
            rec = pd.concat(recs, ignore_index=True)
            # blowout subset: assign per row repeated for zgrid
            blow_mask = np.repeat((common['abs_margin'] >= 15).to_numpy(), len(zgrid))
            stat_res = {}
            for name in ['full', 'q1']:
                r = rec[rec.model == name]
                stat_res[name] = calib_metrics(r.y, r.p)
                bm = blow_mask if len(blow_mask) == len(r) else None
                if bm is not None and bm.sum() > 0:
                    stat_res[name + '_blowout_actual'] = calib_metrics(r.y[bm], r.p[bm])
            fold_res['stats'][stat] = stat_res
        # pair/slip implication from floors: average floor hit rates by model
        fl = {}
        for stat in ['pts', 'reb']:
            for name in ['full', 'q1']:
                c = fold_res['stats'][stat][name]
                fb = c.get('floor_85_95', {})
                fp = c.get('floor_95p', {})
                fl[f'{stat}|{name}'] = {'floor_85_95_hit': fb.get('hit_rate'), 'floor_85_95_mean_p': fb.get('mean_p'),
                                        'floor_85_95_n': fb.get('n'), 'floor_95p_hit': fp.get('hit_rate'),
                                        'floor_95p_mean_p': fp.get('mean_p'), 'floor_95p_n': fp.get('n')}
        fold_res['floors'] = fl
        out['folds'].append(fold_res)
    return out

def eval_nba_f3_period_players(data, N, rng, max_games=None):
    """Diagnostic 2026-27 (Dec 3-25) Q1 / 1H / full player floor calibration using box + PBP q1h1."""
    box = data['box'].copy()
    pbp = data['pbp'].copy()
    # actuals
    b = box[box.minutes > 0].copy()
    b = b.merge(pbp[['gid', 'pid', 'q1_pts', 'h1_pts', 'q1_ast', 'h1_ast', 'q1_reb', 'h1_reb']],
                on=['gid', 'pid'], how='left')
    feat = build_box_features(box)  # pregame prior features
    feat = feat.rename(columns={'gid': 'gid', 'name_key': 'name_key'})
    b = b.merge(feat[['name_key', 'gid', 'pts_mean', 'pts_sd', 'pts_n', 'reb_mean', 'reb_sd', 'reb_n',
                      'ast_mean', 'ast_sd', 'ast_n']], on=['name_key', 'gid'], how='left')
    b['date'] = pd.to_datetime(b['date_et'])
    # F3 window Dec 3-25 2026 (max_date <= 2026-12-26); exclude games after cutoff
    b = b[(b.date >= '2026-12-03') & (b.date <= '2026-12-26')].copy()
    ng = data['ng'].copy()
    ng['date_et'] = pd.to_datetime(ng['date_et'])
    ng['gid'] = ng['gid'].astype(str)
    ng['margin_abs'] = (ng['home_score'] - ng['away_score']).abs()
    b['gid'] = b['gid'].astype(str)
    b = b.merge(ng[['gid', 'margin_abs']], on='gid', how='left')
    if max_games:
        keep = sorted(b.gid.unique())[:max_games]
        b = b[b.gid.isin(keep)]
    consts = q1_share_constants(data)
    zgrid = np.array([-2.0, -1.8, -1.6, -1.45, -1.3, -1.1, -0.9, -0.6])
    out = {'n_player_games': int(len(b)), 'dates': int(b.date.nunique()) if len(b) else 0,
           'constants': consts, 'stats': {}}
    # compute shrunk features
    for stat in ['pts', 'reb', 'ast']:
        m, sd = shrink_features(b, stat)
        b[f'{stat}_m'] = m; b[f'{stat}_sd'] = sd
    for stat, full_col, q1_col, h1_col, share_q1 in [
            ('pts', 'pts', 'q1_pts', 'h1_pts', consts['share_pts']),
            ('reb', 'reb', 'q1_reb', 'h1_reb', consts['share_reb']),
            ('ast', 'ast', 'q1_ast', 'h1_ast', consts['share_ast'])]:
        d = b.dropna(subset=[f'{stat}_m', full_col, q1_col, h1_col])
        if len(d) == 0:
            continue
        y_full = d[full_col].to_numpy(float)
        y_q1 = d[q1_col].to_numpy(float)
        y_h1 = d[h1_col].to_numpy(float)
        mu_full = d[f'{stat}_m'].to_numpy(float)
        sd_full = d[f'{stat}_sd'].to_numpy(float)
        models = {
            'full': (mu_full, sd_full, y_full),
            'q1': (mu_full * share_q1, sd_full * consts['sd_ratio_q1'], y_q1),
            'h1': (mu_full * consts['share_h1'], sd_full * consts['sd_ratio_h1'], y_h1),
        }
        stat_res = {}
        for name, (mu, sd, y) in models.items():
            recs_p = []; recs_y = []; recs_b = []
            for z in zgrid:
                line = mu + z * sd
                p = 0.5 * np.vectorize(math.erfc)((line - mu) / (sd * math.sqrt(2.0)))
                recs_p.append(p); recs_y.append((y > line).astype(float))
                recs_b.append((d['margin_abs'].to_numpy(float) >= 15).astype(float))
            P = np.concatenate(recs_p); Y = np.concatenate(recs_y); B = np.concatenate(recs_b)
            stat_res[name] = calib_metrics(Y, P)
            if B.sum() > 20:
                stat_res[name + '_blowout'] = calib_metrics(Y[B > 0.5], P[B > 0.5])
            stat_res[name + '_mean_pred'] = float(mu.mean()); stat_res[name + '_mean_sd'] = float(sd.mean())
        out['stats'][stat] = stat_res
    return out

def run_nba(stage, N=10000, seed=20261227, max_games=None):
    t0 = time.time()
    rng = np.random.default_rng(seed)
    data = load_nba(stage)
    add_hist_margins(data)
    log('NBA data loaded', round(time.time() - t0, 1), 's; N=', N)
    out = {'sport': 'NBA', 'n_paths': N, 'seed': seed, 'max_date': '2026-12-26'}
    t1 = time.time()
    out['hist'] = eval_nba_hist(data, N, rng, max_games=max_games)
    log('NBA hist done', round(time.time() - t1, 1), 's')
    t1 = time.time()
    f3, ev_f3 = eval_nba_f3(data, N, rng, max_games=max_games)
    out['f3_props'] = f3
    log('NBA f3 props done', round(time.time() - t1, 1), 's; legs', f3.get('n_legs'))
    t1 = time.time()
    gm, ev_gm = eval_nba_f3_game(data, N, rng, max_games=max_games)
    out['f3_game'] = gm
    log('NBA f3 game done', round(time.time() - t1, 1), 's; legs', gm.get('n_legs'))
    t1 = time.time()
    per, ev_per = eval_nba_periods(data, N, rng, max_games=max_games)
    out['periods_1q_1h'] = per
    log('NBA periods done', round(time.time() - t1, 1), 's; legs', per.get('n_legs'))
    t1 = time.time()
    out['q1_hist_floors'] = eval_nba_q1_hist_floors(data, max_rows=max_games)
    log('NBA q1 hist floors done', round(time.time() - t1, 1), 's')
    t1 = time.time()
    out['f3_period_player_floors'] = eval_nba_f3_period_players(data, N, rng, max_games=max_games)
    log('NBA f3 period player floors done', round(time.time() - t1, 1), 's')
    # compare full-game floors vs 1Q/1H floors
    full_fl = gm.get('floor_calib', {})
    out['floor_comparison'] = {
        'full_game_floors': {k: full_fl.get(k) for k in ['floor_85_95', 'floor_95p', 'floor_85p']},
        'period_1q_1h_floors': {p: per.get('by_period', {}).get('sim', {}).get(p, {}).get('floor_85_95') for p in ['1Q', '1H']},
        'period_1q_1h_calib': per.get('by_period', {}).get('sim'),
    }
    out['runtime_s'] = round(time.time() - t0, 1)
    path = f"{out_dir()}/eval_nba.json"
    save_json(out, path)
    log('NBA saved', path, 'runtime', out['runtime_s'], 's')
    return out

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--paths', type=int, default=int(os.environ.get('SIM_PATHS', '10000')))
    ap.add_argument('--seed', type=int, default=20261227)
    ap.add_argument('--max-games', type=int, default=None)
    args = ap.parse_args()
    stage = find_stage()
    run_nba(stage, args.paths, args.seed, args.max_games)
