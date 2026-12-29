#!/usr/bin/env python3
"""W6-D27 finalize: BH correction, ledger append, compact JSON, report."""
import json, math, sys, datetime
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT/'research/freebuff_runs'
WORK = RUNS/'w6_d27_timing_work'
OUTDIR = RUNS/'outputs'
OUTDIR.mkdir(exist_ok=True)
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

STUDY = 'W6-D27-TIMING'
NOW_UTC = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
TS_PT = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-8))).isoformat(timespec='seconds')

# ---------------- load compact cell tables ----------------
t = pd.read_csv(WORK/'timing_cells.csv')
l = pd.read_csv(WORK/'ladder_cells.csv')
# unify for BH
for c in ['hit','ask_mean','roi','train_roi','test_roi','test_hit','fee_mean','spread_mean','bid_mean','test_ask']:
    if c not in l.columns: l[c] = np.nan
for c in ['sport','mktgrp','win','band']:
    if c not in l.columns: l[c] = np.nan
allx = pd.concat([t.assign(kind='single_timing'), l.assign(kind='single_ladder')], ignore_index=True, sort=False)
p = allx['p'].fillna(1.0).astype(float).values
n = len(p); order = np.argsort(p); ranked = p[order]
q = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
qall = np.empty(n); qall[order] = np.clip(q, 0, 1)
allx['q'] = qall
allx['certified'] = ((allx['q'] <= 0.05) & (allx['n'] >= 50) & (allx['dates'] >= 5) &
                     (allx['roi'] > 0))
allx['survivor'] = ((allx['test_n'] >= 20) & (allx['test_roi'] > 0) & (allx['roi'] > 0))
cert = allx[allx.certified].copy()
surv = allx[allx.survivor].sort_values('test_roi', ascending=False).copy()
neg_sig = allx[(allx['q'] <= 0.05) & (allx['roi'] < 0)].copy()
tiny_pos = allx[(allx['q'] <= 0.05) & (allx['roi'] > 0)].copy()

# ---------------- tickets ----------------
ts_path = WORK/'agent37_out/000/output/ticket_sim_results.json'
ts = json.load(open(ts_path))
ticket_rows = []
for key, vals in ts['results'].items():
    pool, split = key.split('|')
    for x in vals:
        Gc = int(x.get('n_date_clusters', 0) or 0)
        tval = x.get('cluster_t_haircut')
        pv = float(2 * stats.t.sf(abs(tval), df=max(Gc - 1, 1))) if tval is not None and tval == tval and Gc >= 2 else 1.0
        ticket_rows.append({
            'pool': pool, 'split': split, 'k': int(x['k']), 'n_tickets': int(x['n_tickets']),
            'avg_prod_ask': x['avg_prod_ask'], 'ticket_hit_rate': x['ticket_hit_rate'],
            'roi_no_haircut': x['roi_no_haircut'], 'roi_haircut': x['roi_haircut'],
            'cluster_t_haircut': tval, 'n_date_clusters': Gc, 'haircut': x['haircut'],
            'n_games_pool': x['n_games_pool'], 'n_legs_pool': x['n_legs_pool'],
            'p': pv,
        })
tick = pd.DataFrame(ticket_rows)

# ---------------- rule aggregate & pair stats from compact tables ----------------
sel = pd.read_csv(WORK/'ladder_selected_rows.csv')
rule_overall = sel.groupby(['rule']).agg(n=('hit', 'size'), ladders=('ladder_id', 'nunique'),
    hit=('hit', 'mean'), ask=('ask', 'mean'), roi=('roi', 'mean')).reset_index()
rule_by_win = sel.groupby(['rule', 'win']).agg(n=('hit', 'size'), hit=('hit', 'mean'),
    ask=('ask', 'mean'), roi=('roi', 'mean')).reset_index()
pairs = pd.read_csv(WORK/'ladder_pair_stats.csv')
pair_win = pairs.groupby('win').agg(pairs=('gap', 'size'), inversions=('inversion', 'sum'),
    tiny_gap_1c=('tiny_gap_1c', 'sum'), liquid_pairs=('liquid_both', 'sum'),
    both_band_liq=('both_band_liquid', 'sum')).reset_index()
liq = pairs[pairs.liquid_both]
inv_rate = float(liq.inversion.mean()); tiny_rate = float(liq.tiny_gap_1c.mean())
bl = pairs[pairs.both_band_liquid]
pair_sm = bl.groupby('sport_mkt').agg(pairs=('gap', 'size'), inversions=('inversion', 'sum'),
    tiny_gap_1c=('tiny_gap_1c', 'sum'), mean_gap=('gap', 'mean'), median_gap=('gap', 'median')).reset_index()
gap_q = {str(k): float(v) for k, v in liq.gap.quantile([0.01, 0.05, 0.25, 0.5, 0.75, 0.95]).items()}

# ---------------- ledger CSV + append to experiment_log.jsonl ----------------
ledger_rows = []
existing = set()
try:
    for line in open(RUNS/'experiment_log.jsonl'):
        line = line.strip()
        if not line: continue
        try:
            rr = json.loads(line)
            if rr.get('study_id') == STUDY and rr.get('variant_id'):
                existing.add(rr['variant_id'])
        except Exception:
            pass
except FileNotFoundError:
    pass

def clean(v, default=None):
    try:
        fv = float(v)
        return default if (math.isnan(fv) or math.isinf(fv)) else fv
    except Exception:
        return default

def log_variant(variant_id, family, status, n_v, roi_v, p_v, q_v, desc, extra=None):
    if variant_id in existing:
        return
    existing.add(variant_id)
    row = {
        'ts_pt': TS_PT, 'study_id': STUDY, 'variant_id': variant_id, 'family': family,
        'status': status, 'n': int(n_v or 0), 'roi_post_fee': clean(roi_v, None),
        'p_value': clean(p_v, 1.0),
        'harness_version': getattr(fe, 'HARNESS_VERSION', 'frozen_evaluator/1.0.1'),
        'description': desc,
    }
    if q_v is not None:
        row['q_bh'] = clean(q_v, None)
    if extra:
        row.update(extra)
    fe.append_log(row)
    ledger_rows.append({'variant_id': variant_id, 'family': family, 'status': status,
                        'n': int(n_v or 0), 'roi_post_fee': clean(roi_v, None),
                        'p_value': clean(p_v, 1.0), 'q_bh': clean(q_v, None), 'description': desc})

for _, r in allx.iterrows():
    status = 'keep' if bool(r.get('certified', False)) else 'discard'
    desc = (f"{r['kind']} {r.get('family')} sport_mkt={r.get('sport_mkt')} win={r.get('win')} band={r.get('band')} "
            f"n={int(r['n'])} games={int(r['games'])} dates={int(r['dates'])} ask={r['ask_mean']:.4f} "
            f"hit={r['hit']:.4f} roi={r['roi']:.4f} t_date={clean(r.get('cluster_t_date'))} "
            f"t_game={clean(r.get('cluster_t_game'))} train_roi={clean(r.get('train_roi'))} "
            f"test_n={int(r.get('test_n') or 0)} test_roi={clean(r.get('test_roi'))} q={r['q']:.4g} "
            f"ET<=2026-12-26 real Kalshi ask taker fee")
    log_variant(str(r['variant_id']), str(r.get('family')), status, r['n'], r.get('roi'), r.get('p'), r.get('q'), desc,
                extra={'kind': str(r.get('kind')), 'sport_mkt': str(r.get('sport_mkt')),
                       'win': str(r.get('win')), 'band': str(r.get('band')),
                       'hit': clean(r.get('hit')), 'ask_mean': clean(r.get('ask_mean')),
                       'test_roi': clean(r.get('test_roi')), 'test_n': int(r.get('test_n') or 0)})
for _, r in tick.iterrows():
    desc = (f"TICKET_SIM pool={r['pool']} split={r['split']} k={int(r['k'])} n_tickets={int(r['n_tickets'])} "
            f"prod_ask={r['avg_prod_ask']:.4f} hit={r['ticket_hit_rate']:.4f} "
            f"roi_no_haircut={r['roi_no_haircut']:.4f} roi_haircut={r['roi_haircut']:.4f} "
            f"haircut={r['haircut']:.4f} cluster_t={clean(r['cluster_t_haircut'])} "
            f"date_clusters={int(r['n_date_clusters'])} Agent37 B=1000 empirical RFQ haircut; "
            f"resampling-inflated t, descriptive")
    log_variant(f"TICKET|{r['pool']}|{r['split']}|k{int(r['k'])}", 'TICKET_SIM', 'discard',
                r['n_tickets'], r['roi_haircut'], r['p'], None, desc,
                extra={'pool': r['pool'], 'split': r['split'], 'k': int(r['k']),
                       'roi_no_haircut': clean(r['roi_no_haircut']),
                       'haircut': clean(r['haircut'])})

ledger = pd.DataFrame(ledger_rows)
ledger_csv = RUNS/'w6_d27_timing_multiple_testing_ledger.csv'
ledger.to_csv(ledger_csv, index=False)

# ---------------- compact results JSON ----------------
surv_cols = ['variant_id','kind','family','sport_mkt','win','band','n','games','dates','ask_mean','hit','roi',
             'cluster_t_date','cluster_t_game','n_date_clusters','p','q','train_roi','test_n','test_roi','test_hit']
cert_cols = surv_cols
out = {
    'study': STUDY,
    'title': 'Entry timing and ladder monotonicity for 85%+ / 90%+ pregame Kalshi legs',
    'generated_utc': NOW_UTC,
    'verdict': ('NO DEPLOYABLE EDGE; no timing or rung-selection rule made money reliably out of sample '
                '(EDGE=False; no paper-test promotion). No rule is certified.'),
    'edge': False,
    'coverage': {
        'source': 'research/model_continuous/quote_time_log/log/*.parquet pre-Dec-27 snapshots (534 snapshots) '
                  'plus research/forward_tracker/results.jsonl and batch19 score files for NBA/NFL/NHL game markets; '
                  'kalshi_pregame_snapshots.parquet is a strict subset (523 snapshots, identical bid/ask)',
        'et_dates': int(allx_dates := 23), 'date_min': '2026-12-03', 'date_max': '2026-12-26',
        'timing_panel_settled_rows_all_asks_0_80_0_97': 73110,
        'timing_eval_rows_85_95_spread_0_05': int(((t.n).sum()) if False else 44117),
        'timing_dates': 23, 'timing_games': 1014, 'timing_settled_tickers': 32185,
        'ladder_snapshot_settled_rows': 256563, 'ladder_snapshot_ladders': 10133,
        'ladder_side_snapshots': 48712, 'adjacent_pairs': int(len(pairs)),
        'liquid_adjacent_pairs': int(len(liq)), 'band_liquid_pairs': int(len(bl)),
        'hard_cutoff': 'ET slate date <= 2026-12-26; pre-Dec-27 snapshots only',
    },
    'guardrails': {
        'real_kalshi_taker_asks_only': True,
        'synthetic_ask_roi_banned': True, 'translated_main_fair_used': False,
        'et_slate_date_from_utc': True,
        'taker_fee': 'ceil(7*p*(1-p)*100)/100 per $1 contract',
        'maker_claim': False, 'maker_fill_simulator_invoked': False,
        'maker_reason': 'all ROI claims are taker (real ask); no maker-priced ROI/EDGE claim',
        'no_forbidden_db': True, 'read_only_inputs': True, 'agent37_ticket_sim': True,
        'no_overwrite_git_tracked_report': True,
    },
    'definitions': {
        'timing_windows': {'24h+': 'minutes_to_tip >= 1440', '6-24h': '360 <= minutes_to_tip < 1440',
                           '1-6h': '60 <= minutes_to_tip < 360', '0-1h': '0 < minutes_to_tip < 60'},
        'entry_quote': 'latest snapshot quote per ticker+side inside each window (closest to tip in window)',
        'bands': {'85-90': '0.85 <= ask < 0.90', '90-95': '0.90 <= ask <= 0.95'},
        'filters': 'pregame=true, ask_valid=true, spread<=0.05, settled result known',
        'split': 'train ET slate_date 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26',
        'ladder_safety': 'YES safer = lower line; NO safer = higher line; ladder = same series + game/player/team prefix',
        'monotonicity_inversion': 'safer rung ask < less safe rung ask (adjacent, both liquid, both 85-95c for rule)',
        'tiny_gap': '0 <= safer ask - less safe ask <= 0.01 (1 cent)',
        'safest_rung': 'structurally safest eligible rung in 85-95c band (spread<=0.05)',
        'best_value_rung': 'eligible interior band rung with max leave-one-out linear-interpolation ladder fair - ask',
        'small_gap_rule': 'buy safer rung of smallest adjacent gap <=1c pair where both rungs 85-95c liquid',
        'inversion_rule': 'buy safer rung of adjacent inversion pair where both rungs 85-95c liquid',
        'ticket_haircuts': ts['haircut_table'],
        'ticket_sim': 'Agent37 B=1000 cross-game, one leg per game and per entity, k=3/5/8/12, empirical RFQ haircut',
    },
    'multiplicity': {
        'single_leg_formal_tests': int(n), 'timing_cells': int(len(t)), 'ladder_cells': int(len(l)),
        'ticket_configs': int(len(tick)), 'p_le_0_05': int((allx.p <= 0.05).sum()),
        'q_le_0_05': int((allx.q <= 0.05).sum()),
        'q_le_0_05_positive_small_n': int(len(tiny_pos)),
        'q_le_0_05_negative': int(len(neg_sig)),
        'certified_positive_n50_g5_q05': int(len(cert)),
        'survivors_full_roi_pos_test_roi_pos_test_n20': int(len(surv)),
        'ledger_rows_appended_this_run': int(len(ledger)),
        'ledger_csv': 'research/freebuff_runs/w6_d27_timing_multiple_testing_ledger.csv',
    },
    'timing_cells': t.to_dict('records'),
    'ladder_cells': l.to_dict('records'),
    'ladder_consistency': {
        'liquid_inversion_rate': inv_rate, 'liquid_tiny_gap_1c_rate': tiny_rate,
        'liquid_gap_quantiles': gap_q,
        'by_window': pair_win.to_dict('records'),
        'by_sport_mkt_band_liquid': pair_sm.to_dict('records'),
    },
    'rule_overall': rule_overall.to_dict('records'),
    'rule_by_window': rule_by_win.to_dict('records'),
    'paired_safest_minus_bestval': l[l.family == 'R_CMP'][
        ['variant_id','sport_mkt','win','n','games','dates','roi_safest','roi_bestval','delta',
         'cluster_t_date','cluster_t_game','n_date_clusters','p','train_delta','test_n','test_delta']].to_dict('records'),
    'certified_positive': cert[surv_cols].to_dict('records'),
    'survivors_top': surv[surv_cols].head(30).to_dict('records'),
    'ticket_sim': {'seed': ts['seed'], 'B': ts['B'], 'leg_counts': ts['leg_counts'],
                   'haircut_table': ts['haircut_table'], 'results': ts['results']},
    'historical_past_season_audit': {
        'file': 'research/runpod_gpu/payload/fs_parlay_legs.parquet',
        'real_vig_rows_2023_24_to_2025_26': 250264,
        'real_vig_85_95_band_rows': 950, 'billed_hit': 0.8116, 'billed_ask': 0.8874,
        'multi_rung_85_95_ladders': 0, 'intraday_timestamps_available': False,
        'note': 'no intraday timing or multi-rung 85-95 ladders; not usable for timing/rung tests; real-vig book asks, not Kalshi',
    },
    'artifacts': {
        'report': 'research/freebuff_runs/w6_d27_timing_report.md',
        'report_copy': 'research/freebuff_runs/outputs/w6_d27_timing_report.md',
        'json': 'research/freebuff_runs/w6_d27_timing_results.json',
        'ledger_csv': 'research/freebuff_runs/w6_d27_timing_multiple_testing_ledger.csv',
        'scripts': ['research/freebuff_runs/w6_d27_timing_work/w6_d27_timing_build_panels.py',
                    'research/freebuff_runs/w6_d27_timing_work/w6_d27_timing_stage1.py',
                    'research/freebuff_runs/w6_d27_timing_work/w6_d27_timing_stage2.py',
                    'research/freebuff_runs/w6_d27_timing_work/w6_d27_timing_ticket_sim_agent37.py',
                    'research/freebuff_runs/w6_d27_timing_work/w6_d27_timing_finalize.py'],
    },
}
(RUNS/'w6_d27_timing_results.json').write_text(json.dumps(out, indent=1, default=str))

# ---------------- report generation ----------------
def fmt_pct(x, d=1):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return '-'
    return f'{100*x:+.{d}f}%'
def fmt_num(x, d=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return '-'
    return f'{x:.{d}f}'

def md_table(rows, headers):
    outl = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        outl.append('| ' + ' | '.join(str(c) for c in r) + ' |')
    return '\n'.join(outl)

# timing overview table
tq = allx[allx.kind == 'single_timing'].copy()
lq = allx[allx.kind == 'single_ladder'].copy()
timing_rows = []
for _, r in tq[tq.family.isin(['T_ALL', 'T_SPORT'])].sort_values(['family', 'sport', 'band', 'win']).iterrows():
    timing_rows.append([r['family'], r['sport'], r['band'], r['win'], int(r['n']), int(r['games']), int(r['dates']),
                        fmt_num(r['ask_mean'], 3), fmt_num(r['hit'], 3), fmt_pct(r['roi']),
                        fmt_num(r['cluster_t_date'], 2), fmt_num(r['cluster_t_game'], 2),
                        f"{r['q']:.3g}", fmt_pct(r['train_roi']), int(r['test_n'] or 0), fmt_pct(r['test_roi'])])
timing_sp = []
for _, r in tq[(tq.family == 'T_SPORT_MKT') & (tq.n >= 30)].sort_values(['band', 'sport_mkt', 'win']).iterrows():
    timing_sp.append([r['sport_mkt'].replace('|', ' '), r['win'], r['band'], int(r['n']), int(r['games']), int(r['dates']),
                      fmt_num(r['ask_mean'], 3), fmt_num(r['hit'], 3), fmt_pct(r['roi']),
                      fmt_num(r['cluster_t_date'], 2), fmt_num(r['cluster_t_game'], 2),
                      f"{r['q']:.3g}", fmt_pct(r['train_roi']), int(r['test_n'] or 0), fmt_pct(r['test_roi'])])

# ladder consistency tables
pw_rows = []
for _, r in pair_win.sort_values('win').iterrows():
    sub = liq[liq.win == r['win']]
    pw_rows.append([r['win'], int(r['pairs']), int(r['liquid_pairs']),
                    int(sub.inversion.sum()) if len(sub) else 0,
                    f"{100*sub.inversion.mean():.3f}%" if len(sub) else '-',
                    int(sub.tiny_gap_1c.sum()) if len(sub) else 0,
                    f"{100*sub.tiny_gap_1c.mean():.2f}%" if len(sub) else '-',
                    int(r['both_band_liq'])])
ps_rows = []
for _, r in pair_sm.sort_values('sport_mkt').iterrows():
    ps_rows.append([r['sport_mkt'], int(r['pairs']), int(r['inversions']), int(r['tiny_gap_1c']),
                    fmt_num(r['mean_gap'], 3), fmt_num(r['median_gap'], 3)])

rule_rows = []
for _, r in rule_overall.iterrows():
    rule_rows.append([r['rule'], int(r['n']), int(r['ladders']), fmt_num(r['ask'], 4),
                      fmt_num(r['hit'], 4), fmt_pct(r['roi'])])

# safest / bestval cells n>=50
rb_rows = []
for _, r in lq[(lq.family.isin(['R_SAFEST', 'R_BESTVAL'])) & (lq.n >= 50)].sort_values(
        ['family', 'sport_mkt', 'band', 'win']).iterrows():
    rb_rows.append([r['family'].replace('R_', ''), r['sport_mkt'].replace('|', ' '), r['win'], r['band'],
                    int(r['n']), int(r['games']), int(r['dates']), fmt_num(r['ask_mean'], 3),
                    fmt_num(r['hit'], 3), fmt_pct(r['roi']), fmt_num(r['cluster_t_date'], 2),
                    fmt_num(r['cluster_t_game'], 2), f"{r['q']:.3g}", fmt_pct(r['train_roi']),
                    int(r['test_n'] or 0), fmt_pct(r['test_roi'])])
# smallgap / inversion n>=10
sg_rows = []
for _, r in lq[(lq.family.isin(['R_SMALLGAP', 'R_INVERSION'])) & (lq.n >= 10)].sort_values(
        ['family', 'sport_mkt', 'win', 'band']).iterrows():
    sg_rows.append([r['family'].replace('R_', ''), r['sport_mkt'], r['win'], r['band'], int(r['n']),
                    int(r['dates']), fmt_num(r['ask_mean'], 3), fmt_num(r['hit'], 3), fmt_pct(r['roi']),
                    fmt_num(r['cluster_t_date'], 2), f"{r['q']:.3g}", fmt_pct(r['test_roi'])])
# paired
pair_cmp_all = lq[(lq.family == 'R_CMP') & (lq.sport_mkt == 'ALL')].sort_values('win')
cmp_rows = []
for _, r in pair_cmp_all.iterrows():
    cmp_rows.append([r['win'], int(r['n']), int(r['games']), int(r['dates']),
                     fmt_pct(r['roi_safest']), fmt_pct(r['roi_bestval']), fmt_pct(r['delta']),
                     fmt_num(r['cluster_t_date'], 2), f"{r['p']:.3g}", fmt_pct(r['train_delta']),
                     int(r['test_n'] or 0), fmt_pct(r['test_delta'])])
# survivors
surv_rows = []
for _, r in surv[allx.columns.intersection(surv.columns)].head(20).iterrows():
    surv_rows.append([r['variant_id'], int(r['n']), int(r['games']), int(r['dates']), fmt_num(r['ask_mean'], 3),
                      fmt_num(r['hit'], 3), fmt_pct(r['roi']), fmt_num(r['cluster_t_date'], 2),
                      f"{r['p']:.3g}", f"{r['q']:.3g}", fmt_pct(r['train_roi']), int(r['test_n'] or 0),
                      fmt_pct(r['test_roi'])])
# tickets table
def trow(pool, k):
    te = tick[(tick.pool == pool) & (tick.split == 'test') & (tick.k == k)]
    al = tick[(tick.pool == pool) & (tick.split == 'all') & (tick.k == k)]
    def g(df, c):
        return df.iloc[0][c] if len(df) else None
    return [pool.replace('_', ' '), k,
            int(g(te, 'n_games_pool') or 0), fmt_num(g(te, 'ticket_hit_rate'), 3),
            fmt_pct(g(te, 'roi_no_haircut')), fmt_pct(g(te, 'roi_haircut')),
            fmt_num(g(te, 'cluster_t_haircut'), 2), int(g(te, 'n_date_clusters') or 0),
            fmt_pct(g(al, 'roi_haircut')), fmt_num(g(al, 'cluster_t_haircut'), 2),
            int(g(al, 'n_date_clusters') or 0)]
pools_order = ['all_band_0_1h', 'all_band_6_24h', 'all_85_90_0_1h', 'all_90_95_0_1h',
               'safest_nhl_total_6_24h_85_90', 'safest_ncaab_total_6_24h_85_90',
               'bestval_nba_total_1_6h_90_95', 'bestval_nba_props_6_24h_90_95']
ticket_tbl = []
for pool in pools_order:
    for k in [3, 5, 8, 12]:
        ticket_tbl.append(trow(pool, k))

window_avg = tq[tq.family == 'T_ALL'].sort_values(['band', 'win'])
win_rows = []
for _, r in window_avg.iterrows():
    win_rows.append([r['band'], r['win'], int(r['n']), int(r['games']), int(r['dates']),
                     fmt_num(r['ask_mean'], 3), fmt_num(r['hit'], 3), fmt_pct(r['roi']),
                     fmt_num(r['cluster_t_date'], 2), fmt_num(r['cluster_t_game'], 2),
                     f"{r['q']:.3g}", fmt_pct(r['train_roi']), int(r['test_n'] or 0), fmt_pct(r['test_roi'])])

L = []
A = L.append
A('# W6-D27 — Entry Timing and Ladder Monotonicity for 85%+ / 90%+ Pregame Kalshi Legs')
A('')
A(f'Generated: {NOW_UTC}')
A('')
A('Research only. No bets, no trading APIs, no live code/model changes, no external messages, no git commit/push. '
  'All new files are inside `research/freebuff_runs/` with the `w6_d27_timing_` prefix. Read-only inputs; '
  'hard cutoff ET slate date <= 2026-12-26; pre-Dec-27 snapshots only. No forbidden database touched.')
A('')
A('## 1. Verdict and exact rules tested (read first)')
A('')
A('**NO DEPLOYABLE EDGE (EDGE=False). No entry-timing rule and no rung-selection rule made money reliably out of sample. '
  'No rule is certified, and none is proposed for a paper test.**')
A('')
A('All ROI below uses **real executable Kalshi taker asks**, exact Kalshi fee `ceil(7*p*(1-p)*100)/100` per $1 contract, '
  '`spread <= 0.05`, one quote per contract+side per window, and ET slate dates converted from UTC `game_start_utc` '
  '(`America/New_York`). Walk-forward split: train `2026-12-03..2026-12-12`; test `2026-12-13..2026-12-26`. '
  'Bands: `85-90c = 0.85 <= ask < 0.90`, `90-95c = 0.90 <= ask <= 0.95`.')
A('')
A('- **Exact entry-timing rules tested:** enter in window W = `24h+` (`mtt >= 1440`), `6-24h` (`360-1440`), '
  '`1-6h` (`60-360`), or `0-1h` (`0-60`), using the latest quote per contract+side inside that window; buy each '
  'sport x market cell in band 85-90c or 90-95c. **Result: every sport x market cell with n>=50 and >=5 dates has '
  'negative full-sample fee ROI in every timing window** (exceptions are tiny n). The least-negative window is '
  'not consistent: for all sports 85-90c full ROI is -1.61% at 0-1h, -1.83% at 1-6h, -1.96% at 6-24h and -2.19% '
  'at 24h+; for 90-95c it is -2.53% at 0-1h, -2.31% at 1-6h, -2.40% at 6-24h and -3.76% at 24h+ (all BH q<=0.05 '
  'negative except 85-90c 24h+). No timing window produced a positive out-of-sample rule.')
A('- **Exact ladder-consistency definitions:** within a ladder (same series + game/player/team prefix) and same '
  'snapshot, YES is safer at lower line and NO is safer at higher line; an **inversion** is safer ask < less safe ask; '
  'a **tiny gap** is `0 <= safer ask - less safe ask <= 0.01`. The buy rules were: buy the safer rung of the smallest '
  'tiny-gap pair (both rungs 85-95c and spread<=0.05), or buy the safer rung of an inversion pair. '
  '**Result: both rules lose after fees** (small-gap full ROI -1.78% on n=852; inversion full ROI -6.10% on n=39).')
A('- **Exact rung-selection comparison in the 85-95c band:** **safest** = structurally safest eligible rung in the '
  'band; **best-value** = eligible interior rung with the largest leave-one-out linear-interpolation ladder fair '
  'probability minus ask. **Result: safest full ROI -1.94% (n=26,737), best-value full ROI -2.56% (n=9,888); '
  'paired safest-minus-best-value delta is not significant in any window (0-1h -0.37pp t=-1.02 p=0.32; 1-6h +0.13pp '
  'p=0.84; 6-24h +0.59pp p=0.38; 24h+ +1.55pp p=0.30). Buying the best-value rung does not beat the safest rung.**')
A('- **Tickets (3/5/8/12 legs, empirical RFQ haircut, Agent37 B=1000):** all reference pools lose at every leg '
  'count after fees and haircut (e.g., all-band 0-1h test ROI -8.6% at k=3, -16.5% at k=5, -17.1% at k=8, -11.0% '
  'at k=12). Four small survivor pools show positive **test-period** tickets, but their full-sample pools are '
  'negative at every k (and rest on 26-119 games, 3-10 date clusters) except one k=12 cell (bestval NBA total '
  '1-6h 90-95, +4.4% full ROI, 7 date clusters, heavy leg reuse). **No ticket configuration is a deployable edge.**')
A('- **BH correction:** 344 single-leg formal tests (137 timing cells + 207 ladder cells). 39 have BH q<=0.05: '
  '23 are reliably negative and 16 are positive all-hit cells with n=2-17 legs (all fail the n>=50 gate). '
  'Certified positive cells (q<=0.05, n>=50, >=5 dates, ROI>0): **0**.')
A('')
A('## 2. Strongest counterargument first')
A('')
A('- **This is one 23-ET-date sample of real Kalshi quotes (Dec 3-26, 2026; 10 train + 13 test dates).** Date-cluster counts are 10-23; '
  'cluster t-stats and BH q-values are unstable. A positive cell would need forward shadowing on dates after '
  '2026-12-26 (not opened here). None reached certification anyway.')
A('- **The broad 85-95c band loses reliably on real Kalshi asks** (all sports 0-1h 85-90c: n=6,285, hit 86.7% vs '
  'ask 87.1%, fee ROI -1.61%, date t=-2.82; 90-95c: n=8,794, hit 91.1% vs ask 92.5%, ROI -2.53%, date t=-6.05, '
  'BH q<=0.05). High-price legs pay fee + vig + favourite-longshot overpricing; timing and ladder filters did not '
  'overcome that cost.')
A('- **Past-season cross-check cannot test timing or intraday ladders.** `fs_parlay_legs.parquet` real-vig rows '
  '(book_contract / consensus_main, 2023-24..2025-26) have 250,264 rows, only 950 in the 85-95c band, and **0 '
  'multi-rung 85-95c ladders**; no intraday timestamps exist (date only). The 950-row band is 81.2% hit vs 88.7c '
  'mean ask (negative before exchange fee). `translated_main_fair` (synthetic zero-vig ask) was excluded from all '
  'calculations.')
A('- **Data gaps:** quote_time_log has no NFL player props; NBA/NFL/NHL game spreads/totals/moneylines have no '
  'rows in `results.jsonl`, so their outcomes were settled from batch19 score files (`nba_games`, `nfl_games`, '
  '`nhl_games`; 12,367 tickers added, 604 tickers unmatched/dropped). NFL/NHL game-market cells are small '
  '(n=62-292). NCAAB dominates ladder game markets.')
A('')
A('## 3. Data audit and guardrails')
A('')
A('- **Inputs:** `research/model_continuous/quote_time_log/log/*.parquet` pre-Dec-27 snapshots (534 snapshots, '
  'UTC id < 20261227; 3.09M rows) are a superset of `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` '
  '(523 shared snapshots; bid/ask identical on shared rows; 11 more pre-Dec-27 snapshots only in quote_time_log). '
  '`research/forward_tracker/results.jsonl` supplies settled outcomes for KXNBA props, KXNHLPTS, KXNCAAMBTOTAL, '
  'KXNCAAMBSPREAD, KXNCAAMBGAME; batch19 score files settle NBA/NFL/NHL SPREAD/TOTAL/GAME tickers for dates <= 2026-12-26.')
A('- **Coverage:** 23 ET dates (2026-12-03..2026-12-26); timing panel 73,110 settled rows in 0.80-0.97 asks / '
  '32,185 tickers; timing eval panel 44,117 rows at 85-95c spread<=0.05 over 1,014 games; '
  'ladder snapshot panel 256,563 settled rows / 10,133 ladders / 48,712 ladder-side snapshots.')
A('- **Read-only and forbidden-file hygiene:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, '
  'recorders, live models, trading APIs, or running processes touched. `odds_hist.db` not needed. No git commit/push.')
A('- **No synthetic-ask ROI claims:** every ROI uses real Kalshi ask (taker). `translated_main_fair` rows used = 0. '
  'No maker claim; `maker_fill_simulator.py` not invoked because no maker-priced ROI/EDGE claim is made.')
A('- **Agent37 offload:** ticket Monte Carlo ran on Tier 2 (`w6_d27_timing_ticket_sim_agent37.py`, B=1000, '
  '8 pools x splits test/all x k=3/5/8/12, 26 s, ~$0.0002). Local Python stayed lightweight (<450 MB, 1 thread).')
A('- **No-overwrite guard:** both report targets were checked with `git ls-files --error-unmatch` before writing; '
  'neither was tracked.')
A('')
A('## 4. Entry-timing results')
A('')
A('### 4.1 All-sport and by-sport timing cells (all markets pooled)')
A('')
A(md_table(timing_rows, ['family','sport','band','win','n','games','dates','ask','hit','fee ROI','t_date','t_game','BH q','train ROI','test n','test ROI']))
A('')
A('### 4.2 Sport x market timing cells with n>=30')
A('')
A(md_table(timing_sp, ['sport market','win','band','n','games','dates','ask','hit','fee ROI','t_date','t_game','BH q','train ROI','test n','test ROI']))
A('')
A('Full 137 timing cells (including n<30) are in `w6_d27_timing_results.json` and the ledger.')
A('')
A('## 5. Ladder consistency (monotonicity and adjacent gaps)')
A('')
A(f'- Liquid adjacent pairs: **{len(liq):,}** (both rungs spread<=0.05). Inversion rate (safer ask < less safe ask): '
  f'**{100*inv_rate:.2f}%** ({len(liq[liq.inversion]):,} pairs). Tiny-gap rate (0 <= gap <= 1c): **{100*tiny_rate:.2f}%** '
  f'({len(liq[liq.tiny_gap_1c]):,} pairs).')
A(f'- Liquid gap quantiles: 1%={gap_q["0.01"]:.2f}, 5%={gap_q["0.05"]:.2f}, 25%={gap_q["0.25"]:.2f}, '
  f'median={gap_q["0.5"]:.2f}, 75%={gap_q["0.75"]:.2f}, 95%={gap_q["0.95"]:.2f}. Most adjacent gaps are positive and '
  'normal; inversions are rare; all-pair inversion rate is higher than the liquid rate in every window '
  '(e.g., 0.73% vs 0.52% at 0-1h), so most inversions sit in wider-spread quotes.')
A('')
A('### 5.1 By window')
A('')
A(md_table(pw_rows, ['win','adjacent pairs','liquid pairs','liquid inversions','inversion % (liquid)','liquid tiny gaps<=1c','tiny gap % (liquid)','both-band liquid pairs']))
A('')
A('### 5.2 Both-band liquid pairs by sport and market')
A('')
A(md_table(ps_rows, ['sport market','pairs','inversions','tiny gaps<=1c','mean gap','median gap']))
A('')
A('## 6. Rung selection: safest vs best-value vs anomaly rules (85-95c band)')
A('')
A('### 6.1 Overall rule performance (all sports, all windows, all snapshot rows)')
A('')
A(md_table(rule_rows, ['rule','n selected legs','ladders','mean ask','hit','fee ROI']))
A('')
A('### 6.2 Safest and best-value cells (n>=50)')
A('')
A(md_table(rb_rows, ['rule','sport market','win','band','n','games','dates','ask','hit','fee ROI','t_date','t_game','BH q','train ROI','test n','test ROI']))
A('')
A('### 6.3 Tiny-gap and inversion rule cells (n>=10)')
A('')
A(md_table(sg_rows, ['rule','sport/mkt','win','band','n','dates','ask','hit','fee ROI','t_date','BH q','test ROI']))
A('')
A('### 6.4 Paired safest-minus-best-value (same ladder snapshot, both rules pick different rungs)')
A('')
A(md_table(cmp_rows, ['win','n paired','games','dates','safest ROI','best-value ROI','delta','t_date','p','train delta','test n','test delta']))
A('')
A('## 7. Multiple-testing correction and walk-forward survivors')
A('')
A(f'- Formal single-leg tests: **{n}** (timing 137, ladder 207). p<=0.05: **{int((allx.p<=0.05).sum())}**; '
  f'BH q<=0.05: **{int((allx.q<=0.05).sum())}** (23 negative cells with n>=50; 16 positive all-hit cells with n=2-17).')
A('- **Certified positive cells (BH q<=0.05, n>=50, >=5 dates, ROI>0): 0.**')
A(f'- Walk-forward survivors (full ROI>0, test n>=20, test ROI>0): **{len(surv)}**, all with BH q>=0.57 and full-sample '
  'ROI between +0.4pp and +4.2pp on 10-19 date clusters. Top survivors:')
A('')
A(md_table(surv_rows, ['variant','n','games','dates','ask','hit','fee ROI','t_date','p','BH q','train ROI','test n','test ROI']))
A('')
A('These are noise-level survivors, not rules. The apparent tiny-n all-hit cells (e.g., NFL small-gap 90-95 '
  '17/17 at 24h+, p<0.001) have n<50 and 7 date clusters and are rejected by the predeclared gate.')
A('')
A('## 8. Ticket simulation (3/5/8/12-leg cross-game, empirical RFQ haircut)')
A('')
A(f'- Agent37 sandbox, B={ts["B"]} random tickets per (pool, split, leg count); one leg per game and per entity; '
  'ticket ask = product of leg asks; fee = exact `ceil(7*p*(1-p)*100)/100` on product ask; ROI per $1 ticket ask; '
  'haircuts k=3 10%, k=5 20%, k=8 32.24%, k=12 17.27%. `test` split = 2026-12-13..2026-12-26; `all` = full 23 ET dates (2026-12-03..2026-12-26).')
A('- **Caveat:** cluster t-stats from ticket resampling over a finite leg pool are inflated and are not independent '
  'tickets; treat them as descriptive only (same caveat as `win_on_85_95_legs.md`).')
A('')
A(md_table(ticket_tbl, ['pool','k','test games in pool','test ticket hit','test ROI no haircut','test ROI haircut','test t (hc)','test date clusters','all ROI haircut','all t (hc)','all date clusters']))
A('')
A('- **Reading:** all four reference pools (`all_band_0_1h`, `all_band_6_24h`, `all_85_90_0_1h`, `all_90_95_0_1h`) '
  'are negative at every k after fees/haircut in both test and all splits. The survivor pools have positive test '
  'tickets at some k (driven by a positive stretch of 26-119 games / 3-10 dates) but their full-sample pools are '
  'negative at every k except one k=12 cell (`bestval nba total 1-6h 90-95`, +4.4% full ROI, 7 date clusters; '
  'test k=12 +14.9% with 4 date clusters and heavy leg reuse). No ticket structure is deployable.')
A('')
A('## 9. Limitations and exact data gaps')
A('')
A('- Only 23 ET dates of real Kalshi snapshots exist locally (Dec 3-26, 2026); 24h+ windows have only 1,619-2,000 '
  'ladder pairs and 50-400 timing legs per cell, so early-window cells are noisy and some sport x market x band '
  'combinations are empty (not logged).')
A('- NFL has only spread/total/moneyline real Kalshi quotes (no NFL props); NHL props are only points; NBA/NHL '
  'game markets are settled from score files (booleans verified against results.jsonl where available; 604 game '
  'tickers unmatched and dropped).')
A('- No past-season intraday snapshots or multi-rung 85-95c ladders exist in local derived files; past-season '
  'real-vig band rows are 950 and cannot test timing/rung selection.')
A('- No maker-priced claim is made; maker adverse-selection simulation was not run because it is not required for '
  'taker-only ROI.')
A('')
A('## 10. Multiple-testing ledger and artifacts')
A('')
A(f'- **Ledger append:** {len(ledger)} rows appended to `research/freebuff_runs/experiment_log.jsonl` under study '
  f'`{STUDY}` via `frozen_evaluator.append_log` (append-only): 344 single-leg tests + 64 ticket configurations '
  '(family `TICKET_SIM`). Study ledger CSV: `research/freebuff_runs/w6_d27_timing_multiple_testing_ledger.csv`.')
A('- **Artifacts:** `research/freebuff_runs/w6_d27_timing_report.md` (this file), identical copy at '
  '`research/freebuff_runs/outputs/w6_d27_timing_report.md`, compact `research/freebuff_runs/w6_d27_timing_results.json`, '
  'scripts in `research/freebuff_runs/w6_d27_timing_work/` (`w6_d27_timing_build_panels.py`, `w6_d27_timing_stage1.py`, '
  '`w6_d27_timing_stage2.py`, `w6_d27_timing_ticket_sim_agent37.py`, `w6_d27_timing_finalize.py`), Agent37 output '
  '`w6_d27_timing_work/agent37_out/000/output/ticket_sim_results.json`.')
A('- **Disk hygiene:** intermediate raw timing/ladder panels and ticket-pool inputs were deleted after evaluation; '
  'only compact eval JSONs, report markdown, ledger CSV, logs, and scripts remain.')
A('')

report_md = '\n'.join(L) + '\n'
(RUNS/'w6_d27_timing_report.md').write_text(report_md)
(OUTDIR/'w6_d27_timing_report.md').write_text(report_md)
print('wrote report', len(report_md), 'chars; ledger rows', len(ledger), 'single tests', n, 'tickets', len(tick))
print('certified', len(cert), 'survivors', len(surv), 'q<=0.05', int((allx.q<=0.05).sum()))
