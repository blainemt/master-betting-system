#!/usr/bin/env python3
"""Build the compact study results JSON from work outputs (no heavy compute)."""
import json
import os
import pandas as pd

W = 'research/freebuff_runs/fbq_fs_20261228_0809_0009_work'
OUTP = 'research/freebuff_runs/FBQ-FS-20261228-0809-0009_near_miss_line_inversion.json'
assert not os.path.exists(OUTP), 'target exists; no-overwrite guard'

r = json.load(open(W + '/results.json'))
led = pd.read_csv(W + '/multiple_testing_ledger.csv')
ev_h = json.load(open(W + '/evals/eval_hgb.json'))['metrics']
ev_g = json.load(open(W + '/evals/eval_glm.json'))['metrics']
bl = json.load(open(W + '/evals/blind_result.json'))
cov = json.load(open(W + '/coverage_audit.json'))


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

st = led[led.family == 'strategy_rules']
st_rows = st[~st.insufficient_n].sort_values('roi_post_fee', ascending=False)
strategy_top = [{k: (None if pd.isna(v) else (float(v) if isinstance(v, (int, float)) else str(v)))
                 for k, v in row.items()} for row in st_rows.head(12).to_dict('records')]


def clean(x):
    if isinstance(x, pd.DataFrame):
        return [clean(v) for v in x.to_dict('records')]
    if isinstance(x, pd.Series):
        return clean(x.to_dict())
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if hasattr(x, 'item'):
        try:
            return x.item()
        except Exception:
            pass
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    return x


sig = led[(led.test_type == 'hypothesis_test') & (led.q_bh_global <= 0.05)]

comp = {
    'study_id': 'FBQ-FS-20261228-0809-0009',
    'title': 'Near-miss line inversion (NBA player props): inverse-side hit rate, pregame predictability, and prior-game near-miss gap rule',
    'verdict': 'NO EDGE',
    'edge': False, 'deployable': False,
    'date': '2026-12-28', 'holdout_max_used_for_fitting': '2026-12-26',
    'headline': {
        'near_miss_share_hist': r['near_miss_diagnostics']['splits']['hist_all']['near_miss_any_share'],
        'near_miss_share_f3_main': r['near_miss_diagnostics']['splits']['f3_main']['near_miss_any_share'],
        'inverse_conditional_roi_post_hist': r['near_miss_diagnostics']['splits']['hist_all']['inverse_conditional_near_miss']['roi_post_fee'],
        'inverse_conditional_roi_post_f3_main': r['near_miss_diagnostics']['splits']['f3_main']['inverse_conditional_near_miss']['roi_post_fee'],
        'canonical_oos_n': 19578,
        'canonical_oos_roi_post_fee': ev_h['roi_post_fee'],
        'canonical_oos_roi_post_fee_ci95_cluster': ev_h['roi_post_fee_boot95_cluster'],
        'canonical_oos_hit_rate': ev_h['hit_rate'],
        'canonical_oos_brier_hgb': ev_h['brier'],
        'canonical_oos_brier_glm': ev_g['brier'],
        'canonical_oos_brier_market_ask': ev_h['brier_market'],
        'canonical_oos_brier_skill_vs_market_hgb': ev_h['brier_skill_vs_market'],
        'canonical_oos_brier_skill_vs_market_glm': ev_g['brier_skill_vs_market'],
        'blind_result': bl['result'],
        'blind_promotion_edge': bl['promotion_edge'],
        'comment': 'Post-game-selected inverse-side hit rate is mechanically 100% on near-miss rows and its positive conditional ROI is NOT tradable. Pregame prior-gap rule has only small hit-rate tilts vs fair (OOS_hist R1_any +0.54 pp; F3_main R1_any +2.25 pp) and no significant positive post-fee ROI; canonical pooled OOS n=19,578 ROI -8.46% post-fee, CI strictly below 0, p=1.0.',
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
        'definition': 'prior_nm_low: prior played-game stat == today line - 0.5 -> bet UNDER today; prior_nm_high: prior stat == today line + 0.5 -> bet OVER today; any = either.',
        'rules': r['prior_gap_rules'],
        'differential_tests': r['prior_gap_tests'],
        'interpretation': 'Raw hit-rate differentials vs control are significant (4 Holm-significant tests) but select lines near the prior stat mode and do not adjust for price. OOS_hist: hit-fair is +0.54 pp pooled (+2.09 low, -1.36 high), ask premium ~2-3.5 pp, all R1 cells negative post-fee. F3_main: hit-fair +2.25 pp pooled (+3.17 low, +1.17 high), ask premium ~1 pp, so post-fee low is +1.07% (n=715, p=0.36, CI spans 0) and any is -2.30%; not significant and only 17 dates/109 games. Not a tradable edge.',
    },
    'model_oos': {
        'folds': 'F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test Dec-2026 F3 main (zero refit). F3_all = all rungs sensitivity.',
        'models': 'GLM logistic (standardized, L2) and HistGradientBoostingClassifier (150 iters) wrapped in CalibratedClassifierCV cv=3 sigmoid; baselines: market fair for side_hit, smoothed market x line empirical (alpha=20) for near_miss_any.',
        'records': mrs,
        'calibration_summary_csv': W + '/calibration_summary.csv',
        'interpretation': 'side_hit: no OOS Brier gain vs market fair (F1 +0.00024 worse, F2 -0.00016/-0.00025 tiny, F3 GLM +0.0003 worse, HGB +0.018 worse with ECE 0.112 / slope 1.98 overfit). near_miss_any: HGB small gain F1 -0.00051 (skill 0.26%, p=0.004), ~0 F2, F3_main -0.00267 (skill 1.47%, p=0.0013), F3_all -0.010 (skill 5.8%); GLM F3_all -0.021 (skill 11.9%) but worse in F1/F2. Some statistical predictability of near-miss occurrence, not direction, and not economically actionable.',
    },
    'feature_candidates': {
        'rows': int((led.family == 'feature_candidates').sum()),
        'significant_global_bh': led[(led.family == 'feature_candidates') & (led.q_bh_global <= 0.05)][
            ['variant_id', 'split', 'dbrier', 'p_value', 'q_bh_global', 'note']],
        'note': '48 residual tests against offset baseline (8 features x 2 targets x 3 folds); only 3 global-BH hits: rest_days F1 (worse), r10_std F1 (tiny better), prior_nm_low F3 (tiny better). No robust economically meaningful feature.',
    },
    'strategies_oos': {
        'n_ledger_rows': int(len(st)),
        'n_with_n_ge_30': int((~st.insufficient_n).sum()),
        'n_insufficient': int(st.insufficient_n.sum()),
        'description': 'R2 model side edge (GLM/HGB, edge thresholds 0 and 0.03 after exact fee); R3 near-miss-high x model edge (top-decile train p_nm); R1 prior-gap low/high/any across 5 splits; price band 0.10-0.90, spread<=0.05, flat-$1 exact Kalshi taker fee; cluster bootstrap by game (B=1500 in run_all; frozen evaluator B=2000).',
        'top_cells_by_roi_post_fee': strategy_top,
        'conclusion': 'All fee-adjusted ROI cells are negative or tiny/insignificant: best cells R1_low F3_main +1.07% (n=715, p=0.36), R3_nmhigh_glm_edge0 F1 +1.06% (n=167, p=0.466) and OOS_hist -0.15% (n=169, p=0.513). All BH family q=1.0 for strategy rules. No EDGE.',
    },
    'canonical_oos_slice': {
        'definition': 'F1(2024-25)+F2(2025-26)+F3_main(Dec-2026), prior_nm_low/high inverse side at real ask, price band 0.10-0.90, spread<=0.05; taker fees only; n=19,578 rows / 972 games / 337 dates; splits F1 9,582, F2 8,674, F3_main 1,322; low 10,770, high 8,808.',
        'frozen_evaluator_hgb': compact_m(ev_h),
        'frozen_evaluator_glm': compact_m(ev_g),
        'raw_fair_rule_comparison': r['canonical_oos_slice'],
        'blind_recompute_hgb_primary': {
            'result': bl['result'], 'reproduction_ok': bl['reproduction_ok'],
            'promotion_edge': bl['promotion_edge'],
            'brier_skill_vs_market': bl['brier_skill_vs_market'],
            'split': bl['split'], 'notes': bl['notes'], 'edge_notes': bl['edge_notes'],
            'blocks': bl['blocks'],
            'n_claims_matched': sum(1 for c in bl['comparisons'] if c['status'] == 'MATCH'),
            'n_claims': len(bl['comparisons']),
            'recomputed': {k: bl['recomputed'].get(k) for k in
                           ['n', 'brier', 'brier_model', 'brier_market', 'brier_skill_vs_market',
                            'roi_pre_fee', 'roi_post_fee', 'fees_total_usd', 'pnl_post_fee_usd']},
        },
        'promotion_note': 'Frozen evaluator logged two discard rows (HGB and GLM variants) in research/freebuff_runs/experiment_log.jsonl. GLM Brier skill vs ask is +0.376% but vs fair only +0.068%, and fee-adjusted ROI is -8.46% (CI strictly <0); not promotable. Blind gate on primary HGB p_model: REPRO_OK_NO_EDGE.',
    },
    'multiple_testing': {
        'summary': r['multiple_testing'],
        'global_bh_significant_rows': int(len(sig)),
        'global_bh_breakdown': '17 global BH q<=0.05 = 5 prior_gap hit-rate differentials (4 Holm-significant) + 12 Brier residual/model rows (6 small improvements, 6 worsening); none demonstrates a positive fee-adjusted tradable edge. 26 near-miss diagnostic rows excluded from multiplicity but listed in ledger.',
        'ledger_csv': W + '/multiple_testing_ledger.csv',
    },
    'leakage_checks': {
        'prior_box_strictly_prior': r['data_coverage']['prior_box_features'],
        'hist_y_consistency': r['data_coverage']['hist']['y_consistency'],
        'f3_et_date_mismatch_vs_game_start_ts': r['data_coverage']['f3']['et_date_mismatch_vs_game_start_ts'],
        'f3_outcome_mismatch_excluded': r['data_coverage']['f3']['excluded_outcome_mismatch'],
        'f3_unmatched_box': r['data_coverage']['f3']['excluded_unmatched_box'],
        'f3_dnp': r['data_coverage']['f3']['excluded_dnp'],
        'f3_date_mismatch': r['data_coverage']['f3']['excluded_date_mismatch'],
        'train_test': 'chronological season walk-forward; F3 model trained on 2023-24..2025-26 only (max date 2026-04-12 <= 2026-12-26); F3 zero refit.',
        'blind_split_status': bl['split'],
        'synthetic_ask_check': 'No synthetic/translated_main_fair rows used: hist real-vig consensus_main (fair=yes_ask/(yes_ask+no_ask); fair_eq_ask_rate=0.0), F3 real Kalshi asks/mids; F3 coverage gate true (18 ET dates, 565,078 matched pregame leg rows).',
        'maker_simulator': 'Not applicable: no maker-priced ROI/EDGE claim; all ROI claims are taker at real ask; no EDGE winner.',
    },
    'guardrails': {
        'research_only': True, 'no_orders_or_bets': True, 'no_databases_opened': True,
        'no_live_model_edits': True, 'no_git_commit_or_push': True,
        'writes_only_in_research_freebuff_runs': True,
        'compute_offload': 'Agent37 Tier 2 batch job a2o2bc7jmu, 4 vCPU/8GB, 34.96s job, ~$0.00244; local Python only lightweight coverage audit, frozen evaluator, blind recompute, formatting.',
        'disk_hygiene': 'Raw canonical prediction parquet (work root + agent37_out copy) deleted after frozen_evaluator and blind_recompute; compact eval JSONs, blind claims/result, results.json, ledger CSV, calibration CSV, scripts, logs remain. Input snapshot copies kept in work/inputs; shared inputs untouched.',
        'no_overwrite_guard': 'Target report/results paths checked with git ls-files --error-unmatch: neither tracked; files absent before write.',
        'artifacts': {
            'work_dir': W,
            'report_md': 'research/freebuff_runs/FBQ-FS-20261228-0809-0009_near_miss_line_inversion.md',
            'results_json': OUTP,
            'eval_hgb': W + '/evals/eval_hgb.json',
            'eval_glm': W + '/evals/eval_glm.json',
            'blind_claims': W + '/evals/blind_claims.json',
            'blind_result': W + '/evals/blind_result.json',
            'run_all_script': W + '/run_all.py',
            'coverage_audit': W + '/coverage_audit.json',
            'calibration': W + '/calibration_summary.csv',
            'ledger': W + '/multiple_testing_ledger.csv',
            'full_results': W + '/results.json',
        },
    },
    'limitations': [
        'Half-point NBA player-prop lines only; no whole-number/push lines.',
        'F3 panel is 17 ET dates 2026-12-03..2026-12-25 (main 5,239 rows; all rungs 13,681); 5 outcome-mismatch rows excluded (0.04%).',
        'Near-miss rate shifts lower in Dec-2026 F3 main (26.7% vs 36.9% historical), causing the historical market x line baseline to overpredict; model near-miss gains partly reflect this distribution shift.',
        'No injury/news/lineup/odds-movement features beyond prior box score and line/market; no closing-line value; no live execution.',
        'Post-game inverse-side conditional ROI is mechanically 100% hit by construction and cannot be traded.',
        'All variants counted in ledger; multiple testing leaves no positive fee-adjusted strategy result.',
    ],
}

json.dump(clean(comp), open(OUTP, 'w'), indent=2)
print('wrote', OUTP, os.path.getsize(OUTP), 'bytes')
