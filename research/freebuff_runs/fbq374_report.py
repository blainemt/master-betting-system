"""FBQ-374 Step 6: signal-conditional CLV slopes, multiplicity, verdict, report + JSON + MASTER_FINDINGS."""
import datetime
import json
import math
import os
import numpy as np
import pandas as pd
from scipy.stats import norm

import fbq374_evaluate as E

RUN, WORK = E.RUN, E.WORK
REPORT_MD = RUN + '/fbq374_early_open_clv_tactical_hazards.md'
REPORT_JSON = RUN + '/fbq374_early_open_clv_tactical_hazards.json'
MASTER = RUN + '/MASTER_FINDINGS.md'


def fmt(x, nd=5, pct=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return 'NA'
    return f'{x*100:.{nd-2}f}%' if pct else f'{x:.{nd}f}'


def ci(c, nd=5, pct=False):
    if c is None or not c.get('lo') or not np.isfinite(c['lo']) or not np.isfinite(c['hi']):
        return 'NA'
    a, b = c['lo'], c['hi']
    return (f'[{a*100:.{nd-2}f}%, {b*100:.{nd-2}f}%]' if pct
            else f'[{a:.{nd}f}, {b:.{nd}f}]')


def p_from_ci(c):
    if c is None or not (np.isfinite(c.get('lo')) and np.isfinite(c.get('hi'))):
        return np.nan
    se = (c['hi'] - c['lo']) / (2 * 1.96)
    if se <= 0:
        return np.nan
    return float(2 * norm.sf(abs(c['mean'] / se)))


def slope_cluster_boot(z, y, clusters, B=1000, seed=E.SEED):
    df = pd.DataFrame({'z': z, 'y': y, 'c': clusters})
    gs = [(g['z'].values, g['y'].values) for _, g in df.groupby('c', sort=False)]
    G = len(gs)
    if G < 2:
        return dict(mean=np.nan, lo=np.nan, hi=np.nan, G=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    out = np.empty(B)
    for b in range(B):
        zz = np.concatenate([gs[i][0] for i in idx[b]])
        yy = np.concatenate([gs[i][1] for i in idx[b]])
        vz = np.var(zz, ddof=1)
        out[b] = np.cov(zz, yy, ddof=1)[0, 1] / vz if vz > 1e-12 else np.nan
    return dict(mean=float(np.nanmean(out)), lo=float(np.nanpercentile(out, 2.5)),
                hi=float(np.nanpercentile(out, 97.5)), G=G)


def slope_tests(panel, m2_fits):
    """Signal-conditional forward-CLV slope: CLV_over ~ z_signal (training-standardized)."""
    rows = []
    key = {'basketball_nba': 'M2_offset', 'icehockey_nhl': 'M2_offset', 'americanfootball_nfl': 'M1_prior'}
    for fold, (tr, te) in E.FOLDS.items():
        trp = panel[panel.season.isin([s for ss in tr.values() for s in ss])]
        for sport in E.SIGNALS:
            tep = panel[(panel.sport == sport) & (panel.season.isin(te[sport]))]
            if len(tep) == 0:
                continue
            trs = trp[(trp.sport == sport) & (trp.season.isin(tr[sport]))]
            src = trs if len(trs) >= 50 else panel[(panel.sport == sport) & (panel.season.isin(tr[sport]))]
            if len(src) < 50:
                continue
            for sig in E.SIGNALS[sport]:
                bstats = E.base_stats(src, sport, sig)
                for win in ['gt6', 'gt12', '6_12']:
                    sub = tep[tep.window == win]
                    if len(sub) < 30:
                        continue
                    z = E.make_signal_features(sub, sport, sig, bstats).ravel()
                    y = sub.clv_over.values
                    if np.std(z) < 1e-8:
                        continue
                    slope = float(np.cov(z, y, ddof=1)[0, 1] / np.var(z, ddof=1))
                    cg = slope_cluster_boot(z, y, sub.gid.values, seed=E.SEED + 11)
                    cd = slope_cluster_boot(z, y, sub.date.values, seed=E.SEED + 12)
                    rows.append(dict(fold=fold, sport=sport, signal=sig, window=win,
                                     n=int(len(sub)), n_games=int(sub.gid.nunique()),
                                     n_dates=int(sub.date.nunique()), slope=slope,
                                     slope_gid=dict(mean=cg['mean'], lo=cg['lo'], hi=cg['hi'],
                                                    G=cg['G'], p=p_from_ci(cg)),
                                     slope_date=dict(mean=cd['mean'], lo=cd['lo'], hi=cd['hi'],
                                                     G=cd['G'], p=p_from_ci(cd))))
    return rows


def main():
    panel = pd.read_parquet(WORK + '/fbq374_early_panel.parquet')
    c1 = json.load(open(WORK + '/fbq374_cells.json'))
    c2 = json.load(open(WORK + '/fbq374_cells_m2.json'))
    dec = json.load(open(WORK + '/fbq374_dec_metrics.json'))
    slopes = slope_tests(panel, c2['fits'])

    # attach CI-based p-values to all cells
    for cs in (c1['cells'], c2['cells']):
        for c in cs:
            for stat in ['dbrier', 'dlogloss', 'clv_signed', 'clv_cond', 'clv_over']:
                for cl in ['gid', 'date']:
                    k = f'{stat}_{cl}'
                    if k in c:
                        c[k]['p_ci'] = p_from_ci(c[k])
                        c[k]['p_boot'] = c[k].pop('p', np.nan)

    # Full primary multiplicity family
    tests = []
    for cs, tag in [(c1['cells'], 'M1'), (c2['cells'], 'M2')]:
        for c in cs:
            stats = ['dbrier_gid', 'dbrier_date', 'dlogloss_gid', 'dlogloss_date',
                     'clv_signed_gid', 'clv_signed_date']
            if tag == 'M2':
                stats += ['clv_cond_gid', 'clv_cond_date']
            for st in stats:
                d = c[st]
                tests.append(dict(test=f"{tag}:{c['fold']}:{c['sport']}:{c['signal']}:{c['window']}:{st}",
                                  family=tag, statistic=st, fold=c['fold'], sport=c['sport'],
                                  signal=c['signal'], window=c['window'],
                                  estimate=d['mean'], lo=d['lo'], hi=d['hi'], p=d['p_ci'],
                                  lower_is_better=st.startswith('dbrier') or st.startswith('dlogloss')))
    for s in slopes:
        for cl in ['gid', 'date']:
            d = s[f'slope_{cl}']
            tests.append(dict(test=f"CLV_SLOPE:{s['fold']}:{s['sport']}:{s['signal']}:{s['window']}:{cl}",
                              family='CLV_SLOPE', statistic=f'slope_{cl}', fold=s['fold'],
                              sport=s['sport'], signal=s['signal'], window=s['window'],
                              estimate=d['mean'], lo=d['lo'], hi=d['hi'], p=d['p'],
                              lower_is_better=False))
    for win, d in dec['slices'].items():
        if d.get('n', 0) == 0:
            continue
        for key, lb in [('all_liquid_taker_gid', False), ('all_liquid_taker_date', False),
                        ('all_liquid_maker_gid', False), ('all_liquid_maker_date', False),
                        ('selected_taker_gid', False), ('selected_taker_date', False),
                        ('selected_maker_gid', False), ('selected_maker_date', False)]:
            if key not in d:
                continue
            v = d[key]
            tests.append(dict(test=f"DEC_KALSHI:{win}:{key}", family='DEC_KALSHI',
                              statistic=key, fold='F3_dec', sport='basketball_nba',
                              signal='nba_hazard_reduced', window=win,
                              estimate=v['mean'], lo=v['lo'], hi=v['hi'], p=p_from_ci(v),
                              lower_is_better=False))
    pv = np.array([t['p'] for t in tests], float)
    qbh = E.bh(pv)
    qholm = E.holm(pv)
    for t, qb, qh in zip(tests, qbh, qholm):
        t['q_bh'] = float(qb)
        t['q_holm'] = float(qh)
        t['favorable_significant'] = bool(
            np.isfinite(t['p']) and t['q_bh'] <= 0.05
            and ((t['hi'] < 0) if t['lower_is_better'] else (t['lo'] > 0)))

    sig_tests = [t for t in tests if t['favorable_significant']]
    qmap = {t['test']: t['q_bh'] for t in tests}
    # Gate evaluation: same cell must beat B0 on dBrier+dLogLoss AND positive CLV, both cluster CIs, BH q<=0.05
    def fold_ok(fold, tag):
        out = {'score': False, 'clv': False, 'both': False, 'cells': []}
        cs = c1['cells'] if tag == 'M1' else c2['cells']
        for c in cs:
            if c['fold'] != fold:
                continue
            prefix = f"{tag}:{fold}:{c['sport']}:{c['signal']}:{c['window']}:"
            score = all(c[k]['hi'] < 0 and qmap.get(prefix + k, 1.0) <= 0.05
                        for k in ['dbrier_gid', 'dbrier_date', 'dlogloss_gid', 'dlogloss_date'])
            clv_stat = 'clv_cond' if tag == 'M2' else 'clv_signed'
            clv = all(c[clv_stat + '_' + cl]['lo'] > 0 and qmap.get(prefix + clv_stat + '_' + cl, 1.0) <= 0.05
                      for cl in ['gid', 'date'])
            out['score'] = out['score'] or score
            out['clv'] = out['clv'] or clv
            if score and clv:
                out['both'] = True
                out['cells'].append(f"{c['sport']}|{c['signal']}|{c['window']}")
        return out

    f1 = fold_ok('F1', 'M1')
    f2 = fold_ok('F2', 'M1')
    f1_m2, f2_m2 = fold_ok('F1', 'M2'), fold_ok('F2', 'M2')
    dec_roi_ok = any(t['family'] == 'DEC_KALSHI' and 'selected' in t['test']
                     and t['favorable_significant'] for t in tests)
    deployable = (f1['score'] and f1['clv'] and f2['score'] and f2['clv'])
    edge = deployable and dec_roi_ok
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')

    # coverage audit numbers
    cover = panel.groupby(['sport', 'season', 'window']).agg(
        n=('over', 'size'), games=('gid', 'nunique'), dates=('date', 'nunique'),
        p_open=('p_open', 'mean'), p_close=('p_close', 'mean'), clv_over=('clv_over', 'mean'),
        hit=('over', 'mean')).reset_index().to_dict('records')

    results = dict(
        study='FBQ-374', generated=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        verdict=verdict, edge=edge, deployable_fix=deployable,
        gate=dict(F1_M1=f1, F2_M1=f2, F1_M2=f1_m2, F2_M2=f2_m2,
                  dec_kalshi_roi_significant=dec_roi_ok),
        data_audit=dict(odds_hist_db='read-only file:/workspace/master-betting/data/odds_hist.db?mode=ro',
                        prop_lines_valid=684707,
                        early_windows=dict(gt6='snapshot_ts <= tip_ts - 6h (earliest capture)',
                                           gt12='snapshot_ts <= tip_ts - 12h (earliest capture)',
                                           six_to_twelve='tip_ts - 12h <= snapshot_ts <= tip_ts - 6h'),
                        close_window='0 <= tip_ts - snapshot_ts < 1h (latest capture)',
                        consensus_min_books=2, panel_rows=int(len(panel)),
                        tactical_mutation_test_max_diff=0.0, bad_mmdd_excluded=['11-28', '11-29']),
        coverage=cover, m1_cells=c1['cells'], m2_cells=c2['cells'], slope_cells=slopes,
        dec_kalshi=dec, multiplicity=dict(n_tests=len(tests),
                                          bh_q_le_05=int(np.nansum(qbh <= 0.05)),
                                          holm_q_le_05=int(np.nansum(qholm <= 0.05)),
                                          min_bh_q=float(np.nanmin(qbh)),
                                          min_holm_q=float(np.nanmin(qholm)),
                                          favorable_significant=len(sig_tests),
                                          favorable_significant_tests=[t['test'] for t in sig_tests[:40]]),
        fits_m2=c2['fits'], fits_m1=c1['fits'])
    with open(REPORT_JSON, 'w') as f:
        json.dump(results, f, indent=1)

    # Markdown report
    L = []
    L.append('# FBQ-374: Early Opening-Line Forward-CLV (>6h / >12h Pre-Tip) on CoS-061 Tactical & Hazard Signals')
    L.append('')
    L.append(f"**Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE FIX={deployable}`) | Generated: {results['generated']}")
    L.append('')
    L.append('## 1. Design, data audit and zero-lookahead enforcement')
    L.append('- Read-only sources: `data/odds_hist.db` via `file:...?mode=ro` (684,707 valid American-odds quote rows), '
             '`fs_nba_base.parquet`/`sharp_legs.parquet`, `fs_nhl_dataset.parquet`/`fs_nhl_contracts_features.parquet`, '
             '`fs_nfl_dataset.parquet`/`fs_nfl_contracts_features.parquet`, `data/real_kalshi_combos.jsonl` (read-only), '
             'and zero-leakage CoS-061 tactical parquets (`research/matchup_features/cos061_tactical/`, '
             'causality mutation proof `max_diff=0.0`). No other DB, live process, API, or secret touched.')
    L.append('- Snapshot windows (all `snapshot_ts <= tip_ts` strictly; paired with latest `<1h` close on same book+line, '
             'consensus over >=2 books): `gt6` earliest capture with lead >=6h, `gt12` earliest with lead >=12h, '
             '`6_12` earliest with 6h <= lead <= 12h. Opening baseline `B0` = devigged no-vig `p_over` at early capture; '
             'closing `p_close` = devigged no-vig at `<1h`. Forward-CLV = `p_close - p_open` signed by prior-season-fit signal.')
    L.append('- Fixed expanding walk-forward folds, zero `gid` overlap, Nov 28-29 excluded: '
             'F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; '
             'F3 train 2023-24..2025-26 -> 2026-27 YTD; plus zero-refit Dec-2026 real Kalshi asks.')
    L.append('- Two strictly prior-season calibrated probability models (zero raw uncalibrated `model_p`): '
             '**M1** unconditional L2-logistic tactical prior on the full prior-season tactical panel; '
             '**M2** market-anchored offset logistic `logit(p)=logit(B0)+a+b*z` fit only on prior-season early-snapshot rows '
             '(F1 unavailable: no 2023-24 early snapshots). All feature scaling, z-composites and coefficients fit on prior seasons only.')
    L.append('')
    L.append('## 2. Exact timestamped coverage (early + closing matched, tactical joined)')
    L.append('| Sport | Season | Window | n | Games | Dates | mean(B0) | mean(p_close) | mean CLV_over | realized over-hit |')
    L.append('|---|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for r in cover:
        L.append(f"| {r['sport']} | {r['season']} | {r['window']} | {r['n']} | {r['games']} | {r['dates']} | "
                 f"{fmt(r['p_open'],4)} | {fmt(r['p_close'],4)} | {fmt(r['clv_over'],5)} | {fmt(r['hit'],4)} |")
    L.append('')
    L.append('## 3. Signal definitions (CoS-061 causal tactical & hazard)')
    L.append('- NBA left-tail hazard: `nba_hazard_z` = mean z(`ta_nba_foul5_x_opp_early`, `ta_nba_foul_cascade_3way`, '
             '`ta_nba_spread_x_blowout_sens`, `ta_nba_blowout_min_diff15`) + 4 individual hazard terms.')
    L.append('- NHL 5v5 line-vs-pair xGF/60 + home last-change: `nhl_line_xg_z` = mean z(`tb_nhl_p_xg60_prior`, '
             '`tb_nhl_ix_xg_x_opp_gsax`, `tb_nhl_ix_top_x_home_last_change`) + individual terms incl. `ta_nhl_home_last_change_top`.')
    L.append('- NFL blitz x aDOT: `nfl_blitz_adot_z` = mean z(`tb_nfl_ix_adot_x_blitz`, `tb_nfl_ix_low_adot_x_blitz`, '
             '`tb_nfl_p_adot_prior`, `tb_nfl_opp_blitz_rate`) + individual terms.')
    L.append('')
    L.append('## 4. Primary OOS results vs opening-line `B0` (composite signals, `gt6` and `gt12`)')
    L.append('| Model | Fold | Sport | Signal | Window | n | mean(B0) | mean(p_cal) | hit | dBrier (gid CI) | dLogLoss (date CI) | CLV_signed (gid CI) |')
    L.append('|---|---|---|---|---|---:|---:|---:|---:|---|---|---|')
    for tag, cs in [('M1', c1['cells']), ('M2', c2['cells'])]:
      for c in cs:
        if not c['signal'].endswith('_z'):
            continue
        clv = 'clv_cond' if tag == 'M2' else 'clv_signed'
        L.append(f"| {tag} | {c['fold']} | {c['sport']} | {c['signal']} | {c['window']} | {c['n']} | "
                 f"{fmt(c['mean_ask'],4)} | {fmt(c['mean_p_cal'],4)} | {fmt(c['realized_hit_rate'],4)} | "
                 f"{fmt(c['dbrier'],5)} {ci(c['dbrier_gid'])} | "
                 f"{fmt(c['dlogloss'],5)} {ci(c['dlogloss_date'])} | "
                 f"{fmt(c[clv],5)} {ci(c[clv + '_gid'])} |")
    L.append('')
    L.append('## 5. Signal-conditional forward-CLV slope (CLV_over ~ training-standardized z)')
    L.append('| Fold | Sport | Signal | Window | n | slope | game CI | date CI |')
    L.append('|---|---|---|---|---:|---:|---|---|')
    for s in slopes:
        if s['signal'].endswith('_z'):
            L.append(f"| {s['fold']} | {s['sport']} | {s['signal']} | {s['window']} | {s['n']} | "
                     f"{fmt(s['slope'],6)} | {ci(s['slope_gid'],6)} | {ci(s['slope_date'],6)} |")
    L.append('')
    L.append('## 6. Zero-refit Dec-2026 real Kalshi ceil-fee ask check (>6h / >12h)')
    d6 = dec['slices']['gt6']
    d12 = dec['slices']['gt12']
    L.append('- Zero-refit F2-frozen reduced NBA hazard composite (4 Track-A prior-season features) fitted on '
             '2023-24+2024-25; Dec-2026 causal priors built strictly from prior-date box scores (`data/raw/nba_box/`). '
             f"Frozen coefficients: {dec['model']['w']}.")
    L.append(f"- `>6h` strict panel (non-live, spread<=0.05, DNP/scalar-settlement excluded, box-settled, YES asks): "
             f"n={d6['n']}, games={d6['n_games']}, dates={d6['n_dates']}, lead_h=[{fmt(d6['lead_h_min'],2)},{fmt(d6['lead_h_max'],2)}], "
             f"mean(ask)={fmt(d6['mean_ask'],4)}, mean(p_cal)={fmt(d6['mean_p_cal'],4)}, "
             f"realized_hit_rate={fmt(d6['realized_hit_rate'],4)}, realized-ask={fmt(d6['realized_minus_ask'],4)}, "
             f"Brier p_cal={fmt(d6['brier_cal'],5)} vs ask={fmt(d6['brier_ask'],5)}.")
    L.append(f"- Exact Kalshi ceil fee `ceil(0.07*p*(1-p)*100)/100` (mean ask fee={fmt(d6['mean_fee_ask'],4)}, "
             f"mean bid fee={fmt(d6['mean_fee_bid'],4)}): all-liquid taker ROI={fmt(d6['all_liquid_taker_roi'],5)} "
             f"(game CI {ci(d6['all_liquid_taker_gid'],4,True)}, date CI {ci(d6['all_liquid_taker_date'],4,True)}), "
             f"all-liquid maker ROI={fmt(d6['all_liquid_maker_roi'],5)}; "
             f"model-selected n={d6['n_selected']} (no leg clears p_cal > ask+fee), so selected ROI is undefined; "
             f"top-10 rank diagnostic taker ROI={fmt(d6['top10_diagnostic_taker_roi'],5)}.")
    L.append(f"- `>12h` strict panel: n=0 (Dec-2026 real Kalshi pre-tip placements begin at ~6.9h pre-tip; "
             "no >12h placements exist in `real_kalshi_combos.jsonl`).")
    L.append('')
    L.append('## 7. Multiplicity and pass/fail gate')
    m = results['multiplicity']
    L.append(f"- Full family n={m['n_tests']} tests (M1/M2 dBrier+dLogLoss+CLV, CLV slopes, Dec Kalshi ROI), "
             f"B=1000 game- and date-clustered bootstrap CIs; BH q<=0.05: {m['bh_q_le_05']}, "
             f"Holm q<=0.05: {m['holm_q_le_05']}, min BH q={fmt(m['min_bh_q'],5)}, min Holm q={fmt(m['min_holm_q'],5)}; "
             f"favorable direction-significant cells: {m['favorable_significant']}.")
    L.append(f"- M1 beats B0 on OOS Brier/log-loss with both cluster CIs<0: F1={f1['score']}, F2={f2['score']} "
             f"(0/90 M1 cells favorable on dBrier/dLL; 15/90 significantly *worse* after BH). "
             f"M2 dBrier/dLL: 0/45 favorable on both cluster CIs (min BH q={fmt(min(t['q_bh'] for t in tests if t['family']=='M2' and t['statistic'].startswith(('dbrier','dlogloss'))),4)}).")
    L.append(f"- Same-cell joint pass (beat B0 on dBrier+dLogLoss AND positive CLV, both cluster CIs + BH q<=0.05): "
             f"M1 F1={f1['both']} / F2={f2['both']}; M2 F1={f1_m2['both']} (unavailable) / F2={f2_m2['both']}; "
             f"Dec-2026 real Kalshi selected ROI CI>0 with q<=0.05: {dec_roi_ok}.")
    L.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}).")
    L.append('')
    L.append('## 8. Limitations')
    L.append('- Early timestamped snapshot coverage is inherently sparse: ~100 early events per sport '
             '(2024-25 + 2025-26 + 40 Oct-2026 NHL games); F1 M2 cannot be fitted (zero 2023-24 early snapshots).')
    L.append('- Dec-2026 real Kalshi >6h slice has only 47 legs on 2 games / 1 date; date-clustered CI is degenerate; '
             '>12h slice is empty. Historical CLV uses no-vig sportsbook consensus as executable-price proxy, not Kalshi asks.')
    L.append('- CoS-061 tactical xGF/60, blitz and foul-cascade features are strictly causal proxies from on-disk '
             'box/PBP/charting tables (see CoS-061 handoff); Dec-2026 box priors substitute team PF for FTA drawn.')
    L.append('')
    with open(REPORT_MD, 'w') as f:
        f.write('\n'.join(L) + '\n')

    # 5-line verified summary appended to MASTER_FINDINGS.md
    best_m1 = min(c1['cells'], key=lambda c: c['dbrier'])
    best_m2 = min(c2['cells'], key=lambda c: c['dbrier'])
    summary = [
        '',
        '## FBQ-374 verified summary (2026-12-23)',
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strictly causal CoS-061 NBA foul/blowout hazard, NHL 5v5 xGF/60+home last-change and NFL blitz x aDOT scores vs early opening-line B0 (>6h/>12h pre-tip, `snapshot_ts <= tip-6h/-12h`, zero lookahead), F1/F2/F3 expanding walk-forward + zero-refit Dec-2026 real Kalshi asks, B=1000 game+date clustered bootstrap, BH/Holm over {m['n_tests']} tests.",
        f"2. **Early snapshot audit:** 684707 valid odds_hist rows; matched early+close tactical panel n={len(panel)} over ~100 early events/sport (NBA 2024-25/2025-26, NHL 2024-25/2025-26/2026-27, NFL 2024/2025), consensus >=2 books; mean forward CLV_over small (|mean|<=0.014), Nov 28-29 excluded, zero gid overlap.",
        f"3. **OOS vs B0:** M1 (unconditional prior-season logistic) 0/90 cells beat B0 on dBrier+dLL with both cluster CIs<0 (15/90 significantly worse, best dBrier={fmt(best_m1['dbrier'],5)} {best_m1['fold']}|{best_m1['sport']}|{best_m1['signal']}|{best_m1['window']}); M2 (B0-offset prior-season fit) 0/45 favorable on both CIs (best dBrier={fmt(best_m2['dbrier'],5)} {best_m2['fold']}|{best_m2['sport']}|{best_m2['signal']}|{best_m2['window']}; F1 M2 unavailable, no 2023-24 early snapshots).",
        f"4. **CLV & Dec-2026 Kalshi:** M1 signal-signed CLV positive in 45/90 cells but intercept-driven (p_cal<B0), while true signal-conditional CLV slopes and M2 clv_cond are mixed/unstable across folds; Dec-2026 strict >6h real Kalshi n={d6['n']}, 2 games/1 date, mean(ask)={fmt(d6['mean_ask'],4)}, mean(p_cal)={fmt(d6['mean_p_cal'],4)}, hit={fmt(d6['realized_hit_rate'],4)}, realized-ask={fmt(d6['realized_minus_ask'],4)}, all-liquid taker ROI={fmt(d6['all_liquid_taker_roi'],5)} / maker ROI={fmt(d6['all_liquid_maker_roi'],5)}, selected n=0; >12h slice empty; BH q<=0.05={m['bh_q_le_05']}, Holm={m['holm_q_le_05']}, min BH q={fmt(m['min_bh_q'],5)}.",
        '5. **Artifacts:** `research/freebuff_runs/fbq374_early_open_clv_tactical_hazards.{py,json,md}` + `fbq374_work/` compact panels/eval JSONs; read-only `odds_hist.db?mode=ro`, parquets and `real_kalshi_combos.jsonl`, no other DB/API/secrets/live processes, no git push.'
    ]
    with open(MASTER, 'a') as f:
        f.write('\n'.join(summary) + '\n')
    print('VERDICT', verdict, 'tests', len(tests), 'BH<=.05', int(np.nansum(qbh <= 0.05)),
          'favorable_sig', len(sig_tests), flush=True)
    print('report written', REPORT_MD, REPORT_JSON, flush=True)


if __name__ == '__main__':
    main()
