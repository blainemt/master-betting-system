import sys,json,collections,math,requests,concurrent.futures as cf
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
from model import *

def injuries():
 out={}
 for sp,p in PATHS.items():
  try:out[sp]=getj(f'https://site.api.espn.com/apis/site/v2/sports/{p}/injuries')
  except Exception as e:out[sp]={'error':str(e),'injuries':[]}
 return out

if __name__=='__main__':
 b=json.load(open(D+'boards.json'));ss=json.load(open(D+'summaries.json'))
 mapping=json.load(open(D+'mapping.json'))
 pool=json.load(open(D+'pool_markets.json'))
 states={}
 for sp,d in b.items():
  for e in d['events']:
   if e['status']['type']['state'] in ('in','pre'):
    states[sp+':'+e['id']]=game_state(sp,e,ss.get(sp+':'+e['id']))
 inj=injuries();json.dump(inj,open(D+'injuries.json','w'))
 unresolved=[]
 for sp in ['NBA','NHL']:
  for t in inj[sp].get('injuries',[]):
   for i in t.get('injuries',[]):
    st=str(i.get('status') or '')
    if re.search('questionable|doubtful|day.to.day|game.time|gtd|dtd',st,re.I):
     unresolved.append((sp,t.get('displayName'),(i.get('athlete') or {}).get('displayName'),st,i.get('shortComment')))
 
 legs=[];drops=collections.Counter()
 preblock=set()
 for g,v in mapping.items():
  st=states.get(g.split(':')[0]+':'+v['id'])
  if not st or st['state']!='pre':continue
  names={t['displayName'] for t in v['teams']}
  relevant=[x for x in unresolved if x[1] in names]
  print('PRE',g,v['name'],relevant)
  # Conservative: avoid pregame team legs if a key player remains unresolved.
  if any(x[2] in ('Luka Doncic','LeBron James','Joel Embiid','Victor Wembanyama','Kevin Durant','Anthony Davis','Cade Cunningham') for x in relevant):
   preblock.add(g)
  if names & {'Washington Wizards','Golden State Warriors'}:preblock.add(g)

 for s,ms in pool.items():
  sp=sport(s)
  if not sp or 'PROT' in s:continue
  for m in ms:
   game=sp+':'+m['event_ticker'].split('-')[1]
   v=mapping.get(game)
   if not v:continue
   for side in ['yes','no']:
    l=dict(ticker=m['ticker'],market_ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,
      series=s,sport=sp,game=game,game_key=game,espn_id=v['id'],player=None,
      title=m.get('title') if side=='yes' else 'NO: '+str(m.get('title')),
      start_utc=v['start'],model_floor=.9,morning=False,pregame_block=game in preblock)
    ok,why,info=assess(l,m,states,mapping)
    if not ok:
     drops[why.split(':')[0].split(' ')[0]]+=1;continue
    if info['side_ask']>.985:
     # Already-decided markets add almost nothing and may settle before placement.
     continue
    l.update(info)
    g=states[sp+':'+v['id']]
    per,kind=classify(s)
    l['segment']=per;l['kind']=kind
    subject=team_subject(m,g) if kind not in ('TOTAL',) else None
    l['subject_id']=subject
    l['line']=m.get('floor_strike')
    legs.append(l)

 # Avoid equivalent opposite moneyline markets: keep the cheaper side for same direction.
 uniq={}
 for l in legs:
  if l['kind'] in ('GAME','1H','1Q','1P'):
   g=states[l['sport']+':'+l['espn_id']]
   ids=list(g['teams'])
   sid=l['subject_id']
   winner=sid if l['side']=='yes' else next((i for i in ids if i!=sid),None)
   k=(l['game'],l['segment'],'winner',winner)
  else:k=(l['ticker'],l['side'])
  if k not in uniq or (l['side_ask'],-l['side_bid'])<(uniq[k]['side_ask'],-uniq[k]['side_bid']):
   uniq[k]=l
 legs=list(uniq.values())
 json.dump(dict(legs=legs,blocked_team_games=list(preblock)),open(D+'candidates.json','w'),indent=1)
 print('legs',len(legs),'drops',drops)
 grouped=collections.defaultdict(list)
 for l in legs:grouped[l['game']].append(l)
 for k,v in sorted(grouped.items()):
  print('==',k,v[0]['phase'],v[0]['game_state'],'n',len(v),collections.Counter((l['segment'],l['kind']) for l in v))
  for l in sorted(v,key=lambda x:x['side_ask'])[:4]:
   print(' ',l['side'],l['side_ask'],l['side_bid'],l.get('live_p'),l['title'])
