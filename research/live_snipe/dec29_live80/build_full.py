import sys,json,collections,time,shutil
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
import fullmodel as F
import model as M
import props
from model import *

t0=time.time()
from concurrent.futures import ThreadPoolExecutor
from fetch import markets as fetch_series
initial_pool=json.load(open(D+'pool_markets.json'))

fetch_pool=ThreadPoolExecutor(12)
fetch_futures={s:fetch_pool.submit(fetch_series,s) for s in initial_pool}

b,ss,mapping,states=build_snapshot()
json.dump([b,ss,mapping,states],open(D+'fresh.json','w'))
inj=getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
props.INJURY_DATA={'NBA':inj};props.CTX=None
old=json.load(open(D+'candidates.json'))
preblock=set(old.get('blocked_team_games') or [])
pool=dict(initial_pool)
for s,future in fetch_futures.items():
 try:
  _,fresh_ms=future.result()
  if fresh_ms:pool[s]=fresh_ms
 except Exception as e:
  print('market refresh error',s,type(e).__name__)
fetch_pool.shutdown(wait=False)
legs=[];drops=collections.Counter()
for s,ms in pool.items():
 sp=sport(s)
 if not sp:continue
 if 'PROT' in s and not (s.startswith('KXNBA') and s[5:] in F.PKEYS):continue
 for m in ms:
  game=sp+':'+m['event_ticker'].split('-')[1]
  v=mapping.get(game)
  if not v:continue
  g=states.get(sp+':'+v['id'])
  if not g:continue
  for side in ['yes','no']:
   try:ask=float(m[side+'_ask_dollars'])
   except:continue
   if ask<.8 or ask>=.99:continue
   player=str(m.get('title') or '').split(':')[0].strip() if 'PROT' in s else None
   # NO player props are allowed as alternative lines, but protect only YES if previously preferred.
   l=dict(ticker=m['ticker'],market_ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,
     series=s,sport=sp,game=game,game_key=game,espn_id=v['id'],player=player,
     title=m.get('title') if side=='yes' else 'NO: '+str(m.get('title')),
     start_utc=v['start'],model_floor=.8,morning=False,pregame_block=game in preblock)
   ok,why,info=F.assess(l,m,states,mapping)
   if not ok:
    drops[re.sub(r'[0-9.<>=/:]+','#',why)]+=1;continue
   l.update(info)
   if player:
    l['segment']='full';l['kind']='PROP';l['subject_id']=info.get('player_team_id')
   else:
    per,kind=classify(s);l['segment']=per;l['kind']=kind
    l['subject_id']=team_subject(m,g) if kind!='TOTAL' else None
   l['line']=m.get('floor_strike')
   legs.append(l)

uniq={}
for l in legs:
 if l['kind'] in ('GAME','1H','1Q','1P'):
  g=states[l['sport']+':'+l['espn_id']];ids=list(g['teams']);sid=l['subject_id']
  winner=sid if l['side']=='yes' else next((i for i in ids if i!=sid),None)
  k=(l['game'],l['segment'],'winner',winner)
 else:k=(l['ticker'],l['side'])
 if k not in uniq or (l['side_ask'],-l['side_bid'])<(uniq[k]['side_ask'],-uniq[k]['side_bid']):uniq[k]=l
legs=list(uniq.values())
def stable(l):
 p=l.get('model_p')
 if p is None:return True
 lp=l.get('live_p')
 return (l['side_ask']>=0.8+.01-1e-9 and p>=0.8+.015
         and p-l['side_ask']>=.015 and (lp is None or float(lp)>=0.8+.015))
stable_legs=[l for l in legs if stable(l)]
import math
games={}
for l in stable_legs:
 games[l['game']]=min(games.get(l['game'],1.),l['side_ask'])
capacity=math.prod(1/v for v in games.values())
required=4 if 0.8>=.9 else 12
if len(stable_legs)>=3:
 legs=stable_legs
import ast,os
recent=set()
for logname in ['run_live80.log', 'finish_missing.log']:
 lp=D+logname
 if not os.path.exists(lp):continue
 recent_lines=[]
 for line in open(lp,errors='replace'):
  if line.startswith('FILLED '):
   recent_lines=[]
  elif line.startswith('Final check rejected legs '):
   recent_lines.append(line)
 for line in recent_lines[-5:]:
  try:
   for b in ast.literal_eval(line.split('Final check rejected legs ',1)[1].strip()):
    recent.add((b['ticker'],b['side']))
  except Exception:pass
filtered=[l for l in legs if (l['ticker'],l['side']) not in recent]
if len(filtered)>=8:
 legs=filtered
# Limit exposure to live-price changes by keeping a smaller set of strong candidates.
def confidence(l):
 p=l.get('model_p')
 if p is None:p=float(l.get('live_p') or 0)
 lp=l.get('live_p')
 lower=min(float(p),float(lp)) if lp is not None else float(p)
 return min(float(p)-float(l['side_ask']),.15)+.3*(float(l['side_bid'])-float(l['side_ask']))+.1*(lower-.8)

ranked_legs=sorted(legs,key=confidence,reverse=True)
selected_small=[]
used_games=set()
for l in ranked_legs:
 if l.get('player') or l.get('segment')!='full':continue
 if l['game'] in used_games:continue
 selected_small.append(l);used_games.add(l['game'])
 if len(selected_small)>=12:break
if len(selected_small)>=4:
 # Allow several alternatives per selected game for the runner's own selection.
 legs=[l for l in ranked_legs if l['game'] in used_games and not l.get('player') and l.get('segment')=='full']
shutil.copy(D+'candidates.json',D+'candidates_previous.json')
json.dump(dict(legs=legs,blocked_team_games=list(preblock)),open(D+'candidates.json','w'),indent=1)
print('elapsed',round(time.time()-t0,1),'legs',len(legs),collections.Counter((l['sport'],l['phase'],bool(l.get('player')),l['near_locked_fallback']) for l in legs))
print('drops',drops.most_common(40))
for l in sorted(legs,key=lambda x:(x['game'],x['side_ask'])):
 print(l['game'],l['side'],l['side_ask'],'model',l['model_p'],'lock' if l['near_locked_fallback'] else '',l['title'],l['game_state'])
