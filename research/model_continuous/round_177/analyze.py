#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
D = Path(__file__).resolve().parent
src = D.parent/'round_173/cohort.json'
pairs = json.loads(src.read_text())['pairs']
train = [r for r in pairs if r['key'][0] <= '2026-11-25']
test = [r for r in pairs if r['key'][0] == '2026-11-27']
def yes(x, key): return x[key] if x['side'] == 'yes' else 1-x[key]
def z(r): return yes(r['low'],'y')-yes(r['high'],'y')
def joint(r): return yes(r['low'],'y')*(1-yes(r['pra'],'y'))
def gap(r): return max(0.,yes(r['low'],'p')-yes(r['high'],'p'))
def calc(r):
 q0=yes(r['low'],'p')*(1-yes(r['pra'],'p'))
 return q0,min(q0,gap(r))
def legs(rows):
 out={}
 for r in rows:
  for name in ('low','high','pra'):
   x=r[name]; key=(x['date'],x['ticker'],x['side'])
   if key in out: assert out[key]==x
   out[key]=x
 return list(out.values())
def score(p,y):
 assert len(p)==len(y) and p
 ll=lambda x,t: -t*math.log(max(.001,min(.999,x)))-(1-t)*math.log1p(-max(.001,min(.999,x)))
 return {'n':len(y),'hits':sum(y),'mean_p':sum(p)/len(p),'brier':sum((x-t)**2 for x,t in zip(p,y))/len(p),'log_loss':sum(ll(x,t) for x,t in zip(p,y))/len(p)}
assert train and test
for r in train+test:
 assert z(r) in (0,1) and yes(r['low'],'p') >= yes(r['high'],'p')
 assert joint(r) <= z(r) and r['y']==joint(r)
interval_hits=sum(z(r) for r in train); joint_hits=sum(joint(r) for r in train)
c=joint_hits/interval_hits if interval_hits else 0
old=json.loads((D.parent/'round_176/results.json').read_text())['train']['coefficient']
rows=[]
for r in test:
 q0,q1=calc(r); fitted=min(q0,min(1,old*gap(r))); cond=min(q0,c*gap(r))
 rows.append({'key':r['key'],'series':r['series'],'z':z(r),'y':joint(r),'q0':q0,'q1':q1,'q_interval':fitted,'q_cond':cond})
b=legs(test); a=legs(train)
result={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'train':{'triads':len(train),'legs':len(a),'games':len({(x['date'],x['game']) for x in a}),'dates':sorted({x['date'] for x in a}),'interval_hits':interval_hits,'joint_hits':joint_hits,'conditional_fraction':c,'interval_mass_coefficient':old},'test':{'pairs':len(test),'legs':len(b),'games':len({(x['date'],x['game']) for x in b}),'player_games':len({(x['date'],x['game'],x['player']) for x in b}),'dates':sorted({x['date'] for x in b}),'series':dict(collections.Counter(r['series'] for r in test)),'interval_hits':sum(x['z'] for x in rows),'logical_violations':0,'changed_vs_cap':sum(abs(r['q_cond']-r['q1'])>1e-12 for r in rows),'joint':{k:score([r[k] for r in rows],[r['y'] for r in rows]) for k in ('q0','q1','q_interval','q_cond')},'sides':{k:score([r[k] for r in b],[r['y'] for r in b]) for k in ('p','ask')}}}
(D/'cohort.json').write_text(json.dumps({'train_pairs':train,'test_pairs':test,'test_legs':b,'joint_forecasts':rows},separators=(',',':'))+'\n')
(D/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
