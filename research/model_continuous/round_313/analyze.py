import collections, datetime as dt, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_313')
S=Path('research/model_continuous/round_312/rows.jsonl')
Q=Path('research/cbb_track_2026-11-30/shadow/quotes.jsonl')
def sha(b):return hashlib.sha256(b).hexdigest()
def tim(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def num(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
sbytes=S.read_bytes(); qbytes=Q.read_bytes(); source=[json.loads(x) for x in sbytes.splitlines()]; keys={(r['ticker'],t) for r in source for t in (r['observed_at'],r['prior_at'])}
quotes=collections.defaultdict(list)
for line in qbytes.splitlines():
 q=json.loads(line); key=(q.get('ticker'),q.get('observed_at'))
 if key in keys:quotes[key].append(q)
rows=[]; receipts=[]; ex=collections.Counter()
for r in source:
 a=quotes[(r['ticker'],r['prior_at'])];b=quotes[(r['ticker'],r['observed_at'])]
 if len(a)!=1 or len(b)!=1:ex['missing_or_duplicate_snapshot']+=1;continue
 a,b=a[0],b[0]; start=tim(r['start_utc'])
 def valid(q):
  return str(q.get('game_id'))==r['game'] and q.get('family')==r['family'] and q.get('side')=='yes' and q.get('market_status')=='active' and tim(q['start_utc'])==start and tim(q['observed_at'])<start
 if not(valid(a) and valid(b) and tim(a['observed_at'])<tim(b['observed_at']) and tim(r['settlement_ts'])>start):ex['invalid_identity_status_or_time']+=1;continue
 if not(a.get('yes_bid')==r['prior_bid'] and a.get('yes_ask')==r['prior_ask'] and b.get('yes_bid')==r['current_bid'] and b.get('yes_ask')==r['ask'] and b.get('model_p')==r['p']):ex['snapshot_value_mismatch']+=1;continue
 vals=[a.get('yes_bid_size'),a.get('yes_ask_size'),b.get('yes_bid_size'),b.get('yes_ask_size')]
 if not all(num(x) and x>=0 for x in vals) or vals[0]+vals[1]<=0 or vals[2]+vals[3]<=0:ex['invalid_or_missing_size']+=1;continue
 i0=(vals[0]-vals[1])/(vals[0]+vals[1]); i1=(vals[2]-vals[3])/(vals[2]+vals[3]); persist=math.copysign(min(abs(i0),abs(i1)),i0) if i0*i1>0 else 0.; d=r['delta']; inter=d*persist
 sig=lambda x:1/(1+math.exp(-x)); base=math.log(r['p']/(1-r['p']))+.5*d+.05*i1
 rows.append({**r,'i0':i0,'i1':i1,'persistence':persist,'interaction':inter,'additive':sig(base),'qplus':sig(base+.5*inter),'qminus':sig(base-.5*inter)})
 receipts.append({'ticker':r['ticker'],'prior':a,'current':b})
assert len(rows)+sum(ex.values())==len(source)
def score(sub):
 games=sorted(set(r['game'] for r in sub)); y=np.array([r['y'] for r in sub]); losses={}; metrics={}
 for k in ('p','ask','additive','qplus','qminus'):
  p=np.array([r[k] for r in sub]); z=np.clip(p,.001,.999);losses[k]=np.column_stack(((p-y)**2,-y*np.log(z)-(1-y)*np.log1p(-z)));metrics[k]={'mean_p':float(p.mean()),'brier':float(losses[k][:,0].mean()),'logloss':float(losses[k][:,1].mean())}
 rng=np.random.default_rng(313); arr=np.array([r['game'] for r in sub]); groups=[np.flatnonzero(arr==g) for g in games]; draws=[np.concatenate([groups[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
 pairs={}
 for a,b in [('p','ask'),('additive','ask'),('qplus','additive'),('qminus','additive'),('qplus','ask'),('qminus','ask')]:
  v=losses[a]-losses[b]; ci=np.quantile([v[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0) if draws else None
  pairs[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 return {'n':len(sub),'games':len(games),'dates':len(set(r['date'] for r in sub)),'hits':int(sum(y)),'nonzero_interaction':sum(r['interaction']!=0 for r in sub),'same_sign_imbalance':sum(r['persistence']!=0 for r in sub),'interaction_range':[min(r['interaction'] for r in sub),max(r['interaction'] for r in sub)],'interaction_mean':float(np.mean([r['interaction'] for r in sub])),'metrics':metrics,'paired':pairs}
res={'prereg_commit':'866bde4d0','sha256':{str(S):sha(sbytes),str(Q):sha(qbytes),str(D/'PREREG.md'):sha((D/'PREREG.md').read_bytes())},'source_sides':len(source),'exclusions':dict(ex),'results':{}}
for fam in ('all','spread','total'):
 sub=[r for r in rows if fam=='all' or r['family']==fam]
 if sub:res['results'][fam]=score(sub)
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'quote_receipts.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in receipts));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps(res,indent=2))
