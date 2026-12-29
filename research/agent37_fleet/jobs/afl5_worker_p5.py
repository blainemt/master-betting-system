
# ======================= TRACK 3: correlated busts across tickets =======================
def ticket_tables(T, pregame_only=True, hp_only=False):
    X = T.copy()
    if pregame_only: X = X[X.pregame]
    if hp_only: X = X[X.ask >= 0.80]
    return X

def pair_stats(X, relation_fn, max_pairs_per_ticket=4000, seed=0):
    \"\"\"Collect leg pairs within tickets by relation; dedupe identical leg pairs across tickets.\"\"\"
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
    \"\"\"Apply ticket-construction caps by dropping legs (in original leg order) that violate caps.\"\"\"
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
    \"\"\"Same-slate systemic busts: per sport-date bust rate dispersion vs binomial expectation.\"\"\"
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
