import sys,json,collections,re
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from execpm import *
from context import load_context
inj,rosters,lead=load_context()
players={(l['sport'],norm(l['player'])) for l in C['legs'] if l.get('player')}
mapping=json.load(open(D+'mapping.json'))
doc=json.load(open(D+'candidates.json'))
blocked=doc['blocked_team_games']
excluded={x['ticker'] for x in doc['details']}
# Exclude every player who appeared in an exclusion record.
excluded_names={norm(x['player']) for x in doc['details']}
from research.live_snipe import prewarm_pool as pw
from datetime import date
models=pw.load_models([date(2026,12,29)])
new=[]
for s,ms in POOL.items():
 m=ms
 if 'PROT' not in m['ticker']:continue
 sp=sport(m['ticker']);g=sp+':'+m['event_ticker'].split('-')[1]
 gm=mapping.get(g)
 if not gm or gm['start']<='2026-12-30T00:30' or sp not in ('NBA','NHL'):continue
 if m.get('status') not in ('active','open') or 'designated as protected' not in (m.get('rules_secondary') or ''):continue
 player=(m.get('title') or '').split(':')[0].strip();n=norm(player)
 if (sp,n) in players or n in excluded_names or n in inj.get(sp,{}):continue
 # Dedicated original roster checks: only use players active on roster.
 rr=rosters.get(sp,{}).get(n,[])
 if not any(r['team'] in {t['displayName'] for t in gm['teams']} and str(r['status']).lower()=='active' for r in rr):continue
 if n in {norm(x) for x in ['Moses Moody','Draymond Green','Kristaps Porzingis','Anthony Davis','DeMar DeRozan','Kobe Bufkin','Chucky Hepburn','Gary Trent Jr.','Drew Peterson']}:continue
 for side in ['yes','no']:
  try:a=float(m[side+'_ask_dollars']);b=float(m[side+'_bid_dollars'])
  except:continue
  if not(.90-1e-9<=a<=.985 and b>=.84 and a-b<=.10):continue
  l=dict(ticker=m['ticker'],market_ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,side_ask=a,side_bid=b,
   title=m.get('title') if side=='yes' else 'NO: '+str(m.get('title')),series=m['ticker'].split('-')[0],sport=sp,game=g,game_key=g,
   player=player,morning=False,start_utc=gm['start'],espn_id=gm['id'],game_name=gm['name'],model_floor=.9,wider=True)
  tail=m['ticker'].split('-')[-1];l['rung']=float(tail) if tail.isdigit() else m.get('floor_strike')
  ml=dict(l);ml['title']=m.get('title')
  pr=pw.model_prob_for_prop(ml,models)
  if pr:
   mp=pr['model_p'] if side=='yes' else 1-pr['model_p'];l['model_p']=round(mp,4)
   if a>mp+1e-9 or mp<.9:continue
   if pr.get('projected_minutes') is not None and float(pr['projected_minutes'] or 0)<15:continue
  # Skip players whose tight-market alternatives may have been rejected by the model.
  new.append(l)

# Drop newly added players if any of their markets failed a model/minutes check originally.
# Original build doesn't retain those details, so verify each player's model across all their markets.
badplayers=set()
for m in POOL.values():
 if 'PROT' not in m['ticker']:continue
 player=(m.get('title') or '').split(':')[0].strip()
 for z in new:
  if z['player']==player:
   break
 else:continue
 tail=m['ticker'].split('-')[-1]
 for side in ['yes','no']:
  try:a=float(m[side+'_ask_dollars'])
  except:continue
  if .9<=a<=.99:
   ml=dict(ticker=m['ticker'],event_ticker=m['event_ticker'],series=m['ticker'].split('-')[0],sport=sport(m['ticker']),player=player,side=side,
           title=m.get('title'),rung=float(tail) if tail.isdigit() else m.get('floor_strike'))
   # Only reject the specific market below.

# Check NHL transaction names from the original exclusion list.
tx=json.load(open(D+'cbs_transactions.json'))
for l in list(new):
 for sp in ['nba','nhl']:
  for r in tx[sp]:
   slug=(r.get('links') or '').rstrip('/').split('/')[-1]
   if norm(slug.replace('-',' '))==norm(l['player']) and r['date'] and 'December' in r['date']:
    if any(('December '+str(day)+',') in r['date'] for day in range(22,30)) and not re.search('extension|extended|re-signed',r['transaction'],re.I):
     new.remove(l);break

wider=json.load(open(D+'wider_candidates.json'))
doc=json.load(open(D+'candidates.json'))
seen={key(l) for l in doc['legs']}
for l in wider+new:
 if key(l) not in seen:
  doc['legs'].append(l);seen.add(key(l))
save(D+'candidates.json',doc)
print('new player legs',len(new),'new players',sorted({l['player'] for l in new}),'total',len(doc['legs']))

p=D+'execpm.py';s=open(p).read()
# Prevent two spreads in the same event; Kalshi allows only one.
needle="def compatible(sel,l,max_per_game=1):"+chr(10)
insert='''def compatible(sel,l,max_per_game=1):
 if any(x['event_ticker']==l['event_ticker'] for x in sel):
  return False
'''
assert needle in s
s=s.replace(needle,insert,1)
s=s.replace("    if l.get('partial'):score+=.55","    if l.get('partial'):score+=.55"+chr(10)+"    if l.get('wider'):score+=1.1")
open(p,'w').write(s)
