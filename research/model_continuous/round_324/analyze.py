#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_324')
SRC=Path('research/model_continuous/round_210/rows.jsonl')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def valid(r):
 try:
  p=float(r['p']); a=float(r['ask']); h=r['hit']; s=r['side']; ids=r['prior_games']; q=r['qualifying_out']; counts=r['attempts']; assists=r['assists_by_scorer']; n=r['assists_total']; num=r['assists_to_qualifying']
  if s not in ('yes','no') or h not in (0,1) or not (math.isfinite(p) and math.isfinite(a) and 0<p<1 and 0<a<1): return 'invalid_probability_or_side'
  if len(set(ids))<5 or len(set(ids))!=len(ids): return 'invalid_history'
  if not isinstance(n,int) or n<=0 or not isinstance(num,int) or num<0 or num>n or any(not isinstance(v,int) or v<0 for v in list(counts.values())+list(assists.values())):return 'invalid_counts'
  if any(str(pid) not in counts for pid in q.values()) or len(set(q.values()))!=len(q):return 'missing_or_duplicate_id'
  if sum(assists.values())!=n or sum(assists.get(str(pid),0) for pid in q.values())!=num:return 'assist_mismatch'
  return None
 except (TypeError,KeyError,ValueError):return 'missing_or_bad_field'
rows=[]; exclusions=collections.Counter(); original=[json.loads(l) for l in SRC.open()]
for r in original:
 issue=valid(r)
 if issue:exclusions[issue]+=1;continue
 x=r['assists_to_qualifying']/r['assists_total']; shot=sum(r['attempts'][str(pid)] for pid in r['qualifying_out'].values()); z=min(1,shot/(20*len(r['prior_games']))); sign=1 if r['side']=='yes' else -1
 b=math.log(r['p']/(1-r['p']))+sign*(.2*x+.2*z)
 sigmoid=lambda t:1/(1+math.exp(-t))
 row={k:r[k] for k in ('ticker','side','game','game_date','player_id','p','ask','hit','prior_games','qualifying_out','attempts','assists_by_scorer','assists_total','assists_to_qualifying','unmatched_out','ambiguous_out')}
 row.update(x=x,z=z,shot_attempts=shot,control=sigmoid(b),plus=sigmoid(b+sign*.4*x*z),minus=sigmoid(b-sign*.4*x*z));rows.append(row)
assert len(original)==len(rows)+sum(exclusions.values())
y=np.array([r['hit'] for r in rows]); games=sorted({r['game'] for r in rows}); losses={}; metrics={}
for k in ('p','ask','control','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);losses[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(p.mean()),'brier':float(losses[k][:,0].mean()),'logloss':float(losses[k][:,1].mean())} if len(rows) else None
rng=np.random.default_rng(324); idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games}; draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
 if not rows:continue
 d=losses[a]-losses[b]; ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
def span(k):return [min((r[k] for r in rows),default=None),max((r[k] for r in rows),default=None)]
res={'source_count':len(original),'scored':len(rows),'exclusions':dict(exclusions),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'sides':dict(collections.Counter(r['side'] for r in rows)),'nonzero_x':sum(r['x']>0 for r in rows),'nonzero_z':sum(r['z']>0 for r in rows),'nonzero_interaction':sum(r['x']*r['z']>0 for r in rows),'absent_scorer_count':dict(collections.Counter(len(r['qualifying_out']) for r in rows)),'unmatched_absence_occurrences':sum(len(r['unmatched_out']) for r in rows),'ambiguous_absence_occurrences':sum(len(r['ambiguous_out']) for r in rows),'ranges':{k:span(k) for k in ('x','z','shot_attempts')},'metrics':metrics,'paired':paired,'inputs_sha256':{str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')}}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
