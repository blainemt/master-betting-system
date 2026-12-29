from pathlib import Path
import os, sys, json, shutil, subprocess, math, collections
from cbb_haircut import favourites, classification
D=Path(__file__).resolve().parent; S=D/'sandbox_c'; S.mkdir(exist_ok=True)
L=Path('/workspace/master-betting/research/live_snipe/dec03_hp')
for name in ['pool.json','cbbpool.json','bad_teams.txt','guards.py','inj_base_pull.json','rfqs.json']:
 if (L/name).exists(): shutil.copy2(L/name,S/name)
for f in L.glob('placed_*.json'): shutil.copy2(f,S/f.name)
(S/'livegate.py').write_text('def blocked(*args, **kwargs):\n    return set(), {}\n')
shutil.copy2(D/'cbb_haircut.py',S)
pool=json.loads((S/'cbbpool.json').read_text()); fav=favourites(pool)
byid={(x['t'],x['bet_side']):x for x in pool}
no={(x['t'],x['bet_side']): x for x in pool if x['mkt']=='SPREAD' and x['bet_side']=='no'}
counts=collections.Counter(classification(x,fav) for x in no.values())
for mode in ['b','c']:
 f=D/('build5_option_b_on_head.py' if mode=='b' else 'build5_option_c.py')
 s=f.read_text().replace('NOW=datetime.now(timezone.utc);','NOW=datetime.fromisoformat("2026-12-03T23:00:00+00:00");').replace('TIPFLOOR=datetime.now(PT).replace','TIPFLOOR=NOW.astimezone(PT).replace')
 s=s.replace('# ladder: one rung',"json.dump(cand,open('candidates.json','w'),default=str)\n# ladder: one rung")
 s=s.replace("pa=math.prod(l['ask']", "json.dump(sel,open('selected.json','w'),default=str)\npa=math.prod(l['ask']")
 (S/(mode+'.py')).write_text(s)
def bucket(x):
 if x['sport']!='cbb': return x['sport']
 p=byid.get((x['ticker'],x['side']))
 if not p: return 'unknown'
 if p['mkt']=='SPREAD':
  cl=classification(p,fav)
  return 'unclassified' if cl=='unclassified' else ('spread YES' if p['bet_side']=='yes' else cl+'-NO')
 return p['mkt'].lower()
def ids(items): return {x['ticker']+':'+x['side']:x for x in items}
def desc(x): return {'ticker':x['ticker'],'side':x['side'],'bucket':bucket(x),'ask':x['ask'],'cal_use':x['cal_use']}
def compare(a,b):
 x,y=ids(a),ids(b); common=x.keys()&y.keys()
 return {'common_cbb':[{'ticker':k,'bucket':bucket(x[k]),'ask':x[k]['ask'],'b':x[k]['cal_use'],'c':y[k]['cal_use']} for k in sorted(common) if x[k]['sport']=='cbb'], 'removed':[desc(x[k]) for k in sorted(x.keys()-y.keys())], 'added':[desc(y[k]) for k in sorted(y.keys()-x.keys())], 'cal_changed':[{'ticker':k,'bucket':bucket(x[k]),'b':x[k]['cal_use'],'c':y[k]['cal_use']} for k in sorted(common) if abs(x[k]['cal_use']-y[k]['cal_use'])>1e-10]}
def metrics(v):
 if not v: return {'n':0,'posted':None,'cal_joint':None,'cal_joint_over_ask_joint':None}
 pa=math.prod(x['ask'] for x in v); cj=math.prod(x['cal_use'] for x in v)
 return {'n':len(v),'posted':1/pa,'cal_joint':cj,'cal_joint_over_ask_joint':cj/pa}
results={'pool_spread_no_counts_unique_ticker':dict(counts),'grid':{}}
for floor in [.70,.75,.80,.85]:
 for target in [50,100]:
  key=f'{floor:.2f}-{target}'; data={}
  for mode in ['b','c']:
   for f in ['candidates.json','selected.json']: (S/f).unlink(missing_ok=True)
   env=dict(os.environ,FLOOR=str(floor),TARGET=str(target),POSTED=str(target*1.6),MINLEAD='0',MINTIP_PT='00:00',ONLY='nba,nhl,cbb',REUSE='0',AVOID_PENDING='1',CUTS='1')
   for name in ['FORCE_HIGH_YES','QUOTE_FLOOR_WAIVED','MINPCT','WAIVED_POSTED_OK','WAIVED_POSTED_LO','WAIVED_POSTED_HI','CBB_HAIRCUT_MODE','CBB_DOG_NO_HAIRCUT','CBB_FAV_NO_HAIRCUT','CBB_SPREAD_TOTAL_HAIRCUT']: env.pop(name,None)
   p=subprocess.run([sys.executable,mode+'.py','CM20c','--dry'],cwd=S,env=env,text=True,capture_output=True)
   (D/f'dry_c_{mode}_{key}.log').write_text(p.stdout+p.stderr)
   def read(f): return json.loads((S/f).read_text()) if (S/f).exists() else []
   data[mode]={'exit':p.returncode,'candidates':read('candidates.json'),'selected':read('selected.json')}
  results['grid'][key]={'candidate':compare(data['b']['candidates'],data['c']['candidates']), 'selected':compare(data['b']['selected'],data['c']['selected']), 'b':{'exit':data['b']['exit'],'candidates':len(data['b']['candidates']),'candidate_buckets':dict(collections.Counter(bucket(x) for x in data['b']['candidates'])),'selected_buckets':dict(collections.Counter(bucket(x) for x in data['b']['selected'])),**metrics(data['b']['selected'])},'c':{'exit':data['c']['exit'],'candidates':len(data['c']['candidates']),**metrics(data['c']['selected'])}}
(D/'dry_bc_comparison.json').write_text(json.dumps(results,indent=2)+'\n')
