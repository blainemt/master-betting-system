import sys,json,collections
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
import fullmodel as F,model as M,props
b,ss,mapping,states=F.M.CURRENT_SUMMARIES,0,0,0
b,ss,mapping,states=json.load(open(M.D+'fresh.json'))
M.CURRENT_SUMMARIES=ss
props.INJURY_DATA={'NBA':M.getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')}
pool=json.load(open(M.D+'pool_markets.json'))
c=json.load(open(M.D+'candidates.json'))['legs']
for l in c:
 if l['game'] in ('NCAAB:26DEC29SDSUUCLA','NBA:26DEC29BKNPOR') or (l['game']=='NCAAB:26DEC29YALESF'):
  k=l['sport']+':'+l['espn_id']
  print(json.dumps(l))
  print('forecast',F.GF.get(k))
  print('state',json.dumps({a:v for a,v in states[k].items() if a!='teams'}))
  break

cnt=collections.Counter()
samples=collections.defaultdict(list)
for s,ms in pool.items():
 sp=M.sport(s)
 for m in ms:
  game=sp+':'+m['event_ticker'].split('-')[1]
  v=mapping.get(game)
  if not v:continue
  g=states.get(sp+':'+v['id'])
  if not g:continue
  for side in ['yes','no']:
   try:ask=float(m.get(side+'_ask_dollars') or 0)
   except:continue
   if not(.9<=ask<.99):continue
   player=str(m.get('title') or '').split(':')[0].strip() if 'PROT' in s else None
   l=dict(ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,series=s,sport=sp,game=game,espn_id=v['id'],player=player)
   try:ok,why,info=F.assess(l,m,states,mapping)
   except Exception as e:ok=False;why='ERR '+repr(e)
   cat=(sp,'prop' if player else 'game',g['state'])
   reason=why.split(':')[0]
   import re
   reason=re.sub(r'[0-9.<>=/]+','#',why)
   cnt[(cat,reason)]+=1
   if len(samples[(cat,reason)])<2:
    samples[(cat,reason)].append((side,ask,m.get(side+'_bid_dollars'),m.get('title')))
for k,v in sorted(cnt.items(),key=lambda x:str(x[0])):
 print(k,v,samples[k])
