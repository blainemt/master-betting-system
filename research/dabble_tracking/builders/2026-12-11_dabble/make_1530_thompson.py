import json, copy, math, sys, collections
sys.path.insert(0, 'board')
from slip_estimator import estimate_slip, leg_multiplier
S = 'slips/'
src = json.load(open(S + '2026-12-10_dabble16_1530.json'))
d = copy.deepcopy(src)
tt = [a for a in d['alternates'] if a['player'] == 'Tage Thompson']
assert len(tt) == 1
tt = copy.deepcopy(tt[0])
idx = [i for i, l in enumerate(d['legs']) if l['player'] == 'Bilal Coulibaly']
assert len(idx) == 1
i = idx[0]
coul = d['legs'][i]
tt['flags'] = [f for f in tt['flags']]
tt['flags'].append("delivered leg: replaced Bilal Coulibaly (WSH) 3-pointers made More 0.5 (57.8%) when Grok Bot delivered 1530 to Blaine about 3:30 PM PT Dec 10")
tt['replaces'] = ['Bilal Coulibaly']
d['legs'][i] = tt
# legality
pairs = collections.Counter((l['team'], l['stat']) for l in d['legs'])
dup = [k for k, v in pairs.items() if v > 1]
assert not dup, dup
assert sum(1 for l in d['legs'] if l['team'] == 'BUF' and l['stat'] == 'points') == 1
assert len(d['legs']) == 16 and len({l['player'] for l in d['legs']}) == 16
# same full leg fields
ks = [set(l) for l in d['legs']]
print('thompson keys missing vs hutson:', sorted(set(d['legs'][0]) - set(tt)))
print('thompson extra keys:', sorted(set(tt) - set(d['legs'][0])))
jp = math.prod(l['p_est'] for l in d['legs'])
est = estimate_slip([{'decimal': l['dabble_decimal_at_delivery']} for l in d['legs']])
for l in d['legs']:
    m = leg_multiplier(l['dabble_decimal_at_delivery'])[0]
    if abs(m - l['est_multiplier']) > 1e-9: print('mult mismatch', l['player'], m, l['est_multiplier'])
d['slip_id'] = '2026-12-10_dabble16_1530_thompson'
d['title'] = 'Dec 10 Dabble 16 (1530 with Coulibaly -> Tage Thompson; DELIVERED by Grok Bot)'
d['cohort'] = 'delivered'
d['delivered'] = True
d['held_for_review'] = False
d['exclude_from_grading'] = False
d['delivered_by'] = 'Grok Bot, about 3:30 PM PT Dec 10 2026'
d['derived_from'] = '2026-12-10_dabble16_1530'
d['placed_status'] = 'delivered to Blaine by Grok Bot (placement not confirmed in this file)'
d['joint_p_est_independent'] = jp
d['estimate'] = est
d['estimate_1530'] = src['estimate']
d['joint_p_est_independent_1530'] = src['joint_p_est_independent']
d['legs_ge80_model'] = sum(1 for l in d['legs'] if (l.get('model_p') or 0) >= 0.8)
d['legs_ge80_p_est'] = sum(1 for l in d['legs'] if l['p_est'] >= 0.8)
d['alternates'] = [a for a in d['alternates'] if a['player'] != 'Tage Thompson'] + [dict(copy.deepcopy(coul), replaces=['Tage Thompson'], backup_note='leg removed from 1530 when Thompson was swapped in')]
d['supersedes'] = src.get('supersedes')
d['revision_note'] = 'Delivered version of 1530: Bilal Coulibaly (WSH) 3-pointers made More 0.5 (57.8%) replaced by backup Tage Thompson (BUF) points More 0.5 (63.9%, dec 1.54, offered at the 3:28 PM PT feed). All other 15 legs unchanged from 1530. 1530 left unchanged.'
d['hold_note'] = 'Delivered to Blaine by Grok Bot about 3:30 PM PT Dec 10 2026; recorded Dec 11 AM PT.'
d['legality_check'] = 'OK: no duplicate (team, stat) among 16 legs; exactly one BUF points leg (Thompson); McDavid is EDM assists.'
mt = collections.Counter(f"{l['league']} {l['stat']}" for l in d['legs'])
d['concentration_note'] = f"{sum(1 for l in d['legs'] if l['league']=='nba' and l['stat']=='threes')} of 16 legs are nba threes (across {len({l['short'] for l in d['legs'] if l['league']=='nba' and l['stat']=='threes'})} games): that block is largely one correlated bet; mixed NBA/NHL otherwise."
json.dump(d, open(S + '2026-12-10_dabble16_1530_thompson.json', 'w'), indent=1, ensure_ascii=False)
print('joint', jp, 'src joint', src['joint_p_est_independent'])
print(json.dumps(est))
print(mt)
for l in d['legs']: print(l['player'], l['team'], l['stat'], l['side'], l['line'], l['p_est'], l['dabble_decimal_at_delivery'], l['est_multiplier'])
