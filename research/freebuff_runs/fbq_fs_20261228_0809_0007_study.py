#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0007: NHL goalie-pull timing effects on player points & team totals.
Research only. Uses derived files only. Data <= 2026-12-26.
"""
import json, math, os, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
OUTDIR = '/workspace/master-betting/research/freebuff_runs'
WORK = OUTDIR + '/fbq_fs_20261228_0809_0007_work'
os.makedirs(WORK, exist_ok=True)

# --- load derived inputs ---
pbp = pd.read_parquet('research/freebuff_runs/fbq_ac1228_4_work/outputs/stage1_success/000/output/pbp_team_games.parquet')
priors = pd.read_parquet('research/freebuff_runs/fbq_ac1228_4_work/outputs/stage1_success/000/output/coach_priors.parquet')
quotes = pd.read_pickle('data/engine/quotes_nhl.pkl')
proj = pd.read_pickle('data/projection_cache/nhl_points_scored.pkl')

# date filters
MAX_DATE = '2026-12-26'
FIT_END = '2025-06-30'  # fit on 2023-24 + 2024-25 seasons
OOS_START = '2025-10-01'  # OOS on 2025-26 onward (within <=MAX_DATE)

for df,name in [(pbp,'pbp'),(priors,'priors'),(quotes,'quotes'),(proj,'proj')]:
    df['date'] = pd.to_datetime(df['date'])
    before = len(df)
    df2 = df[df['date'] <= MAX_DATE].copy()
    # no mutation of original name in outer scope except via same var; use dict
    # but easier just filter in place by reassigning
# filter
pbp = pbp[pd.to_datetime(pbp['date']) <= MAX_DATE].copy()
priors = priors[pd.to_datetime(priors['date']) <= MAX_DATE].copy()
quotes = quotes[pd.to_datetime(quotes['date']) <= MAX_DATE].copy()
proj = proj[pd.to_datetime(proj['date']) <= MAX_DATE].copy()

# normalize date to date string for joins
for df in (pbp, priors, quotes, proj):
    df['date_s'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')

# --- build team-game table with causal coach priors ---
# priors has one row per gid/team with coach_group and prior rates
# pbp has outcomes
priors = priors.drop_duplicates()
tg = pbp.merge(priors[['gid','team','coach_group','coach_n_prior_elig','coach_rate','coach_down2_rate',
                       'coach_pull_time','coach_league_rate','coach_league_time','coach_league_down2',
                       'team_rate','team_pull_time','team_league_rate','team_league_time']],
               on=['gid','team'], how='left', suffixes=('','_p'))
# features: coach pull aggressiveness delta vs league (causal, uses only prior games)
tg['coach_pull_rate_delta'] = tg['coach_rate'] - tg['coach_league_rate']
tg['coach_pull_time_delta'] = tg['coach_pull_time'] - tg['coach_league_time']  # positive = later pull (less aggressive)
tg['team_pull_rate_delta'] = tg['team_rate'] - tg['team_league_rate']
tg['team_pull_time_delta'] = tg['team_pull_time'] - tg['team_league_time']
# outcome: team total goals (gf), empty net for, pulled
# coach aggressiveness index: higher rate + earlier pull (more negative time delta) = more aggressive
tg['coach_agg_index'] = tg['coach_pull_rate_delta'] - (tg['coach_pull_time_delta'] / 300.0)
# clamp inf/nan
for c in ['coach_pull_rate_delta','coach_pull_time_delta','coach_agg_index','team_pull_rate_delta']:
    tg[c] = tg[c].replace([np.inf,-np.inf], np.nan)

# split
tg['split'] = np.where(tg['date_s'] <= FIT_END, 'fit', np.where(tg['date_s'] >= OOS_START, 'oos', 'gap'))

# --- TEAM TOTALS analysis ---
# Question: does coach pull aggressiveness affect team totals (gf)?
# Mechanism: aggressive pull -> more EN goals for (when trailing) but also more EN against; net effect on gf?
# We'll test: among games where team trailed in P3 (pull-eligible), does coach_agg_index predict gf/en_for?
# Also overall gf.

def ols_r2(y, X):
    # simple OLS with intercept
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y=y[mask]; X=X[mask]
    if len(y) < 50 or X.shape[1]==0: return None
    X1 = np.hstack([np.ones((len(y),1)), X])
    try:
        beta = np.linalg.lstsq(X1, y, rcond=None)[0]
    except Exception:
        return None
    pred = X1 @ beta
    ss_res = ((y-pred)**2).sum()
    ss_tot = ((y-y.mean())**2).sum()
    r2 = 1 - ss_res/ss_tot if ss_tot>0 else 0
    # slope t approx
    resid = y-pred
    dof = max(len(y)-X1.shape[1],1)
    s2 = (resid**2).sum()/dof
    XtX_inv = np.linalg.pinv(X1.T @ X1)
    se = np.sqrt(np.diag(XtX_inv)*s2)
    t = beta / np.where(se>0,se,np.nan)
    return {'n':int(len(y)),'r2':float(r2),'betas':beta.tolist(),'se':se.tolist(),'t':t.tolist()}

def corr(x,y):
    x=np.asarray(x,float); y=np.asarray(y,float)
    m=np.isfinite(x)&np.isfinite(y)
    if m.sum()<30: return {'n':int(m.sum()),'r':None}
    r=float(np.corrcoef(x[m],y[m])[0,1])
    return {'n':int(m.sum()),'r':r}

results = {'meta':{'max_date':MAX_DATE,'fit_end':FIT_END,'oos_start':OOS_START,
                   'n_pbp_team_games':int(len(tg)),'n_quotes_player_points':int((quotes['market']=='player_points').sum()),
                   'n_proj_rows':int(len(proj))}}

# Team totals: effect of coach agg on goals for
for split_name in ['fit','oos','all']:
    sub = tg if split_name=='all' else tg[tg['split']==split_name]
    trail = sub[sub['trail_p3']==1]
    results[f'team_goals_{split_name}'] = {
        'all_corr_agg_gf': corr(sub['coach_agg_index'], sub['gf']),
        'all_corr_time_gf': corr(sub['coach_pull_time_delta'], sub['gf']),
        'all_corr_rate_gf': corr(sub['coach_pull_rate_delta'], sub['gf']),
        'trail_corr_agg_gf': corr(trail['coach_agg_index'], trail['gf']),
        'trail_corr_agg_en_for': corr(trail['coach_agg_index'], trail['en_for']),
        'trail_corr_agg_en_against': corr(trail['coach_agg_index'], trail['en_against']),
        'trail_corr_time_en_for': corr(trail['coach_pull_time_delta'], trail['en_for']),
        'trail_n': int(len(trail)),
        'trail_mean_gf': float(trail['gf'].mean()) if len(trail) else None,
        'trail_mean_en_for': float(trail['en_for'].mean()) if len(trail) else None,
    }

# OLS: gf ~ league_baseline + coach_agg (trail P3 only)
for split_name in ['fit','oos']:
    sub = tg[(tg['split']==split_name) & (tg['trail_p3']==1)].copy()
    y = sub['gf'].values
    X = sub[['coach_pull_rate_delta','coach_pull_time_delta']].values
    results[f'ols_gf_trail_{split_name}'] = ols_r2(y,X)
    # en_for model
    y2 = sub['en_for'].values
    results[f'ols_en_for_trail_{split_name}'] = ols_r2(y2,X)

# --- PLAYER POINTS analysis ---
# Join quotes (player_points, real vig) with team-game coach priors via gid+team? quotes don't have team.
# Join quotes with proj to get team, then join to tg.
pp = quotes[quotes['market']=='player_points'].copy()
# Use modal line rows per player/game/line to avoid book duplication; but keep book odds for ROI.
# For predictive analysis, aggregate to consensus no-vig per player-game-line.
pp_key = ['gid','pid','line','date_s']
cons = pp.groupby(pp_key).agg(
    y=('y','max'),
    actual=('actual','max'),
    p_over_nv=('p_over_nv','mean'),
    over_dec=('over_dec','max'),  # best over price (optimistic) - we'll also compute mean
    under_dec=('under_dec','max'),
    n_books=('book','nunique'),
    over_dec_mean=('over_dec','mean'),
    under_dec_mean=('under_dec','mean'),
).reset_index()
# join team from proj
proj_key = proj[['gid','pid','date_s','team','home','opportunity','pp_toi','pp_unit','rate_eb','mu']].drop_duplicates(['gid','pid','date_s'])
cons = cons.merge(proj_key, on=['gid','pid','date_s'], how='left')
# join coach priors via gid+team
cons = cons.merge(tg[['gid','team','date_s','coach_agg_index','coach_pull_rate_delta','coach_pull_time_delta',
                      'coach_rate','coach_pull_time','coach_league_rate','coach_league_time',
                      'trail_p3','gf','en_for','en_against','close_t3','split','n_pulls']],
                  on=['gid','team','date_s'], how='left')
cons = cons[cons['split'].isin(['fit','oos'])].copy()
cons['split'] = cons['split'].fillna('unknown')

# near-miss / inverse side analysis (real vig, sportsbook lines)
# near-miss: actual is exactly 1 goal/point away from line on the losing side? 
# For points prop line 0.5: miss-over means actual==0 (lost by 0.5), near-miss under means actual==1 (won over by 0.5) - not same.
# Better: "near-miss lines" = lines where actual == line + 0.5 (just over) or actual == line - 0.5 (just under) are common; 
# and "inverse side" = betting the opposite of a near-miss signal.
# We'll define: over_bet_won = (actual > line); near_miss_over_loss = (actual == line - 0.5) i.e. landed just under (e.g. 0 on 0.5 line) -- actually that's a miss by 0.5
# near_miss = |actual - line| == 0.5 (always true for half-lines). More useful: for 0.5 line, actual in {0,1} are near.
# Let's define near-miss as actual within 1.0 of line (|actual-line| <= 1.0) and inverse as the other side.
cons['over_won'] = (cons['actual'] > cons['line']).astype(int)
cons['dist'] = cons['actual'] - cons['line']
cons['near_miss'] = cons['dist'].abs() <= 1.0  # within 1 point of line
cons['just_over'] = cons['dist'].between(0.01, 1.0)  # won over by <=1
cons['just_under'] = cons['dist'].between(-1.0, -0.01)  # lost over by <=1
cons['line_half'] = cons['line'] % 1

# ROI helpers (real vig). Use mean book decimal odds as conservative; also report best.
def roi_stats(df, side='over', use_best=True):
    if len(df)==0: return {'n':0}
    if side=='over':
        dec = df['over_dec'] if use_best else df['over_dec_mean']
        win = df['over_won']
    else:
        dec = df['under_dec'] if use_best else df['under_dec_mean']
        win = 1 - df['over_won']
    valid = dec.notna() & win.notna() & (dec>1.01)
    dec=dec[valid]; win=win[valid]
    if len(dec)==0: return {'n':0}
    profit = np.where(win==1, dec-1, -1.0)
    return {'n':int(len(profit)),'hit':float(win.mean()),'mean_dec':float(dec.mean()),
            'roi':float(profit.mean()),'profit_sum':float(profit.sum())}

# baseline ROI by split/line
for split_name in ['fit','oos']:
    sub = cons[cons['split']==split_name]
    for ln in [0.5,1.5]:
        sl = sub[sub['line']==ln]
        results[f'baseline_points_line{ln}_{split_name}_over_best'] = roi_stats(sl,'over',True)
        results[f'baseline_points_line{ln}_{split_name}_over_mean'] = roi_stats(sl,'over',False)
        results[f'baseline_points_line{ln}_{split_name}_under_best'] = roi_stats(sl,'under',True)
        results[f'baseline_points_line{ln}_{split_name}_under_mean'] = roi_stats(sl,'under',False)

# coach agg effect on player points over (conditional on team trailed in P3 / close game)
# hypothesis: aggressive coach pull -> more EN time -> marginally more points for skaters
for split_name in ['fit','oos']:
    sub = cons[(cons['split']==split_name) & cons['coach_agg_index'].notna()].copy()
    # quartiles by coach_agg_index
    try:
        sub['agg_q'] = pd.qcut(sub['coach_agg_index'], 4, labels=['Q1_passive','Q2','Q3','Q4_aggressive'], duplicates='drop')
    except Exception:
        sub['agg_q'] = 'all'
    rows=[]
    for qname, g in sub.groupby('agg_q', observed=True):
        rows.append({'q':str(qname),'n':int(len(g)),'over_hit':float(g['over_won'].mean()),
                     'mean_actual':float(g['actual'].mean()),'mean_line':float(g['line'].mean()),
                     'mean_pnv':float(g['p_over_nv'].mean()),'mean_agg':float(g['coach_agg_index'].mean()),
                     'en_for_team_mean':float(g['en_for'].mean())})
    results[f'player_points_by_coach_agg_{split_name}'] = rows
    # correlation
    results[f'player_points_corr_agg_overwon_{split_name}'] = corr(sub['coach_agg_index'], sub['over_won'])
    results[f'player_points_corr_agg_actual_{split_name}'] = corr(sub['coach_agg_index'], sub['actual'])
    # only games where team trailed in P3
    tr = sub[sub['trail_p3']==1]
    results[f'player_points_trail_corr_agg_overwon_{split_name}'] = corr(tr['coach_agg_index'], tr['over_won'])
    results[f'player_points_trail_corr_agg_actual_{split_name}'] = corr(tr['coach_agg_index'], tr['actual'])
    results[f'player_points_trail_n_{split_name}'] = int(len(tr))

# near-miss + inverse side analysis
# "near-miss lines": bets that lost by just 0.5 (actual == line-0.5 for over bettors) - inverse would be under
# and bets that won by just 0.5 - inverse would be over next time? No, that's gambler's fallacy.
# Better interpretation: evaluate near-miss lines (0.5, 1.5) and their inverse side performance.
# Also check if coach agg interacts with near-miss outcomes.
for split_name in ['fit','oos']:
    sub = cons[cons['split']==split_name]
    for ln in [0.5,1.5]:
        sl = sub[sub['line']==ln]
        # over side
        over = sl.copy()
        over['side_win'] = over['over_won']
        over['side_dec_best'] = over['over_dec']
        over['side_dec_mean'] = over['over_dec_mean']
        # under side
        under = sl.copy()
        under['side_win'] = 1-under['over_won']
        under['side_dec_best'] = under['under_dec']
        under['side_dec_mean'] = under['under_dec_mean']
        # near-miss over losses: actual == 0 for 0.5 line (missed by 0.5)
        just_miss_over = sl[sl['actual'] == (sl['line'] - 0.5)] # e.g. actual 0, line 0.5
        just_make_over = sl[sl['actual'] == (sl['line'] + 0.5)] # e.g. actual 1, line 0.5
        results[f'nearmiss_line{ln}_{split_name}'] = {
            'n':int(len(sl)),'over_hit':float(sl['over_won'].mean()) if len(sl) else None,
            'just_miss_over_n':int(len(just_miss_over)),'just_make_over_n':int(len(just_make_over)),
            'just_miss_over_share':float(len(just_miss_over)/len(sl)) if len(sl) else None,
            'just_make_over_share':float(len(just_make_over)/len(sl)) if len(sl) else None,
            'inverse_under_roi_best':roi_stats(sl,'under',True),
            'inverse_under_roi_mean':roi_stats(sl,'under',False),
            'over_roi_best':roi_stats(sl,'over',True),
            'over_roi_mean':roi_stats(sl,'over',False),
        }
        # coach-agg interaction: when coach is aggressive, do near-miss overs (actual==line+0.5) become more common?
        # i.e. EN point pushes 0->1
        sl2 = sl[sl['coach_agg_index'].notna()].copy()
        if len(sl2)>100:
            sl2['agg_hi'] = sl2['coach_agg_index'] > sl2['coach_agg_index'].median()
            for flag,name in [(True,'agg_hi'),(False,'agg_lo')]:
                g=sl2[sl2['agg_hi']==flag]
                results[f'nearmiss_line{ln}_{split_name}_{name}'] = {
                    'n':int(len(g)),'over_hit':float(g['over_won'].mean()),
                    'mean_actual':float(g['actual'].mean()),
                    'just_make_over_share':float((g['actual']==(g['line']+0.5)).mean()),
                    'just_miss_over_share':float((g['actual']==(g['line']-0.5)).mean()),
                }

# --- Multiple testing ledger ---
# Count every variant tested
ledger = []
# team totals correlations: 6 metrics x 3 splits = 18
for split_name in ['fit','oos','all']:
    for metric in ['all_corr_agg_gf','all_corr_time_gf','all_corr_rate_gf','trail_corr_agg_gf','trail_corr_agg_en_for','trail_corr_agg_en_against','trail_corr_time_en_for']:
        r = results[f'team_goals_{split_name}'][metric]['r']
        ledger.append({'family':'team_totals_corr','split':split_name,'metric':metric,'n':results[f'team_goals_{split_name}'][metric]['n'],'r':r})
# OLS models: 4
for m in ['ols_gf_trail_fit','ols_gf_trail_oos','ols_en_for_trail_fit','ols_en_for_trail_oos']:
    v=results.get(m)
    ledger.append({'family':'ols','split':m.split('_')[-1],'metric':m,'n':(v or {}).get('n'),'r2':(v or {}).get('r2')})
# player points baseline ROI: 2 lines x 2 splits x 2 sides x 2 price types = 16
for split_name in ['fit','oos']:
    for ln in [0.5,1.5]:
        for side in ['over','under']:
            for pt in ['best','mean']:
                k=f'baseline_points_line{ln}_{split_name}_{side}_{pt}'
                v=results.get(k,{})
                ledger.append({'family':'player_points_baseline_roi','split':split_name,'metric':k,'n':v.get('n'),'roi':v.get('roi')})
# player points coach-agg correlations: 4 x 2 splits = 8
for split_name in ['fit','oos']:
    for metric in ['player_points_corr_agg_overwon','player_points_corr_agg_actual','player_points_trail_corr_agg_overwon','player_points_trail_corr_agg_actual']:
        v=results.get(f'{metric}_{split_name}',{})
        ledger.append({'family':'player_points_coach_agg_corr','split':split_name,'metric':metric,'n':v.get('n'),'r':v.get('r')})
# near-miss: 2 lines x 2 splits x 2 agg buckets = 8 plus 4 summaries = 12
for split_name in ['fit','oos']:
    for ln in [0.5,1.5]:
        v=results[f'nearmiss_line{ln}_{split_name}']
        ledger.append({'family':'nearmiss_summary','split':split_name,'metric':f'nearmiss_line{ln}','n':v['n'],'over_hit':v['over_hit']})
        for name in ['agg_hi','agg_lo']:
            k=f'nearmiss_line{ln}_{split_name}_{name}'
            if k in results:
                ledger.append({'family':'nearmiss_agg_interaction','split':split_name,'metric':k,'n':results[k]['n'],'over_hit':results[k]['over_hit']})

results['multiple_testing_ledger'] = ledger
results['n_variants_tested'] = len(ledger)

# --- Benjamini-Hochberg over correlation p-values (approx from r,n) ---
def p_from_r(r,n):
    if r is None or n is None or n<4: return None
    if abs(r)>=1: return 0.0
    t = r*math.sqrt((n-2)/(1-r*r))
    # two-sided p via survival function approx using normal for large n
    z = abs(t)
    # normal approx
    p = 2*(0.5*math.erfc(z/math.sqrt(2)))
    return float(p)

corr_tests = []
for row in ledger:
    if row.get('r') is not None and row.get('n'):
        p=p_from_r(row['r'], row['n'])
        corr_tests.append({**row,'p_approx':p})
# BH
corr_tests_sorted = sorted([t for t in corr_tests if t['p_approx'] is not None], key=lambda x:x['p_approx'])
m=len(corr_tests_sorted)
for i,t in enumerate(corr_tests_sorted,1):
    t['bh_threshold'] = 0.05*i/m if m else None
    t['bh_reject'] = t['p_approx'] <= t['bh_threshold']
# also compute adjusted p
for i,t in enumerate(corr_tests_sorted):
    rank = i+1
    t['bh_adj_p'] = min(1.0, t['p_approx']*m/rank)
# enforce monotonicity
prev=1.0
for t in reversed(corr_tests_sorted):
    prev=min(prev,t['bh_adj_p'])
    t['bh_adj_p_mono']=prev
results['corr_bh_tests'] = corr_tests_sorted
results['n_corr_tests'] = m
results['n_bh_reject_0_05'] = sum(1 for t in corr_tests_sorted if t['bh_reject'])

# --- calibration check: does p_over_nv predict over_won? ---
for split_name in ['fit','oos']:
    sub = cons[(cons['split']==split_name) & cons['p_over_nv'].notna()].copy()
    sub['bucket'] = (sub['p_over_nv']*10).round()/10
    cal=[]
    for b,g in sub.groupby('bucket'):
        cal.append({'bucket':float(b),'n':int(len(g)),'pred':float(g['p_over_nv'].mean()),'actual':float(g['over_won'].mean())})
    results[f'calibration_pnv_{split_name}'] = cal
    # brier
    results[f'brier_pnv_{split_name}'] = float(((sub['p_over_nv']-sub['over_won'])**2).mean())
    results[f'logloss_pnv_{split_name}'] = float(-(sub['over_won']*np.log(np.clip(sub['p_over_nv'],1e-6,1-1e-6)) + (1-sub['over_won'])*np.log(np.clip(1-sub['p_over_nv'],1e-6,1-1e-6))).mean())

# --- leakage checks ---
results['leakage_checks'] = {
    'coach_priors_causal': 'coach_priors.parquet built from strictly earlier ET-dated PBP games (per stage1 script/report).',
    'no_post_dec26_fit': True,
    'max_date_used': str(cons['date_s'].max()),
    'oos_split_temporal': f'fit <= {FIT_END}, oos >= {OOS_START}, gap between excluded from both.',
    'no_live_model_code_edited': True,
    'no_db_opened': True,
    'real_vig_quotes_only_for_roi': 'ROI uses sportsbook decimal odds from quotes_nhl.pkl (real vig). No translated_main_fair used.',
    'join_key': 'gid+pid+date_s for player; gid+team for coach priors; dates normalized to ET-date strings in source artifacts.',
}

# save
with open(WORK+'/results.json','w') as f: json.dump(results, f, indent=2, default=str)
# compact ledger csv
pd.DataFrame(ledger).to_csv(WORK+'/multiple_testing_ledger.csv', index=False)
corr_df = pd.DataFrame(corr_tests_sorted)
if len(corr_df): corr_df.to_csv(WORK+'/corr_bh_tests.csv', index=False)
print('ok')
print('variants', len(ledger))
print('corr tests', m, 'bh_reject', results['n_bh_reject_0_05'])
print('oos rows cons', len(cons[cons['split']=='oos']))
