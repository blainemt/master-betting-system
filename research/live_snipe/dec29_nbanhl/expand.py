import sys,json,collections
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from execpm import *
# Identify unused eligible-looking markets for future expansion.
selected=json.load(open(D+'maximum.json'))
current={key(l) for l in C['legs']}
players={(l['sport'],norm(l['player'])) for l in C['legs'] if l.get('player')}
mapping=json.load(open(D+'mapping.json'))
mapping.update(json.load(open(D+'tomorrow/mapping.json')))
Cdoc=json.load(open(D+'candidates.json'))
td=json.load(open(D+'tomorrow/candidates.json'))
blocked={**Cdoc['blocked_team_games'],**td['blocked_team_games']}
detail={}
for doc in [Cdoc,td]:
 for x in doc['details']:detail[x['ticker']]=x['reason']

# Allow a modest widening of bid/ask spread, while requiring an actual bid
# and preserving all injury, roster, transaction and model exclusions.
added=[]
from research.live_snipe import prewarm_pool as pw
from datetime import date
models=pw.load_models([date(2026,12,29),date(2026,12,30)])
for s,ms in json.load(open(D+'pool_markets.json')).items():
 for m in ms:
  if m.get('status') not in ('active','open'):continue
  sp=sport(s);g=sp+':'+m['event_ticker'].split('-')[1]
  gm=mapping.get(g)
  if not gm or gm['state']!='pre':continue
  if (dt(gm['start'])-datetime.now(timezone.utc)).total_seconds()<180:continue
  prop='PROT' in s
  player=(m.get('title') or '').split(':')[0].strip() if prop else None
  if prop:
   if 'designated as protected' not in (m.get('rules_secondary') or ''):continue
   # Only add another market for a player already verified in the fresh pool.
   if (sp,norm(player)) not in players:continue
  elif g in blocked:continue
  for side in ['yes','no']:
   k=m['ticker']+':'+side
   if k in current:continue
   try:a=float(m[side+'_ask_dollars']);b=float(m[side+'_bid_dollars'])
   except:continue
   if not(.90-1e-9<=a<=.99 and b>=.85 and a-b<=.08):continue
   # Do not reintroduce previously filtered tight markets.
   if a<=.985 and b>=.88 and a-b<=.0401:continue
   l=dict(ticker=m['ticker'],market_ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,side_ask=a,side_bid=b,
    title=m.get('title') if side=='yes' else 'NO: '+str(m.get('title')),series=s,sport=sp,game=g,game_key=g,
    player=player,morning=False,start_utc=gm['start'],espn_id=gm['id'],game_name=gm['name'],model_floor=.9,wider=True)
   if any(x in s for x in ['1H','1Q','1P']):l['partial']=True
   if prop:
    tail=m['ticker'].split('-')[-1]
    l['rung']=float(tail) if tail.isdigit() else m.get('floor_strike')
    ml=dict(l);ml['title']=m.get('title')
    pr=pw.model_prob_for_prop(ml,models)
    if pr:
     mp=pr['model_p'] if side=='yes' else 1-pr['model_p']
     l['model_p']=round(mp,4)
     if a>mp+1e-9 or mp<.9:continue
     if pr.get('projected_minutes') is not None and float(pr['projected_minutes'] or 0)<15:continue
   added.append(l)
print('added',len(added),collections.Counter((x['sport'],x['series'],x['side']) for x in added))
json.dump(added,open(D+'wider_candidates.json','w'),indent=1)

# Also inspect candidates for players not previously included, to estimate lost coverage.
