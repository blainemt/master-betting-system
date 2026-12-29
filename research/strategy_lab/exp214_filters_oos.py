"""Exp 214 (spec exp214_SPEC.md, SHA 438d9c78...07a8 locked before this ran). PAPER, read-only inputs. Writes exp214_results.json and exp214_eval_decisions/*.json.
Part A: four CBB filters F1-F4 on tracker population P, Dec 3-7 OOS. Part B: Dec 8 in-sample descriptive. Part C: eval_set/grade.py gate. Part D: IDEA-281 Dec 8 INTERIM (not the look)."""
import sys, os, json, re, subprocess, collections, datetime
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..')); sys.path.insert(0, H)
import numpy as np, pandas as pd
FT = os.path.join(ROOT, 'research', 'forward_tracker'); B = 2000; SEED = 20261208
MON = {m: i for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'], 1)}
def tkdate(tk):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', str(tk)); return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}' if m else None
def fee(a): return 0.07 * a * (1 - a)
FILT = {'F1_LOWLINE_OVER': lambda d: (d.market == 'total') & (d.side == 'yes') & (d.line <= 122.5),
        'F2_ALL_OVER': lambda d: (d.market == 'total') & (d.side == 'yes'),
        'F3_CBB_GAP8': lambda d: d.gap8.astype(bool),
        'F4_SMALL_MARGIN_NO': lambda d: (d.market == 'spread') & (d.side == 'no') & (d.line <= 12.5)}
def load_P():
    res = {}
    for l in open(os.path.join(FT, 'results.jsonl')):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res[t['ticker']] = t['result']
        except Exception: pass
    last = {}
    for l in open(os.path.join(FT, 'log.jsonl')):
        if '"ncaab"' not in l: continue
        r = json.loads(l)
        if r.get('sport') != 'ncaab' or str(r.get('src', '')).startswith('import'): continue
        d = tkdate(r['ticker'])
        if not d or d < '2026-12-03' or d > '2026-12-07': continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] > r['tip']: continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    rows = []
    for (tk, side), r in last.items():
        if tk not in res or r.get('ask') is None or r.get('cal_p') is None: continue
        rows.append(dict(ticker=tk, side=side, market=r['market'], line=r.get('threshold'), ask=float(r['ask']), cal_p=float(r['cal_p']), model_p=float(r['model_p']), gap8=bool(r.get('gap8')),
                         legdate=tkdate(tk), game=r.get('event'), y=1.0 if res[tk] == side else 0.0))
    d = pd.DataFrame(rows); n0 = len(d)
    d = d[(d.cal_p >= 0.75) & (d.ask >= 0.70) & (d.ask <= 0.95)].copy()
    d['line'] = d.line.astype(float); d['e'] = d.y - d.ask - d.ask * (1 - d.ask) * 0.07
    return d.reset_index(drop=True), n0
def gagg(d, cols):
    return d.groupby('game')[cols].sum()
def boot_filter(d, rem, rng):
    g = pd.DataFrame(dict(game=d.game.values, e_rem=np.where(rem, d.e.values, 0.0), n_rem=rem.astype(float), h_keep=np.where(~rem, d.y.values, 0.0), n_keep=(~rem).astype(float), h_all=d.y.values, n_all=1.0)).groupby('game').sum()
    A = g.values; cols = list(g.columns); ix = rng.integers(0, len(g), size=(B, len(g)))
    S = A[ix].sum(1); c = {k: S[:, i] for i, k in enumerate(cols)}
    with np.errstate(all='ignore'):
        e_rem = c['e_rem'] / c['n_rem']; kh = c['h_keep'] / c['n_keep']; ah = c['h_all'] / c['n_all']
    return e_rem, kh, ah
def ci(x, lo=2.5, hi=97.5): x = x[~np.isnan(x)]; return [float(np.percentile(x, lo)), float(np.percentile(x, hi))] if len(x) else [None, None]
def partA(d):
    out = {}; rng = np.random.default_rng(SEED); ds = sorted(d.legdate.unique()); base_miss = float(1 - d.y.mean())
    out['population'] = dict(n_legs=int(len(d)), n_games=int(d.game.nunique()), n_days=len(ds), date_min=ds[0], date_max=ds[-1], hit=round(float(d.y.mean()), 4), mean_ask=round(float(d.ask.mean()), 4),
                             by_market=d.groupby(['market', 'side']).agg(n=('y', 'size'), hit=('y', 'mean'), ask=('ask', 'mean')).round(4).reset_index().to_dict('records'), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')
    ps = []
    for nm, f in FILT.items():
        rem = f(d).values.astype(bool); r = d[rem]; k = d[~rem]
        e_rem, kh, ah = boot_filter(d, rem, np.random.default_rng(SEED))
        e_pt = float(r.e.mean()) if len(r) else None; eci = ci(e_rem)
        p1 = max(float(np.mean(e_rem[~np.isnan(e_rem)] >= 0)), 1 / (B + 1)) if len(r) else 1.0
        res = dict(n_removed=int(len(r)), n_removed_games=int(r.game.nunique()), n_removed_days=int(r.legdate.nunique()), n_kept=int(len(k)),
                   removed_hit=round(float(r.y.mean()), 4) if len(r) else None, removed_mean_ask=round(float(r.ask.mean()), 4) if len(r) else None, kept_hit=round(float(k.y.mean()), 4), keepall_hit=round(float(d.y.mean()), 4),
                   removed_e_pp=round(100 * e_pt, 2) if len(r) else None, removed_e_CI95_pp=[round(100 * x, 2) if x is not None else None for x in eci], p_one_sided=round(p1, 4),
                   misses_dropped=int((r.y == 0).sum()), total_misses=int((d.y == 0).sum()), hits_dropped=int((r.y == 1).sum()), total_hits=int((d.y == 1).sum()),
                   removal_precision=round(float((r.y == 0).mean()), 4) if len(r) else None, base_miss_rate=round(base_miss, 4),
                   kept_hit_CI95=[round(x, 4) for x in ci(kh)], removed_e_CI_width_pp=round(100 * (eci[1] - eci[0]), 2) if len(r) and eci[0] is not None else None)
        res['flag'] = ('TOO SHORT (n_days<14)' + ('; TOO THIN (CI>12pp)' if res['removed_e_CI_width_pp'] and res['removed_e_CI_width_pp'] > 12 else ''))
        for kk in (40, 50, 60):
            res[f'implied_{kk}leg_kept'] = round(res['kept_hit'] ** kk, 4); res[f'implied_{kk}leg_keepall'] = round(res['keepall_hit'] ** kk, 4)
            lo, hi = ci(kh); res[f'implied_{kk}leg_kept_CI95'] = [round(lo ** kk, 4), round(hi ** kk, 4)]
        res['by_day'] = {dd: dict(n_removed=int(rem[(d.legdate == dd).values].sum()), removed_hit=(round(float(d[(d.legdate == dd).values & rem].y.mean()), 3) if (rem & (d.legdate == dd).values).any() else None)) for dd in ds}
        out[nm] = res; ps.append((nm, p1))
    srt = sorted(ps, key=lambda x: x[1]); m = len(srt); prev = 0; holm = {}
    for i, (nm, p) in enumerate(srt): adj = min(1.0, max(prev, (m - i) * p)); holm[nm] = round(adj, 4); prev = adj
    for nm in FILT:
        r = out[nm]; r['holm_p'] = holm[nm]
        r['OOS_pass'] = bool(r['removed_e_pp'] is not None and r['removed_e_pp'] <= -3 and r['removed_e_CI95_pp'][1] is not None and r['removed_e_CI95_pp'][1] < 0 and holm[nm] < 0.05 and r['kept_hit'] > r['keepall_hit'])
        r['verdict'] = ('LEAD (capped: TOO SHORT)' if r['OOS_pass'] else 'NOT SUPPORTED OOS')
    return out
def partB():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
    d8 = [r for r in rows if r.get('slate_date') == '2026-12-08' and r.get('event') == 'accept_fill']
    res = {(x['ticker'], x['side']): x for x in json.load(open(os.path.join(H, 'exp214_dec08_settlement.json')))['unique_leg_results']}
    leg = {}
    for r in sorted(d8, key=lambda r: r['ts_pt']):
        for l in r['legs']: leg.setdefault((l['ticker'], l['side']), l)
    T = []
    for k, l in leg.items():
        x = res.get(k)
        if l['sport'] != 'cbb' or not x or x.get('hit') is None: continue
        mk = {'KXNCAAMBTOTAL': 'total', 'KXNCAAMBSPREAD': 'spread', 'KXNCAAMBGAME': 'moneyline'}.get(l['market'], l['market'])
        try: line = float(l.get('line')) if l.get('line') not in (None, '') else np.nan
        except Exception: line = np.nan
        T.append(dict(market=mk, side=l['side'], line=line, ask=l['side_ask'], gap8=(l['model_p'] - l['side_ask'] >= 0.08 - 1e-9), y=1.0 if x['hit'] else 0.0, game=l['game']))
    d = pd.DataFrame(T); out = dict(n_finalized_cbb_legs=int(len(d)), n_misses=int((d.y == 0).sum()), n_hit=int((d.y == 1).sum()), totals_over_n=int(((d.market == 'total') & (d.side == 'yes')).sum()), totals_over_misses=int((((d.market == 'total') & (d.side == 'yes')) & (d.y == 0)).sum()))
    for nm, f in FILT.items():
        rem = f(d).values.astype(bool); out[nm] = dict(removed=int(rem.sum()), misses_removed=int((d[rem].y == 0).sum()), hits_removed=int((d[rem].y == 1).sum()))
    return out
def partC():
    cases = json.load(open(os.path.join(H, 'eval_set', 'cases.json')))['cases']; os.makedirs(os.path.join(H, 'exp214_eval_decisions'), exist_ok=True); out = {}
    for nm in FILT:
        dec = {}
        for c in cases:
            mk = {'KXNCAAMBTOTAL': 'total', 'KXNCAAMBSPREAD': 'spread'}.get(c['family']); drop = False
            if c['sport'] == 'ncaab':
                suf = int(c['ticker'].split('-')[-1][re.search(r'\D*', c['ticker'].split('-')[-1]).end():] or 0) if mk else None
                line = suf - 0.5 if suf is not None else None
                if nm == 'F1_LOWLINE_OVER': drop = mk == 'total' and c['side'] == 'yes' and line is not None and line <= 122.5
                elif nm == 'F2_ALL_OVER': drop = mk == 'total' and c['side'] == 'yes'
                elif nm == 'F3_CBB_GAP8': drop = bool(c['gap8'])
                elif nm == 'F4_SMALL_MARGIN_NO': drop = mk == 'spread' and c['side'] == 'no' and line is not None and line <= 12.5
            dec[c['case_id']] = 'drop' if drop else 'keep'
        p = os.path.join(H, 'exp214_eval_decisions', f'{nm}.json'); json.dump(dec, open(p, 'w'), indent=0)
        r = json.loads(subprocess.run([sys.executable, os.path.join(H, 'eval_set', 'grade.py'), p, '--json'], capture_output=True, text=True).stdout)
        out[nm] = dict(dropped=[k for k, v in dec.items() if v == 'drop'], score=r['score'], verdict=r['verdict'])
    return out
def partD():
    from exp211_freeze_gap8 import boot_contrast
    F = json.load(open(os.path.join(H, 'exp211_IDEA281_dec08_gap8_list.json'))); res = {(x['ticker'], x['side']): x for x in json.load(open(os.path.join(H, 'exp214_dec08_settlement.json')))['unique_leg_results']}
    rows = []
    for l in F['legs']:
        x = res.get((l['ticker'], l['side']))
        if x and x.get('hit') is not None: rows.append(dict(game=l['game'], gap8=bool(l['gap8']), R278=bool(l['R278']), y=1.0 if x['hit'] else 0.0, e=(1.0 if x['hit'] else 0.0) - l['side_ask'] - (l.get('fee') or 0), sport=l['sport']))
    d = pd.DataFrame(rows); out = dict(label='INTERIM, descriptive, NOT the IDEA-281 look (needs final regrades on all 10 tickets)', n_legs_finalized=int(len(d)), of_unique=len(F['legs']), n_games=int(d.game.nunique()), by_sport=d.groupby('sport').size().to_dict())
    for flag in ('gap8', 'R278'):
        a = d[d[flag]]; b = d[~d[flag]]; pt, c = boot_contrast(d, flag)
        out[flag] = dict(n_flag=int(len(a)), n_rest=int(len(b)), flag_misses=int((a.y == 0).sum()), rest_misses=int((b.y == 0).sum()), flag_e_pp=round(100 * float(a.e.mean()), 2) if len(a) else None, rest_e_pp=round(100 * float(b.e.mean()), 2),
                         contrast_pp=pt, contrast_CI90=c, misses_removed=int((a.y == 0).sum()), total_misses=int((d.y == 0).sum()), hits_removed=int((a.y == 1).sum()),
                         precision=round(float((a.y == 0).mean()), 4) if len(a) else None, slate_base_miss=round(float((d.y == 0).mean()), 4))
    return out
if __name__ == '__main__':
    d, n0 = load_P(); out = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), tracker_graded_cbb_legs_before_P_filters=n0)
    out['A_oos_dec3_7'] = partA(d); out['B_dec8_in_sample'] = partB(); out['C_eval_gate'] = partC(); out['D_idea281_interim'] = partD()
    json.dump(out, open(os.path.join(H, 'exp214_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
