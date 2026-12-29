import collections, datetime, hashlib, json, math, re
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_340'); S=Path('research/model_continuous/round_338/rows.jsonl')
source=[json.loads(x) for x in S.open()]; output=[json.loads(x) for x in (D/'rows.jsonl').open()]; results=json.loads((D/'results.json').read_text())
assert hashlib.sha256(S.read_bytes()).hexdigest()==results['sha256']
by=collections.defaultdict(list)
for r in source:
 q=r['snapshots'][-1]; suffix=r['ticker'].split('-')[-1]; team=re.sub('[0-9]+$','',suffix) if r['family']=='spread' else ''
 key=(r['game'],r['family'],q['event_ticker'],team); by[key].append((q['floor_strike'],r))
assert len(by)==results['groups']
t=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
expected={}; rejected=0
for group, items in by.items():
 items.sort(key=lambda x:x[0]); assert len(items)==len(set(a for a,_ in items))
 for (l,a),(h,b) in zip(items,items[1:]):
  aa,bb=a['snapshots'],b['snapshots']
  if any(aa[k]['run_id']!=bb[k]['run_id'] or abs((t(aa[k]['observed_at'])-t(bb[k]['observed_at'])).total_seconds())>60 for k in (0,2)):
   rejected+=1; continue
  expected[a['ticker']]=(l,a,h,b)
assert len(expected)==len(output)==results['results']['all']['n'] and rejected==results['exclusions']['different_runs_or_over_60_seconds']
for x in output:
 lo,a,hi,b=expected[x['ticker']]; assert x['neighbor']==b['ticker'] and x['y']==a['y'] and x['p']==a['p'] and x['ask']==a['ask']
 def imb(q): return 2*q['yes_bid_size']/(q['yes_bid_size']+q['yes_ask_size'])-1
 def change(r):
  s=r['snapshots']; return ((s[-1]['yes_bid']+s[-1]['yes_ask'])-(s[0]['yes_bid']+s[0]['yes_ask']))/2
 i,j=imb(a['snapshots'][-1]),imb(b['snapshots'][-1]); d=(change(a)+change(b))/2
 h=(i-j)/2 if i*j<0 else 0; g=1/(1+hi-lo); z=math.log(a['p']/(1-a['p']))+.5*d+.05*h+.05*g
 for k,v in {'i_low':i,'i_high':j,'d':d,'h':h,'g':g,'interaction':d*h*g,'control':1/(1+math.exp(-z)),'plus':1/(1+math.exp(-z-.5*d*h*g)),'minus':1/(1+math.exp(-z+.5*d*h*g))}.items(): assert math.isclose(x[k],v,abs_tol=1e-12)
for name in ('all','spread','total'):
 data=[r for r in output if name=='all' or r['family']==name]; res=results['results'][name]; games=sorted(set(r['game'] for r in data))
 assert res['n']==len(data) and res['games']==len(games) and res['hits']==sum(r['y'] for r in data)
 assert res['opposite_imbalance']==sum(r['h']!=0 for r in data) and res['nonzero_move']==sum(r['d']!=0 for r in data) and res['nonzero_interaction']==sum(r['interaction']!=0 for r in data)
 loss={}
 for k in ('p','ask','control','plus','minus'):
  v=np.array([r[k] for r in data]); y=np.array([r['y'] for r in data]); clipped=np.clip(v,.001,.999)
  loss[k]=np.stack([(v-y)**2,-y*np.log(clipped)-(1-y)*np.log1p(-clipped)],axis=1)
  for field,val in [('mean_p',v.mean()),('brier',loss[k][:,0].mean()),('logloss',loss[k][:,1].mean())]: assert math.isclose(res['metrics'][k][field],val,abs_tol=1e-12)
 rng=np.random.default_rng(340); indices={g:np.flatnonzero(np.array([r['game']==g for r in data])) for g in games}; draws=[np.concatenate([indices[games[j]] for j in rng.integers(len(games),size=len(games))]) for _ in range(5000)]
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  diff=loss[a]-loss[b]
  for col,metric in enumerate(('brier','logloss')):
   found=res['pairs'][a+'_minus_'+b][metric]; bounds=np.percentile([np.mean(diff[ix,col]) for ix in draws],[2.5,97.5]); assert math.isclose(found['difference'],diff[:,col].mean(),abs_tol=1e-12) and np.allclose(found['ci95'],bounds,atol=1e-12,rtol=0)
(D/'verification.json').write_text(json.dumps({'status':'passed','source_rows':len(source),'groups':len(by),'scored_pairs':len(output),'excluded_time_or_run':rejected,'bootstrap_draws_per_family':5000,'limitations':'Inherits source settlement and timing verification; no independent issuance or fill authentication.'},indent=2)+'\n')
print((D/'verification.json').read_text())
