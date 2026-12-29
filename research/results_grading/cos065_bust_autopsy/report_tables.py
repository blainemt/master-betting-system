#!/usr/bin/env python3
"""Derive report tables from bust_catalog.csv / bucket_summary.csv (read-only) and write report_tables.json."""
import csv, json, collections, statistics
OUT = '.'
C = list(csv.DictReader(open('bust_catalog.csv')))
TX = list(csv.DictReader(open('tonight_misses_outside_ge80_catalog.csv')))
B = list(csv.DictReader(open('bucket_summary.csv')))
meta = json.load(open('bust_catalog.json'))['meta']
f = lambda x: float(x) if x not in ('', None) else None
H = [r for r in C if r['source_scope'] == 'historical']
T = [r for r in C if r['source_scope'] == 'dec23_tonight']
R = {}
def cnt(rows, key): return sum(1 for r in rows if key(r))
for lab, rows in (('historical', H), ('tonight', T), ('combined', C)):
    R[f'catalog_{lab}'] = dict(rows=len(rows),
        ge80_model=cnt(rows, lambda r: r['ge80_model'] == 'True'), ge80_market=cnt(rows, lambda r: r['ge80_market'] == 'True'),
        ge90_model=cnt(rows, lambda r: r['ge90_model'] == 'True'), ge90_market=cnt(rows, lambda r: r['ge90_market'] == 'True'),
        ge90_union=cnt(rows, lambda r: r['ge90_union'] == 'True'),
        ge80_model_p_strict=cnt(rows, lambda r: r['model_p'] != '' and float(r['model_p']) >= 0.8),
        ge90_model_p_strict=cnt(rows, lambda r: r['model_p'] != '' and float(r['model_p']) >= 0.9),
        exposure_union_qualifying=sum(int(r['ticket_exposure_count']) for r in rows),
        no_side=cnt(rows, lambda r: r['side'] == 'no'), yes_side=cnt(rows, lambda r: r['side'] == 'yes'))
R['tonight_outside'] = len(TX)
# rollups
GE80 = ('0.80-0.85', '0.85-0.90', '0.90-0.95', '0.95-1.00'); GE90 = ('0.90-0.95', '0.95-1.00')
def rollup(basis, keys):
    agg = collections.defaultdict(lambda: collections.Counter())
    w = collections.defaultdict(lambda: collections.defaultdict(list))
    for b in B:
        if b['bucket_basis'] != basis: continue
        k = tuple(b[x] for x in keys)
        for tn, S in (('80', GE80), ('90', GE90)):
            if b['bucket'] in S:
                agg[k]['g' + tn] += int(b['unique_graded']); agg[k]['b' + tn] += int(b['unique_busts'])
                agg[k]['tg' + tn] += int(b['ticket_leg_graded']); agg[k]['tb' + tn] += int(b['ticket_leg_busts'])
                if b['mean_model_hier']: w[k]['m' + tn].append((float(b['mean_model_hier']), int(b['n_unique_with_model'])))
                if b['mean_side_ask']: w[k]['a' + tn].append((float(b['mean_side_ask']), int(b['n_unique_with_ask'])))
    T80 = sum(v['b80'] for v in agg.values()); T90 = sum(v['b90'] for v in agg.values())
    TT80 = sum(v['tb80'] for v in agg.values()); TT90 = sum(v['tb90'] for v in agg.values())
    rows = []
    for k, v in agg.items():
        def wm(lst):
            n = sum(x[1] for x in lst); return round(sum(x[0] * x[1] for x in lst) / n, 4) if n else None
        hr80 = (v['g80'] - v['b80']) / v['g80'] if v['g80'] else None
        hr90 = (v['g90'] - v['b90']) / v['g90'] if v['g90'] else None
        rows.append(dict(zip(keys, k)) | dict(
            ge80_graded=v['g80'], ge80_busts=v['b80'], ge80_bust_rate=round(v['b80'] / v['g80'], 4) if v['g80'] else None,
            ge80_share=round(v['b80'] / T80, 4) if T80 else None,
            ge80_tl_graded=v['tg80'], ge80_tl_busts=v['tb80'], ge80_tl_share=round(v['tb80'] / TT80, 4) if TT80 else None,
            ge90_graded=v['g90'], ge90_busts=v['b90'], ge90_bust_rate=round(v['b90'] / v['g90'], 4) if v['g90'] else None,
            ge90_share=round(v['b90'] / T90, 4) if T90 else None,
            ge90_tl_busts=v['tb90'], ge90_tl_share=round(v['tb90'] / TT90, 4) if TT90 else None,
            ge80_mean_model=wm(w[k]['m80']), ge80_mean_ask=wm(w[k]['a80']),
            ge80_hit_rate=round(hr80, 4) if hr80 is not None else None,
            ge80_gap_vs_model=round(hr80 - wm(w[k]['m80']), 4) if (hr80 is not None and wm(w[k]['m80']) is not None) else None,
            ge80_gap_vs_ask=round(hr80 - wm(w[k]['a80']), 4) if (hr80 is not None and wm(w[k]['a80']) is not None) else None,
            ge90_hit_rate=round(hr90, 4) if hr90 is not None else None,
            ge90_mean_model=wm(w[k]['m90']), ge90_mean_ask=wm(w[k]['a90'])))
    return rows, dict(T80=T80, T90=T90, TT80=TT80, TT90=TT90)
for basis in ('market', 'model'):
    rows, tot = rollup(basis, ('sport', 'stat_type', 'side'))
    R[f'roll_sss_{basis}'] = dict(totals=tot, by_ge80=sorted(rows, key=lambda r: -r['ge80_busts']), by_ge90=sorted(rows, key=lambda r: -r['ge90_busts']))
    rows, tot = rollup(basis, ('sport', 'stat_type', 'side', 'bucket'))
    R[f'roll_bucket_{basis}'] = dict(totals=tot, by_ge80=sorted([r for r in rows if r['bucket'] in GE80], key=lambda r: -r['ge80_busts']),
                                    by_ge90=sorted([r for r in rows if r['bucket'] in GE90], key=lambda r: -r['ge90_busts']))
    for kk in (('side',), ('sport',)):
        rows, tot = rollup(basis, kk)
        R[f'roll_{"_" .join(kk).replace(" ","")}_{basis}'] = sorted(rows, key=lambda r: -r['ge80_busts'])
# failure modes
def fm(rows):
    n = len(rows)
    t = collections.Counter(x for r in rows for x in r['failure_mode_tags'].split(';') if x)
    return dict(n=n, tags={k: dict(count=v, share=round(v / n, 4)) for k, v in t.most_common()},
                sides=dict(collections.Counter(r['side'] for r in rows)))
R['fm_hist'] = fm(H)
R['fm_hist_ge90_union'] = fm([r for r in H if r['ge90_union'] == 'True'])
R['fm_hist_ge90_market'] = fm([r for r in H if r['ge90_market'] == 'True'])
R['fm_hist_ge90_model'] = fm([r for r in H if r['ge90_model'] == 'True'])
R['fm_tonight'] = fm(T)
no = [r for r in H if r['side'] == 'no' and r['stat_type'] not in ('ML',)]
def mclass(r):
    if r['bust_margin'] == '': return 'na'
    m = float(r['bust_margin'])
    return '0' if m == 0 else ('1' if m == 1 else '2+')
R['no_margin_hist'] = dict(collections.Counter(mclass(r) for r in no))
R['no_margin_by_stat'] = {}
for k in sorted(set((r['sport'], r['stat_type']) for r in no)):
    s = [r for r in no if (r['sport'], r['stat_type']) == k]
    R['no_margin_by_stat'][' '.join(k)] = dict(n=len(s), **collections.Counter(mclass(r) for r in s))
yes = [r for r in H if r['side'] == 'yes']
R['yes_margin_hist'] = dict(collections.Counter(('na' if r['bust_margin'] == '' else ('1' if float(r['bust_margin']) == 1 else ('2' if float(r['bust_margin']) == 2 else '3+'))) for r in yes))
R['yes_by_stat'] = collections.Counter(r['sport'] + ' ' + r['stat_type'] for r in yes).most_common()
R['exact_boundary_by_stat_line'] = collections.Counter(f"{r['sport']} {r['stat_type']} {r['line'].replace('.0','')}+ NO" for r in no if mclass(r) == '0').most_common(15)
R['lowcount'] = dict(n=cnt(H, lambda r: 'low_count_discrete_no_variance' in r['failure_mode_tags']),
                     exact=cnt(H, lambda r: 'low_count_discrete_no_variance' in r['failure_mode_tags'] and 'exact_boundary_inclusive_n_plus' in r['failure_mode_tags']),
                     by_stat=collections.Counter(r['sport'] + ' ' + r['stat_type'] for r in H if 'low_count_discrete_no_variance' in r['failure_mode_tags']).most_common())
R['tier_cross'] = {f'{a} | {b}': v for (a, b), v in collections.Counter((r['prob_tier_model'], r['prob_tier_market']) for r in H).most_common()}
g = [float(r['prob_gap_model_minus_ask']) for r in H if r['prob_gap_model_minus_ask'] != '']
R['gap'] = dict(n=len(g), mean=round(statistics.mean(g), 4), model_above_ask_by_gt3c=sum(1 for x in g if x > 0.03), model_below_ask_by_gt3c=sum(1 for x in g if x < -0.03))
R['actual_sources'] = dict(collections.Counter(r['actual_source'] or 'none' for r in H))
R['prot_rows'] = cnt(H, lambda r: 'PROT' in r['series'])
R['slate_range'] = [min(r['slate_date'] for r in H), max(r['slate_date'] for r in H)]
R['meta'] = meta
json.dump(R, open('report_tables.json', 'w'), indent=1, default=str)
print('ok')
