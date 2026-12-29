#!/usr/bin/env python3
"""FBQ-009: Correlation-aware parlay construction optimizer with maker concentration markup.

Read-only on derived files in research/freebuff_runs. Writes only fbq009_* files there.
Walk-forward: pair phi fit strictly on dates < test date (Nov 28-29 excluded everywhere).
RFQ markup M fit on corr_rfq_concentration.csv.
"""
import json, math, warnings
import numpy as np
import pandas as pd
from scipy import stats as st

warnings.filterwarnings('ignore')
OUT = '/workspace/master-betting/research/freebuff_runs'
SEED = 20261216
RNG = np.random.default_rng(SEED)
B_BOOT = 1000
TARGETS = [25, 100, 250, 500, 1000]
BUILDERS = ['IND', 'SPREAD', 'CORR_OPT', 'HYBRID_2G']
STRESS = {'base': 1.0, 'harsh20': 1.2, 'harsh50': 1.5}
EXCLUDE_DATES = {'2026-11-28', '2026-11-29'}
TEST_START = '2026-11-10'  # first held-out slate; prior dates warm up pair fit
FEE_RATE = 0.07


def side_combo(s1, s2):
    if s1 == s2:
        return 'yes_yes' if s1 == 'yes' else 'no_no'
    return 'yes_no'


def classify_pair(sport, a, b):
    """a,b dict with keys player_key,team,market,side,line. Mirrors corr_pairs.py."""
    if sport == 'ncaab':
        fa, fb = a['market'], b['market']
        if fa == fb:
            if fa == 'total':
                la = 0.0 if pd.isna(a['line']) else float(a['line'])
                lb = 0.0 if pd.isna(b['line']) else float(b['line'])
                if abs(la - lb) < 1e-9:
                    return 'same_market_total_line'
                return 'same_market_total_ladder'
            if fa == 'spread':
                la = 0.0 if pd.isna(a['line']) else float(a['line'])
                lb = 0.0 if pd.isna(b['line']) else float(b['line'])
                if a['team'] == b['team']:
                    if abs(la - lb) < 1e-9:
                        return 'same_team_spread_line'
                    return 'same_team_spread_ladder'
                if abs(la - lb) < 1e-9 and a['side'] != b['side']:
                    return 'same_line_spread_yes_no'
                return 'opposing_team_spread_spread'
            if fa == 'game':
                if a['team'] == b['team']:
                    if a['side'] != b['side']:
                        return 'same_team_game_yes_no'
                    return 'same_team_game'
                if a['side'] != b['side']:
                    return 'same_event_duplicate_game'
                return 'opposing_team_game'
        if 'game' in (fa, fb) and 'spread' in (fa, fb):
            ml, sp = (a, b) if fa == 'game' else (b, a)
            return 'same_team_game_spread' if ml['team'] == sp['team'] else 'opposing_team_game_spread'
        if 'game' in (fa, fb) and 'total' in (fa, fb):
            return 'game_total'
        if 'spread' in (fa, fb) and 'total' in (fa, fb):
            return 'spread_total'
        return f'{fa}_{fb}'
    if sport == 'nba':
        if a['player_key'] == b['player_key']:
            if a['market'] == b['market']:
                la = 0.0 if pd.isna(a['line']) else float(a['line'])
                lb = 0.0 if pd.isna(b['line']) else float(b['line'])
                if abs(la - lb) < 1e-9:
                    return 'same_player_same_line'
                return 'same_player_same_stat_ladder'
            return 'same_player_diff_stat'
        rel = 'teammates' if a['team'] == b['team'] else 'opponents'
        return f'{rel}_same_stat' if a['market'] == b['market'] else f'{rel}_diff_stat'
    if sport == 'nhl':
        player_mkts = {'points', 'goals', 'assists'}
        pa = a['market'] in player_mkts
        pb = b['market'] in player_mkts
        if pa and pb:
            return classify_pair('nba', a, b)
        if not pa and not pb:
            if a['market'] == b['market']:
                if a['market'] == 'total':
                    la = 0.0 if pd.isna(a['line']) else float(a['line'])
                    lb = 0.0 if pd.isna(b['line']) else float(b['line'])
                    if abs(la - lb) < 1e-9:
                        return 'same_market_total_line'
                    return 'same_market_total_ladder'
                if a['market'] == 'spread':
                    return 'same_team_spread_spread' if a['team'] == b['team'] else 'opposing_team_spread_spread'
                return 'same_market_game'
            fams = tuple(sorted([str(a['market']), str(b['market'])]))
            return f'game_line_{fams[0]}_{fams[1]}'
        pleg, gleg = (a, b) if pa else (b, a)
        return f'player_x_{gleg["market"]}'
    return 'other'


def build_pair_daily(legs):
    """Accumulate within-game unordered pair counts by (date, sport|base|combo), plus game cluster."""
    rows = []
    cols = ['player_key', 'team', 'market', 'side', 'line']
    for (sport, game), g in legs.groupby(['sport', 'game'], sort=False):
        n = len(g)
        if n < 2:
            continue
        date = str(g['date'].iloc[0])
        recs = g[cols].to_dict('records')
        y = g['hit'].to_numpy(np.int8)
        from itertools import combinations
        cnt = {}
        for i, j in combinations(range(n), 2):
            base = classify_pair(sport, recs[i], recs[j])
            combo = side_combo(str(recs[i]['side']), str(recs[j]['side']))
            key = f'{sport}|{base}|{combo}'
            a = cnt.get(key)
            if a is None:
                cnt[key] = [1, int(y[i]), int(y[j]), int(y[i] * y[j])]
            else:
                a[0] += 1; a[1] += int(y[i]); a[2] += int(y[j]); a[3] += int(y[i] * y[j])
        for key, a in cnt.items():
            rows.append((date, key, sport, game, a[0], a[1], a[2], a[3]))
    df = pd.DataFrame(rows, columns=['date', 'gkey', 'sport', 'game', 'n', 'y1', 'y2', 'y12'])
    # aggregate per (date, gkey) for cumulative fit; keep game-level for game-cluster bootstrap
    by_date = df.groupby(['date', 'gkey', 'sport'], as_index=False)[['n', 'y1', 'y2', 'y12']].sum()
    return df, by_date


def fit_phi_prior(by_date, date, shrink_k=100.0):
    """phi for each gkey from dates strictly < date (Nov28-29 already removed from by_date)."""
    prior = by_date[by_date['date'] < date]
    if prior.empty:
        return {}, {}
    agg = prior.groupby('gkey')[['n', 'y1', 'y2', 'y12']].sum()
    out = {}
    raw = {}
    for key, r in agg.iterrows():
        n = r['n']
        if n <= 0:
            continue
        p1 = r['y1'] / n; p2 = r['y2'] / n; j = r['y12'] / n
        den = math.sqrt(max(p1 * (1 - p1) * p2 * (1 - p2), 1e-12))
        phi = (j - p1 * p2) / den if den > 0 else 0.0
        phi = float(np.clip(phi, -0.95, 0.95))
        raw[key] = dict(n=int(n), phi=phi)
        out[key] = phi * (n / (n + shrink_k))
    return out, raw


def fit_markup(rfq):
    """OLS log(fill_fair_a) ~ max_game + log_n_legs + log_posted + post_rule, cluster SE by slate_date."""
    d = rfq[(rfq['fill_fair_a'] > 0) & rfq['fill_fair_a'].notna() & (rfq['n_legs'] >= 2)].copy()
    d['logM'] = np.log(d['fill_fair_a'])
    d['log_n_legs'] = np.log(d['n_legs'].clip(lower=1))
    d['log_posted'] = np.log(d['posted_mult'].clip(lower=1e-9))
    d['max_game'] = d['conc_max_game'].astype(float)
    d['post_rule'] = (d['rule'] == 'post').astype(float)
    names = ['const', 'max_game', 'log_n_legs', 'log_posted', 'post_rule']
    X = np.column_stack([np.ones(len(d)), d['max_game'], d['log_n_legs'], d['log_posted'], d['post_rule']])
    y = d['logM'].to_numpy(float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    u = y - X @ beta
    XtX_inv = np.linalg.pinv(X.T @ X)
    cl = d['slate_date'].astype(str).to_numpy()
    meat = np.zeros((X.shape[1], X.shape[1]))
    for c in np.unique(cl):
        m = cl == c
        s = X[m].T @ u[m]
        meat += np.outer(s, s)
    G = len(np.unique(cl)); N = len(d); K = X.shape[1]
    cov = XtX_inv @ meat @ XtX_inv * (G / max(G - 1, 1)) * ((N - 1) / max(N - K, 1))
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    coef = {nm: float(b) for nm, b in zip(names, beta)}
    se_d = {nm: float(s) for nm, s in zip(names, se)}
    r2 = float(1 - np.sum(u ** 2) / np.sum((y - y.mean()) ** 2))
    # OOS temporal check: fit on first 70% dates, test on rest
    cut = '2026-12-08'
    tr = d[d['slate_date'].astype(str) <= cut]; te = d[d['slate_date'].astype(str) > cut]
    oos = None
    if len(tr) >= 10 and len(te) >= 10:
        Xtr = np.column_stack([np.ones(len(tr)), tr['max_game'], tr['log_n_legs'], tr['log_posted'], tr['post_rule']])
        btr, *_ = np.linalg.lstsq(Xtr, tr['logM'].to_numpy(float), rcond=None)
        Xte = np.column_stack([np.ones(len(te)), te['max_game'], te['log_n_legs'], te['log_posted'], te['post_rule']])
        pred = Xte @ btr
        oos = dict(cut=cut, n_fit=int(len(tr)), n_test=int(len(te)),
                   mae_test=float(np.mean(np.abs(pred - te['logM'].to_numpy(float)))),
                   r2_test=float(1 - np.sum((pred - te['logM']) ** 2) / np.sum((te['logM'] - te['logM'].mean()) ** 2)),
                   coef_fit={nm: float(b) for nm, b in zip(names, btr)})
    return coef, se_d, r2, oos, d


def logM_predict(coef, n_legs, max_game, posted_mult, n_sports=1, rule_post=0.0):
    """Empirical RFQ markup M (fill_fair_a). n_sports coefficient fixed at 0 (not identifiable in fills)."""
    n_legs = np.maximum(np.asarray(n_legs, float), 1.0)
    max_game = np.asarray(max_game, float)
    posted_mult = np.maximum(np.asarray(posted_mult, float), 1e-12)
    z = (coef['const'] + coef['max_game'] * max_game + coef['log_n_legs'] * np.log(n_legs)
         + coef['log_posted'] * np.log(posted_mult) + coef['post_rule'] * rule_post)
    return np.clip(np.exp(z), 0.02, 1.0)


def markup_stress(M, factor):
    """Harsher markup: effective price a = prod(ask)/M is multiplied by factor.
    factor>1 => M_stress = M/factor (base factor=1)."""
    if factor == 1.0:
        return M
    return np.clip(M / factor, 0.005, 1.0)


def pair_loglift_matrix(g_univ, sport, phi_dict, raw_phi):
    """Matrix of log lift for pairs within one game; 0 on diagonal/outside.
    Uses phi_shrunk; missing group -> 0. Caps pair log-lift to +/- 1.5."""
    n = len(g_univ)
    L = np.zeros((n, n))
    if n < 2:
        return L
    recs = g_univ[['player_key', 'team', 'market', 'side', 'line']].to_dict('records')
    p = g_univ['p'].to_numpy(float)
    from itertools import combinations
    for i, j in combinations(range(n), 2):
        base = classify_pair(sport, recs[i], recs[j])
        combo = side_combo(str(recs[i]['side']), str(recs[j]['side']))
        phi = phi_dict.get(f'{sport}|{base}|{combo}', 0.0)
        if phi == 0.0:
            continue
        pj = p[i] * p[j] + phi * math.sqrt(max(p[i] * (1 - p[i]) * p[j] * (1 - p[j]), 1e-12))
        lo = max(1e-6, p[i] + p[j] - 1.0)
        hi = min(p[i], p[j]) * 0.999
        pj = min(max(pj, lo), hi)
        ll = math.log(pj / (p[i] * p[j]))
        ll = float(np.clip(ll, -1.5, 1.5))
        L[i, j] = L[j, i] = ll
    return L


def joint_prob_est(sel_idx, univ, games_arr, L_by_game, g_local_pos):
    """Pairwise product lift estimate capped at min selected marginal p."""
    if len(sel_idx) == 0:
        return np.nan
    p = univ['p'].to_numpy(float)
    logp = np.log(p[sel_idx]).sum()
    gam = games_arr[sel_idx]
    total_ll = 0.0
    byg = {}
    for q, gi in enumerate(gam):
        byg.setdefault(gi, []).append(sel_idx[q])
    for gi, idxs in byg.items():
        if len(idxs) < 2:
            continue
        entry = L_by_game.get(gi)
        if entry is None:
            continue
        loc, Lsub = entry
        for a in range(len(idxs)):
            la = g_local_pos[idxs[a]]
            for b in range(a + 1, len(idxs)):
                lb = g_local_pos[idxs[b]]
                total_ll += Lsub[la, lb]
    lp = logp + total_ll
    cap = float(np.min(p[sel_idx])) * 0.999
    pj = math.exp(min(lp, 0.0))
    return float(min(pj, cap))


def build_tickets(univ, date, target, builder, coef, phi_dict, raw_phi, rules_post=0.0):
    """Greedy ticket builder. Returns dict or None if infeasible."""
    n = len(univ)
    if n == 0:
        return None
    p = univ['p'].to_numpy(float)
    ask = univ['ask'].to_numpy(float)
    hit = univ['hit'].to_numpy(int)
    games = univ['game'].astype(str).to_numpy()
    sports = univ['sport'].astype(str).to_numpy()
    sides = univ['side'].astype(str).to_numpy()
    base_score = np.log(p) - np.log(ask)
    logp = np.log(p)

    # unique games and local maps
    ugames = sorted(pd.unique(games))
    g2i = {g: i for i, g in enumerate(ugames)}
    game_idx = np.array([g2i[g] for g in games], dtype=int)
    n_games = len(ugames)

    # per-game pair log-lift matrices on this slate's universe
    L_by_game = {}
    for g in ugames:
        loc = np.where(games == g)[0]
        if len(loc) >= 2:
            gi = g2i[g]
            sport = sports[loc[0]]
            Lsub = pair_loglift_matrix(univ.iloc[loc], sport, phi_dict, raw_phi)
            L_by_game[gi] = (loc, Lsub)
    # map global universe index -> (game index, local index inside L)
    g_local_pos = np.zeros(n, dtype=int)
    for gi, (loc, Lsub) in L_by_game.items():
        for k, row in enumerate(loc):
            g_local_pos[row] = k

    selected = []
    sel_mask = np.zeros(n, dtype=bool)
    game_cnt = np.zeros(n_games, dtype=int)
    corr_sum = np.zeros(n)
    cur_mult = 1.0
    cur_max_game = 0
    cur_sports = set()
    target_hi = target * 1.30
    target_lo = target * 0.75
    max_steps = min(n, 120)

    def delta_logM_for_candidate(cand_ask, cand_game_idx, cand_sport, n_sel, cur_maxg, cur_mult_val, cur_sports_set):
        # vectorized over candidate arrays
        new_maxg = np.maximum(cur_maxg, game_cnt[cand_game_idx] + 1)
        new_mult = cur_mult_val / cand_ask
        new_ns = np.array([len(cur_sports_set | {s}) for s in cand_sport], dtype=float)
        # n_sports coefficient is zero; compute to keep signature
        before = logM_predict(coef, max(n_sel, 1), max(cur_maxg, 1), cur_mult_val, len(cur_sports_set), rules_post)
        after = logM_predict(coef, n_sel + 1, np.maximum(new_maxg, 1), new_mult, new_ns, rules_post)
        return np.log(after) - np.log(before)

    for step in range(max_steps):
        if cur_mult >= target_lo:
            break
        allowed = ~sel_mask
        if builder == 'SPREAD':
            allowed &= (game_cnt[game_idx] == 0)
        elif builder == 'HYBRID_2G':
            allowed &= (game_cnt[game_idx] < 3)
        if not allowed.any():
            break
        # target overshoot filter: prefer legs that keep new_mult <= target_hi
        can_fit = allowed & ((cur_mult / ask) <= target_hi)
        cand_mask = can_fit if can_fit.any() else allowed
        if builder == 'IND':
            score = base_score.copy()
        elif builder == 'SPREAD':
            score = base_score.copy()
        elif builder == 'HYBRID_2G':
            # favor completed 2-3 leg stacks, correlation lift within game, NHL-NO
            stack_bonus = np.where((game_cnt[game_idx] >= 1) & (game_cnt[game_idx] < 3), 0.12, 0.0)
            nhl_no = np.where((sports == 'nhl') & (sides == 'no'), 0.05, 0.0)
            score = base_score + 0.5 * corr_sum + stack_bonus + nhl_no
        else:  # CORR_OPT
            dlogM = delta_logM_for_candidate(ask, game_idx, sports, len(selected), cur_max_game, cur_mult, cur_sports)
            score = logp + corr_sum - dlogM
        score = np.where(cand_mask, score, -np.inf)
        if not np.isfinite(score).any():
            break
        # tie-break: if no candidate fits target ceiling, pick largest ask (least overshoot) among allowed
        if not can_fit.any():
            k = int(np.argmax(np.where(allowed, ask, -np.inf)))
        else:
            k = int(np.argmax(score))
        selected.append(k)
        sel_mask[k] = True
        gi = game_idx[k]
        game_cnt[gi] += 1
        cur_max_game = max(cur_max_game, int(game_cnt[gi]))
        cur_mult = cur_mult / ask[k]
        cur_sports.add(sports[k])
        if gi in L_by_game:
            loc, Lsub = L_by_game[gi]
            lk = g_local_pos[k]
            # update corr_sum for all legs in same game
            corr_sum[loc] += Lsub[:, lk]

    posted_mult = cur_mult
    if len(selected) == 0 or posted_mult < target * 0.75 or posted_mult > target * 2.5:
        return None
    sel = np.array(selected, dtype=int)
    y_ticket = int(np.all(hit[sel] == 1))
    prod_ask = float(np.prod(ask[sel]))
    maxg = int(np.max(game_cnt))
    n_sports = len(cur_sports)
    P_est = joint_prob_est(selected, univ, games, L_by_game, g_local_pos)
    return dict(
        date=date, builder=builder, target=target, feasible=True,
        n_legs=int(len(sel)), posted_mult=float(posted_mult), prod_ask=prod_ask,
        max_game=maxg, n_games=int(np.sum(game_cnt > 0)), n_sports=int(n_sports),
        hit=y_ticket, P_joint_est=float(P_est),
        sports_mask=','.join(sorted(cur_sports)),
        selected_legs=';'.join(univ.iloc[sel]['sport'].astype(str) + '|' + univ.iloc[sel]['game'].astype(str)
                               + '|' + univ.iloc[sel]['market'].astype(str) + '|' + univ.iloc[sel]['side'].astype(str)),
    )


def bootstrap_cluster(values, clusters, B=B_BOOT, rng=RNG):
    """Percentile bootstrap of mean of values resampling clusters."""
    values = np.asarray(values, float); clusters = np.asarray(clusters)
    u = np.unique(clusters)
    if len(values) == 0 or len(u) < 2:
        return None
    by = {c: values[clusters == c] for c in u}
    sums = np.array([by[c].sum() for c in u]); cnts = np.array([len(by[c]) for c in u])
    draws = rng.integers(0, len(u), size=(B, len(u)))
    ests = sums[draws].sum(axis=1) / cnts[draws].sum(axis=1)
    point = float(values.mean())
    lo, hi = np.percentile(ests, [2.5, 97.5])
    p_pos = float((np.sum(ests <= 0) + 1) / (B + 1))
    p_two = float(min(1.0, 2 * min(p_pos, 1 - p_pos + 1.0 / (B + 1))))
    return dict(point=point, lo=float(lo), hi=float(hi), p_two=p_two, n=int(len(values)), n_clusters=int(len(u)))


def bootstrap_roi(tickets, B=B_BOOT, seed=SEED):
    """Date-clustered bootstrap for ROI = sum(r)/sum(a), hit rate, mean profit per $1 payout."""
    if len(tickets) < 2:
        return {}
    d = pd.DataFrame(tickets)
    rng = np.random.default_rng(seed)
    dates = d['date'].astype(str).to_numpy()
    u = np.unique(dates)
    if len(u) < 2:
        return {}
    r = d['r'].to_numpy(float); a = d['a'].to_numpy(float); y = d['y'].to_numpy(float)
    by = {}
    for dt in u:
        m = dates == dt
        by[dt] = (r[m].sum(), a[m].sum(), y[m].sum(), m.sum())
    vals = np.array([by[dt] for dt in u], dtype=float)
    draws = rng.integers(0, len(u), size=(B, len(u)))
    sel = vals[draws]  # B x G x 4
    R = sel[:, :, 0].sum(axis=1); A = sel[:, :, 1].sum(axis=1); Y = sel[:, :, 2].sum(axis=1); C = sel[:, :, 3].sum(axis=1)
    roi_b = R / np.maximum(A, 1e-12)
    hit_b = Y / np.maximum(C, 1e-12)
    prof_b = R / np.maximum(C, 1e-12)
    point_roi = float(r.sum() / max(a.sum(), 1e-12))
    point_hit = float(y.mean())
    point_prof = float(r.mean())
    p_roi = float((np.sum(roi_b <= 0) + 1) / (B + 1))
    p_two = float(min(1.0, 2 * min(p_roi, 1 - p_roi + 1.0 / (B + 1))))
    return dict(
        n_tickets=int(len(d)), n_dates=int(len(u)),
        hit=dict(point=point_hit, lo=float(np.percentile(hit_b, 2.5)), hi=float(np.percentile(hit_b, 97.5))),
        roi=dict(point=point_roi, lo=float(np.percentile(roi_b, 2.5)), hi=float(np.percentile(roi_b, 97.5)),
                 p_two=p_two, p_pos_one_sided=p_roi),
        profit_per_payout=dict(point=point_prof, lo=float(np.percentile(prof_b, 2.5)), hi=float(np.percentile(prof_b, 97.5))),
        mean_a=float(a.mean()), mean_posted_mult=float(d['posted_mult'].mean()),
        mean_M=float(d['M_base'].mean()), mean_n_legs=float(d['n_legs'].mean()),
        mean_P_est=float(d['P_joint_est'].mean()),
    )


def bh_holm(pvals):
    """Return BH q-values and Holm adjusted p-values for a list of p-values."""
    p = np.asarray(pvals, float); m = len(p)
    order = np.argsort(p)
    q = np.empty(m); holm = np.empty(m)
    # BH
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.clip(ranked, 0, 1)
    # Holm
    adj = np.maximum.accumulate(np.minimum(1.0, p[order] * (m - np.arange(m))))
    holm[order] = np.clip(adj, 0, 1)
    return q, holm


def main():
    print('loading legs...', flush=True)
    legs = pd.read_parquet(OUT + '/corr_legs.parquet')
    legs['date'] = legs['date'].astype(str)
    legs = legs[(legs['hit'].isin([0, 1])) & legs['p'].notna() & legs['ask'].notna()
                & (legs['ask'] > 0) & (legs['ask'] < 1) & (legs['p'] > 0) & (legs['p'] < 1)].copy()
    legs = legs[~legs['date'].isin(EXCLUDE_DATES)].copy()
    legs['game'] = legs['game'].astype(str)
    legs['sport'] = legs['sport'].astype(str)

    print('building pair daily stats...', flush=True)
    pair_game, pair_date = build_pair_daily(legs)
    print('pair_date rows', len(pair_date), flush=True)

    # RFQ markup
    rfq = pd.read_csv(OUT + '/corr_rfq_concentration.csv')
    coef, coef_se, markup_r2, markup_oos, rfq_valid = fit_markup(rfq)
    print('markup coef', coef, 'r2', markup_r2, flush=True)

    # test dates
    all_dates = sorted(legs['date'].unique())
    test_dates = [d for d in all_dates if d >= TEST_START]
    print('test dates', len(test_dates), test_dates[0], test_dates[-1], flush=True)

    ticket_rows = []
    infeasible = []
    phi_diag = []
    for di, date in enumerate(test_dates):
        phi_dict, raw_phi = fit_phi_prior(pair_date, date)
        # snapshot fit info for diagnostics
        if raw_phi:
            vals = np.array([v['phi'] for v in raw_phi.values()])
            phi_diag.append(dict(date=date, n_groups=len(vals), mean_abs_phi=float(np.mean(np.abs(vals)))))
        univ = legs[(legs['date'] == date) & (legs['p'] >= 0.80)].copy().reset_index(drop=True)
        if len(univ) == 0:
            continue
        for target in TARGETS:
            for builder in BUILDERS:
                res = build_tickets(univ, date, target, builder, coef, phi_dict, raw_phi)
                if res is None:
                    infeasible.append(dict(date=date, target=target, builder=builder, n_univ=int(len(univ)),
                                           n_games=int(univ['game'].nunique())))
                    continue
                M_base = float(logM_predict(coef, res['n_legs'], res['max_game'], res['posted_mult'],
                                            res['n_sports'], rule_post=0.0))
                res['M_base'] = M_base
                res['sports_mask'] = res['sports_mask']
                ticket_rows.append(res)
        if (di + 1) % 5 == 0:
            print(f'  built {di+1}/{len(test_dates)} dates, tickets={len(ticket_rows)}', flush=True)

    tdf = pd.DataFrame(ticket_rows)
    print('tickets built', len(tdf), 'infeasible', len(infeasible), flush=True)

    # score under markup stress scenarios
    scored = []
    for _, row in tdf.iterrows():
        for sname, factor in STRESS.items():
            M = markup_stress(row['M_base'], factor)
            a = float(row['prod_ask'] / M)
            y = float(row['hit'])
            fee = FEE_RATE * a * (1 - a)
            r = y - a - fee
            rec = row.to_dict()
            rec.update(stress=sname, M=M, a=a, fee=fee, r=r, y=y, roi=r / a if a > 0 else np.nan)
            scored.append(rec)
    sdf = pd.DataFrame(scored)

    # summaries by builder/target/stress
    summary = []
    for sname in STRESS:
        for target in TARGETS:
            for builder in BUILDERS:
                sub = sdf[(sdf['stress'] == sname) & (sdf['target'] == target) & (sdf['builder'] == builder)]
                if len(sub) == 0:
                    summary.append(dict(stress=sname, target=target, builder=builder, n_tickets=0))
                    continue
                bs = bootstrap_roi(sub.to_dict('records'), B=B_BOOT, seed=SEED + target + len(builder))
                summary.append(dict(stress=sname, target=target, builder=builder,
                                    n_univ_dates=int(len(test_dates)),
                                    n_feasible_dates=int(sub['date'].nunique()),
                                    **bs))
    sumdf = pd.DataFrame([s for s in summary if s.get('n_tickets', 0) > 0])
    # multiplicity across all builder x target x stress ROI tests
    if len(sumdf) > 0:
        pvals = sumdf['roi'].apply(lambda x: x['p_two']).to_numpy()
        q, holm = bh_holm(pvals)
        sumdf['roi_p_two'] = pvals
        sumdf['bh_q'] = q
        sumdf['holm_p'] = holm
        sumdf['roi_lo'] = sumdf['roi'].apply(lambda x: x['lo'])
        sumdf['roi_hi'] = sumdf['roi'].apply(lambda x: x['hi'])
        sumdf['roi_point'] = sumdf['roi'].apply(lambda x: x['point'])
        sumdf['hit_point'] = sumdf['hit'].apply(lambda x: x['point'])
        sumdf['hit_lo'] = sumdf['hit'].apply(lambda x: x['lo'])
        sumdf['hit_hi'] = sumdf['hit'].apply(lambda x: x['hi'])
        sumdf['profit_point'] = sumdf['profit_per_payout'].apply(lambda x: x['point'])
        sumdf['profit_lo'] = sumdf['profit_per_payout'].apply(lambda x: x['lo'])
        sumdf['profit_hi'] = sumdf['profit_per_payout'].apply(lambda x: x['hi'])
        sumdf['ci_gt0'] = sumdf['roi_lo'] > 0
    sumdf.to_csv(OUT + '/fbq009_builder_target_summary.csv', index=False)

    # paired comparisons CORR_OPT vs IND/SPREAD (base markup), date-clustered
    comps = []
    base = sdf[sdf['stress'] == 'base']
    for target in TARGETS:
        for other in ['IND', 'SPREAD', 'HYBRID_2G']:
            a = base[(base['builder'] == 'CORR_OPT') & (base['target'] == target)].set_index('date')
            b = base[(base['builder'] == other) & (base['target'] == target)].set_index('date')
            common = sorted(set(a.index) & set(b.index))
            if len(common) < 2:
                comps.append(dict(target=target, comparison=f'CORR_OPT_vs_{other}', n_common_dates=len(common)))
                continue
            aa = a.loc[common]; bb = b.loc[common]
            # paired diff ROI on each date: r/a differences (same date, both one ticket)
            dr = (aa['roi'].to_numpy(float) - bb['roi'].to_numpy(float))
            dy = (aa['y'].to_numpy(float) - bb['y'].to_numpy(float))
            dprofit = (aa['r'].to_numpy(float) - bb['r'].to_numpy(float))
            boot_r = bootstrap_cluster(dr, np.array(common), B=B_BOOT)
            boot_y = bootstrap_cluster(dy, np.array(common), B=B_BOOT)
            boot_p = bootstrap_cluster(dprofit, np.array(common), B=B_BOOT)
            comps.append(dict(target=target, comparison=f'CORR_OPT_vs_{other}',
                              n_common_dates=len(common),
                              corr_roi_point=float(aa['roi'].mean()), other_roi_point=float(bb['roi'].mean()),
                              diff_roi=boot_r, diff_hit=boot_y, diff_profit_per_payout=boot_p,
                              corr_hit=float(aa['y'].mean()), other_hit=float(bb['y'].mean())))
    with open(OUT + '/fbq009_comparisons.json', 'w') as f:
        json.dump(comps, f, indent=1, default=lambda o: None)

    # leg-level calibration + game/date-clustered CIs (p>=0.8 universe, all test dates, excluded Nov28-29)
    test_legs = legs[(legs['date'].isin(test_dates)) & (legs['p'] >= 0.80)].copy()
    test_legs['edge'] = test_legs['hit'] - test_legs['ask']
    calib = []
    for sport, g in [('ALL', test_legs)] + [(s, test_legs[test_legs['sport'] == s]) for s in ['nba', 'nhl', 'ncaab']]:
        if len(g) < 2:
            continue
        rec = dict(sport=sport, n_legs=int(len(g)), hit=float(g['hit'].mean()), p=float(g['p'].mean()),
                   ask=float(g['ask'].mean()), edge_per_payout=float(g['edge'].mean()))
        for clname, clcol in [('game', 'game'), ('date', 'date')]:
            bs = bootstrap_cluster(g['edge'].to_numpy(float), g[clcol].astype(str).to_numpy(), B=B_BOOT,
                                   rng=np.random.default_rng(SEED + 17))
            rec[f'edge_game_CI' if clname == 'game' else 'edge_date_CI'] = [bs['lo'], bs['hi']] if bs else None
            rec[f'edge_{clname}_p_two'] = bs['p_two'] if bs else None
        hid = bootstrap_cluster(g['hit'].to_numpy(float), g['date'].astype(str).to_numpy(), B=B_BOOT,
                                rng=np.random.default_rng(SEED + 31))
        rec['hit_date_CI'] = [hid['lo'], hid['hi']] if hid else None
        calib.append(rec)

    # feasibility table
    infeas = pd.DataFrame(infeasible)
    feas_tbl = []
    if len(infeas):
        cnt = infeas.groupby(['builder', 'target'])['date'].nunique().unstack(fill_value=0)
        for b in BUILDERS:
            for t in TARGETS:
                n_inf = int(cnt.loc[b, t]) if (b in cnt.index and t in cnt.columns) else 0
                n_feas = int(sdf[(sdf['stress'] == 'base') & (sdf['builder'] == b) & (sdf['target'] == t)]['date'].nunique())
                feas_tbl.append(dict(builder=b, target=t, n_feasible_dates=n_feas, n_infeasible_dates=n_inf))

    # save tickets
    sdf.drop(columns=['sports_mask'], errors='ignore').to_csv(OUT + '/fbq009_tickets.csv', index=False)

    # markup details
    markup_meta = dict(
        formula='log(fill_fair_a) = const + b_max_game*max_game + b_logn*log(n_legs) + b_logposted*log(posted_mult) + b_post*I(rule==post); n_sports coefficient fixed 0 (not identifiable in fills)',
        coef=coef, se_cluster_slate_date=coef_se, r2=r2 if False else markup_r2,
        oos_temporal_split=markup_oos, n_fills=int(len(rfq_valid)),
        markup_stress='effective cost a = prod(ask)/M multiplied by factor; M_stress = M_base/factor; factors base=1.0, harsh20=1.2, harsh50=1.5; M clipped [0.005,1]',
        note='base evaluated at pre-rule indicator 0 (conservative); n_sports term absent because fills have no sport labels',
    )

    # verdict flags
    verdict = {}
    if len(sumdf):
        any_ci = sumdf[sumdf['ci_gt0']]
        verdict['any_builder_roi_lower_ci_gt0'] = bool(len(any_ci) > 0)
        verdict['n_positive_lower_ci_tests'] = int(len(any_ci))
        verdict['best_roi_row'] = sumdf.sort_values('roi_point', ascending=False).head(1)[
            ['stress', 'target', 'builder', 'n_tickets', 'roi_point', 'roi_lo', 'roi_hi', 'hit_point', 'bh_q', 'holm_p']].to_dict('records')
        verdict['n_tests'] = int(len(sumdf))
        # base only verdict by target
    # CORR_OPT beats SPREAD/IND?
    beats = []
    for c in comps:
        if 'diff_roi' in c and c['diff_roi']:
            beats.append(dict(target=c['target'], comparison=c['comparison'],
                              diff_roi=c['diff_roi']['point'], diff_roi_lo=c['diff_roi']['lo'],
                              diff_roi_hi=c['diff_roi']['hi'], diff_roi_p_two=c['diff_roi']['p_two'],
                              diff_hit=c['diff_hit']['point'], diff_hit_lo=c['diff_hit']['lo'],
                              diff_hit_hi=c['diff_hit']['hi'], diff_hit_p_two=c['diff_hit']['p_two']))
    verdict['paired_comparisons_base'] = beats

    out = dict(
        study='FBQ-009 correlation-aware parlay construction optimizer',
        method=dict(
            universe='corr_legs.parquet, p>=0.80, 0<ask<1, hit in {0,1}, Nov 28-29 2026 excluded from fit and scoring',
            walk_forward=f'pair phi fit on dates strictly < test date (shrink k=100 toward 0); test dates {test_dates[0]} to {test_dates[-1]} ({len(test_dates)} dates)',
            pair_group='(sport, relationship_type, side_pair)',
            joint_model='P_joint_est = min(exp(sum log p + sum within-game pair log lift), 0.999*min p); cross-game pairs independent; pair log-lift capped +/-1.5',
            builders={
                'IND': 'highest log(p/ask), no concentration constraint',
                'SPREAD': 'max 1 leg per game, highest log(p/ask)',
                'CORR_OPT': 'greedy maximize delta[log P_joint_est - log M_est]',
                'HYBRID_2G': 'max 3 legs per game (2-3 leg stacks), score log(p/ask)+0.5*corr_sum+stack bonus+NHL-NO bonus',
            },
            target_band='posted_mult within [0.75T, 2.5T] (greedy stops at >=0.75T, candidates filtered to <=1.30T when possible)',
            roi='r = y - a - 0.07*a*(1-a) per $1 payout; a = prod(ask)/M_stress; ROI = sum(r)/sum(a)',
            bootstrap=f'{B_BOOT} resamples clustered by slate date',
            multiplicity='BH q-values and Holm adjusted p-values across all builder x target x stress ROI tests',
        ),
        markup=markup_meta,
        leg_calibration=calib,
        feasibility=feas_tbl,
        verdict=verdict,
        summary=[{k: (v if not isinstance(v, (np.floating, np.integer)) else float(v))
                  for k, v in row.items()} for row in sumdf.to_dict('records')],
    )
    with open(OUT + '/fbq009_parlay_optimizer.json', 'w') as f:
        json.dump(out, f, indent=1, default=lambda o: None)
    print('done. summary rows', len(sumdf), 'verdict', verdict.get('any_builder_roi_lower_ci_gt0'), flush=True)


if __name__ == '__main__':
    main()
