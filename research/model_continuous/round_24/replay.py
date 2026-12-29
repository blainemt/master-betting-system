#!/usr/bin/env python3
"""Paper-only replay of v15 planner over frozen pools, then exact-side grades."""
import ast, copy, gzip, hashlib, itertools, json, math, random, sys
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05'
sys.path[:0]=[str(ROOT),str(BASE)]
import _single_game_dp_v1 as dp
from engine.alt_ladder import cal_prob
P=json.loads((ROOT/'data/engine/alt_ladder_v1.json').read_text())
# Snapshot the unchanged haircut bands once; the optimizer otherwise rereads the file
# for every DP candidate. This is exactly haircut(product, n) for the snapshot.
HP=ROOT/'data/iteration/kalshi_combo_haircut_v1.json'
HB=json.loads(HP.read_text())['bands']
assert all(dp.haircut(.5,n)==max(1,HB[k]['ratio']) for n,k in [(1,'le20'),(21,'gt20')])
dp.haircut=lambda product,n:max(1,HB['gt20' if n>20 else 'le20']['ratio'])
assert P['leg_prob']['nba|prop']['w']==.13 and P['leg_prob']['nhl|prop']['w']==.35
assert all(P['leg_prob'][s+'|prop']['model_cap']==.95 for s in ('nba','nhl'))
source=BASE/'_build_day_v15.py'; tree=ast.parse(source.read_text())
# Execute only the planner and its eligibility function, not the builder's live I/O.
nodes=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ('elig_v11','plan')]
class B: TARGETS=[('PAPER_T100',100.),('PAPER_T250',250.),('PAPER_T500',500.)]
class V: pass
v6=V();v6.AUDIT=[]
def make_ticket(legs,tag,target):
 return {'tag':tag,'target_multiple':target,'status':'paper_ticket','legs':legs,'multiple_after_haircut_and_fee':dp.mult_after(legs)}
ns=dict(itertools=itertools,math=math,dp=dp,b=B(),v6=v6,PLAN={},make_ticket=make_ticket)
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),ns)
def valid(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def transform(c,on):
 c=copy.copy(c);p=c.get('model_p');a=c.get('ask')
 if not valid(p) or not 0<=p<=1 or not valid(a) or not 0<a<1: return None
 c['raw_p']=p
 if on and c.get('league') in ('nba','nhl') and str(c.get('market','')).startswith('PROP:'):
  if c['league']=='nhl' and c['market']=='PROP:player_points' and c.get('side')=='no' and p<.95: q=p
  else:q=cal_prob(p,a,c['league'],c['market'],P)
  if not valid(q) or not 0<=q<=1:return None
  c['model_p']=q
 return c
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def build():
 inputs={str(source.relative_to(ROOT)):digest(source),str((BASE/'_single_game_dp_v1.py').relative_to(ROOT)):digest(BASE/'_single_game_dp_v1.py'),'data/engine/alt_ladder_v1.json':digest(ROOT/'data/engine/alt_ladder_v1.json'),'engine/alt_ladder.py':digest(ROOT/'engine/alt_ladder.py'),'engine/combo_haircut.py':digest(ROOT/'engine/combo_haircut.py'),'data/iteration/kalshi_combo_haircut_v1.json':digest(HP)}
 selections={}; exclusions={}
 for day in sorted((BASE/'days').glob('2026-*')):
  if day.name>'2026-11-27':continue
  cp=day/'candidates.json.gz';gps=sorted(day.glob('leg_grades_*.json.gz'))
  if not cp.exists() or not gps:continue
  gp=gps[-1];inputs[str(cp.relative_to(ROOT))]=digest(cp);inputs[str(gp.relative_to(ROOT))]=digest(gp)
  with gzip.open(cp,'rt') as f: pool=json.load(f)['candidates_included']
  selections[day.name]={};exclusions[day.name]={}
  for on in (False,True):
   name='on' if on else 'off';out=[transform(c,on) for c in pool];exclusions[day.name][name]=sum(c is None for c in out);out=[c for c in out if c is not None]
   ns['PLAN']={};v6.AUDIT=[];ns['plan'](out)
   selections[day.name][name]=ns['PLAN']
   print(day.name,name,'tickets',sum(x['status']=='paper_ticket' for x in ns['PLAN'].values()),flush=True)
 (OUT/'selections.json').write_text(json.dumps({'inputs_sha256':inputs,'invalid':exclusions,'days':selections},sort_keys=True)+'\n')
def score():
 data=json.loads((OUT/'selections.json').read_text()); byside={'off':[],'on':[]}; tickets={'off':[],'on':[]}; join=defaultdict(int)
 for day,variants in data['days'].items():
  gp=sorted((BASE/'days'/day).glob('leg_grades_*.json.gz'))[-1]
  assert digest(gp)==data['inputs_sha256'][str(gp.relative_to(ROOT))]
  with gzip.open(gp,'rt') as f: gg=json.load(f)
  index=defaultdict(list)
  for g in gg:index[(g.get('ticker'),g.get('side'))].append(g.get('grade'))
  for mode,plans in variants.items():
   for t in plans.values():
    if t['status']!='paper_ticket':continue
    ys=[]
    for c in t['legs']:
     grades=index[(c['ticker'],c['side'])]; unique=set(grades)
     state='missing' if not grades else 'ambiguous' if len(unique)>1 else next(iter(unique))
     join[mode+':'+str(state)]+=1
     if state in ('win','loss'):
      r={'date':day,'ticker':c['ticker'],'side':c['side'],'game':str(c['event_id']),'league':c['league'],'market':c['market'],'p':c['model_p'],'raw_p':c['raw_p'],'ask':c['ask'],'y':int(state=='win')}
      byside[mode].append(r);ys.append(r['y'])
     else:ys.append(None)
    tickets[mode].append({'date':day,'legs':len(ys),'graded':all(y is not None for y in ys),'win':all(ys) if all(y is not None for y in ys) else None})
 def summarize(rows):
  dates=sorted({x['date'] for x in rows});games={(x['date'],x['league'],x['game']) for x in rows}; n=len(rows)
  if not n:return {'n':0,'dates':0,'games':0}
  def losses(x):
   p,a,y=x['p'],x['ask'],x['y'];q=min(.999,max(.001,p));b=min(.999,max(.001,a))
   return ((p-y)**2-(a-y)**2,-(y*math.log(q)+(1-y)*math.log1p(-q))+(y*math.log(b)+(1-y)*math.log1p(-b)))
  groups={d:[losses(x) for x in rows if x['date']==d] for d in dates};agg={d:(len(v),sum(t[0] for t in v),sum(t[1] for t in v)) for d,v in groups.items()}
  rng=random.Random(24);bs=[[],[]]
  if len(dates)>1:
   for _ in range(10000):
    a=[agg[rng.choice(dates)] for _ in dates];den=sum(z[0] for z in a)
    for j in range(2):bs[j].append(sum(z[j+1] for z in a)/den)
  ci=[([sorted(x)[249],sorted(x)[9749]] if x else None) for x in bs]
  return {'n':n,'dates':len(dates),'games':len(games),'hits':sum(x['y'] for x in rows),'mean_p':sum(x['p'] for x in rows)/n,'mean_ask':sum(x['ask'] for x in rows)/n,'brier_minus_ask':sum(v[1] for v in agg.values())/n,'brier_ci':ci[0],'ll_minus_ask':sum(v[2] for v in agg.values())/n,'ll_ci':ci[1]}
 def key(x):return (x['date'],x['ticker'],x['side'])
 sets={m:{key(r) for r in rows} for m,rows in byside.items()};common=sets['off']&sets['on'];union=sets['off']|sets['on']
 result={'input_hashes':data['inputs_sha256'],'invalid_inputs':data['invalid'],'join_states':dict(join),'date_count':len(data['days']),'ticket_summary':{},'cohort':{},'unique':{'off':len(sets['off']),'on':len(sets['on']),'intersection':len(common),'union':len(union),'games':len({(r['date'],r['league'],r['game']) for rows in byside.values() for r in rows}),'dates':len({r['date'] for rows in byside.values() for r in rows})}}
 for m in ('off','on'):
  ts=tickets[m];result['ticket_summary'][m]={'tickets':len(ts),'fully_graded':sum(t['graded'] for t in ts),'wins':sum(t['win'] is True for t in ts),'legs_selected':sum(t['legs'] for t in ts)}
  result['cohort'][m]={}
  for sport in ('nba','nhl','nfl'):
   rows=[r for r in byside[m] if r['league']==sport and r['market'].startswith('PROP:')]
   result['cohort'][m][sport]={'all_selected':summarize(rows),'common':summarize([r for r in rows if key(r) in common])}
   if sport=='nhl':result['cohort'][m][sport]['points_no']=summarize([r for r in rows if r['market']=='PROP:player_points' and r['side']=='no'])
 (OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k not in ('input_hashes','invalid_inputs')},indent=2))
if __name__=='__main__':
 if sys.argv[1]=='build':build()
 elif sys.argv[1]=='score':score()
