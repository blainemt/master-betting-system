import os, json, math, glob
import numpy as np
import pandas as pd

IN = os.environ.get('AGENT37_INPUT_DIR', '.')
OUT = os.environ.get('AGENT37_OUTPUT_DIR', '.')
os.makedirs(OUT, exist_ok=True)

def find_file(name):
    for root, dirs, files in os.walk(IN):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)

def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k,v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        try:
            v = float(obj)
            return None if (math.isnan(v) or math.isinf(v)) else v
        except Exception:
            return None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj

def taker_fee(p):
    # exact Kalshi taker fee per 1 contract at price p (dollars), ceil to cent
    return math.ceil(7.0 * float(p) * (1.0 - float(p)) - 1e-12) / 100.0 if p < 1 else 0.0

def fee_flat_dollar(ask):
    # frozen evaluator semantics: contracts = 1/ask, fee = ceil(rate*contracts*ask*(1-ask)*100)/100
    a = np.asarray(ask, float)
    contracts = 1.0 / a
    fee = np.ceil(0.07 * contracts * a * (1.0 - a) * 100.0 - 1e-12) / 100.0
    return contracts, fee

def brier(p, y):
    return float(np.mean((np.asarray(p,float)-np.asarray(y,float))**2)) if len(y) else None

def logloss(p, y):
    p = np.clip(np.asarray(p,float), 1e-6, 1-1e-6)
    y = np.asarray(y,float)
    return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))) if len(y) else None

def cluster_ratio_stats(pnl, cap, clusters, B=1000, seed=20261227):
    pnl = np.asarray(pnl,float); cap = np.asarray(cap,float); clusters = np.asarray(clusters).astype(str)
    n = len(pnl)
    if n == 0: return {}
    roi = float(pnl.sum()/cap.sum()) if cap.sum() > 0 else None
    codes, uniq = pd.factorize(clusters)
    G = len(uniq)
    cpnl = np.bincount(codes, weights=pnl, minlength=G)
    ccap = np.bincount(codes, weights=cap, minlength=G)
    # cluster-robust influence t for ratio
    if n > 1:
        infl = (pnl - roi*cap) / cap.sum()
        cinfl = np.bincount(codes, weights=infl, minlength=G)
        var = (G/(G-1)) * np.sum(cinfl**2) if G > 1 else np.inf
        se = math.sqrt(max(var, 0.0))
        t = float(roi/se) if se > 0 else None
    else:
        t = None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    rois = cpnl[idx].sum(axis=1) / ccap[idx].sum(axis=1)
    lo, hi = np.percentile(rois, [2.5, 97.5])
    p_le0 = float((np.sum(rois <= 0) + 1) / (B + 1))
    return {'roi': roi, 't_cluster': t, 'boot95': [float(lo), float(hi)], 'p_le0': p_le0, 'n_clusters': int(G)}

def cluster_mean_stats(x, clusters, B=1000, seed=20261227):
    x = np.asarray(x,float); clusters=np.asarray(clusters).astype(str)
    n=len(x)
    if n==0: return {}
    m=float(x.mean()); codes,uniq=pd.factorize(clusters); G=len(uniq)
    if n>1 and G>1:
        infl=(x-m)/n
        cinfl=np.bincount(codes, weights=infl, minlength=G)
        var=(G/(G-1))*np.sum(cinfl**2)
        se=math.sqrt(max(var,0.0)); t=float(m/se) if se>0 else None
    else: t=None
    csum=np.bincount(codes, weights=x, minlength=G); ccnt=np.bincount(codes, minlength=G)
    rng=np.random.default_rng(seed); idx=rng.integers(0,G,size=(B,G))
    vals=csum[idx].sum(axis=1)/ccnt[idx].sum(axis=1)
    lo,hi=np.percentile(vals,[2.5,97.5])
    p_le0=float((np.sum(vals<=0)+1)/(B+1))
    return {'mean':m,'t_cluster':t,'boot95':[float(lo),float(hi)],'p_le0':p_le0,'n_clusters':int(G)}

def deving_home_prob(odds_home, odds_away):
    pass

def main():
    tg = pd.read_parquet(find_file('team_games.parquet'))
    cg = pd.read_parquet(find_file('consensus_games.parquet'))
    gf = pd.read_parquet(find_file('goalie_pregame_flags.parquet'))
    pg = pd.read_parquet(find_file('panel_games.parquet'))
    pl = pd.read_parquet(find_file('panel_legs.parquet'))
    inj = pd.read_parquet(find_file('nba_injury_snapshot.parquet'))

    # ---------- rolling team features strictly prior to each game ----------
    tg = tg.copy()
    tg['date_dt'] = pd.to_datetime(tg['et_date'])
    tg = tg.sort_values(['sport','team','date_dt','game_id']).reset_index(drop=True)
    for col in ['margin','team_score','opp_score','total','won']:
        for w in [5,10,20]:
            tg[f'{col}_L{w}'] = tg.groupby(['sport','team'], group_keys=False)[col].transform(lambda s, w=w: s.shift(1).rolling(w, min_periods=3).mean())
    # home/away split form: prior home games only / prior away games only
    tg['home_margin_L15'] = np.nan; tg['away_margin_L15'] = np.nan
    for hm, col in [(1,'home_margin_L15'),(0,'away_margin_L15')]:
        sub = tg[tg.home==hm].sort_values(['sport','team','date_dt','game_id'])
        vals = sub.groupby(['sport','team'], group_keys=False)['margin'].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
        tg.loc[sub.index, col] = vals.values
    # goalie pregame quality (NHL)
    gf = gf.copy()
    gf['goalie_quality'] = gf['gsaa60'].fillna(gf['g_gsaa_prior']).fillna(0.0)
    gf['goalie_sv'] = gf['g_sv_reg'].fillna(0.0)
    gf['goalie_rest'] = gf['g_rest'].fillna(0.0)
    gf['goalie_backup'] = gf['backup'].fillna(0.0)
    gcols = ['et_date','team','goalie_quality','goalie_sv','goalie_rest','goalie_backup']
    gf2 = gf[gcols].drop_duplicates(['et_date','team'])
    tg = tg.merge(gf2, on=['et_date','team'], how='left')
    tg['goalie_missing'] = tg['goalie_quality'].isna().astype(int)
    for c in ['goalie_quality','goalie_sv','goalie_rest','goalie_backup']:
        tg[c] = tg[c].fillna(0.0)
    # pivot game rows
    home = tg[tg.home==1].copy()
    away = tg[tg.home==0].copy()
    hm = home[['sport','game_id','et_date','team','team_score','opp_score','margin','total','rest','b2b',
               'margin_L5','margin_L10','margin_L20','team_score_L10','opp_score_L10','won_L10',
               'home_margin_L15','goalie_quality','goalie_sv','goalie_missing']].rename(columns={
        'team':'home_team','team_score':'home_score','opp_score':'away_score','margin':'home_margin_target',
        'rest':'home_rest','b2b':'home_b2b','margin_L5':'net5_h','margin_L10':'net10_h','margin_L20':'net20_h',
        'team_score_L10':'off10_h','opp_score_L10':'def10_h','won_L10':'win10_h','home_margin_L15':'home_split_h',
        'goalie_quality':'gq_h','goalie_sv':'gsv_h','goalie_missing':'gmiss_h'})
    aw = away[['sport','game_id','team','team_score','rest','b2b','margin_L5','margin_L10','margin_L20',
               'team_score_L10','opp_score_L10','won_L10','away_margin_L15','goalie_quality','goalie_sv','goalie_missing']].rename(columns={
        'team':'away_team','team_score':'away_score_a','rest':'away_rest','b2b':'away_b2b',
        'margin_L5':'net5_a','margin_L10':'net10_a','margin_L20':'net20_a','team_score_L10':'off10_a',
        'opp_score_L10':'def10_a','won_L10':'win10_a','away_margin_L15':'away_split_a',
        'goalie_quality':'gq_a','goalie_sv':'gsv_a','goalie_missing':'gmiss_a'})
    gm = hm.merge(aw, on=['sport','game_id'], how='inner')
    gm['away_score'] = gm['away_score_a']
    gm['target_margin'] = gm['home_score'] - gm['away_score']
    gm['target_total'] = gm['home_score'] + gm['away_score']
    # diffs / features
    gm['net5_diff'] = gm['net5_h'] - gm['net5_a']
    gm['net10_diff'] = gm['net10_h'] - gm['net10_a']
    gm['net20_diff'] = gm['net20_h'] - gm['net20_a']
    gm['off10_diff'] = gm['off10_h'] - gm['off10_a']
    gm['def10_diff'] = gm['def10_h'] - gm['def10_a']
    gm['win10_diff'] = gm['win10_h'] - gm['win10_a']
    gm['home_split_diff'] = gm['home_split_h'] - gm['away_split_a']
    gm['rest_diff'] = gm['home_rest'] - gm['away_rest']
    gm['b2b_diff'] = gm['home_b2b'] - gm['away_b2b']
    gm['goalie_diff'] = gm['gq_h'] - gm['gq_a']
    gm['goalie_missing_any'] = ((gm['gmiss_h']>0) | (gm['gmiss_a']>0)).astype(float)
    gm['pace10_avg'] = (gm['total_L10'] if 'total_L10' in gm else np.nan)  # placeholder, replaced below
    # need total_L10 per team: recompute from tg for home/away
    tgl = tg[['sport','game_id','team','home','total_L10']].copy()
    tgl_h = tgl[tgl.home==1][['sport','game_id','total_L10']].rename(columns={'total_L10':'total_L10_h'})
    tgl_a = tgl[tgl.home==0][['sport','game_id','total_L10']].rename(columns={'total_L10':'total_L10_a'})
    gm = gm.merge(tgl_h, on=['sport','game_id'], how='left').merge(tgl_a, on=['sport','game_id'], how='left')
    gm['pace10_avg'] = (gm['total_L10_h'] + gm['total_L10_a'])/2.0
    gm['off10_sum'] = gm['off10_h'] + gm['off10_a']
    gm['def10_sum'] = gm['def10_h'] + gm['def10_a']

    # ---------- merge consensus market features ----------
    cg = cg.copy()
    cg = cg[cg.home_code.notna() & cg.away_code.notna()].copy()
    cg['pair'] = [frozenset([h,a]) for h,a in zip(cg.home_code, cg.away_code)]
    cg = cg.sort_values('n_books', ascending=False).drop_duplicates(['sport','et_date','pair'])
    gm['pair'] = [frozenset([h,a]) for h,a in zip(gm.home_team, gm.away_team)]
    mcols = ['close_home_spread','open_home_spread','spread_move','close_total','open_total','total_move',
             'close_p_home','open_p_home','p_move_home','n_books']
    gm = gm.merge(cg[['sport','et_date','pair']+mcols], on=['sport','et_date','pair'], how='left')
    # attach panel game_key mapping and panel_games fallback market fields
    pg2 = pg.copy()
    pg2['pair'] = [frozenset([a,b]) for a,b in zip(pg2.team_a, pg2.team_b)]
    pg_cols = ['sport','et_date','pair','game_key','fav_team','dog_team','fav_spread_abs']
    pgm = pg2[pg_cols].rename(columns={'game_key':'panel_game_key','fav_team':'panel_fav_team','dog_team':'panel_dog_team',
                                        'fav_spread_abs':'panel_fav_spread_abs'})
    gm = gm.merge(pgm, on=['sport','et_date','pair'], how='left')
    # map panel key -> panel market values (override for panel games; handles NFL two fallback games)
    pgm2 = pg2[['sport','et_date','pair','game_key',
                'close_home_spread','spread_move','close_total','total_move','close_p_home','p_move_home']].rename(columns={
        'game_key':'panel_game_key2','close_home_spread':'pg_close_home_spread',
        'spread_move':'pg_spread_move','close_total':'pg_close_total','total_move':'pg_total_move',
        'close_p_home':'pg_close_p_home','p_move_home':'pg_p_move_home'})
    gm = gm.merge(pgm2, on=['sport','et_date','pair'], how='left')
    sel = gm['panel_game_key2'].notna()
    for base, pgcol in [('close_home_spread','pg_close_home_spread'),('spread_move','pg_spread_move'),
                        ('close_total','pg_close_total'),('total_move','pg_total_move'),
                        ('close_p_home','pg_close_p_home'),('p_move_home','pg_p_move_home')]:
        gm.loc[sel, base] = gm.loc[sel, pgcol]
    # choose panel key / fav
    gm['panel_game_key'] = gm['panel_game_key'].fillna(gm['panel_game_key2'])
    fallback_fav = pd.Series(np.where(gm['close_home_spread']<0, gm['home_team'], gm['away_team']), index=gm.index)
    gm['fav_team'] = gm['panel_fav_team'].fillna(fallback_fav)
    fallback_dog = pd.Series(np.where(gm['fav_team']==gm['home_team'], gm['away_team'], gm['home_team']), index=gm.index)
    gm['dog_team'] = gm['panel_dog_team'].fillna(fallback_dog)
    gm = gm.drop(columns=[c for c in ['panel_game_key2','panel_fav_team','panel_dog_team','panel_fav_spread_abs',
                                      'pg_close_home_spread','pg_spread_move','pg_close_total','pg_total_move',
                                      'pg_close_p_home','pg_p_move_home'] if c in gm.columns], errors='ignore')

    # ---------- attach NBA injury snapshot to panel games (diagnostic / Arm C secondary) ----------
    inj = inj.copy()
    map_team = {'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','WSH':'WAS','UTAH':'UTA'}
    inj['team'] = inj['team'].replace(map_team)
    inj_g = inj.groupby(['game_key','team']).agg(n_injured=('n_injured_listed','max'), n_out=('n_out','max'),
                                                 n_q=('n_questionable','max'), n_dtd=('n_day_to_day','max')).reset_index()
    pg_inj = pg[['game_key','team_a','team_b','home_team','away_team']].copy()
    # home/away team from consensus if present
    pg_inj['home_code'] = np.where(pg_inj['home_team'].notna(), pg_inj['home_team'], pg_inj['team_a'])
    pg_inj['away_code'] = np.where(pg_inj['away_team'].notna(), pg_inj['away_team'], pg_inj['team_b'])
    inj_map = {}
    for _, r in pg_inj.iterrows():
        for t in [r.team_a, r.team_b]:
            q = inj_g[(inj_g.game_key==r.game_key)&(inj_g.team==t)]
            if len(q):
                inj_map[(r.game_key,t)] = int(q.iloc[0]['n_injured'])
            else:
                inj_map[(r.game_key,t)] = 0
    pg['home_code2'] = pg_inj['home_code'].values; pg['away_code2'] = pg_inj['away_code'].values
    pg['home_injured'] = [inj_map.get((gk,t),0) for gk,t in zip(pg['game_key'], pg['home_code2'])]
    pg['away_injured'] = [inj_map.get((gk,t),0) for gk,t in zip(pg['game_key'], pg['away_code2'])]
    pg['inj_diff_home_away'] = pg['home_injured'] - pg['away_injured']

    # ---------- feature columns / walk-forward models ----------
    margin_feats = ['close_home_spread','spread_move','p_move_home','close_p_home','close_total',
                    'net5_diff','net10_diff','net20_diff','home_split_diff','off10_diff','def10_diff',
                    'win10_diff','rest_diff','b2b_diff','goalie_diff','goalie_missing_any']
    total_feats = ['close_total','total_move','pace10_avg','off10_sum','def10_sum','rest_diff','b2b_diff','goalie_diff']
    ALPHA = 10.0
    def fit_ridge(train, feats, target, alpha=ALPHA):
        X = train[feats].apply(pd.to_numeric, errors='coerce').copy()
        y = train[target].astype(float).values
        med = X.median(axis=0, skipna=True).fillna(0.0)
        X = X.fillna(med)
        med_vals = med.values.astype(float)
        mean = X.mean(axis=0).values.astype(float)
        std = X.std(axis=0).values.astype(float)
        std = np.where(std > 1e-9, std, 1.0)
        Z = (X.values.astype(float) - mean) / std
        A = np.column_stack([np.ones(len(Z)), Z])
        yv = y
        P = np.eye(A.shape[1]) * alpha
        P[0,0] = 0.0
        beta = np.linalg.solve(A.T @ A + P, A.T @ yv)
        pred = A @ beta
        resid = yv - pred
        return {'beta': beta, 'mean': mean, 'std': std, 'med': med_vals, 'feats': feats, 'alpha': alpha,
                'n_train': int(len(train)), 'resid_sorted': np.sort(resid), 'sigma': float(np.std(resid, ddof=1))}
    def pred_ridge(model, df):
        X = df[model['feats']].apply(pd.to_numeric, errors='coerce').fillna(pd.Series(model['med'], index=model['feats']))
        Z = (X.values.astype(float) - model['mean']) / model['std']
        A = np.column_stack([np.ones(len(Z)), Z])
        return A @ model['beta']

    def frac_above(sorted_resid, threshold):
        # fraction of residuals strictly greater than threshold
        n = len(sorted_resid)
        idx = np.searchsorted(sorted_resid, threshold, side='right')
        return float((n - idx) / n)

    def frac_below(sorted_resid, threshold):
        n = len(sorted_resid)
        idx = np.searchsorted(sorted_resid, threshold, side='left')
        return float(idx / n)

    # model fit per sport, date; store predictions per panel game_key and fit info
    game_model = {}
    fit_rows = []
    panel_dates = sorted(pg['et_date'].unique())
    for sport in ['NBA','NFL','NHL']:
        all_s = gm[(gm['sport']==sport) & (gm['et_date']>='2024-09-01') & gm['target_margin'].notna() & gm['target_total'].notna()].copy()
        panel_s = gm[(gm['sport']==sport) & gm['panel_game_key'].notna()].copy()
        test_dates = sorted(panel_s['et_date'].unique())
        for d in test_dates:
            tr = all_s[(all_s['et_date'] < d) & all_s['close_home_spread'].notna() & all_s['close_total'].notna()].copy()
            te = panel_s[panel_s['et_date']==d].copy()
            if len(tr) < 80 or len(te)==0: continue
            mm = fit_ridge(tr, margin_feats, 'target_margin')
            mt = fit_ridge(tr, total_feats, 'target_total')
            mu_m = pred_ridge(mm, te)
            mu_t = pred_ridge(mt, te)
            # sorted residuals for signed margins
            res_m = mm['resid_sorted']
            res_t = mt['resid_sorted']
            for idx, (_, row) in enumerate(te.iterrows()):
                gk = row['panel_game_key']
                game_model[gk] = {'sport': sport, 'et_date': d, 'mu_m': float(mu_m[idx]), 'mu_t': float(mu_t[idx]),
                                  'res_m_sorted': res_m, 'res_t_sorted': res_t,
                                  'home_team': row['home_team'], 'away_team': row['away_team'],
                                  'fav_team': row['fav_team'], 'target_margin': row['target_margin'],
                                  'target_total': row['target_total']}
            fit_rows.append({'sport':sport,'test_date':d,'n_train':int(len(tr)),'n_test':int(len(te)),
                             'sigma_margin':mm['sigma'],'sigma_total':mt['sigma'],
                             'beta_margin':[float(x) for x in mm['beta']], 'beta_total':[float(x) for x in mt['beta']],
                             'features_margin':margin_feats,'features_total':total_feats,'alpha':ALPHA})
    # game-level MR table
    gpred = []
    for gk, m in game_model.items():
        mu_m=m['mu_m']; mu_t=m['mu_t']; rs=m['res_m_sorted']
        home_win = frac_above(rs, -mu_m)  # P(mu_m + resid > 0) = P(resid > -mu_m)
        fav_sign = 1.0 if m['fav_team']==m['home_team'] else -1.0
        mu_fav = fav_sign * mu_m
        sorted_signed = rs if fav_sign>0 else np.sort(-rs)
        fav_win = frac_above(sorted_signed, -mu_fav)
        cushion = 12.5 if m['sport'] in ('NBA','NFL') else 2.5
        blowout_risk = frac_above(sorted_signed, cushion - mu_fav)  # P(fav margin > cushion)
        gpred.append({'panel_game_key':gk,'sport':m['sport'],'et_date':m['et_date'],
                      'home_team':m['home_team'],'away_team':m['away_team'],'fav_team':m['fav_team'],
                      'mr_home_margin':mu_m,'mr_total':mu_t,'mr_home_win_prob':home_win,
                      'mr_fav_win_prob':fav_win,'mr_cushion':cushion,'mr_blowout_risk':blowout_risk,
                      'actual_home_margin':m['target_margin'],'actual_total':m['target_total']})
    gpred = pd.DataFrame(gpred)

    # ---------- leg-level p_model ----------
    pl = pl.copy()
    pm = []; mr_home_margin=[]; mr_total=[]; mr_fav_win=[]; mr_blowout=[]; mr_home_win=[]; mr_cushion=[]
    for r in pl.itertuples():
        gk = r.game_key
        if gk not in game_model:
            pm.append(np.nan); mr_home_margin.append(np.nan); mr_total.append(np.nan); mr_fav_win.append(np.nan); mr_blowout.append(np.nan); mr_home_win.append(np.nan); mr_cushion.append(np.nan); continue
        m = game_model[gk]
        mu_m=m['mu_m']; mu_t=m['mu_t']; rs=m['res_m_sorted']; rt=m['res_t_sorted']
        mr_home_margin.append(mu_m); mr_total.append(mu_t); mr_home_win.append(frac_above(rs, -mu_m))
        fav_sign = 1.0 if m['fav_team']==m['home_team'] else -1.0
        mu_fav = fav_sign*mu_m
        sorted_signed = rs if fav_sign>0 else np.sort(-rs)
        mr_cushion.append(12.5 if m['sport'] in ('NBA','NFL') else 2.5)
        mr_fav_win.append(frac_above(sorted_signed, -mu_fav))
        mr_blowout.append(frac_above(sorted_signed, (12.5 if m['sport'] in ('NBA','NFL') else 2.5) - mu_fav))
        market = r.market
        if market == 'GAME':
            leg_team = r.leg_team
            sign = 1.0 if leg_team == m['home_team'] else -1.0
            mu_team = sign*mu_m
            sorted_signed = rs if sign>0 else np.sort(-rs)
            p = frac_above(sorted_signed, 0.0 - mu_team)  # P(sign*(mu+res) > 0)
            p = min(max(p, 0.001), 0.999)
        elif market == 'SPREAD':
            leg_team = r.leg_team
            sign = 1.0 if leg_team == m['home_team'] else -1.0
            mu_team = sign*mu_m
            handicap = float(r.handicap)
            sorted_signed = rs if sign>0 else np.sort(-rs)
            # hit if sign*(mu_m + res) + handicap > 0 => sign*res > -handicap - mu_team
            p = frac_above(sorted_signed, -handicap - mu_team)
            p = min(max(p, 0.001), 0.999)
        elif market == 'TOTAL':
            line = float(r.line)
            over = frac_above(rt, line - mu_t)  # P(mu_t + res > line)
            under = frac_below(rt, line - mu_t) # P(mu_t + res < line)
            p = over if r.side == 'yes' else under
            p = min(max(p, 0.001), 0.999)
        else:
            p = np.nan
        pm.append(p)
    pl['p_model'] = pm
    pl['mr_home_margin'] = mr_home_margin
    pl['mr_total'] = mr_total
    pl['mr_home_win_prob'] = mr_home_win
    pl['mr_fav_win_prob'] = mr_fav_win
    pl['mr_blowout_risk'] = mr_blowout
    pl['mr_cushion'] = mr_cushion
    # ensure numeric
    for c in ['ask','bid','line','handicap','hit','p_model','mr_home_margin','mr_total','mr_home_win_prob','mr_fav_win_prob','mr_blowout_risk','mr_cushion']:
        if c in pl.columns: pl[c] = pd.to_numeric(pl[c], errors='coerce')
    # attach NBA injury counts per leg team/opp
    pg_map = pg[['game_key','home_code2','away_code2','home_injured','away_injured']].drop_duplicates('game_key').set_index('game_key')
    leg_inj_vals = []; opp_inj_vals = []; leg_inj_known=[]
    for r in pl.itertuples():
        if r.sport == 'NBA' and r.game_key in pg_map.index and pd.notna(r.leg_team):
            row = pg_map.loc[r.game_key]
            if r.leg_team == row['home_code2']:
                li, oi = row['home_injured'], row['away_injured']
            elif r.leg_team == row['away_code2']:
                li, oi = row['away_injured'], row['home_injured']
            else:
                li, oi = np.nan, np.nan
            leg_inj_vals.append(li); opp_inj_vals.append(oi); leg_inj_known.append(True)
        else:
            leg_inj_vals.append(np.nan); opp_inj_vals.append(np.nan); leg_inj_known.append(False)
    pl['leg_team_injured_listed'] = leg_inj_vals
    pl['opp_team_injured_listed'] = opp_inj_vals
    pl['injury_feature_available'] = leg_inj_known
    pl['dog_inj_gt_fav_inj'] = np.where(pl['leg_team']==pl['dog_team'], pl['leg_team_injured_listed'] > pl['opp_team_injured_listed'], pl['opp_team_injured_listed'] > pl['leg_team_injured_listed'])

    # ---------- evaluation helpers ----------
    def eval_subset(df, label):
        d = df.dropna(subset=['hit','ask','p_model']).copy()
        n = len(d)
        if n == 0:
            return {'label':label,'n':0}
        y = d['hit'].values.astype(float); ask = d['ask'].values.astype(float); p = d['p_model'].values.astype(float)
        contracts, fee = fee_flat_dollar(ask)
        pnl_post = contracts*(y - ask) - fee
        cap_post = contracts*ask + fee
        pnl_pre = contracts*(y - ask)
        cap_pre = contracts*ask
        roi_pre = float(pnl_pre.sum()/cap_pre.sum()) if cap_pre.sum()>0 else None
        roi_post = float(pnl_post.sum()/cap_post.sum()) if cap_post.sum()>0 else None
        out = {'label':label,'n':int(n),'hit_rate':float(y.mean()),'avg_ask':float(ask.mean()),
               'avg_p_model':float(p.mean()),'hit_minus_ask':float(np.mean(y-ask)),
               'brier_model':brier(p,y),'brier_market':brier(ask,y),
               'brier_skill_vs_market':float(1 - brier(p,y)/brier(ask,y)) if brier(ask,y)>0 else None,
               'logloss_model':logloss(p,y),'logloss_market':logloss(ask,y),
               'roi_pre_fee':roi_pre,'roi_post_fee':roi_post,
               'dates':int(d['et_date'].nunique()),'games':int(d['game_key'].nunique()),
               'sports':d['sport'].value_counts().to_dict()}
        # bootstrap + cluster t by game and date
        bs_g = cluster_ratio_stats(pnl_post, cap_post, d['game_key'].values, B=1000, seed=20261227)
        bs_d = cluster_ratio_stats(pnl_post, cap_post, d['et_date'].values, B=1000, seed=20261227)
        out['roi_post_fee_boot95_game'] = bs_g.get('boot95'); out['p_value_roi_post_fee_le0_game'] = bs_g.get('p_le0'); out['t_roi_game'] = bs_g.get('t_cluster'); out['n_games_cluster'] = bs_g.get('n_clusters')
        out['roi_post_fee_boot95_date'] = bs_d.get('boot95'); out['p_value_roi_post_fee_le0_date'] = bs_d.get('p_le0'); out['t_roi_date'] = bs_d.get('t_cluster'); out['n_dates_cluster'] = bs_d.get('n_clusters')
        # hit-minus-ask cluster t
        out['t_hma_game'] = cluster_mean_stats(y-ask, d['game_key'].values, B=500).get('t_cluster')
        out['t_hma_date'] = cluster_mean_stats(y-ask, d['et_date'].values, B=500).get('t_cluster')
        out['p_value_hma_le0_game'] = cluster_mean_stats(y-ask, d['game_key'].values, B=500).get('p_le0')
        return out

    # Arm definitions / variants
    variants = {}
    pl['armA_all'] = pl['armA']
    pl['armB_exact'] = pl['is_armB']
    pl['armB_broad'] = pl['is_armB_big']
    # Arm C thresholds on model blowout risk for underdog cushions (broad and exact)
    for thr in [0.15,0.20,0.25,0.30]:
        pl[f'armC_broad_br_lt_{int(thr*100):02d}'] = pl['armB_broad'] & (pl['mr_blowout_risk'] < thr) if False else False
    # For each broad armB leg, blowout risk specific to leg = 1 - p_model (model loss probability for cushion)
    pl['leg_blowout_loss_prob'] = 1.0 - pl['p_model']
    for thr in [0.10,0.15,0.20,0.25,0.30]:
        pl[f'armC_broad_loss_lt_{int(thr*100):02d}'] = pl['armB_broad'] & (pl['leg_blowout_loss_prob'] < thr)
        pl[f'armC_exact_loss_lt_{int(thr*100):02d}'] = pl['armB_exact'] & (pl['leg_blowout_loss_prob'] < thr)
    pl['armC_broad_model_ge_ask'] = pl['armB_broad'] & (pl['p_model'] >= pl['ask'])
    pl['armC_exact_model_ge_ask'] = pl['armB_exact'] & (pl['p_model'] >= pl['ask'])
    pl['armC_broad_positive_edge_2c'] = pl['armB_broad'] & ((pl['p_model'] - pl['ask']) >= 0.02)
    pl['armC_exact_positive_edge_2c'] = pl['armB_exact'] & ((pl['p_model'] - pl['ask']) >= 0.02)
    # Arm C opposing-side spread/ceiling legs: all underdog spread legs vetoed by model loss/below ask
    pl['armC_all_dog_spread_model_ge_ask'] = pl['dog_spread_alt'] & (pl['p_model'] >= pl['ask'])
    pl['armC_all_legs_model_ge_ask'] = pl['p_model'] >= pl['ask']
    # Arm C injury overlay for NBA (secondary): broad dog cushions where underdog not more injured than favorite
    pl['armC_broad_injury_overlay'] = pl['armB_broad'] & (~pl['dog_inj_gt_fav_inj'].fillna(False))

    def add_variant(name, mask):
        if mask is None:
            return
        variants[name] = eval_subset(pl[mask], name)

    add_variant('armA_ml', pl['fav_ml'])
    add_variant('armA_spread_alt', pl['fav_spread_alt'])
    add_variant('armA_total_alt', pl['armA_total'])
    add_variant('armA_combined', pl['armA_all'])
    add_variant('armB_exact_cushion', pl['armB_exact'])
    add_variant('armB_broad_cushion', pl['armB_broad'])
    add_variant('armC_broad_loss_lt_15', pl['armC_broad_loss_lt_15'])
    add_variant('armC_broad_loss_lt_20', pl['armC_broad_loss_lt_20'])
    add_variant('armC_broad_loss_lt_25', pl['armC_broad_loss_lt_25'])
    add_variant('armC_broad_model_ge_ask', pl['armC_broad_model_ge_ask'])
    add_variant('armC_broad_positive_edge_2c', pl['armC_broad_positive_edge_2c'])
    add_variant('armC_exact_loss_lt_15', pl['armC_exact_loss_lt_15'])
    add_variant('armC_exact_loss_lt_20', pl['armC_exact_loss_lt_20'])
    add_variant('armC_exact_model_ge_ask', pl['armC_exact_model_ge_ask'])
    add_variant('armC_all_dog_spread_model_ge_ask', pl['armC_all_dog_spread_model_ge_ask'])
    add_variant('armC_broad_injury_overlay', pl['armC_broad_injury_overlay'])
    add_variant('armC_all_legs_model_ge_ask', pl['armC_all_legs_model_ge_ask'])
    # full panel / market benchmark
    add_variant('all_panel_legs', pd.Series(True, index=pl.index))

    # per sport x arm breakdowns
    by_sport = {}
    for arm, mask in [('armA_combined', pl['armA_all']), ('armA_spread_alt', pl['fav_spread_alt']),
                      ('armA_total_alt', pl['armA_total']), ('armB_exact_cushion', pl['armB_exact']),
                      ('armB_broad_cushion', pl['armB_broad']), ('armC_broad_model_ge_ask', pl['armC_broad_model_ge_ask'])]:
        for sport in ['NBA','NFL','NHL']:
            sub = pl[mask & (pl['sport']==sport)]
            if len(sub)>=5:
                by_sport[f'{arm}__{sport}'] = eval_subset(sub, f'{arm}__{sport}')
    # ask band breakdown for arm A vs B broad
    by_band = {}
    bands = [('80_85',0.80,0.85),('85_90',0.85,0.90),('90_95',0.90,0.95),('95_plus',0.95,1.01)]
    for arm, mask in [('armA_combined', pl['armA_all']), ('armA_total_alt', pl['armA_total']),
                      ('armA_spread_alt', pl['fav_spread_alt']), ('armB_broad_cushion', pl['armB_broad']),
                      ('armB_exact_cushion', pl['armB_exact'])]:
        for bname,lo,hi in bands:
            sub = pl[mask & (pl['ask']>=lo) & (pl['ask']<hi)]
            if len(sub)>=5:
                by_band[f'{arm}__{bname}'] = eval_subset(sub, f'{arm}__{bname}')

    # model diagnostic: calibration/Brier by arm and quintile of MR favorite win prob
    # actual favorite win rate vs MR buckets for games
    gpred['mr_fav_bucket'] = pd.cut(gpred['mr_fav_win_prob'], bins=[0,0.5,0.65,0.8,0.9,1.0], include_lowest=True)
    fav_win_actual = []
    for _, r in gpred.iterrows():
        fav_win_actual.append(1 if ((r['actual_home_margin']>0 and r['fav_team']==r['home_team']) or (r['actual_home_margin']<0 and r['fav_team']==r['away_team'])) else 0)
    gpred['actual_fav_win'] = fav_win_actual
    gpred['actual_total_over_cushion'] = (gpred['actual_home_margin'].abs() > gpred['mr_cushion']).astype(int)
    # actual favorite margin > cushion
    gpred['actual_fav_margin'] = np.where(gpred['fav_team']==gpred['home_team'], gpred['actual_home_margin'], -gpred['actual_home_margin'])
    gpred['actual_blowout_fav_by_cushion'] = (gpred['actual_fav_margin'] > gpred['mr_cushion']).astype(int)
    mr_calib = []
    for bucket, sub in gpred.groupby('mr_fav_bucket', observed=True):
        if len(sub)==0: continue
        mr_calib.append({'bucket':str(bucket),'n':int(len(sub)),'mean_mr_fav_win_prob':float(sub['mr_fav_win_prob'].mean()),
                         'actual_fav_win_rate':float(sub['actual_fav_win'].mean()),
                         'mean_mr_blowout_risk':float(sub['mr_blowout_risk'].mean()),
                         'actual_blowout_rate':float(sub['actual_blowout_fav_by_cushion'].mean())})
    gpred['mr_fav_bucket'] = gpred['mr_fav_bucket'].astype(str)
    # game-level MR correlation
    gpred['mr_home_win_prob_calib'] = gpred['mr_home_win_prob']
    from math import sqrt
    def corr(a,b):
        a=np.asarray(a,float); b=np.asarray(b,float)
        if len(a)<2: return None
        return float(np.corrcoef(a,b)[0,1])
    mr_by_sport = {}
    for sp, sub in gpred.groupby('sport'):
        mr_by_sport[sp] = {'n':int(len(sub)),
                           'corr_mr_home_margin_actual': corr(sub['mr_home_margin'], sub['actual_home_margin']),
                           'corr_mr_total_actual': corr(sub['mr_total'], sub['actual_total']),
                           'brier_fav_win_mr': brier(sub['mr_fav_win_prob'], sub['actual_fav_win']),
                           'brier_fav_win_market_base_050': float(((sub['actual_fav_win'] - 0.5)**2).mean()),
                           'brier_blowout_mr': brier(sub['mr_blowout_risk'], sub['actual_blowout_fav_by_cushion']),
                           'favorite_win_rate': float(sub['actual_fav_win'].mean()),
                           'blowout_rate': float(sub['actual_blowout_fav_by_cushion'].mean()),
                           'mean_mr_fav_win_prob': float(sub['mr_fav_win_prob'].mean()),
                           'mean_mr_blowout_risk': float(sub['mr_blowout_risk'].mean())}
    mr_summary = {'n_games':int(len(gpred)),
                  'by_sport': mr_by_sport,
                  'corr_mr_home_margin_actual_pooled': corr(gpred['mr_home_margin'], gpred['actual_home_margin']),
                  'corr_mr_total_actual_pooled': corr(gpred['mr_total'], gpred['actual_total']),
                  'note_pooled_total_corr':'pooled total corr is dominated by NBA/NFL vs NHL scoring scale; use by_sport correlations',
                  'brier_fav_win_mr': brier(gpred['mr_fav_win_prob'], gpred['actual_fav_win']),
                  'brier_fav_win_market_base_050': float(((gpred['actual_fav_win'] - 0.5)**2).mean()),
                  'brier_blowout_mr': brier(gpred['mr_blowout_risk'], gpred['actual_blowout_fav_by_cushion']),
                  'favorite_win_rate': float(gpred['actual_fav_win'].mean()),
                  'blowout_rate': float(gpred['actual_blowout_fav_by_cushion'].mean()),
                  'calibration': mr_calib}

    # ---------- simulated 3/5/8/12-leg combos with empirical RFQ haircut ----------
    # empirical RFQ table from FBQ-836 / rfq_fills; conservative pre-registered values
    HC_TABLE = {3: (0.10, 'estimate_10pct_no_empirical_3-4_bucket'),
                5: (0.1432, 'empirical_5-8_mean_FBQ836'),
                8: (0.3224, 'empirical_5-8_median_FBQ836'),
                12: (0.1873, 'empirical_9-12_mean_FBQ836')}
    def sample_combo_legs(df, n, max_combos=1500, seed=12345):
        rng = np.random.default_rng(seed+n)
        combos = []
        # group by slate date, distinct games
        groups = []
        for d, g in df.groupby('et_date'):
            # list of legs per game
            by_game = [sub for _, sub in g.groupby('game_key') if len(sub)>0]
            if len(by_game) >= n:
                groups.append((d, by_game))
        total_possible = sum(len(g) for _,g in groups)
        if not groups: return combos
        # allocate max_combos across dates proportional
        per_date = max(1, max_combos // len(groups))
        for d, by_game in groups:
            G = len(by_game)
            # random subsets of G games; cap attempts
            seen = set(); added = 0
            attempts = 0
            max_attempts = min(per_date*5, 20000)
            while added < per_date and attempts < max_attempts:
                attempts += 1
                gidx = rng.choice(G, size=n, replace=False)
                key = tuple(sorted(gidx.tolist()))
                if key in seen: continue
                seen.add(key)
                legs = []
                for gi in gidx:
                    sub = by_game[gi]
                    # choose a leg uniformly; prefer unique ticker
                    r = sub.iloc[int(rng.integers(0,len(sub)))]
                    legs.append(r)
                prod_ask = float(np.prod([float(r.ask) for r in legs]))
                hit = int(all(float(r.hit)>0.5 for r in legs))
                prod_model = float(np.prod([float(r.p_model) for r in legs]))
                combos.append({'slate_date':str(d),'sport_mix':','.join(sorted(set([str(r.sport) for r in legs]))),
                               'prod_ask':prod_ask,'prod_model':prod_model,'hit':hit,
                               'gids':'|'.join(str(r.game_key) for r in legs)})
                added += 1
        return combos
    def eval_combos(combos, label, n):
        if not combos: return {'label':label,'n_legs':n,'n_combos':0}
        d = pd.DataFrame(combos)
        hc, hc_label = HC_TABLE[n]
        fee = np.array([taker_fee(p) for p in d['prod_ask'].values])
        hit = d['hit'].values.astype(float)
        prod = d['prod_ask'].values.astype(float)
        pnl_no = hit*(1-prod-fee) + (1-hit)*(-prod-fee)
        pnl_hc = hit*((1-hc)-prod-fee) + (1-hit)*(-prod-fee)
        res = {'label':label,'n_legs':n,'n_combos':int(len(d)),'haircut':hc,'haircut_label':hc_label,
               'hit_rate':float(hit.mean()),'avg_prod_ask':float(prod.mean()),'avg_prod_model':float(d['prod_model'].mean()),
               'roi_no_haircut':float(pnl_no.mean()),'roi_haircut':float(pnl_hc.mean()),
               'n_dates':int(d['slate_date'].nunique())}
        # cluster bootstrap by slate date (units = combos, cluster date)
        st_no = cluster_mean_stats(pnl_no, d['slate_date'].values, B=500)
        st_hc = cluster_mean_stats(pnl_hc, d['slate_date'].values, B=500)
        res['roi_no_haircut_boot95_date'] = st_no.get('boot95'); res['p_le0_no_haircut_date'] = st_no.get('p_le0'); res['t_no_haircut_date'] = st_no.get('t_cluster')
        res['roi_haircut_boot95_date'] = st_hc.get('boot95'); res['p_le0_haircut_date'] = st_hc.get('p_le0'); res['t_haircut_date'] = st_hc.get('t_cluster')
        # also row-level CI
        res['roi_haircut_boot95_row'] = cluster_mean_stats(pnl_hc, np.arange(len(d)), B=500).get('boot95')
        return res
    combo_specs = [('armA_combined', pl['armA_all']), ('armA_total_alt', pl['armA_total']),
                   ('armA_spread_alt', pl['fav_spread_alt']), ('armA_ml', pl['fav_ml']),
                   ('armB_exact_cushion', pl['armB_exact']), ('armB_broad_cushion', pl['armB_broad']),
                   ('armC_broad_model_ge_ask', pl['armC_broad_model_ge_ask']),
                   ('armC_broad_positive_edge_2c', pl['armC_broad_positive_edge_2c']),
                   ('armC_all_legs_model_ge_ask', pl['armC_all_legs_model_ge_ask'])]
    combos_out = []
    for arm_name, mask in combo_specs:
        df_arm = pl[mask]
        for n in [3,5,8,12]:
            cs = sample_combo_legs(df_arm, n, max_combos=1200, seed=9876+n)
            combos_out.append(eval_combos(cs, f'{arm_name}_combo_{n}leg', n))
    # cross-slate sensitivity for armB broad / armA combined (if same-date insufficient)
    # (all legs pooled, distinct game requirement via sampling)
    combos_allpanel = []
    for arm_name, mask in [('armA_combined', pl['armA_all']), ('armB_broad_cushion', pl['armB_broad']),
                           ('armC_broad_model_ge_ask', pl['armC_broad_model_ge_ask'])]:
        df_arm = pl[mask].copy()
        for n in [3,5,8,12]:
            cs = sample_combo_legs(df_arm, n, max_combos=1200, seed=5555+n)
            combos_allpanel.append(eval_combos(cs, f'{arm_name}_combo_{n}leg_same_date', n))

    # ---------- save outputs ----------
    # compact model eval parquet for local frozen evaluator/blind recompute; no raw large dumps
    keep_cols = ['sport','et_date','game_key','game_id','series','market','ticker','side','leg_team','opp_leg_team',
                 'handicap','line','ask','bid','hit','p_model','mr_home_margin','mr_total','mr_home_win_prob',
                 'mr_fav_win_prob','mr_blowout_risk','mr_cushion','fav_team','dog_team','fav_spread_abs',
                 'close_total','close_home_spread','spread_move','total_move','p_move_home',
                 'fav_ml','fav_spread_alt','armA_total','is_armB','is_armB_big','dog_spread_alt','is_spread','is_total',
                 'armA','armA_all','armB_exact','armB_broad','leg_blowout_loss_prob',
                 'armC_broad_loss_lt_15','armC_broad_loss_lt_20','armC_broad_loss_lt_25','armC_broad_model_ge_ask',
                 'armC_broad_positive_edge_2c','armC_exact_loss_lt_15','armC_exact_loss_lt_20',
                 'armC_exact_model_ge_ask','armC_all_dog_spread_model_ge_ask','armC_broad_injury_overlay',
                 'armC_all_legs_model_ge_ask','leg_team_injured_listed','opp_team_injured_listed',
                 'injury_feature_available','dog_inj_gt_fav_inj']
    keep_cols = [c for c in keep_cols if c in pl.columns]
    pl[keep_cols].to_parquet(os.path.join(OUT,'model_eval_panel.parquet'), index=False)
    gpred.to_parquet(os.path.join(OUT,'panel_game_predictions.parquet'), index=False)
    bl = {}
    for lo,hi,name in [(0.80,0.85,'80_85'),(0.85,0.90,'85_90'),(0.90,0.95,'90_95'),(0.95,1.01,'95_plus')]:
        bl[name] = int(((pl['ask']>=lo)&(pl['ask']<hi)).sum())
    results = {
        'study':'FBQ-MATCHUP_RATING_WINNING_SIDE_ALT',
        'n_panel_games': int(len(pg)),
        'n_panel_legs': int(len(pl)),
        'n_eval_legs': int(pl['p_model'].notna().sum()),
        'ask_bands': bl,
        'model': {'alpha':ALPHA,'margin_features':margin_feats,'total_features':total_feats,
                  'n_fits':len(fit_rows),'fit_rows':fit_rows,
                  'mr_summary':mr_summary,
                  'note':'Walk-forward expanding window by ET date: model for each test ET date trained only on games with et_date < test_date, per sport; market features are pregame consensus last snapshot before commence_time (game_snapshots) or fallback nfl_games close lines for 2 NFL Dec-26 games; team features use prior games only; NHL goalie pregame gsaa60/g_gsaa_prior through Dec22; NBA injury status available only in Dec-2026 pregame quote_time_log snapshot (diagnostic/overlay, not in historical model).'},
        'variants': variants,
        'by_sport': by_sport,
        'by_ask_band': by_band,
        'combos_same_date': combos_out,
        'combos_sensitivity': combos_allpanel,
        'haircut_table': {str(k):{'haircut':v[0],'label':v[1]} for k,v in HC_TABLE.items()},
        'guardrails': {'max_date':'2026-12-26','strict_pregame_quote':'last snapshot 0<minutes_to_tip<=120, ask_valid, yes_ask-yes_bid<=0.05, ask>=0.80',
                       'settlement':'final scores from nba_box (ESPN id), nhl_box (startTimeUTC->ET), nfl_games.csv; no Dec27+ scoring',
                       'maker_claims':False,'synthetic_ask_claims':False}
    }
    with open(os.path.join(OUT,'agent37_results.json'),'w') as f:
        json.dump(clean_json(results), f, indent=2)
    print(json.dumps(clean_json({'n_legs':len(pl),'n_games':len(gpred),'variants':{k:{kk:v[kk] for kk in ['n','hit_rate','avg_ask','hit_minus_ask','roi_post_fee','t_roi_game','t_roi_date','brier_skill_vs_market','p_value_roi_post_fee_le0_game'] if kk in v} for k,v in variants.items()}}), indent=2))

if __name__ == '__main__':
    main()
