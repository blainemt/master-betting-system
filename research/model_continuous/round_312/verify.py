import collections,datetime as dt,hashlib,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_312');S=Path('research/model_continuous/round_309/rows.jsonl');Q=Path('research/cbb_track_2026-11-30/shadow/quotes.jsonl')
def ts(x):return dt.datetime.fromisoformat(x.replace('Z','+00:00'))
def valid(q):
 try:return q['side']=='yes' and q['market_status']=='active' and 0<=q['yes_bid']<q['yes_ask']<1
 except (KeyError,TypeError):return False
src={r['ticker']:r for r in map(json.loads,S.open())};out={r['ticker']:r for r in map(json.loads,(D/'rows.jsonl').open())};assert len(src)==1646 and len(out)==1583
series=collections.defaultdict(list)
for line in Q.open():
 q=json.loads(line);t=q.get('ticker')
 if t in src and valid(q):
  s=src[t]
  if str(q['game_id'])==s['game'] and q['family']==s['family'] and ts(q['start_utc'])==ts(s['start_utc']):series[t].append(q)
no_prior=0;first_no_prior=0
for t,s in src.items():
 start=ts(s['start_utc']); rr=series[t]
 first=ts(s['observed_at']); assert sum(ts(q['observed_at'])==first and q['yes_ask']==s['ask'] and q['model_p']==s['p'] for q in rr)==1
 assert not any(2700<=(first-ts(q['observed_at'])).total_seconds()<=7200 for q in rr);first_no_prior+=1
 eligible=[q for q in rr if ts(q['observed_at'])<start and isinstance(q.get('model_p'),(int,float)) and 0<q['model_p']<1]
 latest=max(ts(q['observed_at']) for q in eligible);c=[q for q in eligible if ts(q['observed_at'])==latest];assert len(c)==1;c=c[0]
 before=[q for q in rr if 2700<=(latest-ts(q['observed_at'])).total_seconds()<=7200 and ts(q['observed_at'])<start]
 if not before:assert t not in out;no_prior+=1;continue
 q=min(before,key=lambda x:(abs((latest-ts(x['observed_at'])).total_seconds()-3600),ts(x['observed_at'])))
 r=out[t]; assert ts(r['observed_at'])==latest and r['prior_at']==q['observed_at'] and r['p']==c['model_p'] and r['ask']==c['yes_ask'] and r['y']==s['y'] and ts(s['settlement_ts'])>start
 move=(c['yes_bid']+c['yes_ask']-q['yes_bid']-q['yes_ask'])/2;assert abs(move-r['delta'])<1e-12
 for name,sign in [('qplus',1),('qminus',-1)]:
  p=r['p'];v=1/(1+math.exp(-(math.log(p/(1-p))+sign*.5*move)));assert abs(v-r[name])<1e-12
assert no_prior==63 and first_no_prior==1646
res=json.loads((D/'results.json').read_text());allrows=list(out.values())
for family in ('all','spread','total'):
 rows=[r for r in allrows if family=='all' or r['family']==family]; v=res['results'][family];assert len(rows)==v['n'] and len({r['game'] for r in rows})==v['games'] and sum(r['y'] for r in rows)==v['hits'] and sum(r['delta']!=0 for r in rows)==v['nonzero_movement']
 loss={}
 for k in ('p','ask','qplus','qminus'):
  b=[];ll=[]
  for r in rows:
   p=r[k];y=r['y'];cp=min(.999,max(.001,p));b.append((p-y)**2);ll.append(-y*math.log(cp)-(1-y)*math.log(1-cp))
  loss[k]=np.column_stack((b,ll));assert abs(sum(b)/len(b)-v['scores'][k]['brier'])<1e-12 and abs(sum(ll)/len(ll)-v['scores'][k]['logloss'])<1e-12
 games=sorted({r['game'] for r in rows}); groups=[np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games];rng=np.random.default_rng(312)
 draws=[np.concatenate([groups[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
 for key,m in v['paired'].items():
  a,b=key.split('-');d=loss[a]-loss[b]; ci=np.quantile([d[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0);assert np.allclose(ci[:,0],m['brier_ci'],atol=1e-12) and np.allclose(ci[:,1],m['logloss_ci'],atol=1e-12)
assert hashlib.sha256(Q.read_bytes()).hexdigest()==res['hashes'][str(Q)]
verification={'source_sides':len(src),'first_rule_no_prior':first_no_prior,'later_no_prior':no_prior,'later_verified_sides':len(out),'families':{f:{'n':res['results'][f]['n'],'games':res['results'][f]['games'],'hits':res['results'][f]['hits']} for f in res['results']},'checked':'independent reconstruction of both selections, both sensitivities, native results inherited from round 309, scores and game-bootstrap intervals; source receipt time and actual execution not verified'}
(D/'verification.json').write_text(json.dumps(verification,indent=2)+'\n');print(json.dumps(verification,indent=2))
