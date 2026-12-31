import json, sys
sys.path.insert(0,'.')
from research.live_snipe import ordered_ladder as ol, leg_policy_v2 as v
for t in ('new','flagsoff'):
    d=json.load(open('research/ops/gb228/dry/%s.json'%t))
    seen={}
    for r in d['rungs']:
        for l in r['legs']: seen.setdefault((l['ticker'],l['side']),l)
    cfg=v.load_cfg()
    print(t, len(seen))
    for k,l in seen.items():
        print('  ', k[0], 'problem=', ol.problem(l,cfg), 'mp', l.get('model_p'), 'cal', l.get('cal_p'), 'sharp', l.get('sharp_p'))
    print('  keys wave:', [k for k in d.get('wave_controls',{})][:20] if isinstance(d.get('wave_controls'),dict) else type(d.get('wave_controls')))
