import json,sys
R=json.load(open('research/model_continuous/nfl_alt_dispersion_2026-12-04/results.json'))
def f(c): return f"n={c['n']} g={c.get('games')} p={c.get('p')} hit={c.get('hit')} gap={c.get('gap'):+.4f} [{c.get('lo'):+.4f},{c.get('hi'):+.4f}] p2={c.get('p2'):.3f} holm={c.get('holm')}" if c.get('n') else 'n=0'
def cs(c): return f"{c['pt']:+.4f} [{c['lo']:+.4f},{c['hi']:+.4f}]" if c else '-'
print('COVERAGE',json.dumps(R['coverage']))
print('== F1');
for k,v in R['F1'].items(): print(k,f(v))
print('== LOSS (own sets) / PAIRED common set')
for k,v in R['loss'].items(): print(k,round(v['brier'],4),round(v['logloss'],4),'| paired',round(R['paired_loss'][k]['brier'],4),round(R['paired_loss'][k]['logloss'],4),'n_common',R['paired_loss'][k.split('|')[0]+'|n_common'])
print('matched k123',R['matched_k123'])
for sec in ['dist','lbucket']:
    print('==',sec)
    for k,v in R[sec].items():
        print(k); [print('   ',kk,f(c)) for kk,c in v.items()]
print('== sens')
for vn,v in R['sens'].items():
    print(vn); [print('  ',k,f(c)) for k,c in v.items()]
for vn in ['primary','S-DNP']:
    print('=====',vn)
    for k,v in R['rungs'][vn].items():
        if 'ASK_ONLY' in k:
            print(k,'n',v['n'],'g',v['games'],'hit',round(v['hit'],4),'ask',round(v['mean_ask'],4),'R',cs(v),'hit-ask',cs(v['hit_minus_ask']));continue
        print(k,'n_pm80',v['n_pm80'],'g',v['games'])
        if v['n_pm80']: print('   gap_pm',cs(v['gap_pm']),'hit-ask',cs(v['hit_minus_ask']),'hit',round(v['hit'],4),'p',round(v['mean_p'],4),'ask',round(v['mean_ask'],4))
        if 'd_brier_vs_ask' in v: print('   dBrier vs ask(n=%d)'%v['n_ask80'],cs(v['d_brier_vs_ask']),'dLL',cs(v['d_logloss_vs_ask']))
        print('   PASS n',v['n_pass'],'g',v['pass_games'], ('R '+cs(v['pass'])+' roi '+cs(v['pass']['roi'])+' hit %.3f ask %.3f p %.3f p_one %.3f holm %s'%(v['pass']['hit'],v['pass']['mean_ask'],v['pass']['mean_p'],v['pass']['p_one'],v['pass'].get('holm'))) if 'pass' in v else '')
print(R['F2'])
