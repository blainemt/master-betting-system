import sys,json,collections,re
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_nbanhl/')
c=json.loads((D/'candidates.json').read_text())
m=json.loads((D/'mapping.json').read_text())
gs=json.loads((D/'goalies_parsed.json').read_text())
pool=json.loads((D/'pool_markets.json').read_text())
extra=json.loads((D/'extra_markets.json').read_text())
added=[]
for s in ['KXNBA1H','KXNBA1HSPREAD','KXNBA1HTOTAL','KXNBA1Q','KXNBA1QSPREAD','KXNBA1QTOTAL','KXNHL1P','KXNHL1PSPREAD','KXNHL1PTOTAL']:
 ms=[x for x in extra.get(s,[]) if '26DEC29' in x['event_ticker']]
 pool[s]=ms
 for x in ms:
  if x.get('status') not in ('active','open'):continue
  sp='NBA' if s.startswith('KXNBA') else 'NHL'
  g=sp+':'+x['event_ticker'].split('-')[1]
  game=m.get(g)
  if not game or game['start']<='2026-12-30T00:30' or game['state']!='pre' or g in c['blocked_team_games']:continue
  for side in ['yes','no']:
   try:a=float(x[side+'_ask_dollars']);b=float(x[side+'_bid_dollars'])
   except:continue
   if not (.9-1e-9<=a<=.985 and b>=.86 and a-b<=.0601):continue
   l=dict(ticker=x['ticker'],market_ticker=x['ticker'],event_ticker=x['event_ticker'],side=side,side_ask=a,side_bid=b,
    title=(x.get('title') if side=='yes' else 'NO: '+str(x.get('title'))),series=s,sport=sp,game=g,game_key=g,player=None,
    morning=False,start_utc=game['start'],espn_id=game['id'],game_name=game['name'],model_floor=.90,partial=True)
   if sp=='NHL':
    gn={re.sub('[^a-z]','',k.lower()):v for k,v in gs.items()}
    l['goalies']={}
    for t in game['teams']:
     v=gn.get(re.sub('[^a-z]','',t['displayName'].lower()),{})
     l['goalies'][t['abbreviation']]=dict(name=v.get('goalie'),status=v.get('status'))
   added.append(l)
c['legs']=[l for l in c['legs'] if not l.get('partial')]+added
(D/'pool_markets.json').write_text(json.dumps(pool))
(D/'candidates.json').write_text(json.dumps(c,indent=1))
print('added',len(added),collections.Counter(l['game'] for l in added))

p=D/'execpm.py';s=p.read_text()

needle='def conflict(x,l):'+chr(10)
insert=r'''def period(l):
 s=l['series']
 for p in ['1H','1Q','1P']:
  if p in s:return p
 return 'full'

def margin(l):
 # Return implied full/period support? Encode directional team backing.
 s=l['series'];t=team_code(l)
 if s.endswith('SPREAD'):
  return dict(team=t,backing=1 if l['side']=='yes' else -1)
 if s.endswith(('GAME','1H','1Q','1P')):
  return dict(team=t,backing=1 if l['side']=='yes' else -1)
 return None

def conflict(x,l):
 px,pl=period(x),period(l)
 if px!='full' or pl!='full':
  mx,ml=margin(x),margin(l)
  tx,tl=total_info(x),total_info(l)
  if px==pl:
   if mx and ml:return True
   if tx and tl:return True
   if x.get('player') is None and l.get('player') is None and x['event_ticker']==l['event_ticker']:return True
  if px!=pl:
   # Avoid directly opposing team-winning legs across periods.
   if mx and ml:
    if mx['backing']==1 and ml['backing']==1 and mx['team']!=ml['team']:return True
    if mx['team']==ml['team'] and mx['backing']!=ml['backing']:return True
    if mx['backing']==-1 and ml['backing']==1 and mx['team']!=ml['team']:return True
    if mx['backing']==1 and ml['backing']==-1 and mx['team']!=ml['team']:return True
   # A partial-game score cannot exceed the full-game score.
   for a,b,ta,tb in [(x,l,tx,tl),(l,x,tl,tx)]:
    if ta and tb and period(a)!='full' and period(b)=='full':
     if ta['dir']==1 and tb['dir']==-1 and ta['line']>=tb['line']:return True
     if tb['kind']=='team' and ta['dir']==1 and tb['dir']==-1:
      # partial game total can exceed one team's score; don't treat as impossible.
      pass
  return False
'''
assert needle in s
s=s.replace(needle,insert,1)
old="    if not l.get('player'):score-=.15"
assert old in s
s=s.replace(old,old+chr(10)+"    if l.get('partial'):score+=.55")
s=s.replace("range(1,13)","range(1,17)")
p.write_text(s)
