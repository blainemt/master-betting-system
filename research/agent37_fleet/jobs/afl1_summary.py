#!/usr/bin/env python3
import json, os
import pandas as pd
RUNS = '/workspace/master-betting/research/agent37_fleet/runs'
B = os.path.join(RUNS, 'afl1_first_batch')
summ = json.load(open(os.path.join(B, 'summary.json')))
jobs = summ['jobs']
meta = json.load(open('/workspace/master-betting/research/agent37_fleet/jobs/afl1_inputs/inputs_meta.json'))
T = pd.read_csv(os.path.join(B, 'afl1_strategy_tstats.csv'))
S = pd.read_csv(os.path.join(B, 'afl1_all_strategies.csv'))
BR = pd.read_csv(os.path.join(B, 'afl1_brier_tstats.csv'))
keys = ['sport', 'test_season', 'predictor', 'rule']
T = T.merge(S[keys + ['roi_net_lo_pct', 'roi_net_hi_pct']].drop_duplicates(keys), on=keys, how='left')
T['clears_t3'] = (T.t_cluster_pnl >= 3.0) & (T.roi_net_pct > 0)

def cell(sport, season, pred, rule):
    r = T[(T.sport == sport) & (T.test_season == season) & (T.predictor == pred) & (T.rule == rule)]
    if r.empty:
        return None
    r = r.iloc[0]
    return {'sport': sport, 'test_season': season, 'predictor': pred, 'rule': rule, 'n': int(r.n), 'n_games': int(r.n_games),
            'hit': round(float(r.hit), 4), 'mean_p': round(float(r.mean_p), 4), 'mean_ask': round(float(r.mean_ask), 4),
            'roi_net_pct': round(float(r.roi_net_pct), 2), 'roi_ci95_pct': [round(float(r.roi_net_lo_pct), 2), round(float(r.roi_net_hi_pct), 2)],
            't_cluster_pnl': round(float(r.t_cluster_pnl), 2), 'clears_t3': bool(r.clears_t3)}

def brier(sport, season, pred):
    r = BR[(BR.sport == sport) & (BR.test_season == season) & (BR.predictor == pred)].iloc[0]
    return {'sport': sport, 'test_season': season, 'predictor': pred, 'n': int(r.n), 'n_games': int(r.n_games),
            'brier': round(float(r.brier), 5), 'brier_fair': round(float(r.brier_fair), 5),
            'brier_diff_vs_fair': round(float(r.brier_diff_vs_fair), 5),
            't_cluster_brier_diff': None if pd.isna(r.t_cluster_brier_diff) else round(float(r.t_cluster_brier_diff), 2)}

c = T[T.n >= 100]
counts = {sp: {'cells_n_ge_100': int(len(g)), 'positive_roi': int((g.roi_net_pct > 0).sum()), 'positive_and_t_ge_3': int(g.clears_t3.sum())}
          for sp, g in c.groupby('sport')}
both = {}
for sp in ['NBA', 'NFL', 'NHL']:
    g = c[c.sport == sp].groupby(['predictor', 'rule']).agg(seasons=('test_season', 'nunique'), t3=('clears_t3', 'sum'))
    both[sp] = int(((g.seasons == 2) & (g.t3 == 2)).sum())

mlb = pd.read_csv(os.path.join(B, '035/output/metrics.csv'))
ncaaf = pd.read_csv(os.path.join(B, '036/output/metrics.csv'))
kh = pd.read_csv(os.path.join(B, '037/output/kalshi_fill_haircut.csv'))
kt = pd.read_csv(os.path.join(B, '037/output/kalshi_ticket_summary.csv'))
kl = pd.read_csv(os.path.join(B, '037/output/kalshi_leg_calibration.csv'))
dg = pd.read_csv(os.path.join(B, '038/output/dabble_graded_calibration.csv'))
de = pd.read_csv(os.path.join(B, '038/output/dabble_ess003_summary.csv'))

def rec(df, **kw):
    m = pd.Series(True, index=df.index)
    for k, v in kw.items():
        m &= df[k].astype(str) == str(v)
    r = df[m]
    return None if r.empty else {k: (None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)) for k, v in r.iloc[0].items()}

out = {
  'batch': {
    'batch_id': summ['batch_id'], 'success': summ['success'], 'jobs_total': len(jobs),
    'jobs_succeeded': sum(j['status'] == 'succeeded' for j in jobs), 'jobs_failed': sum(j['status'] != 'succeeded' for j in jobs),
    'sandboxes_deleted': sum(bool(j.get('deleted')) for j in jobs), 'cleanup_errors': summ['cleanup_errors'],
    'runtime_seconds': summ['runtime_seconds'], 'wall_clock_pt': '8:28:32 PM -> 8:47:27 PM PT, Dec 26 2026',
    'estimated_batch_cost_usd': round(sum(j.get('estimated_cost_usd') or 0 for j in jobs), 8),
    'shape': '39 x 2 vCPU / 4 GB',
    'balance_usd_at_2054_pt': 55.918858,
    'balance_note': 'Balance snapshot at 8:54 PM PT includes concurrent AFL-2 (bfcf968852f1) usage; pre-batch balance was 55.999784. AFL-2 sandboxes were not touched.',
    'active_sandboxes_at_2054_pt': '22, all a37fleet-bfcf968852f1-* (AFL-2); zero AFL-1 sandboxes remain',
  },
  'datasets': meta,
  'protected_dbs_touched': False,
  'sports': ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB'],
  'candidate_rule': 'net ROI > 0, game-clustered t >= 3.0, n >= 100; cells overlap across predictors/rules/thresholds and are not independent tests',
  'cell_counts_by_sport': counts,
  'rules_clearing_t3_in_both_oos_seasons': both,
  'brier_vs_fair': [brier(s, se, p) for s, se, p in [
      ('NBA','2024-25','hgb_s'),('NBA','2025-26','hgb_s'),('NBA','2024-25','logit'),('NBA','2025-26','logit'),('NBA','2024-25','hgb_reg'),('NBA','2025-26','hgb_reg'),
      ('NFL','2024-25','hgb_s'),('NFL','2025-26','hgb_s'),('NFL','2025-26','hgb_m'),
      ('NHL','2024-25','hgb_s'),('NHL','2025-26','logit'),('NCAAB','2025-26','hgb_s'),('NCAAB','2025-26','logit')]],
  'strategy_cells': [cell(*a) for a in [
      ('NBA','2024-25','fair','all_legs'),('NBA','2025-26','fair','all_legs'),
      ('NBA','2024-25','hgb_s','edge_ev_gt_0.04'),('NBA','2025-26','hgb_s','edge_ev_gt_0.04'),
      ('NBA','2024-25','hgb_s','edge_ev_gt_0.06'),('NBA','2025-26','hgb_s','edge_ev_gt_0.06'),
      ('NBA','2024-25','logit','edge_ev_gt_0.04'),('NBA','2025-26','logit','edge_ev_gt_0.04'),
      ('NBA','2024-25','fair','floor_0.85_YES'),('NBA','2025-26','fair','floor_0.85_YES'),
      ('NFL','2024-25','fair','all_legs'),('NFL','2025-26','fair','all_legs'),
      ('NFL','2024-25','hgb_s','edge_ev_gt_0.04'),('NFL','2025-26','hgb_s','edge_ev_gt_0.04'),
      ('NFL','2024-25','p_logit_resid','edge_ev_gt_0.04'),('NFL','2025-26','p_logit_resid','edge_ev_gt_0.04'),
      ('NFL','2024-25','p_lgbm_tail','floor_0.85'),('NFL','2025-26','p_lgbm_tail','floor_0.85'),
      ('NHL','2024-25','hgb_s','edge_ev_gt_0.04'),('NHL','2025-26','hgb_s','edge_ev_gt_0.04'),
      ('NCAAB','2025-26','fair','all_legs'),('NCAAB','2025-26','hgb_s','edge_ev_gt_0.04'),
      ('NCAAB','2025-26','p_xgb_resid','edge_ev_gt_0.04'),('NCAAB','2025-26','p_lgbm_resid','edge_ev_gt_0.04')]],
  'mlb': [{k: (None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)) for k, v in r.items()} for _, r in mlb[mlb.predictor.isin(['p0','p1'])].iterrows()],
  'ncaaf': [{k: (None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)) for k, v in r.items()} for _, r in ncaaf[ncaaf.slice == 'all'].iterrows()],
  'kalshi': {
    'tickets_all': rec(kt, slice='all'),
    'leg_side_ask_all': rec(kl, predictor='side_ask', slice='all'),
    'leg_model_p_all': rec(kl, predictor='model_p', slice='all'),
    'fill_haircut_all': rec(kh, slice='all'),
    'fill_haircut_by_posted': [{k: (None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)) for k, v in r.items()} for _, r in kh[kh.slice.str.startswith('posted=')].iterrows()],
    'fill_haircut_target_1000': rec(kh, slice='target=1000'),
    'fill_haircut_target_100': rec(kh, slice='target=100'),
    'ols_log_fill_on_log_posted': rec(kh, slice='ols_log_fill_ratio_on_log_posted'),
  },
  'dabble': {
    'note': 'No fresh Dabble 16-leg v2.1 combinatorial resimulation was run. Graded 16-leg slip legs (CLA-089) and ESS-003 2-3 leg slip simulations were evaluated.',
    'graded_legs_all': rec(dg, predictor='pm', slice='all'),
    'graded_legs_floor_0.70': rec(dg, slice='floor_0.70'),
    'graded_legs_floor_0.80': rec(dg, slice='floor_0.80'),
    'graded_legs_floor_0.85': rec(dg, slice='floor_0.85'),
    'ess003_all_folds': [{k: (None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)) for k, v in r.items()} for _, r in de[de.fold == 'ALL_FOLDS'].iterrows()],
    'ess003_caveat': 'ROI uses fixed 3x/6x multipliers; ESS-003 verdict was NO EDGE.',
  },
  'caveats': [
    'NBA asks are proxies: 631,421 of 779,307 legs are translated_main_fair (ask == fair), 147,886 consensus_main. Not confirmed executable Kalshi asks.',
    'NFL/NHL asks are book_contract; NCAAB asks are book_game_contract. Not Kalshi asks.',
    'NCAAF covers only 2026-11-24..2026-12-26 (single season, secondary) and has no posted prices.',
    'MLB legs have no prices; calibration only.',
    'Multiple overlapping cells: t >= 3 is not corrected for multiple testing.',
  ],
  'files': {
    'report': os.path.join(RUNS, 'afl1_first_batch_report.md'),
    'summary': os.path.join(RUNS, 'afl1_first_batch_summary.json'),
    'batch_summary': os.path.join(B, 'summary.json'),
    'aggregates': [os.path.join(B, f) for f in ['afl1_all_metrics.csv','afl1_all_strategies.csv','afl1_strategy_tstats.csv','afl1_brier_tstats.csv']],
  },
}
json.dump(out, open(os.path.join(RUNS, 'afl1_first_batch_summary.json'), 'w'), indent=2, default=str)
print(json.dumps({k: out[k] for k in ['batch', 'cell_counts_by_sport', 'rules_clearing_t3_in_both_oos_seasons']}, indent=1))
print([x for x in out['strategy_cells'] if x is None])
