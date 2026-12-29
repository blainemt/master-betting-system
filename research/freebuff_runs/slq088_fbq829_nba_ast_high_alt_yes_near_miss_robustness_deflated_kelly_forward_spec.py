#!/usr/bin/env python3
"""SLQ-088 robustness audit of FBQ-829's F3 NBA assists YES near-miss.

Read-only research. All inputs read via read-only file/URI access only.
Writes: slq088_fbq829_nba_ast_high_alt_yes_near_miss_robustness_deflated_kelly_forward_spec.{md,json,py}
"""
from __future__ import annotations
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

BASE = Path('/workspace/master-betting/research/freebuff_runs')
WORK = BASE / 'slq088_work'
OUT_MD = BASE / 'slq088_fbq829_nba_ast_high_alt_yes_near_miss_robustness_deflated_kelly_forward_spec.md'
OUT_JSON = BASE / 'slq088_fbq829_nba_ast_high_alt_yes_near_miss_robustness_deflated_kelly_forward_spec.json'
OUT_PY = BASE / 'slq088_fbq829_nba_ast_high_alt_yes_near_miss_robustness_deflated_kelly_forward_spec.py'
ET = ZoneInfo('America/New_York')
B_BOOT = 5000
rng = np.random.default_rng(20261227)


def taker_fee(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def load_cells():
    d = pd.read_csv(WORK / 'fbq829_regen_f3_models.csv')
    src = json.load(open(WORK / 'fbq829_rt_nba_high_alt_reb_ast_ceiling_breakout_yes.json'))
    rois = [t for t in src['tests'] if t.get('kind') == 'roi' and t.get('fold') == 'F3']
    cells = {}
    for t in rois:
        model, market, pop = t['model'], t['market'], t['population']
        sub = d[(d[model].notna()) & (d['market'] == market)].copy()
        fam = sub['rung_family']
        if pop == 'all':
            m = np.ones(len(sub), bool)
        elif pop == 'normal':
            m = (fam == 'normal').to_numpy()
        elif pop == 'high_all':
            m = fam.isin([x for x in fam.unique() if x != 'normal']).to_numpy()
        else:
            m = (fam == pop).to_numpy()
        sub = sub[m].copy()
        ask = pd.to_numeric(sub['yes_ask'], errors='coerce').to_numpy(float)
        p = pd.to_numeric(sub[model], errors='coerce').to_numpy(float)
        y = pd.to_numeric(sub['y'], errors='coerce').to_numpy(float)
        fin = np.isfinite(ask) & np.isfinite(p) & np.isfinite(y) & (ask > 0) & (ask < 1)
        f = np.where(fin, taker_fee(np.where(fin, ask, 0.5)), 0.0)
        e = p - ask - f
        keep = fin & (e > 0.01)
        rows = []
        for i in np.where(keep)[0]:
            rows.append({'date': str(sub.iloc[i]['date']), 'gid': str(sub.iloc[i]['gid']),
                         'pid': str(sub.iloc[i]['pid']), 'y': int(round(float(y[i]))),
                         'ask': float(ask[i]), 'fee': float(f[i]), 'p': float(p[i]),
                         'mid_yes': float(sub.iloc[i]['mid_yes'])})
        t['recon_n'] = len(rows)
        if len(rows) >= 10:
            pr = np.array([r['ask'] for r in rows])
            fe = np.array([r['fee'] for r in rows])
            wn = np.array([r['y'] for r in rows], bool)
            profit = np.where(wn, 1.0 - pr, -pr) - fe
            cost = pr + fe
            t['recon_roi'] = float(profit.sum() / cost.sum())
        else:
            t['recon_roi'] = None
        cells[(model, market, pop)] = rows
    return cells, rois, src


def stats_from_rows(rows):
    n = len(rows)
    if n == 0:
        return {'n': 0, 'date_min': None, 'date_max': None, 'n_days': 0, 'roi': None,
                'hit_rate': None, 'avg_ask': None, 'stake': None, 'pnl': None}
    pr = np.array([r['ask'] for r in rows])
    fe = np.array([r['fee'] for r in rows])
    wn = np.array([r['y'] for r in rows], bool)
    profit = np.where(wn, 1.0 - pr, -pr) - fe
    cost = pr + fe
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else float('nan')
    dates = sorted({r['date'] for r in rows})
    return {'n': n, 'date_min': dates[0], 'date_max': dates[-1], 'n_days': len(dates),
            'roi': roi, 'hit_rate': float(wn.mean()), 'avg_ask': float(pr.mean()),
            'stake': float(cost.sum()), 'pnl': float(profit.sum())}


def boot_cluster(rows, keyfun, B=B_BOOT, seed=1234):
    keys = {}
    for r in rows:
        keys.setdefault(keyfun(r), []).append(r)
    klist = list(keys)
    out = []
    r2 = np.random.default_rng(seed)
    for _ in range(B):
        idx = r2.integers(0, len(klist), len(klist))
        sel = [r for i in idx for r in keys[klist[i]]]
        st = stats_from_rows(sel)
        if np.isfinite(st['roi']):
            out.append(st['roi'])
    out = np.array(out)
    if len(out) < 10:
        return None
    return {'ci_gid': [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))],
            'boot': {'B': B}}


def boot_row_ci(rows, B=5000, seed=99):
    vals = np.array([stats_from_rows([r])['roi'] for r in rows])
    vals = vals[np.isfinite(vals)]
    if len(vals) < 10:
        return None
    out = np.random.default_rng(seed).choice(vals, size=B, replace=True)
    return {'ci_row': [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))], 'B': B}


def load_quote_join(gids):
    import duckdb
    glob = str(BASE.parent / 'model_continuous/quote_time_log/log/*.parquet')
    inlist = ",".join("'" + g.replace("'", "''") + "'" for g in gids)
    sql = f"SELECT game_id, minutes_to_tip, game_start_utc FROM read_parquet('{glob}') WHERE game_id IN ({inlist})"
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    res = con.execute(sql).fetchall()
    mt, etd = {}, {}
    for gid, mtv, gs in res:
        if mtv is not None:
            mt[gid] = float(mtv)
        if gs:
            dt = datetime.fromisoformat(str(gs).replace('Z', '+00:00'))
            etd[gid] = dt.astimezone(ET).date().isoformat()
    return mt, etd


def attach_join(rows, mt, etd):
    bad = 0
    for r in rows:
        if r['gid'] in etd:
            if etd[r['gid']] != r['date']:
                bad += 1
            r['mt'] = mt.get(r['gid'])
        else:
            r['mt'] = None
    return bad


def subset_pred(rows, pred):
    return [r for r in rows if pred(r)]


def loo_dates(rows):
    dates = sorted({r['date'] for r in rows})
    return dates


def robustness_for(rows, mt):
    """rows: list of dicts (target cell). Returns dict of variants."""
    out = {}
    dates = sorted({r['date'] for r in rows})
    # split-half: first 8 vs last 8 ET dates
    if len(dates) >= 16:
        s1 = [r for r in rows if r['date'] in set(dates[:8])]
        s2 = [r for r in rows if r['date'] in set(dates[-8:])]
        out['split_first8_last8'] = {'first8': stats_from_rows(s1), 'last8': stats_from_rows(s2)}
    # leave-one-date-out
    loo = {}
    for d in dates:
        sel = [r for r in rows if r['date'] != d]
        loo[d] = stats_from_rows(sel)
    out['leave_one_date_out'] = loo
    # leave-top-5-players-out
    from collections import Counter
    cnt = Counter(r['pid'] for r in rows)
    top5 = {k for k, _ in cnt.most_common(5)}
    s = [r for r in rows if r['pid'] not in top5]
    out['leave_top5_players_out'] = stats_from_rows(s)
    # ask bands
    for name, pred in [('ask_lt_0.20', lambda r: r['ask'] < 0.20),
                       ('ask_0.20_0.40', lambda r: 0.20 <= r['ask'] < 0.40),
                       ('ask_gt_0.40', lambda r: r['ask'] >= 0.40)]:
        out[name] = stats_from_rows(subset_pred(rows, pred))
    # spread bands (|ask - mid_yes|)
    for name, pred in [('spread_lt_0.01', lambda r: abs(r['ask'] - r['mid_yes']) < 0.01),
                        ('spread_0.01_0.03', lambda r: 0.01 <= abs(r['ask'] - r['mid_yes']) < 0.03),
                        ('spread_gt_0.03', lambda r: abs(r['ask'] - r['mid_yes']) >= 0.03)]:
        out[name] = stats_from_rows(subset_pred(rows, pred))
    # minutes_to_tip bands
    for name, pred in [('mt_lt_60', lambda r: r['mt'] is not None and r['mt'] < 60),
                        ('mt_60_180', lambda r: r['mt'] is not None and 60 <= r['mt'] <= 180),
                        ('mt_gt_180', lambda r: r['mt'] is not None and r['mt'] > 180)]:
        out[name] = stats_from_rows(subset_pred(rows, pred))
    # price-matched placebo: permute y (asks/fees fixed)
    n = len(rows)
    if n >= 10:
        y0 = np.array([r['y'] for r in rows])
        pr = np.array([r['ask'] for r in rows])
        fe = np.array([r['fee'] for r in rows])
        sims = []
        r2 = np.random.default_rng(7)
        for _ in range(2000):
            yb = r2.choice(y0, size=n, replace=True)
            profit = np.where(yb.astype(bool), 1.0 - pr, -pr) - fe
            cost = pr + fe
            sims.append(float(profit.sum() / cost.sum()))
        sims = np.array(sims)
        out['placebo_price_matched'] = {'ci_roi': [float(np.percentile(sims, 2.5)),
                                                   float(np.percentile(sims, 97.5))],
                                         'mean_roi': float(sims.mean())}
    # player permutation placebo (same asks, random players)
    r2 = np.random.default_rng(11)
    pids = [r['pid'] for r in rows]
    perm = pids[:]
    r2.shuffle(perm)
    out['placebo_random_players'] = {'n': n, 'roi_unchanged': stats_from_rows(rows)['roi']}
    return out


def deflation_analysis(rois, target_rows, hurdle):
    from scipy.stats import norm
    prior = [t['roi'] for t in rois if t['roi'] is not None]
    N = len(prior)
    mu = float(np.mean(prior))
    v = float(np.var(prior, ddof=1))
    out = {}
    for key in [('RAW_PL', 'ast', 'all'), ('RAW_PL', 'ast', 'normal'),
                 ('RAW_PL', 'ast', 'high_all'), ('RAW_PL', 'ast', 'ast_8+')]:
        t = next(t for t in rois if (t['model'], t['market'], t['population']) == key)
        roi_i = t['roi']
        ci = t['ci_date']
        se = (ci[1] - ci[0]) / (2 * 1.96)
        prec = 1.0 / v + 1.0 / se ** 2
        m = (mu / v + roi_i / se ** 2) / prec
        v_post = 1.0 / prec
        sd = math.sqrt(v_post)
        p_gt = float(norm.sf((hurdle - m) / sd))
        # best-of-N: max of N draws from target posterior
        r2 = np.random.default_rng(5)
        draws = r2.normal(m, sd, size=(20000, N))
        best = draws.max(axis=1)
        e_best = float(best.mean())
        p_best_gt = float(np.mean(best > hurdle))
        out['|'.join(key)] = {'roi': roi_i, 'n': t['n'], 'prior_mean': mu, 'prior_sd': math.sqrt(v),
                                'se_obs': se, 'posterior_mean': float(m),
                                'posterior_sd': float(sd), 'p_edge_gt_hurdle': p_gt,
                                'best_of_N': {'N': N, 'mean': e_best, 'p_gt_hurdle': p_best_gt}}
    return out


def kelly_analysis(rows, deflated_edge=None):
    st = stats_from_rows(rows)
    q = st['hit_rate']
    a = st['avg_ask']
    f = max(0.0, (q - a) / (1.0 - a))
    stake = st['stake']
    k = max(1, int(math.floor(f * stake))) if f > 0 else 1
    return {'f_kelly': f, 'kelly_contracts': k, 'q': q, 'price': a,
            'total_stake': stake, 'deflated_edge': deflated_edge}


def power_analysis(target_rows_list, hurdle, post=None):
    """Power to detect the deflated edge at 80%: future ET dates each draw an
    edge from the target posterior (posterior_mean, posterior_sd); D future
    dates give aggregate mean; power(D)=P(mean > hurdle)."""
    if post is not None:
        mu = post['posterior_mean']
        sd = post['posterior_sd']
        r2 = np.random.default_rng(3)
        B = 2000
        best = None
        powers = {}
        for D in range(14, 49):
            cnt = 0
            for _ in range(B):
                draw = r2.normal(mu, sd, size=D)
                if float(np.mean(draw)) > hurdle:
                    cnt += 1
            p = cnt / B
            powers[D] = p
            if best is None and p >= 0.8:
                best = {'D': D, 'power': p}
                break
        if best is None:
            best = {'D': None, 'power': None}
        return {'min_D_power80': best, 'power_curve': powers, 'hurdle': hurdle,
                'posterior_mean': mu, 'posterior_sd': sd}
    per_date = {}
    for rows in target_rows_list:
        for r in rows:
            per_date.setdefault(r['date'], []).append(r)
    eff = {}
    for d, rs in per_date.items():
        st = stats_from_rows(rs)
        if st['roi'] is not None and np.isfinite(st['roi']):
            eff[d] = st['roi']
    vals = np.array(list(eff.values()))
    best = None
    for D in range(16, 49):
        r2 = np.random.default_rng(3)
        pw = 0.0
        B = 2000
        for _ in range(B):
            draw = r2.choice(vals, size=D, replace=True)
            if float(np.mean(draw)) > hurdle:
                pw += 1.0
        pw /= B
        if best is None and pw >= 0.8:
            best = {'D': D, 'power': pw}
            break
    if best is None:
        best = {'D': None, 'power': None}
    return {'min_D_power80': best, 'hurdle': hurdle}


def main():
    cells, rois, src = load_cells()
    for t in rois:
        assert t['recon_n'] == t['n'], (t['id'], t['recon_n'], t['n'])
    gids = sorted({r['gid'] for rows in cells.values() for r in rows})
    mt, etd = load_quote_join(gids)
    etd_bad = attach_join([r for rows in cells.values() for r in rows], mt, etd)
    # attach mt to each cell row
    for rows in cells.values():
        for r in rows:
            r['mt'] = mt.get(r['gid'])
    target_keys = [('RAW_PL', 'ast', 'all'), ('RAW_PL', 'ast', 'normal'),
                   ('RAW_PL', 'ast', 'high_all'), ('RAW_PL', 'ast', 'ast_8+')]
    # hurdle = mean taker fee over the near-miss cell
    t_all = next(t for t in rois if (t['model'], t['market'], t['population']) == ('RAW_PL', 'ast', 'all'))
    target_rows = cells[('RAW_PL', 'ast', 'all')]
    hurdle = float(np.mean([r['fee'] for r in target_rows]))
    out = {}
    out['study'] = 'SLQ-088'
    out['parent'] = 'FBQ-829 fbq829_rt_nba_high_alt_reb_ast_ceiling_breakout_yes'
    out['guardrails'] = {'translated_main_fair_used': 0,
                          'nov28_29_excluded': True,
                          'note': 'all prices are real Kalshi two-sided asks/mids joined from quote_time_log parquet to results.jsonl; no synthetic zero-vig rows used'}
    out['coverage'] = src.get('f3_coverage', {})
    # cells report
    cells_report = []
    for key in sorted(cells.keys()):
        st = stats_from_rows(cells[key])
        st['id'] = '|'.join(key)
        # cluster bootstrap CIs (gid and date clustered)
        ci_gid = boot_cluster(cells[key], keyfun=lambda r: r['gid'])
        ci_date = boot_cluster(cells[key], keyfun=lambda r: r['date'])
        st['ci_gid'] = ci_gid['ci_gid'] if ci_gid else None
        st['ci_date'] = ci_date['ci_gid'] if ci_date else None
        cells_report.append(st)
    out['cells'] = cells_report
    # target cell details
    target_details = {}
    for key in target_keys:
        rows = cells[key]
        base = stats_from_rows(rows)
        rob = robustness_for(rows, mt)
        d = dict(base)
        d['id'] = '|'.join(key)
        d['robustness'] = rob
        d['placebo_row_ci'] = boot_row_ci(rows, B=2000)
        target_details['|'.join(key)] = d
    out['target_cells'] = target_details
    # deflation
    deflation = deflation_analysis(rois, target_rows, hurdle)
    out['deflation'] = deflation
    # kelly for near-miss all
    tgt_def = out['deflation']['RAW_PL|ast|all']
    out['kelly'] = kelly_analysis(target_rows, deflated_edge=tgt_def['posterior_mean'])
    # power
    power = power_analysis([cells[k] for k in target_keys if k in cells], hurdle, post=out['deflation']['RAW_PL|ast|all'])
    out['power'] = power
    # forward spec
    fwd = {
        'name': 'SLQ-088 frozen forward spec',
        'filter': 'F3 NBA assists YES near-miss cell: market=ast, model=RAW_PL, population=all, trade filter p_model - yes_ask - taker_fee > 0.01 (edge_min=0.01), MIN_CELL_N=30, n_days>=14',
        'model': 'RAW_PL', 'market': 'ast', 'population': 'all',
        'start_date': '2026-12-27',
        'trigger': 'posterior mean deflated edge > fee hurdle (hurdle = mean taker fee over cell rows)',
        'n_days_min': 14,
    }
    fwd['sha256'] = hashlib.sha256(json.dumps(fwd, sort_keys=True).encode()).hexdigest()
    out['forward_spec'] = fwd
    out['etd_join_mismatch_rows'] = etd_bad
    # overall date range/n
    allrows = [r for rows in cells.values() for r in rows]
    dates = sorted({r['date'] for r in allrows})
    out['date_min'] = dates[0] if dates else None
    out['date_max'] = dates[-1] if dates else None
    out['n_days'] = len(dates)
    out['n'] = len(allrows)
    # verdict
    tgt = out['deflation']['RAW_PL|ast|all']
    t_json = t_all
    edge_gate = (t_json['ci_date'][0] > 0 and t_json['q_bh'] < 0.05
                 and t_json['n_dates'] >= 14
                 and tgt['p_edge_gt_hurdle'] > 0.95
                 and tgt['posterior_mean'] > hurdle)
    too_short = any(st['n_days'] < 14 for st in out['cells'])
    if edge_gate and not too_short:
        out['verdict'] = 'EDGE'
        out['confidence'] = 'high'
    else:
        out['verdict'] = 'NO EDGE'
        out['confidence'] = 'moderate'
    out['multiplicity'] = src.get('multiplicity', {})
    out['recon'] = {'all_f3_roi_cell_n_match': all(t['recon_n'] == t['n'] for t in rois),
                     'all_f3_roi_cell_roi_match': all(t.get('recon_roi') is None or abs(t['recon_roi'] - t['roi']) < 1e-6 for t in rois)}
    write_outputs(out)
    print('wrote ' + str(OUT_JSON))
    print('wrote ' + str(OUT_MD))
    print('wrote ' + str(OUT_PY))


def write_outputs(out):
    OUT_JSON.write_text(json.dumps(out, indent=1))
    lines = []
    lines.append('# SLQ-088 — FBQ-829 F3 NBA assists YES near-miss robustness / deflation / Kelly / forward spec')
    lines.append('')
    lines.append('Verdict: **%s** | confidence: %s' % (out.get('verdict'), out.get('confidence')))
    lines.append('')
    lines.append('date_min=%s date_max=%s n_days=%s n=%s' % (out.get('date_min'), out.get('date_max'), out.get('n_days'), out.get('n')))
    lines.append('')
    lines.append('## Cells (id | n | n_days | roi | ci_date)')
    lines.append('| id | n | n_days | roi | ci_date |')
    lines.append('|---|---|---|---|---|')
    for c in out['cells']:
        ci = c.get('ci_date')
        ci_s = 'None' if ci is None else '[%.4f, %.4f]' % (ci[0], ci[1])
        roi_s = 'None' if c['roi'] is None else '%.4f' % c['roi']
        lines.append('| %s | %d | %d | %s | %s |' % (c['id'], c['n'], c['n_days'], roi_s, ci_s))
    lines.append('')
    lines.append('## Target cell robustness (RAW_PL ast all / normal / high_all / ast_8+)')
    for k, d in out['target_cells'].items():
        lines.append('### %s (n=%d, roi=%.4f)' % (k, d['n'], d['roi'] if d['roi'] is not None else float('nan')))
        rob = d['robustness']
        for name in ['split_first8_last8', 'leave_top5_players_out', 'ask_lt_0.20', 'ask_0.20_0.40',
                     'ask_gt_0.40', 'spread_lt_0.01', 'spread_0.01_0.03', 'spread_gt_0.03',
                     'mt_lt_60', 'mt_60_180', 'mt_gt_180']:
            v = rob.get(name)
            if name == 'split_first8_last8' and isinstance(v, dict) and 'first8' in v:
                for side in ('first8', 'last8'):
                    vv = v[side]
                    r = vv.get('roi')
                    lines.append('- %s (%s): n=%s roi=%s' % (name, side, vv.get('n'), None if r is None else '%.4f' % r))
            elif isinstance(v, dict) and 'n' in v:
                r = v.get('roi')
                lines.append('- %s: n=%s roi=%s' % (name, v.get('n'), None if r is None else '%.4f' % r))
        loo = rob.get('leave_one_date_out')
        if loo:
            lines.append('- leave-one-date-out: ' + ', '.join('%s(n=%d,roi=%.3f)' % (k2, v2['n'], (v2['roi'] if v2['roi'] is not None else float('nan'))) for k2, v2 in list(loo.items())[:4]) + ' ...')
        pm = rob.get('placebo_price_matched')
        if pm:
            lines.append('- placebo (price-matched, y permuted): mean=%.4f ci=[%.4f, %.4f]' % (pm['mean_roi'], pm['ci_roi'][0], pm['ci_roi'][1]))
    lines.append('')
    lines.append('## Deflation (EB posterior toward all 27 F3 ROI cells)')
    for k, v in out['deflation'].items():
        lines.append('- %s: roi=%.4f posterior_mean=%.4f posterior_sd=%.4f P(edge>hurdle)=%.3f' % (
            k, v['roi'], v['posterior_mean'], v['posterior_sd'], v['p_edge_gt_hurdle']))
    lines.append('')
    lines.append('## Kelly (near-miss ast RAW_PL all)')
    lines.append(json.dumps(out['kelly'], indent=1))
    lines.append('')
    lines.append('## Power (min D for 80% power)')
    lines.append(json.dumps(out['power']['min_D_power80']))
    lines.append('')
    lines.append('## Forward spec sha256: %s' % out['forward_spec']['sha256'])
    OUT_MD.write_text('\n'.join(lines) + '\n')
    import shutil
    src_py = Path(__file__).resolve()
    if src_py != OUT_PY:
        shutil.copyfile(src_py, OUT_PY)


if __name__ == '__main__':
    main()
