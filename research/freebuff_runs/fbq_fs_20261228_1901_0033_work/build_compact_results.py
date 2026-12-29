#!/usr/bin/env python3
"""Build the compact study results JSON for FBQ-FS-20261228-1901-0033 (lightweight)."""
import json
import os

import numpy as np
import pandas as pd

W = 'research/freebuff_runs/fbq_fs_20261228_1901_0033_work'
OUTP = 'research/freebuff_runs/FBQ-FS-20261228-1901-0033_near_miss_line_inversion.json'
assert not os.path.exists(OUTP), 'target exists; no-overwrite guard'

r = json.load(open(W + '/results.json'))
led = pd.read_csv(W + '/multiple_testing_ledger.csv')
ev_h = json.load(open(W + '/evals/eval_hgb.json'))['metrics']
ev_g = json.load(open(W + '/evals/eval_glm.json'))['metrics']
ev_eh = json.load(open(W + '/evals/eval_ext_hgb.json'))['metrics']
ev_eg = json.load(open(W + '/evals/eval_ext_glm.json'))['metrics']
bl_h = json.load(open(W + '/evals/blind_result_hgb.json'))
bl_g = json.load(open(W + '/evals/blind_result_glm.json'))
bl_eh = json.load(open(W + '/evals/blind_result_ext_hgb.json'))
bl_eg = json.load(open(W + '/evals/blind_result_ext_glm.json'))
cov = json.load(open(W + '/coverage_audit.json'))


def fair_skill(fname):
    df = pd.read_parquet(W + '/' + fname)
    y = df['outcome'].to_numpy(float)
    b_fair = float(np.mean((df['p_fair_side'].to_numpy(float) - y) ** 2))
    b_ask = float(np.mean((df['p_market'].to_numpy(float) - y) ** 2))
    out = {'brier_fair': b_fair, 'brier_ask': b_ask}
    for col in ['p_model', 'p_model_glm']:
        b = float(np.mean((df[col].to_numpy(float) - y) ** 2))
        out[col + '_skill_vs_ask'] = float(1.0 - b / b_ask)
        out[col + '_skill_vs_fair'] = float(1.0 - b / b_fair)
    return out


fair_primary = fair_skill('oos_canonical_prior_nm_inverse_rows.parquet')
fair_ext = fair_skill('oos_canonical_extended_inverse_rows.parquet')


def compact_m(m):
    keys = ['n', 'hit_rate', 'hit_rate_wilson95', 'brier', 'brier_model', 'brier_market',
            'brier_skill_vs_market', 'log_loss', 'log_loss_market', 'ece_10bin',
            'roi_pre_fee', 'roi_post_fee', 'roi_post_fee_boot95_row',
            'roi_post_fee_boot95_cluster', 'p_value_roi_post_fee_le0',
            'roi_one_contract_post_fee', 'fees_total_usd', 'capital_pre_fee_usd',
            'pnl_pre_fee_usd', 'pnl_post_fee_usd', 'date_min', 'date_max', 'n_clusters']
    return {k: m.get(k) for k in keys if k in m}


mrs = []
for m in r['model_records']:
    if m['target'] in ('side_hit_over', 'near_miss_any') and m['fold'] in ('F1', 'F2', 'F3', 'F3_all'):
        mrs.append({k: m.get(k) for k in
                    ['fold', 'target', 'model', 'n', 'brier', 'brier_base', 'dbrier',
                     'dbrier_p_two', 'brier_skill_vs_base', 'brier_skill_vs_ask',
                     'ece_10bin', 'auc', 'cal_intercept', 'cal_slope']})

st = led[led.family == 'strategy_rules'].copy()
st_rows = st[~st.insufficient_n].sort_values('roi_post_fee', ascending=False)


def rec_clean(row):
    return {k: (None if pd.isna(v) else (float(v) if isinstance(v, (int, float, np.integer, np.floating)) else str(v)))
            for k, v in row.items()}


strategy_top = [rec_clean(row) for row in st_rows.head(15).to_dict('records')]
r5 = [rec_clean(row) for row in st[st.variant_id.str.contains('R5_')].to_dict('records')]
r1_cells = [rec_clean(row) for row in st[st.variant_id.str.contains('R1_low|R1_high|R1_any')].to_dict('records')]


def clean(x):
    if isinstance(x, pd.DataFrame):
        return [clean(v) for v in x.to_dict('records')]
    if isinstance(x, pd.Series):
        return clean(x.to_dict())
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        xf = float(x)
        return None if (np.isnan(xf) or np.isinf(xf)) else xf
    if isinstance(x, np.bool_):
        return bool(x)
    if x is None or x is pd.NA:
        return None
    return x


sig = led[(led.test_type == 'hypothesis_test') & (led.q_bh_global <= 0.05)]
st_sig = led[(led.family == 'strategy_rules') & (led.q_bh_global <= 0.05)]

comp = {
    'study_id': 'FBQ-FS-20261228-1901-0033',
    'title': 'Near-miss line inversion (NBA player props): independent replication and extension with multi-game near-miss, injury, and pace/opponent-allowed signals',
    'verdict': 'NO EDGE',
    'edge': False,
    'deployable': False,
    'date': '2026-12-28',
    'holdout_max_used_for_fitting': '2026-12-26',
    'headline': {
        'near_miss_share_hist': r['near_miss_diagnostics']['splits']['hist_all']['near_miss_any_share'],
        'near_miss_share_f3_main': r['near_miss_diagnostics']['splits']['f3_main']['near_miss_any_share'],
        'inverse_conditional_roi_post_hist': r['near_miss_diagnostics']['splits']['hist_all']['inverse_conditional_near_miss']['roi_post_fee'],
        'inverse_conditional_roi_post_f3_main': r['near_miss_diagnostics']['splits']['f3_main']['inverse_conditional_near_miss']['roi_post_fee'],
        'canonical_oos_n': int(len(pd.read_parquet(W + '/oos_canonical_prior_nm_inverse_rows.parquet'))),
        'canonical_oos_roi_post_fee': ev_h['roi_post_fee'],
        'canonical_oos_roi_post_fee_ci95_cluster': ev_h['roi_post_fee_boot95_cluster'],
        'canonical_oos_hit_rate': ev_h['hit_rate'],
        'canonical_oos_brier_hgb': ev_h['brier'],
        'canonical_oos_brier_glm': ev_g['brier'],
        'canonical_oos_brier_market_ask': ev_h['brier_market'],
        'canonical_oos_brier_skill_vs_market_hgb': ev_h['brier_skill_vs_market'],
        'canonical_oos_brier_skill_vs_market_glm': ev_g['brier_skill_vs_market'],
        'canonical_oos_brier_skill_vs_fair_hgb': fair_primary['p_model_skill_vs_fair'],
        'canonical_oos_brier_skill_vs_fair_glm': fair_primary['p_model_glm_skill_vs_fair'],
        'extended_oos_n': ev_eh['n'],
        'extended_oos_roi_post_fee': ev_eh['roi_post_fee'],
        'extended_oos_roi_post_fee_ci95_cluster': ev_eh['roi_post_fee_boot95_cluster'],
        'extended_oos_hit_rate': ev_eh['hit_rate'],
        'extended_oos_brier_skill_vs_market_hgb': ev_eh['brier_skill_vs_market'],
        'extended_oos_brier_skill_vs_market_glm': ev_eg['brier_skill_vs_market'],
        'extended_oos_brier_skill_vs_fair_glm': fair_ext['p_model_glm_skill_vs_fair'],
        'blind_primary_hgb_result': bl_h['result'],
        'blind_primary_hgb_promotion_edge': bl_h['promotion_edge'],
        'blind_primary_glm_result': bl_g['result'],
        'blind_extended_hgb_result': bl_eh['result'],
        'blind_extended_glm_result': bl_eg['result'],
        'comment': 'Post-game-selected inverse-side hit rate on near-miss rows is 100% by construction and NOT tradable. '
                   'Pregame inverse rules have raw hit-rate tilts but the market ask premium and taker fees absorb them. '
                   'Primary canonical OOS n=19,578 post-fee ROI -8.46% (CI strictly below 0, p=1.0); extended union '
                   'n=34,949 ROI -8.11% (CI strictly below 0, p=1.0). GLM Brier skill vs real ask is small positive '
                   '(+0.37% primary / +0.25% extended) but only +0.06% / -0.03% vs no-vig fair; no economic edge.',
    },
    'data_coverage': {
        'hist': r['data_coverage']['hist'],
        'f3': r['data_coverage']['f3'],
        'prior_box_features': r['data_coverage']['prior_box_features'],
        'f3_coverage_audit': cov,
    },
    'near_miss_diagnostics': {
        'definition': 'half-point lines: near-miss = actual ends exactly 0.5 from line; over-loss near-miss actual=line-0.5 (inverse under wins), under-loss near-miss actual=line+0.5 (inverse over wins). Inverse conditional diagnostic is post-game-selected and mechanically hits 100%.',
        'splits': r['near_miss_diagnostics']['splits'],
        'by_market': r['near_miss_diagnostics']['by_market'],
        'top_lines_hist': r['near_miss_diagnostics']['by_line_top'][:10],
    },
    'prior_gap_rule_R1': {
        'definition': 'R1: prior played-game stat == today line - 0.5 -> bet UNDER today; == today line + 0.5 -> bet OVER today; any = either.',
        'R1_cells': r1_cells,
        'all_rule_cells': r['prior_gap_rules'],
        'differential_tests': r['prior_gap_tests'],
        'subgroup_tests': r['subgroup_tests'],
        'interpretation': 'Raw hit-rate differences vs control are significant (legs selected near the prior stat mode) but do not adjust for price. '
                          'Replication matches prior study: OOS_hist R1_any n=18,256 hit 51.16% fair 50.62% ask 54.09% ROI -8.91%; '
                          'F3_main R1_low n=715 hit 62.52% fair 59.35% ask 60.32% ROI +1.07% (p=0.37). New R2 last-2, R3 repeat, '
                          'R4 +/-1.5 and R1t tight cells are all negative on OOS_hist (max +1.44%, n=158, p=0.40); a few small '
                          'positive F3_main cells (R3_both_low +6.23% n=160 p=0.19; R1t_tight_low +2.87% n=630 p=0.23) are not '
                          'significant and have no OOS_hist support. R5 injury cells are tiny (F3_main n<30; F3_all any n=39).',
    },
    'model_oos': {
        'folds': 'F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test Dec-2026 F3 main (zero refit). F3_all = all rungs sensitivity.',
        'models': 'GLM logistic (standardized, L2) and HistGradientBoostingClassifier (150 iters) wrapped in CalibratedClassifierCV cv=3 sigmoid; baselines: market fair for side_hit, smoothed market x line empirical (alpha=20) for near_miss_any. Extended features add last-2-game gap, repeat near-miss, +/-1.5 gap, minutes trend, team pace, opponent allowed stat.',
        'records': mrs,
        'calibration_summary_csv': W + '/calibration_summary.csv',
        'interpretation': 'side_hit: no OOS Brier gain vs market fair (F1 GLM +0.00031 worse, HGB +0.00058 worse; F2 GLM -0.00008 p=0.68, HGB -0.00027 p=0.08; F3 GLM +0.00038 p=0.07, HGB +0.01366 worse with ECE 0.091 / slope 1.79 overfit). '
                          'near_miss_any: mixed tiny statistical signal only; GLM worse F1/F2 (+0.0049/+0.0055) but better F3_main (-0.00241 p=0.13) and F3_all (-0.0216 distribution shift); HGB F1 -0.00054, F2 -0.00030, F3 +0.00054. No direction predictability.',
    },
    'feature_candidates': {
        'rows': int((led.family == 'feature_candidates').sum()),
        'significant_global_bh': led[(led.family == 'feature_candidates') & (led.q_bh_global <= 0.05)][
            ['variant_id', 'split', 'dbrier', 'p_value', 'q_bh_global', 'note']],
        'note': '120 residual tests (20 features x 2 targets x 3 folds); injury_flag constant in training folds is skipped with p=1.0. '
                'Six global-BH hits: rest_days F1 worse (+0.001065), both_nm_high F1 tiny (+0.000070), last2_nm_low F3 tiny (-0.000175), '
                'both_nm_low F3 tiny (-0.000194), team_pace10 F3 tiny (+0.000006), plus other model tests counted separately. No economically meaningful feature.',
    },
    'strategies_oos': {
        'n_ledger_rows': int(len(st)),
        'n_with_n_ge_30': int((~st.insufficient_n).sum()),
        'n_insufficient': int(st.insufficient_n.sum()),
        'description': 'Rules R1 prior-game near-miss, R1t tight spread<=0.03, R2 last-2-game mean gap, R3 both last two games gap, R4 prior gap +/-1.5, R5 prior near-miss x injury flag (F3 only), across F1/F2/OOS_hist/F3_main/F3_all; plus model edge rules R2/R3. Price band 0.10-0.90, spread<=0.05, flat-$1 exact Kalshi taker fee, cluster bootstrap by game.',
        'top_cells_by_roi_post_fee': strategy_top,
        'R5_injury_cells': r5,
        'BH_significant_cells': int(len(st_sig)),
        'conclusion': 'No strategy cell survives multiple testing (all strategy BH q >= 0.25). Best cell is tiny R5 injury F3_all n=39 (+22.8%, p=0.053, q=0.31); '
                      'best nontrivial cells R3_both_low F3_main +6.23% n=160 p=0.19 and R1t_tight_low F3_main +2.87% n=630 p=0.23 have negative OOS_hist counterparts. '
                      'All OOS_hist simple-rule cells are negative (-14.7% to +1.4%). No EDGE.',
    },
    'canonical_oos_slice': {
        'definition': 'F1(2024-25)+F2(2025-26)+F3_main(Dec-2026), prior_nm_low/high inverse side at real ask, price band 0.10-0.90, spread<=0.05; taker fees only; n=19,578 rows / 972 games / 337 dates.',
        'frozen_evaluator_hgb': compact_m(ev_h),
        'frozen_evaluator_glm': compact_m(ev_g),
        'fair_vs_ask_brier': fair_primary,
        'raw_fair_rule_comparison': r['canonical_oos_slice'],
        'blind_recompute_hgb': {
            'result': bl_h['result'], 'reproduction_ok': bl_h['reproduction_ok'],
            'promotion_edge': bl_h['promotion_edge'], 'brier_skill_vs_market': bl_h['brier_skill_vs_market'],
            'split': bl_h['split'], 'edge_notes': bl_h.get('edge_notes', []),
            'n_claims_matched': sum(1 for c in bl_h['comparisons'] if c['status'] == 'MATCH'),
            'n_claims': len(bl_h['comparisons']),
        },
        'blind_recompute_glm': {
            'result': bl_g['result'], 'reproduction_ok': bl_g['reproduction_ok'],
            'promotion_edge': bl_g['promotion_edge'], 'brier_skill_vs_market': bl_g['brier_skill_vs_market'],
            'split': bl_g['split'],
            'note': 'Reproduction matches exactly (10/10 claims). Promotion edge flag is PASS only because GLM Brier is '
                    'slightly below the real ask Brier; vs no-vig fair skill is only +0.056% and post-fee ROI is -8.46% '
                    'with cluster CI strictly below 0 (p=1.0), so this is NOT an economic edge.',
            'n_claims_matched': sum(1 for c in bl_g['comparisons'] if c['status'] == 'MATCH'),
            'n_claims': len(bl_g['comparisons']),
        },
        'promotion_note': 'Frozen evaluator logged four discard rows in research/freebuff_runs/experiment_log.jsonl (primary HGB/GLM, extended HGB/GLM). Blind recompute reproduces all claims exactly; HGB returns REPRO_OK_NO_EDGE, GLM reproduces with positive Brier skill vs ask only. Verdict remains NO EDGE / not deployable.',
    },
    'canonical_extended_slice': {
        'definition': 'OOS F1+F2+F3_main union of R1/R2/R3/R4 inverse rules, one bet per leg, real ask, price band 0.10-0.90, spread<=0.05; n=34,949 rows / 972 games / 337 dates.',
        'frozen_evaluator_hgb': compact_m(ev_eh),
        'frozen_evaluator_glm': compact_m(ev_eg),
        'fair_vs_ask_brier': fair_ext,
        'raw_fair_rule_comparison': r['canonical_extended_slice'],
        'blind_recompute_hgb': {
            'result': bl_eh['result'], 'reproduction_ok': bl_eh['reproduction_ok'],
            'promotion_edge': bl_eh['promotion_edge'], 'brier_skill_vs_market': bl_eh['brier_skill_vs_market'],
            'split': bl_eh['split'], 'edge_notes': bl_eh.get('edge_notes', []),
            'n_claims_matched': sum(1 for c in bl_eh['comparisons'] if c['status'] == 'MATCH'),
            'n_claims': len(bl_eh['comparisons']),
        },
        'blind_recompute_glm': {
            'result': bl_eg['result'], 'reproduction_ok': bl_eg['reproduction_ok'],
            'promotion_edge': bl_eg['promotion_edge'], 'brier_skill_vs_market': bl_eg['brier_skill_vs_market'],
            'split': bl_eg['split'],
            'note': 'Reproduction matches exactly; GLM Brier skill vs ask +0.25% but vs no-vig fair -0.03% (negative) and ROI -8.11% post-fee CI strictly negative.',
            'n_claims_matched': sum(1 for c in bl_eg['comparisons'] if c['status'] == 'MATCH'),
            'n_claims': len(bl_eg['comparisons']),
        },
    },
    'multiple_testing': r['multiple_testing'],
    'leakage_checks': {
        'max_date_used': r['leakage_checks']['max_date_used'],
        'hist_max_date': r['leakage_checks']['hist_max_date'],
        'f3_max_date': r['leakage_checks']['f3_max_date'],
        'all_dates_le_holdout': r['leakage_checks']['all_dates_le_holdout'],
        'folds': r['leakage_checks']['folds'],
        'prior_box_strictly_prior': r['leakage_checks']['feature_causal_prior_box'],
        'team_features_strictly_prior': 'Team pace and opponent-allowed features use team games with ET date strictly before the leg date from box scores; no future games.',
        'hist_y_consistency': r['leakage_checks']['hist_y_consistency'],
        'f3_box_join': r['leakage_checks']['f3_box_join'],
        'f3_outcome_mismatch_excluded': r['leakage_checks']['f3_outcome_mismatch_excluded'],
        'f3_et_date_mismatch_vs_game_start_ts': r['leakage_checks']['f3_et_date_mismatch_vs_game_start_ts'],
        'train_test': 'chronological season walk-forward; F3 model trained on 2023-24..2025-26 only (max date 2026-04-12 <= 2026-12-26); F3 zero refit.',
        'blind_split_status': {'hgb': bl_h['split'], 'glm': bl_g['split'], 'ext_hgb': bl_eh['split'], 'ext_glm': bl_eg['split']},
        'synthetic_ask_check': 'No synthetic/translated_main_fair rows used: hist real-vig consensus_main (fair=yes_ask/(yes_ask+no_ask); fair_eq_ask_rate=0.0), F3 real Kalshi asks/mids; F3 coverage gate true (18 ET dates, 565,078 matched pregame leg rows).',
        'maker_simulator': 'Not applicable: no maker-priced ROI/EDGE claim; all ROI claims are taker at real ask; no EDGE winner.',
    },
    'guardrails': {
        'research_only': True, 'no_orders_or_bets': True, 'no_databases_opened': True,
        'no_live_model_edits': True, 'no_git_commit_or_push': True,
        'writes_only_in_research_freebuff_runs': True,
        'compute_offload': 'Agent37 Tier 2 batch job 1735a62059b040b283f562d09a55d99d (instance 4swtawbge9), 4 vCPU/8GB, 53.98s job, ~$0.00489; local Python only lightweight coverage audit, frozen evaluator, blind recompute, formatting.',
        'disk_hygiene': 'Raw canonical prediction parquets deleted after frozen_evaluator and blind_recompute; compact eval JSONs, blind claims/results, results.json, ledger CSV, calibration CSV, scripts, logs remain. Input snapshot copies kept in work/inputs; shared inputs untouched.',
        'no_overwrite_guard': 'Target report/results paths checked with git ls-files --error-unmatch: neither tracked; files absent before write. Prior study FBQ-FS-20261228-0809-0009 files untouched.',
        'artifacts': {
            'work_dir': W,
            'report_md': 'research/freebuff_runs/FBQ-FS-20261228-1901-0033_near_miss_line_inversion.md',
            'results_json': OUTP,
            'eval_hgb': W + '/evals/eval_hgb.json',
            'eval_glm': W + '/evals/eval_glm.json',
            'eval_ext_hgb': W + '/evals/eval_ext_hgb.json',
            'eval_ext_glm': W + '/evals/eval_ext_glm.json',
            'blind_result_hgb': W + '/evals/blind_result_hgb.json',
            'blind_result_glm': W + '/evals/blind_result_glm.json',
            'blind_result_ext_hgb': W + '/evals/blind_result_ext_hgb.json',
            'blind_result_ext_glm': W + '/evals/blind_result_ext_glm.json',
            'run_all_script': W + '/run_all.py',
            'coverage_audit': W + '/coverage_audit.json',
            'calibration': W + '/calibration_summary.csv',
            'ledger': W + '/multiple_testing_ledger.csv',
            'full_results': W + '/results.json',
        },
    },
    'limitations': [
        'Half-point NBA player-prop lines only; no whole-number/push lines or team markets.',
        'F3 panel is 17 ET dates 2026-12-03..2026-12-25 (main 5,239 rows; all rungs 13,681); 5 outcome-mismatch rows excluded (0.04%).',
        'Near-miss rate shifts lower in Dec-2026 F3 main (26.7% vs 36.9% historical), causing the historical market x line baseline to overpredict; model near-miss gains partly reflect this distribution shift.',
        'Injury status is only available in F3 (mostly Not listed; 246 Day-To-Day/Questionable), so injury-conditional rules are tiny and not fitted in historical folds.',
        'Team pace / opponent-allowed features cover 95-100% of legs (box coverage ends 2026-12-23; some F3 late games lack opponent mapping) and are noisy proxies.',
        'No lineup/odds-movement/closing-line features; no closing-line value; no live execution.',
        'Post-game inverse-side conditional ROI is mechanically 100% hit by construction and cannot be traded.',
        'All variants (327 ledger rows; 286 hypothesis tests) counted; multiple testing leaves no positive fee-adjusted strategy result.',
    ],
}

json.dump(clean(comp), open(OUTP, 'w'), indent=2)
print('wrote', OUTP, os.path.getsize(OUTP), 'bytes')
