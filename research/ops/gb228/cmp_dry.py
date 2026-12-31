import json, collections, sys
def load(t): return json.load(open('research/ops/gb228/dry/%s.json' % t))
for t in ('new2','flagsoff2'):
    d=load(t)
    st=collections.Counter(x.get('stage') for x in d.get('pool_dropped',[]))
    print(t, dict(st))
    imp=[x for x in d.get('pool_dropped',[]) if any('implausible' in r for r in x.get('reasons') or [])]
    print('  implausible', len(imp))
    for x in imp[:20]: print('   ', x['ticker'], x['side'], [r for r in x['reasons'] if 'implaus' in r][:2], [r for r in x['reasons'] if 'implaus' not in r][:2])
    top=d['rungs'][-1]
    print('  top legs', [(l['ticker'], l['side'], l.get('model_p'), (l.get('model_gate') or {}).get('recal_p'), l.get('side_ask')) for l in top['legs']])
    allk=set()
    for r in d['rungs']:
        for l in r['legs']: allk.add((l['ticker'],l['side']))
    print('  distinct legs used', len(allk))
    # canonical consistency on every rung leg
    bad=[(l['ticker'], l.get('model_p'), (l.get('model_gate') or {}).get('recal_p')) for r in d['rungs'] for l in r['legs']
         if l.get('model_gate') and abs((l.get('model_p') or 0)-((l['model_gate'].get('recal_p') if l['model_gate'].get('recal_p') is not None else l['model_gate'].get('model_p')) or 0))>1e-6]
    print('  legs where saved model_p != gate prob:', len(bad), bad[:5])
