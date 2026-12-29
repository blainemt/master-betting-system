#!/usr/bin/env python3
"""Print compact tables from results.json (CLA-166)."""
import json, sys
SUF = sys.argv[1] if len(sys.argv) > 1 else ''
R = json.load(open('/workspace/master-betting/research/claude_architect/reports/CLA-166_scripts/results' + SUF + '.json'))
if 'feature_mean_by_season_raw' in R:
    print('feature means raw', R['feature_mean_by_season_raw'])
if 'feature_mean_by_season_centred' in R:
    print('feature means centred', R['feature_mean_by_season_centred'])


def f(x, n=4):
    if x is None:
        return 'na'
    try:
        return ('%.' + str(n) + 'f') % x
    except Exception:
        return str(x)


print('== OVERALL (delta Brier x1e4, z) ==')
for mk, t in R['overall'].items():
    for k, v in t.items():
        print(mk, k, 'n', v['n'], 'brier_base', f(v['brier_base']), 'dB(1e-4)', f(v['d_brier'] * 1e4, 2), 'z', f(v['z_brier'], 2), 'dLL(1e-4)', f(v['d_logloss'] * 1e4, 2), 'z', f(v['z_ll'], 2))
print('== LOCK ZONE own selection ==')
for mk, t in R['lock'].items():
    for side, u in t.items():
        for a, v in u.items():
            if a in ('on_B0_set', 'equal_count_topN'):
                continue
            if v.get('n', 0) == 0:
                continue
            print(mk, side, a, 'n', v['n'], 'pred', f(v['pred']), 'hit', f(v['hit']), 'resid', f(v['resid']), 'se', f(v['se']))
        if 'on_B0_set' in u:
            for a, v in u['on_B0_set'].items():
                print(mk, side, 'onB0set', a, 'n', v['n'], 'dB(1e-4)', f(v['d_brier'] * 1e4, 2), 'z', f(v['z_brier'], 2))
            print(mk, side, 'eqN', ' '.join('%s:%s' % (a, f(v['hit'])) for a, v in u['equal_count_topN'].items()), 'N', u['equal_count_topN']['B0']['n'])
print('== BUCKETS ==')
for mk, t in R['buckets'].items():
    for side, u in t.items():
        for nm in ('q5_chsum', 'pitcher_tercile', 'opp_tercile', 'cell_p3o', 'x_tail'):
            print(mk, side, nm, ' | '.join('b%d n%d p%s h%s r%s z%s' % (b['bin'], b['n'], f(b['pred'], 3), f(b['hit'], 3), f(b['resid'], 3), f(b['z'], 1)) for b in u[nm]))
        for nm in ('by_season_hh', 'by_season_ll'):
            for y, bl in u[nm].items():
                print(mk, side, nm, y, ' | '.join('b%d n%d p%s h%s r%s z%s' % (b['bin'], b['n'], f(b['pred'], 3), f(b['hit'], 3), f(b['resid'], 3), f(b['z'], 1)) for b in bl))
print('== STAR FLOORS K ==')
sfk = R['star_floors_K']
for a, v in sfk['all'].items():
    if v.get('n', 0):
        print('star', a, 'n', v['n'], 'pred', f(v['pred']), 'hit', f(v['hit']), 'resid', f(v['resid']), 'se', f(v['se']))
for nm in ('q5', 'opp_tercile', 'pitcher_tercile'):
    print('star', nm, ' | '.join('b%d n%d p%s h%s r%s z%s' % (b['bin'], b['n'], f(b['pred'], 3), f(b['hit'], 3), f(b['resid'], 3), f(b['z'], 1)) for b in sfk[nm]))
for rr, bl in sfk['by_rung'].items():
    print('star rung', rr, ' | '.join('b%d n%d p%s h%s r%s' % (b['bin'], b['n'], f(b['pred'], 3), f(b['hit'], 3), f(b['resid'], 3)) for b in bl))
print('== RIGHT TAIL K ==')
for rr, u in R['right_tail_K'].items():
    print(rr, 'q5', ' | '.join('b%d n%d p%s h%s r%s z%s' % (b['bin'], b['n'], f(b['pred'], 3), f(b['hit'], 3), f(b['resid'], 3), f(b['z'], 1)) for b in u['q5']))
    print(rr, 'cell', ' | '.join('b%d n%d p%s h%s r%s z%s' % (b['bin'], b['n'], f(b['pred'], 3), f(b['hit'], 3), f(b['resid'], 3), f(b['z'], 1)) for b in u['cell']))
    print(rr, 'B0CI dB(1e-4)', f(u['cmp_B0CI']['d_brier'] * 1e4, 2), 'z', f(u['cmp_B0CI']['z_brier'], 2), 'B1CI vs B1', f(u['cmp_B1CI_vs_B1']['d_brier'] * 1e4, 2), 'z', f(u['cmp_B1CI_vs_B1']['z_brier'], 2))
print('== PER RUNG K ==')
for rr, u in R['per_rung_K'].items():
    print(rr, 'rate', f(u['base_rate'], 3), 'B0CI dB', f(u['B0CI']['d_brier'] * 1e4, 2), 'z', f(u['B0CI']['z_brier'], 2), 'B1CI-B1 dB', f(u['B1CI_vs_B1']['d_brier'] * 1e4, 2), 'z', f(u['B1CI_vs_B1']['z_brier'], 2))
print('== KALSHI ==')
K = R['kalshi']
print(dict((k, K[k]) for k in ('quotes', 'matched', 'width_le5', 'quote_after_tip', 'n_legs', 'dates', 'date_min', 'date_max')))
for side in ('floors', 'ceilings'):
    for nm, bl in K[side].items():
        print(side, nm, ' | '.join('b%d n%d d%d ask%s mid%s hit%s h-m%s z%s' % (b['bin'], b['n'], b['dates'], f(b['ask'], 3), f(b['mid'], 3), f(b['hit'], 3), f(b['hit_minus_mid'], 3), f(b['z'], 1)) for b in bl))
print('all chsum', ' | '.join('b%d n%d mid%s hit%s h-m%s z%s' % (b['bin'], b['n'], f(b['mid'], 3), f(b['hit'], 3), f(b['hit_minus_mid'], 3), f(b['z'], 1)) for b in K['all_legs']['chsum_tercile']))
for s, u in K['offset_slopes'].items():
    print('slopes', s, ' | '.join('%s b%s se%s z%s' % (k, f(v.get('beta_per_sd'), 3), f(v.get('se'), 3), f(v.get('z'), 2)) for k, v in u.items()), 'n', list(u.values())[0].get('n'))
print('wf split cut', K['wf_2026_split']['cut'])
for k, v in K['wf_2026_split']['res'].items():
    print('wf', k, 'n', v['n'], 'brier_mid', f(v['brier_mid'], 5), 'dB(1e-4)', f(v['d_brier'] * 1e4, 2), 'se', f((v['se'] or 0) * 1e4, 2), 'coef', [round(c, 3) for c in v['coef']])
print('model_vs_mid', K['model_vs_mid'])
