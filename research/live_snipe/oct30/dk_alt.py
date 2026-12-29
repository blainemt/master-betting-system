# DK ALT-LINE parlay: soft alt 'X+' floors, Model>=88% (incumbent eligibility: exp min>=28, |spread|<=10.5, assists only if >=93%),
# one leg per game (no same-game correlation), up to 8 legs, ranked by Model. Price proxy = Kalshi ask (DK price must be confirmed).
import json,math,sys
sys.argv=[sys.argv[0]]+sys.argv[1:]
exec(open('build.py').read().split('pool=sorted')[0])
P=sorted([r for r in d['rows'] if ok(r,.88)],key=lambda r:-r['model'])
legs=[];g=set();pl=set()
for r in P:
    if r['event_id'] in g or r['player'] in pl: continue
    legs.append(r);g.add(r['event_id']);pl.add(r['player'])
    if len(legs)==8: break
pa=math.prod(r['yes_ask'] for r in legs);jm=math.prod(r['model'] for r in legs)
out=dict(legs=[dict(player=r['player'],game=r['game'],start_pt=r['start_pt'],leg=r['strike'],model=r['model'],book_nb=r.get('book_nb'),kalshi_ask=r['yes_ask'],ticker=r['ticker']) for r in legs],joint_model=jm,proxy_mult=1/pa,stake=2.5)
json.dump(out,open('dk_alt.json','w'),indent=1)
print('DK ALT',len(legs),'joint %.1f%% proxy mult %.2fx payout $%.2f'%(jm*100,1/pa,2.5/pa))
for l in out['legs']: print('  ',l['game'],l['start_pt'],l['player'],l['leg'],'%.1f%%'%(l['model']*100),l['kalshi_ask'])
