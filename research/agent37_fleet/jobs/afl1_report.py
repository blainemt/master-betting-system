#!/usr/bin/env python3
"""Write AFL-1 report.md from aggregated shard outputs."""
import json, os
import pandas as pd

RUNS = '/workspace/master-betting/research/agent37_fleet/runs'
B = os.path.join(RUNS, 'afl1_first_batch')
meta = json.load(open('/workspace/master-betting/research/agent37_fleet/jobs/afl1_inputs/inputs_meta.json'))
summ = json.load(open(os.path.join(B, 'summary.json')))
jobs = summ['jobs']
M = pd.read_csv(os.path.join(B, 'afl1_all_metrics.csv'))
T = pd.read_csv(os.path.join(B, 'afl1_strategy_tstats.csv'))
BR = pd.read_csv(os.path.join(B, 'afl1_brier_tstats.csv'))
S = pd.read_csv(os.path.join(B, 'afl1_all_strategies.csv'))
keys = ['sport', 'test_season', 'predictor', 'rule']
ci = S[keys + ['roi_net_lo_pct', 'roi_net_hi_pct']].drop_duplicates(keys)
T = T.merge(ci, on=keys, how='left')
T['clears_t3'] = (T.t_cluster_pnl >= 3.0) & (T.roi_net_pct > 0)

def f(x, n=4):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return 'n/a'
    return f'{x:.{n}f}'

def md_table(df, cols, fmts=None):
    fmts = fmts or {}
    cols = [c for c in cols if c in df.columns]
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if c in fmts:
                cells.append(fmts[c](v))
            elif isinstance(v, float):
                cells.append(f(v))
            else:
                cells.append(str(v))
        out.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(out)

L = []
A = L.append
n_ok = sum(j['status'] == 'succeeded' for j in jobs)
n_del = sum(bool(j.get('deleted')) for j in jobs)
cost = sum(j.get('estimated_cost_usd') or 0 for j in jobs)

A('# AFL-1 — First parallel Agent37 Tier 2 batch: multi-sport walk-forward calibration / edge / right-tail, Kalshi combos, Dabble')
A('')
A('Research only. No bets placed, no live DB opened, no git push. Generated Dec 26, 2026 (PT).')
A('')
A('## 1. Batch telemetry')
A('')
A(f'- Batch ID: {summ["batch_id"]}')
A(f'- Jobs: {len(jobs)} submitted, {n_ok} succeeded, {len(jobs)-n_ok} failed; sandboxes deleted: {n_del}/{len(jobs)}; cleanup_errors: {json.dumps(summ["cleanup_errors"])}')
A('- Shape: 39 parallel sandboxes x 2 vCPU / 4 GB (156 GB requested of 200 GB Tier 2)')
A(f'- Wall clock: {summ["runtime_seconds"]:.1f} s ({summ["runtime_seconds"]/60:.2f} min), 8:28:32 PM -> 8:47:27 PM PT')
A(f'- Estimated batch cost (runner ledger): {cost:.6f} USD; dry-run worst case was 0.151299 USD')
A('- AFL-2 (bfcf968852f1) ran concurrently afterwards; the live account balance also reflects AFL-2 usage. AFL-2 sandboxes were not touched.')
A('')
A('## 2. Datasets (safe research exports only; core 6 sports only)')
A('')
A('| Extract (jobs/afl1_inputs/) | Source | Rows | Coverage |')
A('|---|---|---:|---|')
fl = meta['fs_legs']
A(f"| fs_legs.parquet | research/freebuff_runs/fs_parlay_legs.parquet | {fl['rows']:,} | " + ', '.join(f'{k} {v:,}' for k, v in fl['by_sport_season'].items()) + ' |')
sc = meta['fs_scored']
A(f"| fs_scored.parquet | research/freebuff_runs/fs_parlay_scored_nfl/nhl/ncaab.parquet (Dec 16 walk-forward model benchmark) | {sc['rows']:,} | " + ', '.join(f'{k} {v:,}' for k, v in sc['by_sport_season'].items()) + ' |')
fw = meta['fs_forward']
A(f"| fs_forward.parquet | research/freebuff_runs/fs_parlay_forward_legs.parquet | {fw['rows']:,} | " + ', '.join(f'{k} {v:,}' for k, v in fw['by_sport_season'].items()) + ' (secondary) |')
mb = meta['mlb_wf_legs']
A(f"| mlb_wf_legs.parquet | research/claude_architect/reports/CLA-086_scripts/mlb_wf_legs.jsonl | {mb['rows']:,} | " + ', '.join(f'{k} {v:,}' for k, v in mb['by_season'].items()) + ' |')
nc = meta['ncaaf_oof']
A(f"| ncaaf_oof.parquet | research/claude_architect/reports/CLA-083_scripts/ncaaf_oof.jsonl | {nc['rows']:,} | {nc['date_min']}..{nc['date_max']} (single season, secondary) |")
kc = meta['kalshi_combos']
A(f"| kalshi_combo_tickets/legs.parquet | data/real_kalshi_combos.jsonl (leg_grades rows, latest correction per ticker) | {kc['tickets_kept_core6']} tickets / {kc['legs_kept']:,} legs | legs by sport: " + ', '.join(f'{k} {v:,}' for k, v in kc['legs_by_sport'].items()) + f"; dropped {kc['unique_combo_tickets']-kc['tickets_kept_core6']} ticket containing cwbb (non-core) legs |")
km = meta['kalshi_mult_rows']
A(f"| kalshi_mult_rows.parquet | data/real_kalshi_combos.jsonl (placement rows with posted/filled multipliers) | {km['rows']} rows / {km['unique_keys']} keys | 1 ticket with a cwbb leg excluded |")
dg = meta['dabble_graded_legs']
A(f"| dabble_graded_legs.parquet | research/claude_architect/reports/CLA-089_scripts/dabble_nba/nhl_states.jsonl | {dg['rows']} | {dg['date_min']}..{dg['date_max']} (secondary) |")
de = meta['dabble_ess003']
A(f"| dabble_ess003_slips.parquet | research/freebuff_runs/ess003_dabble_slips.csv | {de['rows']:,} | {de['date_min']}..{de['date_max']}; " + ', '.join(f'{k} {v:,}' for k, v in de['by_sport'].items()) + ' |')
A('')
A('Protected files (master.db, pm.db, snapshots.db, WAL/SHM, :8787, production models) were not opened. No non-core sport rows were used (1 Kalshi combo ticket with women\'s college basketball legs and 1 multiplier row with a cwbb leg were excluded).')
A('')
A('## 3. Design')
A('')
A('- Walk-forward folds (expanding, earlier seasons only), verified zero gid overlap in every fold:')
A('')
FA = pd.concat([pd.read_csv(os.path.join(B, d, 'output/folds.csv')) for d in ['000', '008', '017', '026']])
A(md_table(FA, ['sport', 'test_season', 'train_seasons', 'n_train', 'n_test', 'n_train_games', 'n_test_games', 'gid_overlap']))
A('')
A('- Predictors per sport: market fair (no-vig), raw ask, Platt(fair), Platt(ask), isotonic(fair); logistic and HistGradientBoosting (hgb_s/m/l/reg) using market logit(fair)+logit(ask) plus sport features; plus _nomkt variants without market inputs. NFL/NHL/NCAAB also re-evaluated the Dec 16 scored benchmark models.')
A('- Economics: buy at ask, Kalshi-style fee 0.07*ask*(1-ask) per contract; ROI net = sum(hit - ask - fee)/sum(ask + fee). Rules: probability floors 0.70-0.90 (also split YES/NO), and model edge EV = p - ask - fee > 0.02/0.04/0.06.')
A('- Uncertainty: game-clustered bootstrap 95% CIs (1,000 draws) and game-clustered t-stats (CR0). Candidate bar used here: net ROI > 0 with clustered t >= 3.0 and n >= 100.')
A('- Price caveat: NBA ask is a proxy for 631,421 of 779,307 legs (translated_main_fair, ask == fair) and consensus for 147,886; NFL/NHL/NCAAB asks are sportsbook contract prices, not Kalshi asks. Positive proxy-price ROI is not proof of executable Kalshi edge.')
A('')
A('## 4. Calibration: OOS Brier vs market fair (negative diff = better than market)')
A('')
BR2 = BR[BR.predictor != 'fair'].copy()
A(md_table(BR2, ['sport', 'test_season', 'predictor', 'n', 'n_games', 'brier', 'brier_fair', 'brier_diff_vs_fair', 't_cluster_brier_diff'],
           {'n': lambda v: f'{int(v):,}', 'n_games': lambda v: f'{int(v):,}', 'brier': lambda v: f(v, 5), 'brier_fair': lambda v: f(v, 5),
            'brier_diff_vs_fair': lambda v: f(v, 5), 't_cluster_brier_diff': lambda v: f(v, 2)}))
A('')
scm = M[(M.family == 'scored')]
A('Dec 16 scored benchmark models (Brier diff vs fair, game-clustered bootstrap 95% CI):')
A('')
A(md_table(scm, ['sport', 'test_season', 'predictor', 'n', 'brier', 'logloss', 'ece10', 'brier_diff_vs_ref', 'brier_diff_lo', 'brier_diff_hi'],
           {'n': lambda v: f'{int(v):,}'}))
A('')
A('## 5. Strategy rules: net ROI with game-clustered t')
A('')
c = T[T.n >= 100]
cnt = c.groupby('sport').agg(cells=('rule', 'size'), pos=('roi_net_pct', lambda s: int((s > 0).sum())), t3=('clears_t3', 'sum')).reset_index()
A('Cells = predictor x rule x test season with n >= 100. pos = net ROI > 0; t3 = net ROI > 0 and clustered t >= 3.0.')
A('')
A(md_table(cnt, ['sport', 'cells', 'pos', 't3']))
A('')
cols = ['sport', 'test_season', 'predictor', 'rule', 'n', 'n_games', 'hit', 'mean_p', 'mean_ask', 'roi_net_pct', 'roi_net_lo_pct', 'roi_net_hi_pct', 't_cluster_pnl', 'clears_t3']
fmt = {'n': lambda v: f'{int(v):,}', 'n_games': lambda v: f'{int(v):,}', 'roi_net_pct': lambda v: f(v, 2), 'roi_net_lo_pct': lambda v: f(v, 2), 'roi_net_hi_pct': lambda v: f(v, 2), 't_cluster_pnl': lambda v: f(v, 2)}
A('### 5a. Edge rules (EV > 0.04 after fee), all model predictors')
A('')
A(md_table(c[(c.rule == 'edge_ev_gt_0.04')].sort_values(['sport', 'predictor', 'test_season']), cols, fmt))
A('')
A('### 5b. Market-fair baseline: floor rules and all legs')
A('')
A(md_table(c[(c.predictor == 'fair') & ~c.rule.str.startswith('edge')].sort_values(['sport', 'test_season', 'rule']), cols, fmt))
A('')
A('### 5c. All cells clearing t >= 3.0 with positive net ROI (n >= 100)')
A('')
A(md_table(c[c.clears_t3].sort_values(['sport', 'predictor', 'test_season', 'rule']), cols, fmt))
A('')
mlb = pd.read_csv(os.path.join(B, '035/output/metrics.csv'))
mlbs = pd.read_csv(os.path.join(B, '035/output/strategies.csv'))
A('## 6. MLB (CLA-086 walk-forward legs, 2022-2025; no prices, calibration only)')
A('')
A(md_table(mlb, ['test_season', 'train_seasons', 'gid_overlap', 'predictor', 'n', 'n_test_games', 'hit', 'mean_p', 'brier', 'logloss', 'ece10', 'brier_diff_vs_ref', 'brier_diff_lo', 'brier_diff_hi'],
           {'n': lambda v: f'{int(v):,}'}))
A('')
A(md_table(mlbs[mlbs.rule.isin(['floor_0.90', 'floor_0.95']) & mlbs.predictor.isin(['p0', 'p1'])], ['test_season', 'predictor', 'rule', 'n', 'n_games', 'hit', 'hit_lo', 'hit_hi', 'mean_p'], {'n': lambda v: f'{int(v):,}'}))
A('')
ncm = pd.read_csv(os.path.join(B, '036/output/metrics.csv'))
ncs = pd.read_csv(os.path.join(B, '036/output/strategies.csv'))
A('## 7. NCAAF (CLA-083 OOF right-tail legs, 2026-11-24..2026-12-26 only — single season, secondary; no posted prop prices)')
A('')
A(md_table(ncm, ['predictor', 'slice', 'n', 'n_clusters', 'hit', 'mean_p', 'brier', 'logloss', 'ece10', 'brier_diff_vs_ref', 'brier_diff_lo', 'brier_diff_hi'], {'n': lambda v: f'{int(v):,}'}))
A('')
A(md_table(ncs, ['predictor', 'rule', 'n', 'hit', 'hit_lo', 'hit_hi', 'mean_p'], {'n': lambda v: f'{int(v):,}'}))
A('')
FW = []
for d in ['000', '017', '026']:
    x = pd.read_csv(os.path.join(B, d, 'output/forward_secondary.csv'))
    if 'kind' in x:
        x = x[x.kind.isna()]
    FW.append(x)
FW = pd.concat(FW)
A('## 8. Secondary sanity check: 2026-27 forward legs (Nov-Dec 2026), calibrators trained on all historical seasons')
A('')
A(md_table(FW, ['sport', 'predictor', 'n_forward_rows_total', 'n_forward_rows_priced', 'n', 'hit', 'mean_p', 'brier', 'logloss', 'ece10', 'brier_diff_vs_ref', 'brier_diff_lo', 'brier_diff_hi'], {'n': lambda v: f'{int(v):,}'}))
A('')
K = os.path.join(B, '037/output')
kl = pd.read_csv(os.path.join(K, 'kalshi_leg_calibration.csv'))
kb = pd.read_csv(os.path.join(K, 'kalshi_leg_bands.csv'))
kt = pd.read_csv(os.path.join(K, 'kalshi_ticket_summary.csv'))
kh = pd.read_csv(os.path.join(K, 'kalshi_fill_haircut.csv'))
A('## 9. Kalshi combos: leg calibration, ticket joint vs independence, RFQ fill haircut')
A('')
A('Leg-level calibration (settled hit/miss legs inside graded combo tickets):')
A('')
A(md_table(kl, ['predictor', 'slice', 'n', 'n_clusters', 'hit', 'mean_p', 'brier', 'logloss', 'ece10', 'calib_slope'], {'n': lambda v: f'{int(v):,}'}))
A('')
A(md_table(kb, ['predictor', 'bin_lo', 'bin_hi', 'n', 'mean_p', 'hit', 'hit_lo', 'hit_hi'], {'n': lambda v: f'{int(v):,}'}))
A('')
A('Ticket-level: realized win rate vs mean independence product of leg side_ask / model_p:')
A('')
A(md_table(kt, ['slice', 'n_tickets', 'wins', 'win_rate', 'n_with_side_ask', 'mean_indep_prod_side_ask', 'realized_over_indep_side_ask', 'n_with_model_p', 'mean_indep_prod_model_p', 'realized_over_indep_model_p', 'mean_legs']))
A('')
A('RFQ fill haircut = filled multiplier / posted multiplier (deduped placement rows with both values):')
A('')
A(md_table(kh, ['slice', 'n', 'median_fill_ratio', 'mean_fill_ratio', 'p25_fill_ratio', 'p75_fill_ratio', 'share_below_0.60', 'median_posted', 'median_filled', 'median_legs', 'slope', 'corr']))
A('')
D = os.path.join(B, '038/output')
dg = pd.read_csv(os.path.join(D, 'dabble_graded_calibration.csv'))
de = pd.read_csv(os.path.join(D, 'dabble_ess003_summary.csv'))
A('## 10. Dabble')
A('')
A('Graded Dabble 16-leg slip legs (CLA-089 states; NBA+NHL, Oct 21-Dec 25 2026; pm = market probability). Secondary window, not multi-season. No fresh Dabble 16-leg v2.1 combinatorial resimulation was run in this batch.')
A('')
A(md_table(dg, ['predictor', 'slice', 'n', 'n_clusters', 'hit', 'mean_p', 'brier', 'logloss', 'ece10', 'calib_slope', 'hit_lo', 'hit_hi']))
A('')
A('ESS-003 2-3 leg Dabble slip simulations (NBA + NHL). Caveat: payouts use Dabble fixed 3x (2-leg) / 6x (3-leg) table; ESS-003 own verdict was NO EDGE because adjusted multipliers for heavy favourites / same-player slips are unobserved. ROI below is therefore not executable evidence.')
A('')
A(md_table(de, ['sport', 'variant', 'fold', 'n_slips', 'n_games', 'date_min', 'date_max', 'slip_hit', 'mean_p_model_hit', 'mean_p_market_prod', 'roi_pct', 'roi_lo_pct', 'roi_hi_pct'], {'n_slips': lambda v: f'{int(v):,}'}))
A('')
A('## 11. Files')
A('')
A('- Shard outputs: research/agent37_fleet/runs/afl1_first_batch/000..038/output/, batch summary.json')
A('- Aggregates: afl1_first_batch/afl1_all_metrics.csv, afl1_all_strategies.csv, afl1_strategy_tstats.csv, afl1_brier_tstats.csv')
A('- Worker: research/agent37_fleet/jobs/afl1_worker.py; manifest jobs/afl1_manifest.json; input builder jobs/afl1_build_inputs.py; aggregator jobs/afl1_aggregate.py')
open(os.path.join(RUNS, 'afl1_first_batch_report.md'), 'w').write('\n'.join(L) + '\n')
print('report lines', len(L))
