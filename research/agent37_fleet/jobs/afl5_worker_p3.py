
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
    \"\"\"Diagnostic postgame classification of a bust (uses same-game outcomes; anatomy only).\"\"\"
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
