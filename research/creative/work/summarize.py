import json
R=json.load(open('research/creative/work/sweep_results.json'))
def f(s):
    if not s or s.get('n',0)==0: return 'n=0'
    return f"n={s['n']} hit={s['hit']:.3f} pr={s['price']:.3f} gap={s['gap']:+.3f}[{s['lo']:+.3f},{s['hi']:+.3f}]"
def fd(d):
    if not d or d.get('diff') is None: return ''
    return f"diff={d['diff']:+.3f}[{d.get('lo',float('nan')):+.3f},{d.get('hi',float('nan')):+.3f}] p={d['p']:.3f}"
print('=== A shape ===')
for r in R['A_shape']:
    print(r['band'], r['league'], r['mtype'], '| YL', f(r.get('yes_low')), '| NH', f(r.get('no_high')), '|', fd(r.get('diff_nohigh_minus_yeslow')))
print('=== B direction ===')
for r in R['B_direction']:
    print(r['band'], r['lean'], r['league'], r['kind'], '| AL', f(r['aligned']), '| OP', f(r['opposed']), '|', fd(r.get('diff_aligned_minus_opposed')))
    for lab in ['strength_weak','strength_strong']:
        if lab in r: print('     ', lab, 'AL', f(r[lab]['aligned']), 'OP', f(r[lab]['opposed']), fd(r[lab]['diff']))
    for mt,v in r.get('by_market',{}).items():
        print('      ', mt, 'AL', f(v['aligned']), 'OP', f(v['opposed']), fd(v['diff']))
print('=== C lean quality ===')
for r in R['C_lean_quality']:
    print(r['league'], r['mtype'], r['lean'], 'n', r['n'], 'acc %.3f [%.3f,%.3f]'%(r['acc'],r['lo'],r['hi']), 'mkt fav %.3f'%r['market_fav_acc'])
print('=== D distance ===')
for r in R['D_distance']:
    print(r['lean'], r['league'], r['kind'], r['strength'], r['dist'], 'aligned' if r['aligned'] else 'opposed', f(r))
print('=== E model edge ===')
for r in R['E_model_edge']:
    print(r['league'], r['edge'], r['aligned'], f(r))
print('=== F fragility ===')
for r in R['F_fragility']:
    if 'selection_rules' in r:
        for k,v in r['selection_rules'].items(): print('  ', k, f(v), 'YL share', round(v['yes_low_share'],2))
    elif 'shape2' in r: print(r['shape2'], r['frag'], f(r))
    else: print(json.dumps(r)[:600])
print('=== G ladder up ===')
for r in R['G_ladder_up']: print(json.dumps(r))
print('=== H prot ===')
for r in R['H_prot_ladder']: print(r['league'], r['prot'], r['side'], f(r))
print('=== I placed ===')
for r in R['I_placed']:
    if 'yes' in r: print(r['band'], r['sport'], r['mtype'], '| YES', f(r['yes']), '| NO', f(r['no']), '|', fd(r['diff_no_minus_yes']))
    else: print(r['band'], r['sport'], 'prot', r['prot'], r['side'], f(r))
print('=== J ==='); print(json.dumps(R['J_placed_miss_causes'])[:1500])
print('=== K ==='); print(json.dumps(R['K_placed_lean']))
print('=== N ncaab ===')
for r in R['N_ncaab']['rows']:
    print(r['band'], r['family'], '| YL', f(r.get('yes_low')), '| NH', f(r.get('no_high')), '|', fd(r.get('diff')))
    for lc in ['lean_model','lean_mkt']:
        if lc in r:
            print('    ', lc, 'AL', f(r[lc]['aligned']), 'OP', f(r[lc]['opposed']), fd(r[lc]['diff']))
            for lab in ['weak','strong']:
                if lab in r[lc]: print('       ', lab, 'AL', f(r[lc][lab]['aligned']), 'OP', f(r[lc][lab]['opposed']), fd(r[lc][lab]['diff']))
    for k,v in r.items():
        if k.endswith('_al') or k.endswith('_op'): print('     ', k, f(v))
print(R['hist_gamelines_coverage'])
print('=== BK book ===')
for r in R['BK_book_alts']:
    print(r['band'], r['market'], '| YL', f(r.get('yes_low')), '| NH', f(r.get('no_high')), '| AL', f(r.get('aligned')), '| OP', f(r.get('opposed')), '|', fd(r.get('diff')))
    if 'lean_model' in r: print('     lean AL', f(r['lean_model']['aligned']), 'OP', f(r['lean_model']['opposed']), fd(r['lean_model']['diff']))
    for sh in ['YES_low','NO_high']:
        if sh in r: print('    ', sh, f(r[sh]))
