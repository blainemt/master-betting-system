import collections, datetime, hashlib, json, math, re
from pathlib import Path
import numpy as np

ROOT=Path('research/model_continuous/round_340')
SRC=Path('research/model_continuous/round_338/rows.jsonl')
def timestamp(x): return datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
def sigmoid(x): return 1/(1+math.exp(-x))
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):
 with path.open() as f: return [json.loads(x) for x in f]
def key_and_strike(row):
 ss=row['snapshots']; assert len(ss)==3
 ticker=row['ticker']; family=row['family']; assert family in ('spread','total')
 last=ss[-1]; event=last['event_ticker']; strike=float(last['floor_strike'])
 assert math.isfinite(strike)
 prefix=re.sub(r'\d+$','',ticker.rsplit('-',1)[1]) if family=='spread' else ''
 assert family!='spread' or prefix
 for q in ss:
  assert q['ticker']==ticker and q['event_ticker']==event and q['family']==family and str(q['game_id'])==row['game'] and float(q['floor_strike'])==strike
  assert q['side']=='yes' and q['market_status']=='active'
  assert 0<=q['yes_bid']<=q['yes_ask']<=1 and q['yes_bid_size']>=0 and q['yes_ask_size']>=0 and q['yes_bid_size']+q['yes_ask_size']>0
  assert timestamp(q['observed_at'])<timestamp(q['start_utc'])
 assert ss[-1]['model_p']==row['p'] and ss[-1]['yes_ask']==row['ask']
 return (row['game'],family,event,prefix),strike
rows=read(SRC); groups=collections.defaultdict(list); exclusions=collections.Counter()
assert len(rows)==len({r['ticker'] for r in rows})
for r in rows:
 try:
  key,strike=key_and_strike(r); groups[key].append((strike,r))
 except (KeyError,ValueError,TypeError,AssertionError,OverflowError): exclusions['invalid_source_row']+=1
out=[]; candidates=0
for group,items in sorted(groups.items()):
 items.sort(key=lambda x:x[0]); strikes=[x[0] for x in items]
 if len(strikes)!=len(set(strikes)):
  exclusions['duplicate_strike_groups']+=1; exclusions['duplicate_strike_rows']+=len(items); continue
 for (lo,a),(hi,b) in zip(items,items[1:]):
  candidates+=1
  qa=a['snapshots']; qb=b['snapshots']
  if not all(qa[i]['run_id']==qb[i]['run_id'] and abs((timestamp(qa[i]['observed_at'])-timestamp(qb[i]['observed_at'])).total_seconds())<=60 for i in (0,2)):
   exclusions['different_runs_or_over_60_seconds']+=1; continue
  def imbalance(q): return (q['yes_bid_size']-q['yes_ask_size'])/(q['yes_bid_size']+q['yes_ask_size'])
  def mid(q): return (q['yes_bid']+q['yes_ask'])/2
  i,j=imbalance(qa[2]),imbalance(qb[2]); d=((mid(qa[2])-mid(qa[0]))+(mid(qb[2])-mid(qb[0])))/2
  h=(i-j)/2 if i*j<0 else 0.; g=1/(1+hi-lo); inter=d*h*g
  p=a['p']; assert 0<p<1 and a['y'] in (0,1)
  z=math.log(p/(1-p))+.5*d+.05*h+.05*g
  out.append({'ticker':a['ticker'],'neighbor':b['ticker'],'game':a['game'],'date':a['date'],'family':a['family'],'low_strike':lo,'high_strike':hi,'p':p,'ask':a['ask'],'y':a['y'],'i_low':i,'i_high':j,'d':d,'h':h,'g':g,'interaction':inter,'control':sigmoid(z),'plus':sigmoid(z+.5*inter),'minus':sigmoid(z-.5*inter)})
assert candidates==len(out)+exclusions['different_runs_or_over_60_seconds']
assert len(out)==len({r['ticker'] for r in out})
def score(sub):
 if not sub: return {'n':0}
 games=sorted({r['game'] for r in sub}); y=np.array([r['y'] for r in sub]); loss={}; metrics={}
 for name in ('p','ask','control','plus','minus'):
  v=np.array([r[name] for r in sub]); vc=np.clip(v,.001,.999)
  loss[name]=np.column_stack(((v-y)**2,-y*np.log(vc)-(1-y)*np.log1p(-vc)))
  metrics[name]={'mean_p':float(v.mean()),'brier':float(loss[name][:,0].mean()),'logloss':float(loss[name][:,1].mean())}
 rng=np.random.default_rng(340); inds={g:np.array([i for i,r in enumerate(sub) if r['game']==g]) for g in games}
 boot=None
 if len(games)>=10: boot=[np.concatenate([inds[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
 pairs={}
 for x,z in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  diff=loss[x]-loss[z]; entry={}
  for col,metric in enumerate(('brier','logloss')):
   entry[metric]={'difference':float(diff[:,col].mean()),'ci95':([float(v) for v in np.quantile([diff[ix,col].mean() for ix in boot],[.025,.975])] if boot is not None else None)}
  pairs[x+'_minus_'+z]=entry
 return {'n':len(sub),'games':len(games),'dates':sorted({r['date'] for r in sub}),'hits':int(y.sum()),'opposite_imbalance':sum(r['h']!=0 for r in sub),'nonzero_move':sum(r['d']!=0 for r in sub),'nonzero_interaction':sum(r['interaction']!=0 for r in sub),'spacing_min':min(r['high_strike']-r['low_strike'] for r in sub),'spacing_max':max(r['high_strike']-r['low_strike'] for r in sub),'metrics':metrics,'pairs':pairs}
with (ROOT/'rows.jsonl').open('w') as f:
 for r in out: f.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n')
res={'source':str(SRC),'sha256':digest(SRC),'source_rows':len(rows),'groups':len(groups),'candidate_pairs':candidates,'exclusions':dict(exclusions),'results':{'all':score(out),'spread':score([r for r in out if r['family']=='spread']),'total':score([r for r in out if r['family']=='total'])}}
(ROOT/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps(res,indent=2))
