#!/usr/bin/env python3
import collections, gzip, hashlib, json, math, pathlib
root=pathlib.Path(__file__).resolve().parents[2]
here=pathlib.Path(__file__).resolve().parent
src=root/'model_continuous/round_25/cohort.json.gz'
a=json.load(gzip.open(src,'rt')); legs=a['legs']; groups=collections.defaultdict(list)
for x in legs:
 assert x['date']<'2026-11-29'
 if x['series'] not in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'): continue
 parts=x['ticker'].split('-')
 if len(parts)!=4 or not parts[-1].isdigit() or int(parts[-1])<=0: continue
 if x['side'] not in ('yes','no') or x['y'] not in (0,1) or not all(isinstance(x[k],(int,float)) and math.isfinite(x[k]) and 0<x[k]<1 for k in ('p','ask')): continue
 groups[(x['date'],x['game'],x['player'])].append(x)
pairs=[]
for group in groups.values():
 for c in group:
  if c['series']=='KXNBAPRA' or c['side']!='yes': continue
  for a in group:
   if a['series']!='KXNBAPRA' or a['side']!='no': continue
   if int(c['ticker'].split('-')[-1])<int(a['ticker'].split('-')[-1]): continue
   pairs.append({'component':c,'aggregate':a})
keys=lambda x:(x['date'],x['ticker'],x['side'])
unique={keys(x):x for z in pairs for x in (z['component'],z['aggregate'])}
def metrics(pred,ys):
 n=len(ys)
 if not n:return None
 b=sum((p-y)**2 for p,y in zip(pred,ys))/n
 ll=sum(-y*math.log(min(.999,max(.001,p)))-(1-y)*math.log(1-min(.999,max(.001,p))) for p,y in zip(pred,ys))/n
 return {'brier':b,'log_loss':ll,'mean_p':sum(pred)/n,'hits':sum(ys),'n':n}
rows=list(unique.values()); y=[x['y'] for x in rows]; j=[z['component']['y']*z['aggregate']['y'] for z in pairs]
pred=[z['component']['p']*z['aggregate']['p'] for z in pairs]
ask=[z['component']['ask']*z['aggregate']['ask'] for z in pairs]
summary={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'n_pairs':len(pairs),'n_legs':len(rows),'n_games':len({x['game'] for x in rows}),'n_dates':len({x['date'] for x in rows}),'n_player_games':len({(x['date'],x['game'],x['player']) for x in rows}),'dates':sorted({x['date'] for x in rows}),'by_component':dict(collections.Counter(z['component']['series'] for z in pairs)),'leg_model':metrics([x['p'] for x in rows],y),'leg_ask':metrics([x['ask'] for x in rows],y),'pair_independence':metrics(pred,j),'pair_constraint':metrics([0.]*len(pairs),j),'pair_individual_ask_product_reference':metrics(ask,j),'contradictions':[{'component':z['component']['ticker'],'aggregate':z['aggregate']['ticker']} for z in pairs if z['component']['y']*z['aggregate']['y']==1]}
(here/'cohort.json').write_text(json.dumps(pairs,indent=2)+'\n'); (here/'results.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
