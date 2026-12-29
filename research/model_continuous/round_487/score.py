#!/usr/bin/env python3
"""Exposed Dec 8 placed-ticket reconciliation; see PREREG.md."""
import csv, hashlib, json, math
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
SRC=ROOT/'data/real_kalshi_combos.jsonl'
raw=SRC.read_bytes()
rows=[(i,json.loads(s)) for i,s in enumerate(raw.decode().splitlines(),1) if s.strip()]
settled={r['tag']: (i,r) for i,r in rows if r.get('event')=='settlement' and str(r.get('ref_id','')).startswith('dec08_') and r.get('source')=='results_grading_evening_20261208'}
placed={r['tag']: (i,r) for i,r in rows if r.get('slate_date')=='2026-12-08' and r.get('tag') in settled and isinstance(r.get('legs'),list)}
grades={r['tag']: (i,r) for i,r in rows if r.get('row_type')=='leg_grades' and str(r.get('ref_id','')).startswith('dec08_') and r.get('tag') in settled}
assert set(settled)==set(placed)==set(grades), (set(settled),set(placed),set(grades))
assert len(settled)==13

def prob(x):
 try: x=float(x)
 except (TypeError,ValueError): return None
 return x if math.isfinite(x) and 0<=x<=1 else None

def family(p):
 market=p['ticker'].split('-')[0]; side=p.get('side','').lower(); source=p.get('p_source') or p.get('model_source')
 if source=='live_ingame' and side=='no' and ('SPREAD' in market or 'TOTAL' in market): return 'live margin/total NO'
 if market=='KXNCAAMBTOTAL' and side=='yes': return 'NCAAB total OVER'
 if market=='KXNCAAMBSPREAD' and side=='no': return 'NCAAB win-by-X NO'
 if market=='KXNHLPTS': return 'NHL player points'
 return 'other'

def pick_p(p):
 source=p.get('p_source') or p.get('model_source')
 if source in ('market_fallback','live_ingame'): return None,None
 for k in ('p_adj','cal_p','model_p','p'):
  v=prob(p.get(k))
  if v is not None: return v,k
 return None,None

instances=[]; invalid=[]
for tag in sorted(settled):
 pi,p=placed[tag]; gi,g=grades[tag]; si,s=settled[tag]
 assert p.get('ticker')==g.get('ticker')==s.get('ticker'),tag
 pl={(x['ticker'],str(x['side']).lower()):x for x in p['legs']}
 gr={(x['market_ticker'],str(x['side']).lower()):x for x in g['legs']}
 assert len(pl)==len(p['legs']) and len(gr)==len(g['legs']) and set(pl)==set(gr),tag
 for key,leg in pl.items():
  grade=gr[key]; status=grade.get('market_status'); result=str(grade.get('result','')).lower()
  outcome=grade.get('outcome'); side=key[1]
  n,field=pick_p(leg)
  ask=prob(leg.get('side_ask'))
  ask_field='side_ask'
  if ask is None: ask=prob(leg.get('ask')); ask_field='ask'
  record=dict(ticket=tag,ticker=key[0],side=side,family=family(leg),game=key[0].split('-')[1] if '-' in key[0] else '',leg=leg.get('leg'),model_p=n,p_field=field,p_source=leg.get('p_source') or leg.get('model_source'),ask=ask,ask_field=ask_field,market_status=status,result=result,outcome=outcome,expiration_value=grade.get('expiration_value'),placement_line=pi,grade_line=gi,settlement_line=si)
  if status=='finalized' and result in ('yes','no') and outcome in ('hit','miss') and (outcome=='hit')==(side==result): record['y']=int(side==result)
  else: record['y']=None
  instances.append(record)

by=defaultdict(list)
for r in instances: by[(r['ticker'],r['side'])].append(r)
unique=[]
for key,rs in sorted(by.items()):
 r=rs[0].copy(); r['tickets']=','.join(x['ticket'] for x in rs);r['instances']=len(rs)
 # A missing p and a supplied p are conflicts too, as are differently timed asks.
 signatures={(x['model_p'],x['ask'],x['y'],x['family']) for x in rs}
 r['reason']=None
 if len(signatures)>1:r['reason']='conflicting p, ask, outcome, or category across ticket instances'
 elif r['y'] is None:r['reason']='void, pending, or unverifiable individual result'
 elif r['model_p'] is None:r['reason']='no recorded model probability'
 elif r['ask'] is None:r['reason']='no exact-side ask'
 r['scored']=r['reason'] is None
 unique.append(r)

def ll(p,y):
 p=max(.001,min(.999,p)); return -(y*math.log(p)+(1-y)*math.log(1-p))
def summary(rs):
 n=len(rs)
 if not n:return {'n':0}
 return dict(n=n,games=len({x['game'] for x in rs}),hits=sum(x['y'] for x in rs),mean_p=sum(x['model_p'] for x in rs)/n,mean_ask=sum(x['ask'] for x in rs)/n,brier_delta=sum((x['model_p']-x['y'])**2-(x['ask']-x['y'])**2 for x in rs)/n,logloss_delta=sum(ll(x['model_p'],x['y'])-ll(x['ask'],x['y']) for x in rs)/n,saturated=sum(x['model_p']>=.95 for x in rs))
fs=['NCAAB total OVER','NCAAB win-by-X NO','live margin/total NO','NHL player points','other']
result={'source_sha256':hashlib.sha256(raw).hexdigest(),'source_n_bytes':len(raw),'tickets':sorted(settled),'instances':len(instances),'unique_contract_sides':len(unique),'finalized_instances':sum(x['y'] is not None for x in instances),'scored_unique':sum(x['scored'] for x in unique),'exclusions':dict(Counter(x['reason'] for x in unique if x['reason'])),'families':{}}
for f in fs:
 u=[x for x in unique if x['family']==f]; pair=[x for x in u if x['scored']]
 result['families'][f]={'unique':len(u),'valid_outcome':sum(x['y'] is not None for x in u),'exclusions':dict(Counter(x['reason'] for x in u if x['reason'])),'score':summary(pair)}
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
for name,rs in [('instances.csv',instances),('contracts.csv',unique)]:
 fields=list(rs[0])
 with (OUT/name).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rs)
print(json.dumps(result,indent=2))
