#!/usr/bin/env python3
"""Read-only calibration of the saved r194 ticket join and actual settlement ledger."""
import collections, datetime, hashlib, json, math, re
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import numpy as np

ROOT=Path('research/model_continuous/round_225')
LEDGER=Path('data/real_kalshi_combos.jsonl')
JOIN=Path('research/model_continuous/round_194/legs.jsonl')
MANIFEST=Path('research/model_continuous/round_194/results.json')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def fee(p):
 p=Decimal(str(p)); total=p+Decimal('.07')*p*(1-p)
 return float(total.quantize(Decimal('.0001'),rounding=ROUND_CEILING)-p)
def val(x):
 try:
  v=float(x); return v if math.isfinite(v) else None
 except (TypeError,ValueError): return None
index=[json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()]
settlements=collections.defaultdict(list); fills=collections.defaultdict(list)
for x in index:
 t=x.get('ticker') if x.get('event')=='settlement' else x.get('market_ticker')
 if not t: continue
 if x.get('event')=='settlement': settlements[t].append(x)
 else: fills[t].append(x)
rows=[json.loads(l) for l in JOIN.read_text().splitlines() if l.strip()]
valid={}; conflicts=[]
for t,ss in settlements.items():
 outcomes={(x.get('result'),x.get('won')) for x in ss if x.get('result') in ('yes','no') and isinstance(x.get('won'),bool)}
 if len(outcomes)==1:
  candidates=[x for x in ss if (x.get('result'),x.get('won')) in outcomes]
  # Dollar figures must agree across duplicates; otherwise exclude the ticket.
  dollar={(val(x.get('stake')),val(x.get('payout'))) for x in candidates}
  if len(dollar)==1: valid[t]=candidates[0]
  else: conflicts.append(t)
 elif len(outcomes)>1:conflicts.append(t)
graded=[x for x in rows if x.get('status')=='graded' and x.get('ticket') in valid]
paired=[x for x in graded if x.get('p') is not None and x.get('ask') is not None and x.get('ask_field') in ('ask_now','market_ask','yes_ask','live_ask')]
for x in paired:
 m=re.match(r'(\d\d)(OCT|NOV|DEC)(\d\d)',x.get('game') or '')
 x['game_date']=datetime.datetime.strptime('20'+''.join(m.groups()),'%Y%b%d').date().isoformat() if m else None
 x['assumed_fee']=fee(x['ask'])
def metrics(a):
 n=len(a)
 if not n:return {'n':0}
 return {'n':n,'hits':sum(x['hit'] for x in a),'tickets':len({x['ticket'] for x in a}), 'games':len({(x['sport'],x['game']) for x in a if x.get('game')}),'dates':len({x['game_date'] for x in a if x.get('game_date')}),'mean_p':sum(x['p'] for x in a)/n,'mean_ask':sum(x['ask'] for x in a)/n,'mean_assumed_ask_fee':sum(x['ask']+x['assumed_fee'] for x in a)/n,'p_lt_ask_fee':sum(Decimal(str(x['p'])) < Decimal(str(x['ask']))+Decimal(str(x['assumed_fee'])) for x in a), 'brier_diff':sum((x['p']-x['hit'])**2-(x['ask']-x['hit'])**2 for x in a)/n,'ll_diff':sum(loss(x['p'],x['hit'])-loss(x['ask'],x['hit']) for x in a)/n}
def loss(p,y):
 p=max(.001,min(.999,p));return -y*math.log(p)-(1-y)*math.log1p(-p)
def boot(a,key):
 gs=collections.defaultdict(list)
 for x in a:
  k=(x.get('sport'),x.get('game')) if key=='game' and x.get('game') else x.get('game_date') if key=='date' else None
  if k is not None:gs[k].append(x)
 if len(gs)<2:return {'clusters':len(gs),'rows':sum(map(len,gs.values())),'ci':None}
 vals=[]
 for group in gs.values():
  vals.append([len(group),sum(x['p']-x['hit'] for x in group),sum((x['p']-x['hit'])**2-(x['ask']-x['hit'])**2 for x in group),sum(loss(x['p'],x['hit'])-loss(x['ask'],x['hit']) for x in group)])
 mat=np.array(vals);rng=np.random.default_rng(225 if key=='game' else 226);idx=rng.integers(0,len(mat),size=(2000,len(mat)));s=mat[idx].sum(axis=1);q=np.quantile(s[:,1:]/s[:,0,None],[.025,.975],axis=0)
 return {'clusters':len(gs),'rows':int(mat[:,0].sum()),'ci_p_minus_hit':q[:,0].tolist(),'ci_brier_diff':q[:,1].tolist(),'ci_ll_diff':q[:,2].tolist()}
bins=[('<50%',0,.5),('50–<60%',.5,.6),('60–<70%',.6,.7),('70–<80%',.7,.8),('80–<90%',.8,.9),('90–<95%',.9,.95),('95–100%',.95,1.00001),('70–<90%',.7,.9)]
bucket={name:metrics([x for x in paired if lo<=x['p']<hi]) for name,lo,hi in bins}
# Explicit settlement event and linked fill with an actual stored joint p and stake/payout.
ticket_ids=sorted({x['ticket'] for x in graded}); tickets=[]
for t in ticket_ids:
 fs=[x for x in fills[t] if val(x.get('model_joint')) is not None]
 if len(fs)!=1:continue
 f=fs[0];s=valid[t];p=val(f.get('model_joint'));stake=val(s.get('stake'));payout=val(s.get('payout'))
 if p is None or not 0<=p<=1 or stake is None or payout is None:continue
 tickets.append({'ticket':t,'p':p,'hit':int(s['won']),'stake':stake,'payout':payout})
out={'label':'live-tier only, understates historical loss','source_hashes':{str(p):digest(p) for p in (LEDGER,JOIN,MANIFEST)},'settled_ticket_join':{'graded_leg_occurrences':len(graded),'tickets':len(ticket_ids),'paired_occurrences':len(paired),'unique_ticker_sides':len({(x['ticker'],x['side']) for x in paired}),'missing_p':sum(x.get('p') is None for x in graded),'missing_ask':sum(x.get('ask') is None for x in graded),'status_counts_all_join':dict(collections.Counter(x['status'] for x in rows)),'conflicting_settlement_tickets':len(conflicts),'paired_by_ask_field':dict(collections.Counter(x['ask_field'] for x in paired))},'overall':metrics(paired),'bucket':bucket,'clusters':{k:boot(paired,k) for k in ('game','date')},'ticket_joint':{'n':len(tickets),'hits':sum(x['hit'] for x in tickets),'mean_p':sum(x['p'] for x in tickets)/len(tickets) if tickets else None,'stake':sum(x['stake'] for x in tickets),'payout':sum(x['payout'] for x in tickets),'net':sum(x['payout']-x['stake'] for x in tickets),'tickets':tickets},'nov30':metrics([x for x in paired if x['ticket_date_pt']=='2026-11-30']),'sports':{sport:{'metrics':metrics([x for x in paired if x['sport']==sport]),'game_boot':boot([x for x in paired if x['sport']==sport],'game')} for sport in sorted({x['sport'] for x in paired if x['sport']})}}
(ROOT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
(ROOT/'paired.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in paired))
print(json.dumps({k:v for k,v in out.items() if k not in ('ticket_joint','source_hashes')},indent=2));print('ticket_joint',json.dumps({k:v for k,v in out['ticket_joint'].items() if k!='tickets'}))
