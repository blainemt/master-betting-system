#!/usr/bin/env python3
import collections, gzip, hashlib, itertools, json, math, pathlib
import numpy as np
R=pathlib.Path('/workspace/master-betting'); O=R/'research/model_continuous/round_25'; D=R/'data/paper_trial_2026-11-06_to_2026-12-05/days'
counts=collections.Counter(); sources={}; legs=[]
for day in ('2026-11-23','2026-11-24','2026-11-25','2026-11-26','2026-11-27'):
 files=sorted((D/day).glob('leg_grades_*.json.gz'))
 if not files: counts['days_missing_file']+=1; continue
 f=files[-1]; sources[str(f.relative_to(R))]=hashlib.sha256(f.read_bytes()).hexdigest()
 raw=json.loads(gzip.decompress(f.read_bytes())); counts['input_rows']+=len(raw); best={}
 for i,r in enumerate(raw):
  t=r.get('ticker',''); s=r.get('side'); parts=t.split('-'); series=parts[0]
  if r.get('league')!='nba' or not r.get('market','').startswith('PROP:') or len(parts)<4 or not series.startswith('KXNBA') or not any(x in series for x in ('PTS','REB','AST','3PT','PRA')) or s not in ('yes','no'):
   counts['non_target_rows']+=1; continue
  try: p=float(r['model_p']); a=float(r['ask'])
  except (KeyError,TypeError,ValueError): counts['missing_or_invalid_probability']+=1; continue
  if not(math.isfinite(p) and math.isfinite(a) and 0<p<1 and 0<a<1): counts['missing_or_invalid_probability']+=1; continue
  if not .55<=a<=.95: counts['outside_ask_range']+=1; continue
  if len(parts[1])<=7 or not parts[2]: counts['invalid_ticker']+=1; continue
  x={'date':day,'ticker':t,'side':s,'game':day+'|'+parts[1][7:],'player':parts[2], 'series':series,'p':p,'ask':a,'grade':r.get('grade')}
  counts['eligible_rows_before_dedup']+=1
  rank=(-a,s,i)
  if t not in best or rank<best[t][0]: best[t]=(rank,x)
 counts['deduplicated_tickers']+=len(best)
 for rank,x in best.values():
  if x['grade'] not in ('win','loss'): counts['nonbinary_grade']+=1; continue
  x['y']=int(x.pop('grade')=='win'); legs.append(x)
by=collections.defaultdict(list)
for l in legs: by[(l['game'],l['player'])].append(l)
pairs=[]; used={}
for k,ls in sorted(by.items()):
 for a,b in itertools.combinations(sorted(ls,key=lambda z:(z['ticker'],z['side'])),2):
  if a['series']==b['series'] or a['ticker']==b['ticker'] or a['side']==b['side']: continue
  ka=(a['date'],a['ticker'],a['side']); kb=(b['date'],b['ticker'],b['side']); used[ka]=a; used[kb]=b
  pairs.append({'a':list(ka),'b':list(kb),'date':a['date'],'game':a['game'],'player':a['player'],'y':a['y']*b['y'],'p0':a['p']*b['p'],'p1':.93*a['p']*b['p'],'ask_product':a['ask']*b['ask']})
legrows=list(used.values())
def ll(p,y):
 p=min(.999,max(.001,p)); return -(y*math.log(p)+(1-y)*math.log1p(-p))
def b(p,y):return (p-y)**2
def bootstrap(rows, grouping, metrics,seed):
 grp=collections.defaultdict(lambda:[0]*len(metrics))
 for r in rows:
  v=grp[r[grouping]]; v[0]+=1
  for i,f in enumerate(metrics[1:],1):v[i]+=f(r)
 arr=np.array(list(grp.values()),dtype=float); rng=np.random.default_rng(seed); idx=rng.integers(0,len(arr),(10000,len(arr))); sampled=arr[idx].sum(axis=1); av=sampled[:,1:]/sampled[:,0,None]
 return [[float(x) for x in np.quantile(av[:,i],[.025,.975])] for i in range(av.shape[1])]
legf=[None,lambda r:b(r['p'],r['y'])-b(r['ask'],r['y']),lambda r:ll(r['p'],r['y'])-ll(r['ask'],r['y'])]
pairf=[None,lambda r:b(r['p1'],r['y'])-b(r['p0'],r['y']),lambda r:ll(r['p1'],r['y'])-ll(r['p0'],r['y'])]
def mean(rows,f):return sum(map(f,rows))/len(rows)
out={'sources':sources,'counts':dict(counts),'legs':{'n':len(legrows),'games':len({x['game'] for x in legrows}),'dates':len({x['date'] for x in legrows}),'hits':sum(x['y'] for x in legrows),'model':mean(legrows,lambda x:x['p']),'ask':mean(legrows,lambda x:x['ask']),'brier_model_minus_ask':mean(legrows,legf[1]),'ll_model_minus_ask':mean(legrows,legf[2]),'date_ci':bootstrap(legrows,'date',legf,2501)},'pairs':{'n':len(pairs),'games':len({x['game'] for x in pairs}),'dates':len({x['date'] for x in pairs}),'player_games':len({(x['game'],x['player']) for x in pairs}),'hits':sum(x['y'] for x in pairs),'p0':mean(pairs,lambda x:x['p0']),'p1':mean(pairs,lambda x:x['p1']),'ask_product':mean(pairs,lambda x:x['ask_product']),'brier_p0':mean(pairs,lambda x:b(x['p0'],x['y'])),'brier_p1':mean(pairs,lambda x:b(x['p1'],x['y'])),'ll_p0':mean(pairs,lambda x:ll(x['p0'],x['y'])),'ll_p1':mean(pairs,lambda x:ll(x['p1'],x['y'])),'brier_p1_minus_p0':mean(pairs,pairf[1]),'ll_p1_minus_p0':mean(pairs,pairf[2]),'date_ci':bootstrap(pairs,'date',pairf,2501),'game_ci':bootstrap(pairs,'game',pairf,2502),'by_date':{d:sum(x['date']==d for x in pairs) for d in sorted({x['date'] for x in pairs})}}}
(O/'results.json').write_text(json.dumps(out,indent=2)+'\n')
with gzip.open(O/'cohort.json.gz','wt') as f:json.dump({'legs':legrows,'pairs':pairs},f,separators=(',',':'))
print(json.dumps(out,indent=2))
