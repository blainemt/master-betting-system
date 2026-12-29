#!/usr/bin/env python3
"""W2-D27 Stage 1: formal evaluation of predeclared role-locked floor variants.
Real Kalshi (F3 primary + legs_all/combo/forward secondary) and historical real-vig book.
Walk-forward chronological splits, date/game clustered t, BH correction, append-only ledger."""
import json, math, sys, numpy as np, pandas as pd
from pathlib import Path
from datetime import datetime, timezone, timedelta
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT/'research/freebuff_runs'
WORK = RUNS/'w2_d27_floors_work'
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

STUDY = 'FBQ-W2-FLOORS'
PT = timezone(timedelta(hours=-8))

def fee_vec(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100.0

def cluster_stats(x, g):
    x = np.asarray(x, float); g = np.asarray(g)
    n = len(x)
    if n < 2:
        return float(x.mean()) if n else None, None, 1, 1.0
    m = float(x.mean())
    df = pd.DataFrame({'x': x, 'g': g})
    S = df.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2:
        return m, None, G, 1.0
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    t = m / se if se > 0 else None
    p = float(2 * stats.t.sf(abs(t), df=max(G - 1, 1))) if t is not None else 1.0
    return m, (float(t) if t is not None else None), int(G), float(min(max(p, 0.0), 1.0))

def safe(v):
    if v is None: return None
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.floating, float)):
        return None if (not np.isfinite(v)) else float(v)
    if isinstance(v, (np.bool_, bool)): return bool(v)
    return v

TESTS = []

def evaluate_cell(g, family, variant_id, keys, source, roi_allowed=True, extra_note=None):
    n = len(g)
    if n == 0:
        return None
    hit = g['hit'].astype(float).values
    gkcol = 'game_key' if 'game_key' in g.columns else ('gid' if 'gid' in g.columns else None)
    out = {
        'family': family, 'variant_id': variant_id, 'source': source, 'roi_allowed': bool(roi_allowed),
        'n': int(n), 'games': int(g[gkcol].nunique()) if gkcol else None,
        'dates': int(g['slate_date'].nunique()) if 'slate_date' in g else None,
        'ask': safe(float(g['ask'].mean())), 'hit_rate': safe(float(hit.mean())),
        'note': extra_note,
    }
    if roi_allowed:
        fee = fee_vec(g['ask'].values)
        roi = (hit - g['ask'].values - fee) / g['ask'].values
        g = g.assign(_roi=roi, _fee=fee)
        out['fee_mean'] = safe(float(fee.mean()))
        out['roi_post_fee'] = safe(float(roi.mean()))
        _, t_d, G_d, p_d = cluster_stats(roi, g['slate_date'].values)
        _, t_g, G_g, p_g = cluster_stats(roi, g[gkcol].values if gkcol else g['slate_date'].values)
        out['t_date'] = safe(t_d); out['p_value'] = safe(p_d); out['q_value'] = None
        out['t_game'] = safe(t_g); out['p_game'] = safe(p_g)
        # walk-forward split stats
        if 'split' in g:
            tr = g[g['split'] == 'train']; te = g[g['split'] == 'test']
            out['train_n'] = int(len(tr)); out['train_roi'] = safe(float(tr['_roi'].mean())) if len(tr) else None
            if len(te):
                out['test_n'] = int(len(te)); out['test_ask'] = safe(float(te['ask'].mean()))
                out['test_hit'] = safe(float(te['hit'].mean()))
                out['test_roi'] = safe(float(te['_roi'].mean()))
                _, tt, Gt, pt = cluster_stats(te['_roi'].values, te['slate_date'].values)
                out['test_t_date'] = safe(tt); out['test_p_date'] = safe(pt)
                out['test_dates'] = int(Gt); out['test_games'] = int(te[gkcol].nunique()) if gkcol else None
            else:
                out.update(test_n=0, test_ask=None, test_hit=None, test_roi=None, test_t_date=None,
                           test_p_date=None, test_dates=0, test_games=0)
        else:
            out.update(train_n=None, train_roi=None, test_n=None, test_ask=None, test_hit=None,
                       test_roi=None, test_t_date=None, test_p_date=None, test_dates=None, test_games=None)
    else:
        # outcome-only replication: compare hit rate with break-even 0.885, no ROI claim
        x = hit - 0.885
        out['break_even_ref'] = 0.885
        out['roi_post_fee'] = None
        _, t_d, G_d, p_d = cluster_stats(x, g['slate_date'].values)
        out['t_date'] = safe(t_d); out['p_value'] = safe(p_d); out['q_value'] = None
        out['t_game'] = None; out['p_game'] = None
        if 'split' in g:
            tr = g[g['split'] == 'train']; te = g[g['split'] == 'test']
            out['train_n'] = int(len(tr)); out['train_roi'] = None
            out['train_hit'] = safe(float(tr['hit'].mean())) if len(tr) else None
            if len(te):
                out['test_n'] = int(len(te)); out['test_ask'] = None
                out['test_hit'] = safe(float(te['hit'].mean()))
                out['test_roi'] = None
                _, tt, Gt, pt = cluster_stats(te['hit'].values - 0.885, te['slate_date'].values)
                out['test_t_date'] = safe(tt); out['test_p_date'] = safe(pt)
                out['test_dates'] = int(Gt); out['test_games'] = int(te[gkcol].nunique()) if gkcol else None
            else:
                out.update(test_n=0, test_ask=None, test_hit=None, test_roi=None, test_t_date=None,
                           test_p_date=None, test_dates=0, test_games=0)
        else:
            out.update(train_n=None, train_roi=None, test_n=None, test_ask=None, test_hit=None,
                       test_roi=None, test_t_date=None, test_p_date=None, test_dates=None, test_games=None)
    out['keys'] = {k: (safe(v) if not isinstance(v, (np.bool_,)) else bool(v)) for k, v in keys.items()}
    TESTS.append(out)
    return out

def run_family(df, keys, family, source, roi_allowed=True, note=None, mask=None):
    if mask is not None:
        df = df[mask]
    if len(df) == 0:
        return []
    rows = []
    for key, g in df.groupby(keys, dropna=False, observed=True):
        if not isinstance(key, tuple): key = (key,)
        kd = {k: v for k, v in zip(keys, key)}
        vid = family + '|' + '|'.join(f"{k}={v}" for k, v in zip(keys, key))
        r = evaluate_cell(g, family, vid, kd, source, roi_allowed=roi_allowed, extra_note=note)
        if r: rows.append(r)
    return rows

# ======================= LOAD F3 PRIMARY =======================
f3 = pd.read_parquet(WORK/'f3_yes_panel.parquet')
f3['band'] = pd.cut(f3['ask'], [0.7999, 0.85, 0.90, 0.95, 0.96], labels=['80-85', '85-90', '90-95', '95-96']).astype(str)
f3 = f3[f3['band'].isin(['80-85', '85-90', '90-95'])].copy()
f3['split'] = np.where(f3['slate_date'] <= '2026-12-12', 'train', 'test')
nba_rl = (f3['n_prior'] >= 5) & (f3['starter_rate'] >= 0.7) & (f3['min_mean'] >= 22) & (f3['min_cv'] <= 0.40) & (f3['inj_out'] == 0)
nhl_rl = (f3['is_g'] == 0) & (f3['n_prior'] >= 5) & (f3['min_mean'] >= 15.0) & (f3['min_cv'] <= 0.35)
f3['role_locked'] = np.where(f3['sport'] == 'NBA', nba_rl, np.where(f3['sport'] == 'NHL', nhl_rl, False))
f3['floor_far'] = ((f3['z'] <= -0.8) | (f3['prior_over_rate'] >= 0.85)).fillna(False)
f3['spread_le3'] = f3['game_spread_abs'] <= 3
f3['spread_le6'] = f3['game_spread_abs'] <= 6
f3['spread_le9'] = f3['game_spread_abs'] <= 9
f3['spread_group'] = np.select(
    [f3['game_spread_abs'] <= 3, f3['game_spread_abs'] <= 6, f3['game_spread_abs'] <= 9],
    ['le3', '3to6', '6to9'], default='gt9')
f3['band'] = pd.Categorical(f3['band'], categories=['80-85', '85-90', '90-95'], ordered=True)

print('F3 cells base...')
run_family(f3, ['sport','series','band'], 'F3_A_base', 'f3_kalshi')
run_family(f3, ['sport','series','band','role_locked'], 'F3_B_role', 'f3_kalshi',
           mask=f3['band'].isin(['85-90','90-95']))
run_family(f3, ['sport','series','band','floor_far'], 'F3_C_floor_dist', 'f3_kalshi',
           mask=f3['band'].isin(['85-90','90-95']))
# NBA spread comparisons (cumulative cut le3/le6/le9 vs mismatch)
nba = f3[(f3['sport'] == 'NBA') & (f3['band'].isin(['85-90','90-95']))].copy()
for cut, flag in [(3,'spread_le3'),(6,'spread_le6'),(9,'spread_le9')]:
    run_family(nba, ['band', flag], f'F3_D_spread_cut{cut}', 'f3_kalshi')
    run_family(nba[nba['role_locked']], ['band', flag], f'F3_D_spread_cut{cut}_role', 'f3_kalshi')
run_family(nba, ['band','spread_group'], 'F3_D_spread_bins', 'f3_kalshi')
run_family(nba[nba['role_locked']], ['band','spread_group'], 'F3_D_spread_bins_role', 'f3_kalshi')

# F3 candidate / adjacent line rules (KXNBAREB)
reb = f3[(f3['series'] == 'KXNBAREB') & (f3['band'].isin(['85-90','90-95']))].copy()
reb['line_bucket'] = pd.cut(reb['line'], [0, 0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 20.5],
                            labels=['0-0.5','0.5-1.5','1.5-2.5','2.5-3.5','3.5-4.5','4.5-5.5','5.5-6.5','6.5-7.5','7.5+']).astype(str)
run_family(reb, ['line_bucket','band'], 'F3_E_nbareb_line_buckets', 'f3_kalshi')
def one(mask, vid, family='F3_E_candidate', note=None):
    return evaluate_cell(reb[mask], family, vid, {'rule': vid}, 'f3_kalshi', extra_note=note)
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90'), 'nbareb_yes_35_45_85_90')
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90') & reb['role_locked'], 'nbareb_yes_35_45_85_90_role')
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90') & reb['floor_far'], 'nbareb_yes_35_45_85_90_floor_far')
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90') & reb['spread_le6'], 'nbareb_yes_35_45_85_90_close6')
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90') & reb['spread_le9'], 'nbareb_yes_35_45_85_90_close9')
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '90-95'), 'nbareb_yes_35_45_90_95')
one((reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '90-95') & reb['role_locked'], 'nbareb_yes_35_45_90_95_role')
one((reb['line'] >= 2.5) & (reb['line'] <= 3.5) & (reb['band'] == '85-90'), 'nbareb_yes_25_35_85_90')
one((reb['line'] >= 2.5) & (reb['line'] <= 3.5) & (reb['band'] == '90-95'), 'nbareb_yes_25_35_90_95')
# NBA pooled references
for b in ['85-90','90-95']:
    for rl, lab in [(nba['role_locked'],'role'), (pd.Series(True, index=nba.index),'all')]:
        g = nba[(nba['band'] == b) & rl]
        evaluate_cell(g, 'F3_ref_nba', f'f3_nba_{lab}_{b}', {'band': b, 'role': lab}, 'f3_kalshi')
# NHL reference
for b in ['80-85','85-90','90-95']:
    g = f3[(f3['sport']=='NHL') & (f3['band']==b)]
    if len(g):
        evaluate_cell(g, 'F3_ref_nhl', f'f3_nhl_yes_{b}', {'band': b}, 'f3_kalshi')

# ======================= EXTRA REAL KALSHI =======================
ex = pd.read_parquet(WORK/'extra_kalshi_panel.parquet')
FLOOR_MK = ['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA',
            'KXNFLRECYDS','KXNFLREC','KXNFLRSHYDS','KXNFLPASSYDS','KXNHLPTS','KXNHLGOAL']
ex = ex[(ex['base_market'].isin(FLOOR_MK)) & (ex['band'].isin(['85-90','90-95']))].copy()
ex['split'] = np.where(ex['slate_date'] <= '2026-12-12', 'train', 'test')
ex['role_locked'] = False
la_nba = (ex['source'] == 'legs_all') & (ex['sport'] == 'NBA')
ex.loc[la_nba, 'role_locked'] = ((ex.loc[la_nba,'n_prior'] >= 5) & (ex.loc[la_nba,'l5_min'] >= 22) &
                                 (ex.loc[la_nba,'season_min'] >= 20) & (ex.loc[la_nba,'l10_reach'] >= 0.8))
ex['line_bucket'] = pd.cut(ex['line'], [0, 0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 20.5, 300],
                           labels=['0-0.5','0.5-1.5','1.5-2.5','2.5-3.5','3.5-4.5','4.5-5.5','5.5-6.5','6.5-7.5','7.5-20.5','20.5+']).astype(str)
print('Extra base cells...')
run_family(ex, ['source','sport','base_market','band'], 'EX_A_base', 'extra_kalshi', mask=ex['is_prot'] == 0)
run_family(ex, ['source','sport','base_market','band','is_prot'], 'EX_protected_vs_regular', 'extra_kalshi',
           mask=ex['sport'].isin(['NBA','NFL']))
run_family(ex[(ex['source']=='legs_all') & (ex['sport']=='NBA')], ['base_market','band','role_locked'],
           'EX_B_legsall_nba_role', 'extra_kalshi')
# spread comparison on real Kalshi Dec-2026 sources (spread available for Dec 3-26)
exs = ex[(ex['source'].isin(['legs_all','combo_legs'])) & ex['game_spread_abs'].notna()].copy()
for cut, flag in [(3,'game_spread_abs_le3'),(6,'game_spread_abs_le6'),(7,'game_spread_abs_le7'),(9,'game_spread_abs_le9')]:
    exs[flag] = exs['game_spread_abs'] <= cut
run_family(exs[exs['sport']=='NBA'], ['band','game_spread_abs_le3'], 'EX_C_spread_nba_le3', 'extra_kalshi')
run_family(exs[exs['sport']=='NBA'], ['band','game_spread_abs_le6'], 'EX_C_spread_nba_le6', 'extra_kalshi')
run_family(exs[exs['sport']=='NBA'], ['band','game_spread_abs_le9'], 'EX_C_spread_nba_le9', 'extra_kalshi')
run_family(exs[exs['sport']=='NFL'], ['band','game_spread_abs_le3'], 'EX_C_spread_nfl_le3', 'extra_kalshi')
run_family(exs[exs['sport']=='NFL'], ['band','game_spread_abs_le7'], 'EX_C_spread_nfl_le7', 'extra_kalshi')
# forward candidate replication
fw = ex[ex['source']=='forward_legs'].copy()
fwr = fw[fw['base_market']=='KXNBAREB']
run_family(fwr, ['line_bucket','band'], 'EX_D_forward_nbareb_lines', 'forward_kalshi')
g = fwr[(fwr['line']>=3.5)&(fwr['line']<=4.5)&(fwr['band']=='85-90')]
evaluate_cell(g, 'EX_D_forward_candidate', 'forward_nbareb_35_45_85_90', {'rule':'forward_nbareb_35_45_85_90'}, 'forward_kalshi')
g = fwr[(fwr['line']>=3.5)&(fwr['line']<=4.5)&(fwr['band']=='90-95')]
evaluate_cell(g, 'EX_D_forward_candidate', 'forward_nbareb_35_45_90_95', {'rule':'forward_nbareb_35_45_90_95'}, 'forward_kalshi')
# legs_all candidate
lar = ex[(ex['source']=='legs_all') & (ex['base_market']=='KXNBAREB')]
g = lar[(lar['line']>=3.5)&(lar['line']<=4.5)&(lar['band']=='85-90') & (lar['is_prot']==0)]
evaluate_cell(g, 'EX_D_legsall_candidate', 'legsall_nbareb_35_45_85_90', {'rule':'legsall_nbareb_35_45_85_90'}, 'legsall_kalshi')

# ======================= HISTORICAL REAL-VIG BOOK =======================
hr = pd.read_parquet(WORK/'hist_realvig_yes_panel.parquet')
hr['band'] = pd.cut(hr['ask'], [0.7999, 0.85, 0.90, 0.95, 0.96], labels=['80-85','85-90','90-95','95-96']).astype(str)
hr = hr[hr['band'].isin(['80-85','85-90','90-95'])].copy()
hr['split'] = np.where(hr['season'].isin(['2023-24','2024-25']), 'train', 'test')
print('Hist real-vig cells...', len(hr))
nfl = hr[hr['sport']=='NFL'].copy()
nfl['role_locked'] = (nfl['f_snap']>=0.6) & (nfl['f_route']>=0.3) & (nfl['f_ewm5_usage']>=3.0)
nfl['spread_group'] = np.select([nfl['f_abs_spread']<=3, nfl['f_abs_spread']<=7, nfl['f_abs_spread'].notna()], ['le3','3to7','gt7'], default='na')
run_family(nfl, ['market','band'], 'HIST_NFL_base', 'book_contract')
run_family(nfl, ['market','band','role_locked'], 'HIST_NFL_role', 'book_contract')
run_family(nfl, ['band','spread_group'], 'HIST_NFL_spread', 'book_contract')
run_family(nfl[(nfl['band']=='85-90')], ['market','role_locked'], 'HIST_NFL_8590_role_by_market', 'book_contract')
run_family(nfl[(nfl['band']=='85-90')], ['spread_group'], 'HIST_NFL_8590_spread', 'book_contract')
nhl = hr[hr['sport']=='NHL'].copy()
nhl['role_locked'] = (nhl['f_backup']==0) & (nhl['f_toi']>=15.0) & (nhl['f_pp_toi']>=1.0)
run_family(nhl, ['market','band'], 'HIST_NHL_base', 'book_contract')
run_family(nhl, ['market','band','role_locked'], 'HIST_NHL_role_goalie_toi', 'book_contract')

# Historical NBA outcome-only replication (translated_main_fair selection only; NO ROI claim)
tn = pd.read_parquet(WORK/'hist_nba_outcome_panel.parquet')
tn['season_split'] = np.where(tn['season'].isin(['2023-24','2024-25']), 'train', 'test')
tn['split'] = tn['season_split']
tn['band'] = pd.cut(tn['ask'], [0, 0.80, 0.85, 0.90, 0.95, 0.96, 1.01],
                    labels=['lt80','80-85','85-90','90-95','95-96','gt96']).astype(str)
tn['role_locked'] = (tn['f_min_mean']>=22) & (tn['f_pct_min24']>=0.75) & (tn['f_n_prior']>=5)
tn['floor_far'] = ((tn['f_z']<=-0.8) | (tn['f_prior_over']>=0.85)).fillna(False)
tr_ = tn[(tn['market']=='reb') & (tn['band'].isin(['85-90','90-95']))].copy()
tr_['line_bucket'] = pd.cut(tr_['line'], [0,0.5,1.5,2.5,3.5,4.5,5.5,6.5,7.5,20.5],
    labels=['0-0.5','0.5-1.5','1.5-2.5','2.5-3.5','3.5-4.5','4.5-5.5','5.5-6.5','6.5-7.5','7.5+']).astype(str)
run_family(tr_, ['line_bucket','band'], 'HIST_NBA_outcome_reb_lines', 'book_outcome_only', roi_allowed=False,
           note='outcome-only; translated_main_fair ask used ONLY for selection; NO ROI claim')
cand = tr_[(tr_['line']>=3.5)&(tr_['line']<=4.5)&(tr_['band']=='85-90')]
evaluate_cell(cand, 'HIST_NBA_outcome_candidate', 'hist_nbareb_35_45_85_90', {'rule':'hist_nbareb_35_45_85_90'},
              'book_outcome_only', roi_allowed=False, extra_note='outcome-only; NO ROI claim')
run_family(cand, ['season'], 'HIST_NBA_outcome_candidate_by_season', 'book_outcome_only', roi_allowed=False,
           note='outcome-only; NO ROI claim')
run_family(cand, ['role_locked'], 'HIST_NBA_outcome_candidate_role', 'book_outcome_only', roi_allowed=False,
           note='outcome-only; NO ROI claim')
run_family(cand[cand['role_locked']], ['floor_far'], 'HIST_NBA_outcome_candidate_role_floor', 'book_outcome_only', roi_allowed=False,
           note='outcome-only; NO ROI claim')
# all NBA markets outcome-only at 85-90 for reference (selection by synthetic fair)
for mk in ['pts','ast','tpm','reb']:
    g = tn[(tn['market']==mk) & (tn['band']=='85-90')]
    evaluate_cell(g, 'HIST_NBA_outcome_all_market', f'hist_nba_{mk}_85_90_all', {'market': mk}, 'book_outcome_only',
                  roi_allowed=False, extra_note='outcome-only; NO ROI claim')

# ======================= BH + LEDGER =======================
def finite_or_none(v):
    return None if (v is None or (isinstance(v, float) and not math.isfinite(v))) else v

pvals = [finite_or_none(t.get('p_value')) for t in TESTS]
qvals = fe.benjamini_hochberg(pvals)
for t, q in zip(TESTS, qvals):
    t['q_value'] = safe(q) if q is not None else None

# load existing ledger study variants (latest per variant); append revision only if metrics changed
existing = {}
if (RUNS/'experiment_log.jsonl').exists():
    with open(RUNS/'experiment_log.jsonl') as f:
        for line in f:
            try: r = json.loads(line)
            except Exception: continue
            if r.get('study_id') == STUDY:
                existing[r.get('variant_id')] = r

ts = datetime.now(PT).isoformat()
n_logged = 0
for t in TESTS:
    sig_ok = (t.get('q_value') is not None and t['q_value'] <= 0.05 and t.get('roi_post_fee') is not None
              and t['roi_post_fee'] > 0 and t['n'] >= 50 and (t.get('dates') or 0) >= 5)
    status = 'keep' if sig_ok else 'discard'
    t['status'] = status
    prev = existing.get(t['variant_id'])
    if prev is not None:
        same_n = prev.get('n') == t['n']
        pr = prev.get('roi_post_fee'); nr = finite_or_none(t.get('roi_post_fee'))
        same_roi = (pr is None and nr is None) or (pr is not None and nr is not None and abs(float(pr)-float(nr)) < 1e-9)
        if same_n and same_roi:
            continue
    row = {
        'ts_pt': ts, 'study_id': STUDY, 'variant_id': t['variant_id'], 'family': t['family'],
        'status': status, 'n': t['n'], 'roi_post_fee': finite_or_none(t.get('roi_post_fee')),
        'p_value': finite_or_none(t.get('p_value')), 'q_value': finite_or_none(t.get('q_value')),
        'harness_version': fe.HARNESS_VERSION,
        'description': (f"source={t['source']} ask={t['ask']} hit={t['hit_rate']} "
                        f"t_date={t.get('t_date')} test_roi={t.get('test_roi')} q={t.get('q_value')}"
                        + (f" note={t['note']}" if t.get('note') else ''))[:900],
    }
    fe.append_log(row)
    n_logged += 1

# save compact results
res = {
    'generated_utc': datetime.now(timezone.utc).isoformat(),
    'study_id': STUDY,
    'n_formal_tests': len(TESTS),
    'n_logged_now': n_logged,
    'tests': TESTS,
}
with open(RUNS/'w2_d27_floors_stage1_results.json', 'w') as f:
    json.dump(res, f, indent=1, default=str)
pd.DataFrame(TESTS).to_csv(WORK/'variants_stage1.csv', index=False)

# concise print summary
df = pd.DataFrame(TESTS)
print('\nformal tests', len(TESTS), 'logged', n_logged, 'bh q<=0.05', int((df['q_value'].fillna(1) <= 0.05).sum()))
sel = df[(df.get('test_n', pd.Series(dtype=float)).fillna(0) >= 15) & (df.get('test_roi', pd.Series(dtype=float)).notna())]
sel = sel.sort_values('test_roi', ascending=False)
cols = ['family','variant_id','n','games','dates','ask','hit_rate','roi_post_fee','t_date','p_value','q_value','train_roi','test_n','test_hit','test_roi','test_t_date','test_dates']
cols = [c for c in cols if c in sel.columns]
print('\nTop tests by OOS test ROI (test_n>=15):')
print(sel[cols].head(30).to_string(index=False))
print('\nTop tests by overall ROI (n>=50):')
sel2 = df[df['n'] >= 50].sort_values('roi_post_fee', ascending=False)
print(sel2[cols].head(25).to_string(index=False))
print('\nCertified (q<=0.05, n>=50, dates>=5, ROI>0):')
print(df[df['status'] == 'keep'][cols].to_string(index=False))
