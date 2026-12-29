#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
D=Path(__file__).resolve().parent; root=D.parents[2]
c=json.loads((D/'cohort.json').read_text()); out=json.loads((D/'results.json').read_text()); prev=json.loads((D.parent/'round_179/cohort.json').read_text())
for path,h in out['hashes'].items(): assert hashlib.sha256((root/path).read_bytes()).hexdigest()==h
training=c['training']; rows=c['rows']; source={tuple(x['key'])+(x['series'],x['k'],x['m']):x for x in prev['selected']}; sides={}
for z in training+rows:
 r=z['role']; h=r['history']; assert len(h)>=3 and len(h)<=5 and all(a['date']<z['key'][0] and a['team_ast']>0 for a in h)
 assert sum(a['player_ast'] for a in h)==r['player_ast'] and sum(a['team_ast'] for a in h)==r['team_ast']
 assert abs(r['share']-r['player_ast']/r['team_ast'])<1e-12 and r['role']==('high' if r['share']>=.2 else 'low')
for z in rows:
 # A pair is identified by its thresholds in the component nodes.
 k=z['parts'][0]['v']; m=z['parts'][-1]['v']+1
 x=source[tuple(z['key'])+(z['series'],k,m)]
 nodes=[x['low'],*x['intermediates'],x['high']]; breaks=[int(a['ticker'].rsplit('-',1)[1]) for a in nodes]
 probs=[a['p'] if a['side']=='yes' else 1-a['p'] for a in nodes]; acc=[0.,0.,0.]
 for p in z['parts']:
  v=p['v']; i=next(i for i in range(len(breaks)-1) if breaks[i]<=v<breaks[i+1]); mass=(probs[i]-probs[i+1])/(breaks[i+1]-breaks[i]); t=m-1-v
  pool=sum(a['other']<=t for a in training)/len(training); same=[a for a in training if a['component']==v]; group=[a for a in same if a['role']['role']==z['role']['role']]
  comp=(sum(a['other']<=t for a in same)+10*pool)/(len(same)+10); role=(sum(a['other']<=t for a in group)+10*comp)/(len(group)+10)
  assert abs(p['mass']-mass)<1e-12 and p['group_n']==len(group) and p['same_n']==len(same)
  for j,value in enumerate((pool,comp,role)):acc[j]+=mass*value
 for key,val in zip(('pool','component','role_p'),acc):assert abs(z[key]-min(x['ind'],val))<1e-12
 assert z['y']==x['y'] and z['ind']==x['ind']
 for a in nodes+[x['pra']]:
  key=(a['date'],a['ticker'],a['side']); assert key not in sides or sides[key]==a; sides[key]=a
assert {tuple(a[k] for k in ('date','ticker','side')) for a in c['sides']}==set(sides)
def check(xs,field,metric):
 assert metric['n']==len(xs) and metric['hits']==sum(a['y'] for a in xs)
 assert abs(metric['mean']-sum(a[field] for a in xs)/len(xs))<1e-12
 assert abs(metric['brier']-sum((a[field]-a['y'])**2 for a in xs)/len(xs))<1e-12
 ll=sum(-a['y']*math.log(max(.001,min(.999,a[field])))-(1-a['y'])*math.log1p(-max(.001,min(.999,a[field]))) for a in xs)/len(xs)
 assert abs(metric['ll']-ll)<1e-12
for key,value in out['joint_scores'].items():check(rows,key,value)
for key,value in out['side_scores'].items():check(list(sides.values()),key,value)
assert out['training']['interval_triads']==len(training) and out['test']['pairs']==len(rows)
assert out['test']['games']==len({tuple(z['key'][:2]) for z in rows})
assert out['test']['parts_without_role_training']==sum(p['group_n']==0 for r in rows for p in r['parts'])
print(json.dumps({'ok':True,'source_hashes_checked':len(out['hashes']),'training_triads':len(training),'pairs':len(rows),'sides':len(sides),'checks':'recomputed all conditional probabilities, forecasts, grades and scores; history dates and aggregate role arithmetic; not independent verification of completeness of historical box rows'},indent=2))
