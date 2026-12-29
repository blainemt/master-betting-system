#!/usr/bin/env python3
"""Independently reconstruct complete qualifying sample from the saved receipt."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, re, statistics
from pathlib import Path
from zoneinfo import ZoneInfo
p=Path(__file__).resolve().parent
r=json.loads(gzip.decompress((p/'receipt.json.gz').read_bytes()))
c=json.loads((p/'capture.json').read_text())
h=lambda b:hashlib.sha256(b).hexdigest()
checks={}
checks['receipt_hash']=h((p/'receipt.json.gz').read_bytes())==c['receipt_sha256']
checks['protocol_hash']=h((p/'PREREG.md').read_bytes())==r['protocol_sha256']
checks['code_hash']=h((p/'capture.py').read_bytes())==r['code_sha256']
selector=p.parents[2]/'round_223'/'selector.py'
checks['selector_hash']=h(selector.read_bytes())==r['selector_sha256']
bodies=[]
for read in r['reads']:
 raw=base64.b64decode(read['body_b64'],validate=True)
 assert read['status']==200 and h(raw)==read['sha256']
 bodies.append(json.loads(raw))
checks['raw_hashes']=True
checks['all_schedule_pregame']=all(e.get('status',{}).get('type',{}).get('state')=='pre' for e in bodies[0]['events'])
checks['pagination_ends']=bool(bodies[1:]) and not bodies[-1].get('cursor') and all(x.get('cursor') for x in bodies[1:-1])
normalize=lambda x:re.sub(r'[^a-z0-9]','',str(x).casefold())
games=[]
for ev in bodies[0]['events']:
 try:
  start=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00'))
  if start.astimezone(ZoneInfo('America/New_York')).date()!=dt.date(2026,12,2):continue
  teams=[]
  for competitor in ev['competitions'][0]['competitors']:
   team=competitor['team'];teams.append({normalize(team.get(k,'')) for k in ('displayName','shortDisplayName','location','name')}-{''})
  if len(teams)==2:games.append((str(ev['id']),start,teams))
 except (KeyError,IndexError,TypeError):continue
end=dt.datetime.fromisoformat(r['reads'][-1]['end'])
events={}
for doc in bodies[1:]:
 for ev in doc['events']:
  t=ev.get('event_ticker','')
  if t.startswith('KXNCAAMBGAME-26DEC02'):
   assert t not in events;events[t]=ev
used=set();expected={};excluded=collections.Counter()
for event_ticker,ev in sorted(events.items()):
 try:
  rawrows=[];names=set()
  for m in ev['markets']:
   if m.get('status') not in ('active','open'):continue
   name=normalize(m.get('yes_sub_title',''));ticker=m.get('ticker','')
   if not name or name in names or not ticker.startswith(event_ticker+'-') or m.get('event_ticker',event_ticker)!=event_ticker:raise ValueError('ambiguous market identity')
   names.add(name)
   try:
    bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
    ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
   except (KeyError,TypeError,ValueError):continue
   if math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask<1:rawrows.append((name,ticker,bid,ask,m))
  if len(rawrows)!=2:raise ValueError('not exactly two priced teams')
  a,b=[z[0] for z in rawrows]
  matched=[g for g in games if (a in g[2][0] and b in g[2][1]) or (a in g[2][1] and b in g[2][0])]
  if len(matched)!=1:raise ValueError('not uniquely matched')
  game=matched[0]
  if game[0] in used:raise ValueError('duplicate game')
  if (game[1]-end).total_seconds()<5700:raise ValueError('too near start')
  for _,ticker,bid,ask,m in rawrows:
   v=m.get('no_ask_dollars')
   if v is None and m.get('no_ask') is not None:v=float(m['no_ask'])/100
   if v is not None and math.isfinite(float(v)) and abs(float(v)-(1-bid))>1e-8:raise ValueError('direct NO ask disagrees with complement')
  used.add(game[0]);expected[event_ticker]=(game,sorted(rawrows,key=lambda x:x[1]))
 except (KeyError,ValueError,TypeError) as e:excluded[str(e)]+=1
checks['exact_sample']=set(expected)=={x['event_ticker'] for x in c['selected']}
checks['exclusion_counts']=dict(excluded)==c['counts']['excluded']
def cost(p):return p+.07*p*(1-p)
values={'yes_pair':[],'no_pair_derived':[]}; earliest=[]
for x in c['selected']:
 game,rows=expected[x['event_ticker']]
 assert x['schedule_id']==game[0]
 earliest.append((game[1]-end).total_seconds()/60)
 for k,asks in [('yes_pair',[r[3] for r in rows]),('no_pair_derived',[1-r[2] for r in rows])]:
  total=sum(map(cost,asks)); stress=sum(cost(z+.01) for z in asks) if all(z+.01<=1 for z in asks) else None
  assert all(abs(a-b)<1e-9 for a,b in zip(asks,x[k]['asks']))
  assert abs(x[k]['cost']-total)<1e-9 and abs(x[k]['bound']-(1-total))<1e-9
  assert (stress is None and x[k]['stress_cost'] is None) or (stress is not None and abs(x[k]['stress_cost']-stress)<1e-9)
  values[k].append(1-total)
checks['arithmetic_and_game_identity']=True
checks['selected_count']=len(expected)==c['counts']['selected']
for k in values:
 checks[k+'_count']=sum(v>1e-10 for v in values[k])==c['counts'][k+'_positive']
 checks[k+'_stress_count']=sum(x[k]['stress_bound'] is not None and x[k]['stress_bound']>1e-10 for x in c['selected'])==c['counts'][k+'_stress_positive']
stats={k:{'n':len(v),'min_bound':min(v) if v else None,'median_bound':statistics.median(v) if v else None,'max_bound':max(v) if v else None} for k,v in values.items()}
out={'checks':checks,'all_pass':all(checks.values()),'bounds':stats,'minimum_minutes_before_tip':min(earliest) if earliest else None,'requests':len(r['reads']),'excluded':dict(excluded)}
(p/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
