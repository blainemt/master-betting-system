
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
    \"\"\"Expanding walk-forward by date: train on dates < d, predict date d. Returns OOS predictions.\"\"\"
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
    \"\"\"Within each OOS date, veto the top-fraction highest predicted bust risk (threshold from prior OOS dates'
    score distribution when available, else within-date rank). Evaluate kept vs all.\"\"\"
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
    \"\"\"Rule vetoes: thresholds that are quantile-based are computed on prior dates only (expanding).\"\"\"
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
