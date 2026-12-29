import collections, datetime as dt, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_312')
S=Path('research/model_continuous/round_309/rows.jsonl')
Q=Path('research/cbb_track_2026-11-30/shadow/quotes.jsonl')
source=[json.loads(x) for x in S.open()]; targets={r['ticker']:r for r in source}
assert len(targets)==len(source)
quotes=collections.defaultdict(list)
def time(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def num(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def valid(q):
 b=q.get('yes_bid');a=q.get('yes_ask')
 return num(b) and num(a) and 0<=b<a<1 and q.get('market_status')=='active'
for line in Q.open():
 q=json.loads(line); t=q.get('ticker')
 if t in targets: quotes[t].append(q)
rows=[];ex=collections.Counter()
for r in source:
 seq=quotes[r['ticker']];start=time(r['start_utc'])
 curr=[q for q in seq if str(q.get('game_id'))==r['game'] and q.get('family')==r['family'] and q.get('side')=='yes' and valid(q) and num(q.get('model_p')) and 0<q['model_p']<1 and time(q['start_utc'])==start and time(q['observed_at'])<start]
 if not curr:ex['no_current_snapshot']+=1;continue
 latest=max(time(q['observed_at']) for q in curr); cc=[q for q in curr if time(q['observed_at'])==latest]
 if len(cc)!=1:ex['ambiguous_current_timestamp']+=1;continue
 c=cc[0];now=latest
 if time(r['settlement_ts'])<=start:ex['settlement_not_after_start']+=1;continue
 options=[]
 for q in seq:
  if q.get('side')!='yes' or str(q.get('game_id'))!=r['game'] or q.get('family')!=r['family'] or not valid(q):continue
  if time(q['start_utc'])!=start:continue
  d=(now-time(q['observed_at'])).total_seconds()
  if 2700<=d<=7200 and time(q['observed_at'])<start:options.append((abs(d-3600),time(q['observed_at']),q))
 if not options:ex['no_prior_45_to_120min']+=1;continue
 options.sort(key=lambda x:(x[0],x[1]));prior=options[0][2]
 if len(options)>1 and options[0][:2]==options[1][:2]:ex['ambiguous_prior_timestamp']+=1;continue
 oldmid=(prior['yes_bid']+prior['yes_ask'])/2;newmid=(c['yes_bid']+c['yes_ask'])/2;move=newmid-oldmid
 p=c['model_p']; l=math.log(p/(1-p));sig=lambda x:1/(1+math.exp(-x))
 rows.append({**r,'original_observed_at':r['observed_at'],'observed_at':c['observed_at'],'p':p,'ask':c['yes_ask'],'current_bid':c['yes_bid'],'current_mid':newmid,'prior_at':prior['observed_at'],'prior_bid':prior['yes_bid'],'prior_ask':prior['yes_ask'],'prior_mid':oldmid,'delta':move,'qplus':sig(l+.5*move),'qminus':sig(l-.5*move)})
assert len(rows)+sum(ex.values())==len(source)
def metrics(sub):
 games=sorted({r['game'] for r in sub}); y=np.array([r['y'] for r in sub]);loss={};scores={}
 for k in ['p','ask','qplus','qminus']:
  p=np.array([r[k] for r in sub]);v=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(v)-(1-y)*np.log1p(-v)));scores[k]={'mean_p':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
 rng=np.random.default_rng(312); groups=[np.flatnonzero(np.array([r['game'] for r in sub])==g) for g in games]
 draws=[np.concatenate([groups[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
 pairs={}
 for a,b in [('p','ask'),('qplus','p'),('qminus','p'),('qplus','ask'),('qminus','ask')]:
  v=loss[a]-loss[b];ci=np.quantile([v[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0) if draws else None
  pairs[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 return {'n':len(sub),'games':len(games),'dates':len({r['date'] for r in sub}),'hits':int(sum(y)),'nonzero_movement':sum(r['delta']!=0 for r in sub),'movement_mean':float(np.mean([r['delta'] for r in sub])),'movement_range':[min(r['delta'] for r in sub),max(r['delta'] for r in sub)],'scores':scores,'paired':pairs}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
res={'prereg_commit':'403432f9e','hashes':{str(p):sha(p) for p in [S,Q,D/'PREREG.md']},'source_sides':len(source),'excluded':dict(ex),'results':{}}
for fam in ('all','spread','total'):
 sub=[r for r in rows if fam=='all' or r['family']==fam]
 if sub:res['results'][fam]=metrics(sub)
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
