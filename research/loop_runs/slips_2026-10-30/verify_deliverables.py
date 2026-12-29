import sys
sys.dont_write_bytecode=True
import json,math,itertools
from pathlib import Path
from datetime import datetime,timezone
OUT=Path(__file__).parent;ROOT=OUT.parents[2];sys.path.insert(0,str(ROOT))
from models.v2.runtime import probabilities
from models.harness import norm_name
from engine.injury_gate import load

def main():
 now=datetime.now(timezone.utc);gate=load(now);d=json.loads((OUT/'slips.json').read_text());f=json.loads((OUT/'prizepicks_flex.json').read_text());checks=[]
 for name in ['standard','goblin_scenario']:
  x=f[name];legs=x['legs'];s=x['score'];assert len(legs)==6;assert len({norm_name(r['player']) for r in legs})==6;assert len({r['game'] for r in legs})==6
  exact=[0.]*7
  for mask in itertools.product((0,1),repeat=6):exact[sum(mask)]+=math.prod(r['calibrated'] if bit else 1-r['calibrated'] for r,bit in zip(legs,mask))
  assert all(abs(a-b)<1e-12 for a,b in zip(exact,s['success_count_probabilities']));assert abs(sum(exact)-1)<1e-12
  for r in legs:
   assert gate.annotate(r).get('injury_soft_ok'),r['player'];assert datetime.fromisoformat(r['start_utc'])>now
   m=probabilities(r['league'],'2026-10-30',r['player'],'player_'+r['stat'],r['line']);assert m is not None and not m.get('saturated') and not m.get('rejected');assert abs(m[r['side']]-r['model'])<1e-10,(r['player'],m,r['model'])
  assert f['conditional_stake']+f['reserve']==f['bankroll'];assert s['stake']==20
  checks.append(name+': 6 distinct players/games, current exact-line raw probability, strict injury gate, 64-outcome enumeration agrees with DP, sum=1')
 ppnames={norm_name(r['player']) for r in f['standard']['legs']};dk_names=set()
 for name in ['alt','regular']:
  x=d['draftkings'][name];legs=x['legs'];assert len(legs)<=8;assert len({norm_name(r['player']) for r in legs})==len(legs);assert len({r['game'] for r in legs})==len(legs)
  for r in legs:
   assert gate.annotate(r).get('injury_soft_ok');assert norm_name(r['player']) not in ppnames;assert norm_name(r['player']) not in dk_names;dk_names.add(norm_name(r['player']))
  p=math.prod(r['calibrated'] for r in legs);assert abs(p-x['independent_model_score_hit'])<1e-12
  cost=math.prod(r['yes_ask'] if name=='alt' else r['proxy_ask'] for r in legs);assert abs(cost-x['proxy_joint_price'])<1e-12;assert abs(x['ev_per_dollar']-(p/cost-1))<1e-12
  checks.append(name+': <=8 legs, distinct games/players, no cross-ticket player repeats with standard PP, strict injury gate, independent product/price/EV verified')
 for file in ['PRIZEPICKS_FLEX.md','SLIPS.md','slips.json','STATUS.md']:assert (OUT/file).stat().st_size>0
 result=dict(status='PASS',at=now.isoformat(),checks=checks,scope='mathematical and data-integrity checks only; not evidence of prediction accuracy or offer availability')
 (OUT/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
