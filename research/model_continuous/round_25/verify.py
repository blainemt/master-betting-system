#!/usr/bin/env python3
import collections,gzip,hashlib,itertools,json,math,pathlib
root=pathlib.Path('/workspace/master-betting'); here=root/'research/model_continuous/round_25'
r=json.loads((here/'results.json').read_text()); cohort=json.load(gzip.open(here/'cohort.json.gz','rt')); legs=cohort['legs']; pairs=cohort['pairs']
for path,digest in r['sources'].items(): assert hashlib.sha256((root/path).read_bytes()).hexdigest()==digest
key=lambda x:(x['date'],x['ticker'],x['side'])
L={key(x):x for x in legs}; assert len(L)==len(legs)==r['legs']['n']
# Independently find all selected date/ticker sides from source and audit each saved row.
all_selected=[]
for path in r['sources']:
 data=json.load(gzip.open(root/path,'rt')); day=path.split('/days/')[1].split('/')[0]; selected={}
 for i,x in enumerate(data):
  t=x.get('ticker',''); s=x.get('side'); q=t.split('-'); series=q[0]
  if x.get('league')!='nba' or not x.get('market','').startswith('PROP:') or len(q)<4 or not series.startswith('KXNBA') or not any(k in series for k in ('PTS','REB','AST','3PT','PRA')) or s not in ('yes','no'):continue
  try:p=float(x['model_p']);a=float(x['ask'])
  except (KeyError,ValueError,TypeError):continue
  if not (math.isfinite(p) and math.isfinite(a) and 0<p<1 and .55<=a<=.95 and len(q[1])>7 and q[2]):continue
  rank=(-a,s,i)
  if t not in selected or rank<selected[t][0]:selected[t]=(rank,x)
 for t,(_,x) in selected.items():
  if x['grade'] in ('win','loss'):
   q=t.split('-'); all_selected.append({'date':day,'ticker':t,'side':x['side'],'game':day+'|'+q[1][7:],'player':q[2],'series':q[0]})
 for k,v in L.items():
  if k[0]!=day:continue
  assert k[1] in selected
  x=selected[k[1]][1]; assert x['side']==k[2] and x['grade'] in ('win','loss') and v['y']==int(x['grade']=='win') and v['p']==float(x['model_p']) and v['ask']==float(x['ask'])
# Completeness of all pairs among the selected participating legs.
expected=set()
by=collections.defaultdict(list)
for x in all_selected:by[(x['game'],x['player'])].append(x)
for group in by.values():
 for a,b in itertools.combinations(group,2):
  if a['ticker']!=b['ticker'] and a['series']!=b['series'] and a['side']!=b['side']:expected.add(tuple(sorted((key(a),key(b)))))
actual=set()
for x in pairs:
 a=L[tuple(x['a'])];b=L[tuple(x['b'])];actual.add(tuple(sorted((key(a),key(b)))))
 assert a['game']==b['game']==x['game'] and a['player']==b['player']==x['player'] and x['y']==a['y']*b['y'] and abs(x['p0']-a['p']*b['p'])<1e-14 and abs(x['p1']-.93*x['p0'])<1e-14 and abs(x['ask_product']-a['ask']*b['ask'])<1e-14
assert actual==expected and len(actual)==len(pairs)==r['pairs']['n']
assert set(L)=={k for pair in expected for k in pair}
assert len({x['game'] for x in legs})==r['legs']['games'] and len({x['date'] for x in legs})==r['legs']['dates'] and sum(x['y'] for x in legs)==r['legs']['hits']
assert len({(x['game'],x['player']) for x in pairs})==r['pairs']['player_games'] and sum(x['y'] for x in pairs)==r['pairs']['hits']
def loss(p,y):p=min(.999,max(.001,p));return -y*math.log(p)-(1-y)*math.log1p(-p)
def avg(vals):return sum(vals)/len(vals)
for k,v in {'model':avg([x['p'] for x in legs]),'ask':avg([x['ask'] for x in legs]),'brier_model_minus_ask':avg([(x['p']-x['y'])**2-(x['ask']-x['y'])**2 for x in legs]),'ll_model_minus_ask':avg([loss(x['p'],x['y'])-loss(x['ask'],x['y']) for x in legs])}.items():assert abs(v-r['legs'][k])<1e-12
for k,v in {'p0':avg([x['p0'] for x in pairs]),'p1':avg([x['p1'] for x in pairs]),'ask_product':avg([x['ask_product'] for x in pairs]),'brier_p0':avg([(x['p0']-x['y'])**2 for x in pairs]),'brier_p1':avg([(x['p1']-x['y'])**2 for x in pairs]),'ll_p0':avg([loss(x['p0'],x['y']) for x in pairs]),'ll_p1':avg([loss(x['p1'],x['y']) for x in pairs])}.items():assert abs(v-r['pairs'][k])<1e-12
print('Verified hashes, input rows, pair completeness, scores and counts:',len(legs),'legs,',len(pairs),'pairs')
# Reproduce percentile intervals independently from cluster means and counts.
import numpy as np
def audit_ci(rows, group, fns, seed, target):
 clusters={}
 for x in rows:clusters.setdefault(x[group],[]).append(x)
 values=np.array([[len(xs)]+[sum(f(x) for x in xs) for f in fns] for xs in clusters.values()])
 draws=np.random.default_rng(seed).integers(0,len(values),size=(10000,len(values)))
 samples=values[draws].sum(axis=1)
 for i,ci in enumerate(target,1):assert np.allclose(np.quantile(samples[:,i]/samples[:,0],[.025,.975]),ci,rtol=0,atol=1e-12)
audit_ci(legs,'date',[lambda x:(x['p']-x['y'])**2-(x['ask']-x['y'])**2,lambda x:loss(x['p'],x['y'])-loss(x['ask'],x['y'])],2501,r['legs']['date_ci'])
fns=[lambda x:(x['p1']-x['y'])**2-(x['p0']-x['y'])**2,lambda x:loss(x['p1'],x['y'])-loss(x['p0'],x['y'])]
audit_ci(pairs,'date',fns,2501,r['pairs']['date_ci']); audit_ci(pairs,'game',fns,2502,r['pairs']['game_ci'])
print('Verified all reported bootstrap intervals')
