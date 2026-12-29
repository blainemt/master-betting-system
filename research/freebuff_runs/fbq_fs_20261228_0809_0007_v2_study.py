#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0007 v2: NHL goalie-pull TIMING (actual first-pull remaining
seconds, trailing P3) effects on team totals & player points; audit of v1.
Research only, derived files only, data <=2026-12-26. No DBs, no bets/APIs, no live edits.
Actual pull timing is POST-TIP information: in-game descriptive only, NOT a pregame
tradable feature. Pregame feature remains v1's causal coach prior. No ROI is claimed
conditional on realized (future) pull timing; price-bearing ROI uses v1's pregame
real-vig sportsbook odds only (audited/recomputed here unconditionally by line/split).
"""
import json, math, os, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

OUT = '/workspace/master-betting/research/freebuff_runs'
WORK = OUT + '/fbq_fs_20261228_0809_0007_v2_work'
os.makedirs(WORK, exist_ok=True)
MAXD, FIT_END, OOS_START = '2026-12-26', '2025-06-30', '2025-10-01'
ledger = []
corrs = []  # for BH

def split_of(date_s):
    return np.where(date_s <= FIT_END, 'fit', np.where(date_s >= OOS_START, 'oos', 'gap'))

def corr_rec(family, split, metric, x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 30 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        r = None
        ledger.append({'family': family, 'split': split, 'metric': metric, 'n': int(m.sum()), 'r': r})
        return {'n': int(m.sum()), 'r': None}
    r = float(np.corrcoef(x[m], y[m])[0, 1])
    ledger.append({'family': family, 'split': split, 'metric': metric, 'n': int(m.sum()), 'r': r})
    corrs.append({'family': family, 'split': split, 'metric': metric, 'n': int(m.sum()), 'r': r})
    return {'n': int(m.sum()), 'r': r}

def ols(y, X, names):
    X = np.asarray(X, float); y = np.asarray(y, float)
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y, X = y[m], X[m]
    if len(y) < 50: return None
    X1 = np.hstack([np.ones((len(y), 1)), X])
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    resid = y - X1 @ beta
    dof = max(len(y) - X1.shape[1], 1)
    s2 = (resid ** 2).sum() / dof
    se = np.sqrt(np.diag(np.linalg.pinv(X1.T @ X1)) * s2)
    return {'n': int(len(y)), 'r2': float(1 - (resid ** 2).sum() / ((y - y.mean()) ** 2).sum()),
            'names': ['intercept'] + names, 'beta': beta.tolist(), 'se': se.tolist(),
            't': (beta / np.where(se > 0, se, np.nan)).tolist()}

def roi(df, side, col):
    if len(df) == 0: return {'n': 0}
    win = df['over_won'].values if side == 'over' else 1 - df['over_won'].values
    dec = df[col].values.astype(float)
    m = np.isfinite(dec) & (dec > 1.01) & np.isfinite(win)
    if m.sum() == 0: return {'n': 0}
    profit = np.where(win[m] == 1, dec[m] - 1, -1.0)
    return {'n': int(m.sum()), 'hit': float(win[m].mean()), 'mean_dec': float(dec[m].mean()),
            'roi': float(profit.mean())}

# ---------- load ----------
pbp = pd.read_parquet(OUT + '/fbq_ac1228_4_work/outputs/stage1_success/000/output/pbp_team_games.parquet')
priors = pd.read_parquet(OUT + '/fbq_ac1228_4_work/outputs/stage1_success/000/output/coach_priors.parquet')
quotes = pd.read_pickle('data/engine/quotes_nhl.pkl')
proj = pd.read_pickle('data/projection_cache/nhl_points_scored.pkl')
v1 = json.load(open(OUT + '/fbq_fs_20261228_0809_0007_work/results.json'))

pbp['date_s'] = pbp['date'].astype(str).str[:10]  # source date is ET game-date string (stage1), not UTC ts slicing of box timestamps
# NOTE: pbp 'date' values are YYYY-MM-DD ET game dates from stage1 extraction (converted upstream); no timestamp slicing.
priors['date_s'] = priors['date'].astype(str).str[:10]
for df in (quotes, proj):
    df['date_s'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
pbp = pbp[pbp.date_s <= MAXD].copy(); priors = priors[priors.date_s <= MAXD].copy()
quotes = quotes[quotes.date_s <= MAXD].copy(); proj = proj[proj.date_s <= MAXD].copy()
pbp['split'] = split_of(pbp.date_s.values)

R = {'meta': {'max_date': MAXD, 'fit_end': FIT_END, 'oos_start': OOS_START,
              'n_pbp': int(len(pbp)), 'pbp_date_range': [str(pbp.date_s.min()), str(pbp.date_s.max())],
              'n_quotes_pp': int((quotes.market == 'player_points').sum())}}

# ---------- A. audit v1 ----------
priors_d = priors.drop_duplicates()
tg = pbp.merge(priors_d[['gid', 'team', 'coach_rate', 'coach_pull_time', 'coach_league_rate', 'coach_league_time']],
               on=['gid', 'team'], how='left')
tg['coach_agg'] = (tg.coach_rate - tg.coach_league_rate) - ((tg.coach_pull_time - tg.coach_league_time) / 300.0)
tg['split'] = split_of(tg.date_s.values)
audit = {}
for sp in ('fit', 'oos'):
    sub = tg[(tg.split == sp) & (tg.trail_p3 == 1)]
    audit[f'v2_trail_corr_agg_gf_{sp}'] = corr_rec('audit_v1_team', sp, 'corr_agg_gf_trail', sub.coach_agg, sub.gf)
    audit[f'v2_trail_corr_agg_enfor_{sp}'] = corr_rec('audit_v1_team', sp, 'corr_agg_enfor_trail', sub.coach_agg, sub.en_for)
    audit[f'v1_trail_corr_agg_gf_{sp}'] = v1[f'team_goals_{sp}']['trail_corr_agg_gf']
    audit[f'v1_trail_corr_agg_enfor_{sp}'] = v1[f'team_goals_{sp}']['trail_corr_agg_en_for']
# en_for conflation check: en_for>0 among teams that never pulled (opponent pull channel)
audit['enfor_mean_pulled0'] = float(tg.loc[tg.pulled_p3 == 0, 'en_for'].mean())
audit['enagainst_mean_pulled1'] = float(tg.loc[tg.pulled_p3 == 1, 'en_against'].mean())
audit['enfor_mean_pulled1'] = float(tg.loc[tg.pulled_p3 == 1, 'en_for'].mean())
R['audit_v1'] = audit
ledger.append({'family': 'audit_v1_conflation', 'split': 'all', 'metric': 'enfor_mean_pulled0_gt0_check',
               'n': int((tg.pulled_p3 == 0).sum()), 'r': audit['enfor_mean_pulled0']})

# ---------- B. actual pull timing (trailing, rem<=600, margin>=1) ----------
tg['final_diff'] = tg.gf - tg.ga
# margin at pull = deficit (positive = trailing by that many) per stage1 lines 123-124
tg['post_pull_net'] = tg.final_diff + tg.first_pull_margin  # goals net after first pull (approx at play order)
tg['exp_min'] = tg.first_pull_rem_s / 60.0
tg['en_ag_per_min'] = tg.en_against / tg.exp_min.replace(0, np.nan)
tg['en_for_per_min'] = tg.en_for / tg.exp_min.replace(0, np.nan)
tg['tie_or_better'] = (tg.post_pull_net >= tg.first_pull_margin).astype(float)
tg['win_final'] = (tg.final_diff > 0).astype(float)
clean = tg[(tg.pulled_p3 == 1) & (tg.first_pull_margin >= 1) & (tg.first_pull_rem_s > 0) & (tg.first_pull_rem_s <= 600)].copy()
bins = [0, 60, 120, 180, 300, 600]
labels = ['0-60s', '61-120', '121-180', '181-300', '301-600']
clean['rem_bucket'] = pd.cut(clean.first_pull_rem_s, bins, labels=labels)
R['actual_timing'] = {}
for sp in ('fit', 'oos'):
    sub = clean[clean.split == sp]
    rows = []
    for b, g in sub.groupby('rem_bucket', observed=True):
        rows.append({'bucket': str(b), 'n': int(len(g)), 'rem_mean': float(g.first_pull_rem_s.mean()),
                     'margin_mean': float(g.first_pull_margin.mean()),
                     'post_pull_net': float(g.post_pull_net.mean()),
                     'en_against': float(g.en_against.mean()), 'en_against_per_min': float(g.en_ag_per_min.mean()),
                     'en_for': float(g.en_for.mean()), 'en_for_per_min': float(g.en_for_per_min.mean()),
                     'tie_or_better': float(g.tie_or_better.mean()), 'win_final': float(g.win_final.mean()),
                     'gf': float(g.gf.mean()), 'ga': float(g.ga.mean())})
        ledger.append({'family': 'actual_timing_bucket', 'split': sp, 'metric': f'bucket_{b}',
                       'n': int(len(g)), 'r': None, 'post_pull_net': float(g.post_pull_net.mean())})
    R['actual_timing'][sp] = {'n_clean': int(len(sub)), 'buckets': rows}
    R['actual_timing'][sp]['corr_rem_postnet'] = corr_rec('actual_timing', sp, 'corr_rem_post_pull_net', sub.first_pull_rem_s, sub.post_pull_net)
    R['actual_timing'][sp]['corr_rem_enag_rate'] = corr_rec('actual_timing', sp, 'corr_rem_enagainst_per_min', sub.first_pull_rem_s, sub.en_ag_per_min)
    R['actual_timing'][sp]['corr_rem_enfor_rate'] = corr_rec('actual_timing', sp, 'corr_rem_enfor_per_min', sub.first_pull_rem_s, sub.en_for_per_min)
    R['actual_timing'][sp]['corr_rem_gf'] = corr_rec('actual_timing', sp, 'corr_rem_gf', sub.first_pull_rem_s, sub.gf)
    m1 = sub[sub.first_pull_margin == 1]
    R['actual_timing'][sp]['corr_rem_postnet_m1'] = corr_rec('actual_timing', sp, 'corr_rem_postnet_margin1only', m1.first_pull_rem_s, m1.post_pull_net)
    R['actual_timing'][sp]['ols_postnet'] = ols(sub.post_pull_net, sub[['first_pull_rem_s', 'first_pull_margin', 'home']].assign(first_pull_rem_s=lambda d: d.first_pull_rem_s / 60.0),
                                                 ['rem_min', 'margin_at_pull', 'home']) if False else ols(sub.post_pull_net.values,
                                                 np.column_stack([sub.first_pull_rem_s.values / 60.0, sub.first_pull_margin.values, sub.home.values]),
                                                 ['rem_min', 'margin_at_pull', 'home'])
    ledger.append({'family': 'actual_timing_ols', 'split': sp, 'metric': 'ols_postnet_rem+margin+home',
                   'n': (R['actual_timing'][sp]['ols_postnet'] or {}).get('n'), 'r': None,
                   'r2': (R['actual_timing'][sp]['ols_postnet'] or {}).get('r2')})
# early vs late contrast (margin=1 only, removes margin composition)
for sp in ('fit', 'oos'):
    sub = clean[(clean.split == sp) & (clean.first_pull_margin == 1)]
    early = sub[sub.first_pull_rem_s > 180]; late = sub[sub.first_pull_rem_s <= 120]
    R['actual_timing'][sp]['m1_early_gt180_vs_late_le120'] = {
        'early': {'n': int(len(early)), 'post': float(early.post_pull_net.mean()), 'en_ag_pm': float(early.en_ag_per_min.mean()), 'en_for_pm': float(early.en_for_per_min.mean()), 'tie': float(early.tie_or_better.mean())},
        'late': {'n': int(len(late)), 'post': float(late.post_pull_net.mean()), 'en_ag_pm': float(late.en_ag_per_min.mean()), 'en_for_pm': float(late.en_for_per_min.mean()), 'tie': float(late.tie_or_better.mean())}}
    ledger.append({'family': 'actual_timing_contrast_m1', 'split': sp, 'metric': 'early_vs_late_postnet_diff',
                   'n': int(len(early) + len(late)), 'r': None, 'diff': float(early.post_pull_net.mean() - late.post_pull_net.mean())})

# ---------- C. team-total thresholds (descriptive, NO prices -> no ROI) ----------
R['team_total_thresholds'] = {}
for sp in ('fit', 'oos'):
    sub = clean[clean.split == sp]
    for thr in (2.5, 3.5):
        near = float((sub.gf == thr - 0.5).mean())  # just-under (near-miss for over)
        over = float((sub.gf > thr).mean())
        R['team_total_thresholds'][f'{sp}_gf{thr}'] = {'n': int(len(sub)), 'over_rate': over, 'under_rate': 1 - over,
                                                       'just_under_share': near, 'just_over_share': float((sub.gf == thr + 0.5).mean())}
        ledger.append({'family': 'team_total_thr_descriptive', 'split': sp, 'metric': f'gf_gt_{thr}_in_clean_pulled',
                       'n': int(len(sub)), 'r': None, 'over_rate': over})
    # game total by either-team clean pull (game-level)
    gsub = tg[tg.split == sp].copy()
    gsub['gtot'] = gsub.gf + gsub.ga
    # any clean pull in game: merge via gid
    clean_gids = set(clean[clean.split == sp].gid)
    gsub['any_clean_pull'] = gsub.gid.isin(clean_gids).astype(float)
    for thr in (5.5, 6.5):
        R['team_total_thresholds'][f'{sp}_gtot{thr}'] = {
            'pull_over': float((gsub.loc[gsub.any_clean_pull == 1, 'gtot'] > thr).mean()),
            'nopull_over': float((gsub.loc[gsub.any_clean_pull == 0, 'gtot'] > thr).mean()),
            'n_pull': int((gsub.any_clean_pull == 1).sum()), 'n_nopull': int((gsub.any_clean_pull == 0).sum())}
        ledger.append({'family': 'game_total_thr_descriptive', 'split': sp, 'metric': f'gtot_gt_{thr}_anycleanpull_vs_not',
                       'n': int(len(gsub)), 'r': None})

# ---------- D/E. player points ----------
pp = quotes[quotes.market == 'player_points'].copy()
cons = pp.groupby(['gid', 'pid', 'line', 'date_s']).agg(
    actual=('actual', 'max'), p_over_nv=('p_over_nv', 'mean'),
    over_dec_mean=('over_dec', 'mean'), under_dec_mean=('under_dec', 'mean'),
    over_dec=('over_dec', 'max'), under_dec=('under_dec', 'max')).reset_index()
cons['over_won'] = (cons.actual > cons.line).astype(int)
proj_k = proj[['gid', 'pid', 'date_s', 'team']].drop_duplicates(['gid', 'pid', 'date_s'])
cons = cons.merge(proj_k, on=['gid', 'pid', 'date_s'], how='left')
cons['split'] = split_of(cons.date_s.values)
cons = cons[cons.split.isin(['fit', 'oos'])].copy()

# audit v1 unconditional baseline ROI (mean odds, pregame-identifiable)
R['player_baseline_audit'] = {}
for sp in ('fit', 'oos'):
    for ln in (0.5, 1.5):
        sl = cons[(cons.split == sp) & (cons.line == ln)]
        R['player_baseline_audit'][f'{sp}_L{ln}_over_mean'] = roi(sl, 'over', 'over_dec_mean')
        R['player_baseline_audit'][f'{sp}_L{ln}_under_mean'] = roi(sl, 'under', 'under_dec_mean')
        ledger.append({'family': 'player_baseline_roi_audit', 'split': sp, 'metric': f'L{ln}_over_mean_roi',
                       'n': R['player_baseline_audit'][f'{sp}_L{ln}_over_mean'].get('n'), 'r': None,
                       'roi': R['player_baseline_audit'][f'{sp}_L{ln}_over_mean'].get('roi')})
        ledger.append({'family': 'player_baseline_roi_audit', 'split': sp, 'metric': f'L{ln}_under_mean_roi_inverse',
                       'n': R['player_baseline_audit'][f'{sp}_L{ln}_under_mean'].get('n'), 'r': None,
                       'roi': R['player_baseline_audit'][f'{sp}_L{ln}_under_mean'].get('roi')})

# calibration (market no-vig)
R['calibration'] = {}
for sp in ('fit', 'oos'):
    sub = cons[(cons.split == sp) & cons.p_over_nv.notna()].copy()
    p = np.clip(sub.p_over_nv.values, 1e-6, 1 - 1e-6)
    # ECE with 10 equal-width buckets
    ece = 0.0
    for lo in np.arange(0, 1, 0.1):
        m = (sub.p_over_nv.values >= lo) & (sub.p_over_nv.values < lo + 0.1)
        if m.sum(): ece += m.mean() * abs(sub.over_won.values[m].mean() - sub.p_over_nv.values[m].mean())
    R['calibration'][sp] = {'n': int(len(sub)),
                            'brier': float(((sub.p_over_nv - sub.over_won) ** 2).mean()),
                            'logloss': float(-(sub.over_won.values * np.log(p) + (1 - sub.over_won.values) * np.log(1 - p)).mean()),
                            'ece10': float(ece)}
    ledger.append({'family': 'calibration_pnv', 'split': sp, 'metric': 'brier_logloss_ece', 'n': int(len(sub)), 'r': None})

# actual-timing channels (POST-TIP descriptive; no ROI claimed)
own = tg[['gid', 'team', 'pulled_p3', 'first_pull_rem_s', 'first_pull_margin']].rename(
    columns={'first_pull_rem_s': 'own_rem', 'first_pull_margin': 'own_margin', 'pulled_p3': 'own_pulled'})
cons = cons.merge(own, on=['gid', 'team'], how='left')
# opponent timing: swap team<->opp using pbp rows keyed gid+team where team==opp of player team
oppk = tg[['gid', 'team', 'first_pull_rem_s', 'first_pull_margin', 'pulled_p3']].rename(
    columns={'team': 'opp_team_key', 'first_pull_rem_s': 'opp_rem', 'first_pull_margin': 'opp_margin', 'pulled_p3': 'opp_pulled'})
tg_opp = tg[['gid', 'team', 'opp']].merge(oppk, left_on=['gid', 'opp'], right_on=['gid', 'opp_team_key'], how='left')
cons = cons.merge(tg_opp[['gid', 'team', 'opp_rem', 'opp_margin', 'opp_pulled']], on=['gid', 'team'], how='left')

def timing_class(pulled, rem, margin):
    if pulled != 1 or pd.isna(rem) or pd.isna(margin) or margin < 1 or rem <= 0 or rem > 600: return 'none_or_nonclean'
    if rem > 180: return 'early_181_600'
    if rem <= 120: return 'late_0_120'
    return 'mid_121_180'

cons['own_cls'] = [timing_class(r.own_pulled, r.own_rem, r.own_margin) for r in cons.itertuples()]
cons['opp_cls'] = [timing_class(r.opp_pulled, r.opp_rem, r.opp_margin) for r in cons.itertuples()]

R['player_actual_timing'] = {}
for sp in ('fit', 'oos'):
    for channel, col in (('own_pull', 'own_cls'), ('opp_pull_ENexposure', 'opp_cls')):
        for ln in (0.5, 1.5):
            for cls, g in cons[(cons.split == sp) & (cons.line == ln)].groupby(col):
                R['player_actual_timing'][f'{sp}_{channel}_L{ln}_{cls}'] = {
                    'n': int(len(g)), 'over_hit': float(g.over_won.mean()), 'actual_mean': float(g.actual.mean()),
                    'just_over_share_actual_eq_line+0.5': float((g.actual == ln + 0.5).mean()),
                    'just_miss_share_actual_eq_line-0.5': float((g.actual == ln - 0.5).mean())}
                ledger.append({'family': f'player_{channel}_descriptive_posttip', 'split': sp,
                               'metric': f'L{ln}_{cls}_overhit', 'n': int(len(g)), 'r': None,
                               'over_hit': float(g.over_won.mean())})
    # correlations rem vs actual (clean only)
    for ch, remc, mc, pc in (('own', 'own_rem', 'own_margin', 'own_pulled'), ('opp', 'opp_rem', 'opp_margin', 'opp_pulled')):
        g = cons[(cons.split == sp) & (cons[pc] == 1) & (cons[mc] >= 1) & (cons[remc] > 0) & (cons[remc] <= 600) & (cons.line == 0.5)]
        R['player_actual_timing'][f'{sp}_corr_{ch}rem_actual_L0.5'] = corr_rec(f'player_{ch}_timing', sp, f'corr_{ch}_rem_actual_L0.5', g[remc], g.actual)
        R['player_actual_timing'][f'{sp}_corr_{ch}rem_overwon_L0.5'] = corr_rec(f'player_{ch}_timing', sp, f'corr_{ch}_rem_overwon_L0.5', g[remc], g.over_won)

# ---------- F. BH over v2 correlations ----------
def p_from_r(r, n):
    if r is None or n is None or n < 4 or abs(r) >= 1: return 0.0 if (r is not None and abs(r) >= 1) else None
    t = r * math.sqrt((n - 2) / (1 - r * r))
    return float(math.erfc(abs(t) / math.sqrt(2)))  # normal approx (large n), same as v1
ct = []
for t in corrs:
    p = p_from_r(t['r'], t['n'])
    if p is not None: ct.append({**t, 'p_approx': p})
ct.sort(key=lambda x: x['p_approx'])
m = len(ct)
for i, t in enumerate(ct, 1): t['bh_reject_05'] = bool(t['p_approx'] <= 0.05 * i / m) if m else False
prev = 1.0
for t in reversed(ct):
    idx = ct.index(t) + 1
    prev = min(prev, min(1.0, t['p_approx'] * m / idx)); t['bh_adj_p'] = prev
R['bh_v2'] = {'n_tests': m, 'n_reject_05': int(sum(t['bh_reject_05'] for t in ct)), 'tests': ct}
R['n_variants_v2'] = int(len(ledger))
R['n_variants_v1'] = int(v1.get('n_variants_tested', 61))
R['n_variants_combined_family'] = int(len(ledger)) + int(v1.get('n_variants_tested', 61))
R['leakage'] = {
    'actual_pull_timing_posttip': True,
    'actual_timing_not_pregame_tradable': 'first_pull_rem_s realized in-game; conditional hit rates are descriptive only. No pregame ROI claimed on them.',
    'coach_prior_causal': 'stage1 priors use strictly earlier ET-dated games (upstream script).',
    'date_handling': 'pbp date = ET game-date string from stage1 extraction; quotes/proj dates parsed as dates for slate joins. No UTC [:10] slicing on timestamps.',
    'max_date': str(max(pbp.date_s.max(), cons.date_s.max())),
    'synthetic_ask_ban': 'ROI only from real sportsbook mean decimal odds in quotes_nhl.pkl; no translated_main_fair. Team-total thresholds are price-free descriptive rates, labelled no-ROI.',
    'f3_coverage': 'No NHL team-total F3 real-Kalshi series joined here; fbq581 documents total/spread F3 (16 dates) exists upstream but is not a coach-timing-joined panel. No Kalshi taker/maker totals claim.',
    'maker': 'No new maker claim. Prior mandatory sim (fbq_ac1228_4 outputs/maker_check.json) on fbq404_work/shadow_sim.parquet NHL KXNHLPTS 564 rows: bid adverse -14.95pp ROI -15.32%, bid+1c adverse -8.10pp ROI -6.02%. Copied into results for reference.',
}
try:
    R['maker_prior'] = json.load(open(OUT + '/fbq_ac1228_4_work/outputs/maker_check.json'))
except Exception as e:
    R['maker_prior'] = {'error': str(e)}
# strip bulky maker prior to cells only
mp = R.get('maker_prior', {})
if isinstance(mp, dict) and 'cells' in mp:
    R['maker_prior'] = {'n_nhl': mp.get('n_nhl'), 'cells': mp.get('cells')}

json.dump(R, open(WORK + '/results_v2.json', 'w'), indent=2, default=str)
pd.DataFrame(ledger).to_csv(WORK + '/multiple_testing_ledger_v2.csv', index=False)
pd.DataFrame(ct).to_csv(WORK + '/corr_bh_tests_v2.csv', index=False)
print('ok variants_v2', len(ledger), 'combined', R['n_variants_combined_family'])
print('bh_v2 tests', m, 'reject', R['bh_v2']['n_reject_05'])
print('audit trail fit', audit.get('v2_trail_corr_agg_gf_fit'), 'v1', audit.get('v1_trail_corr_agg_gf_fit'))
print('audit trail oos', audit.get('v2_trail_corr_agg_gf_oos'), 'v1', audit.get('v1_trail_corr_agg_gf_oos'))
print('clean fit/oos', R['actual_timing']['fit']['n_clean'], R['actual_timing']['oos']['n_clean'])
print('baseline audit oos L0.5 overmean', R['player_baseline_audit']['oos_L0.5_over_mean'])
print('calib', R['calibration'])
