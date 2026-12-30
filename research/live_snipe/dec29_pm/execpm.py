import sys,json,time,math,collections,os,random,fcntl,glob
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_pm')
from mapping import *
from research.live_snipe import fast_parlay_placer as fp
from scripts import requote_loop as rq
import requests
PT=ZoneInfo('America/Los_Angeles')
ROOT='/workspace/master-betting/'

def save(p,o):
 tmp=p+'.tmp'
 with open(tmp,'w') as f:json.dump(o,f,indent=1,default=str)
 os.replace(tmp,p)
def key(l):return l['ticker']+':'+l['side']
def transport():return fp.Transport(fp.default_req(),allow_writes=True,deadline=time.monotonic()+300)
def balance(t):
 s,b=t('GET',fp.TRADE+'/portfolio/balance')
 if s!=200:raise RuntimeError(('balance',s,b))
 return float(b.get('balance_dollars') if b.get('balance_dollars') is not None else b['balance']/100)
def posted(ls):return math.prod(1/float(l['side_ask']) for l in ls)
def stats(ls):
 ps=[float(l['side_ask']) for l in ls]
 return dict(n=len(ls),games=len(set(l['game'] for l in ls)),posted=round(posted(ls),1),min=min(ps) if ps else None,
 avg=round(sum(ps)/len(ps),4) if ps else None,sports=dict(collections.Counter(l['sport'] for l in ls)),
 morning=sum(bool(l.get('morning')) for l in ls),props=sum(bool(l.get('player')) for l in ls))

def fresh_games():
 out={}
 paths={'NBA':'basketball/nba','NHL':'hockey/nhl','NCAAB':'basketball/mens-college-basketball'}
 from concurrent.futures import ThreadPoolExecutor
 def one(kv):
  sp,p=kv
  url=f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates=20261229&limit=1000'+('&groups=50' if sp=='NCAAB' else '')
  r=requests.get(url,timeout=20);r.raise_for_status()
  return sp,r.json()['events']
 with ThreadPoolExecutor(3) as ex:
  for sp,es in ex.map(one,paths.items()):
   for e in es:out[(sp,e['id'])]=e
 return out

def refresh(t,ls):
 ms,errs=fp.fetch_markets(t,[l['ticker'] for l in ls],workers=16)
 games=fresh_games();now=datetime.now(timezone.utc)
 good=[];bad=[]
 for l in ls:
  m=ms.get(l['ticker']);reason=None
  e=games.get((l['sport'],l['espn_id']))
  if not m:reason='market unavailable '+str(errs.get(l['ticker']))
  elif m.get('status') not in ('active','open'):reason='market '+str(m.get('status'))
  elif not e:reason='ESPN game unavailable'
  elif e['status']['type']['state']!='pre' or (dt(e['date'])-now).total_seconds()<120:reason='game started or imminent'
  elif not e['competitions'][0].get('timeValid',True):reason='invalid start time'
  else:
   try:
    ask=float(m[l['side']+'_ask_dollars']);bid=float(m[l['side']+'_bid_dollars'])
   except Exception:ask=0;bid=0
   if ask<.90-1e-9:reason=f'below 90%: {ask}'
   elif l.get('model_p') is not None and (ask>float(l['model_p'])+1e-9 or float(l['model_p'])<.90):reason=f'model disagreement {ask} vs {l["model_p"]}'
   elif l.get('player') and ('PROT' not in l['series'] or 'designated as protected' not in (m.get('rules_secondary') or '')):reason='unprotected prop'
  if reason:bad.append(dict(ticker=l['ticker'],side=l['side'],reason=reason))
  else:
   z=dict(l);z.update(side_ask=ask,side_bid=bid,start_utc=e['date']);good.append(z)
 return good,bad

def market_group(l):
 s=l['series']
 if l.get('player'):return 'player:'+norm(l['player'])
 if s.endswith('TEAMTOTAL'):
  return 'teamtotal:'+re.sub(r'[0-9.]+$','',l['ticker'].split('-')[2])
 if s.endswith('TOTAL'):return 'total'
 return 'winner'

def favored_team(l):
 s=l['series']
 if not (s.endswith('GAME') or s.endswith('SPREAD')):return None
 code=re.sub(r'[0-9.]+$','',l['ticker'].split('-')[2])
 return code if l['side']=='yes' else 'NOT:'+code

def compatible(sel,l,max_per_game=1):
 if any(x['ticker']==l['ticker'] for x in sel):return False
 if l.get('player') and any(x.get('player') and norm(x['player'])==norm(l['player']) for x in sel):return False
 same=[x for x in sel if x['game']==l['game'] or x['espn_id']==l['espn_id']]
 if len(same)>=max_per_game:return False
 for x in same:
  if market_group(x)==market_group(l):return False
  # Avoid combining player ceilings with team overs from the same game:
  # these are opposing tendencies.
 return True

def usage():
 u=collections.Counter()
 for f in sorted(glob.glob(D+'legs_*X.json')):
  for l in json.load(open(f)):u[key(l)]+=1
 return u

def add_to(sel,cands,target_posted,u,seed=0,maxlegs=130,exclude=()):
 sel=list(sel);rng=random.Random(seed)
 noise={key(l):rng.random() for l in cands}
 for maxg in [1,2,3,4,5]:
  while posted(sel)<target_posted and len(sel)<maxlegs:
   best=None;bs=None
   for l in cands:
    if key(l) in exclude or not compatible(sel,l,maxg):continue
    p=l['side_ask'];spread=p-l['side_bid']
    # Prefer ~90-93%, avoid morning legs and reuse across afternoon tickets.
    score=max(0,p-.90)*100
    if p>.95:score+=2.0
    score+=3.0 if l.get('morning') else 0
    score+=.65*u[key(l)]
    score+=spread*18
    if l.get('model_p') is not None:score-=.35
    if l.get('player'):
     if l['side']=='no':score+=.25
     # slightly avoid props in games with unresolved stars
     if l['game'] in BLOCKED:score+=.8
    if l['sport']=='NHL':
     gg=l.get('goalies') or {}
     normgs={norm(k):v for k,v in GS.items()}
     for ab,v in gg.items():
      if v.get('status') not in ('Confirmed',):score+=.15
    # Diversify sports modestly
    if sel:
     frac=sum(x['sport']==l['sport'] for x in sel)/len(sel)
     if frac>.75:score+=.35
    # Prefer later games slightly
    mins=(dt(l['start_utc'])-datetime.now(timezone.utc)).total_seconds()/60
    if mins<60:score+=.25
    score+=noise[key(l)]*.9
    # Avoid huge overshoot on final leg is unnecessary; smaller increments fine.
    if bs is None or score<bs:best,bs=l,score
   if best is None:break
   # If adding this produces a very large jump beyond target, still acceptable.
   sel.append(dict(best))
  if posted(sel)>=target_posted or len(sel)>=maxlegs:break
 return sel

C=json.load(open(D+'candidates.json'))
BLOCKED=C['blocked_team_games']
GS=json.load(open(D+'goalies_parsed.json'))

def quote_info(q):
 try:
  nb=float(q.get('no_bid_dollars') or 0)
  n=float(q.get('no_contracts_fp') or q.get('contracts_fp') or 0)
 except:return None
 if not (0<nb<1) or n<=0 or q.get('status') not in (None,'open'):return None
 yes=round(1-nb,4)
 return dict(id=q['id'],yes=yes,n=n,cost=round(yes*n,6),mult=round(1/yes,3),fee=round(.07*yes*(1-yes)*n,6))

def ranked(qs):
 out=[]
 for q in qs or []:
  i=quote_info(q)
  if i:out.append((i,q))
 out.sort(key=lambda z:(-z[0]['mult'],-z[0]['cost']))
 return out

def choose(qs,remaining):
 rr=ranked(qs)
 if not rr:return None
 # Ignore tiny capacity quotes unless nothing else exists; maximize actual payout
 # attainable plus realistic capacity. Prefer quotes that fill a meaningful share.
 substantial=[z for z in rr if z[0]['cost']>=min(1.0,remaining*.35)]
 pool=substantial or rr
 return pool[0]

def ask_quote(tier,legs=None,stake=5.0,wait=7):
 t=transport();label=f'D29_PM_{tier}X'
 path=D+f'legs_{tier}X.json'
 if legs is None:legs=json.load(open(path))
 good,bad=refresh(t,legs)
 if bad:
  print('DROPPED',bad,flush=True)
  badkeys={b['ticker']+':'+b['side'] for b in bad}
  C['legs']=[l for l in C['legs'] if key(l) not in badkeys]
  doc=json.load(open(D+'candidates.json'));doc['legs']=[l for l in doc['legs'] if key(l) not in badkeys];save(D+'candidates.json',doc)
 out=fp._open_rfq_round(t,good,stake=stake,quote_wait_s=wait)
 used=out.get('legs') or good
 rec=dict(label=label,tier=tier,stake=stake,legs=used,bad=bad,rfq=out,quoted_at=time.time())
 n=len(glob.glob(D+f'quote_{tier}X_*.json'))
 save(D+f'quote_{tier}X_{n}.json',rec)
 save(D+f'latest_{tier}X.json',rec)
 if stake==5:save(path,used)
 print(label,stats(used),'status',out.get('collection_status'),out.get('error'),str(out.get('collection_error') or out.get('rfq_error') or '')[:300],flush=True)
 if out.get('collection_dropped'):print('collection dropped',[(x.get('ticker'),x.get('reason')) if isinstance(x,dict) else x for x in out['collection_dropped']],flush=True)
 print('quotes',[i for i,q in ranked(out.get('quotes'))][:8],flush=True)
 return rec

if __name__=='__main__':
 cmd=sys.argv[1]
 if cmd=='build':
  for f in glob.glob(D+'legs_*X.json'):
   if not f.endswith('legs_50X.json'):os.remove(f)
  for idx,tier in enumerate([100,250,500,1000]):
   factor={100:1.05,250:1.15,500:1.25,1000:1.35}[tier]
   u=usage()
   sel=add_to([],C['legs'],tier*factor,u,seed=29+idx,maxlegs=130)
   save(D+f'legs_{tier}X.json',sel)
   print(tier,stats(sel))
 elif cmd=='quote':
  ask_quote(int(sys.argv[2]))
 elif cmd=='add':
  tier=int(sys.argv[2]);target=float(sys.argv[3])
  p=D+f'legs_{tier}X.json';sel=json.load(open(p))
  u=usage()
  for l in sel:u[key(l)]-=1
  prev=json.load(open(D+f'latest_{tier}X.json'))
  exclude={key(x) for x in []}
  sel=add_to(sel,C['legs'],posted(sel)*target,u,seed=int(time.time()),exclude=exclude)
  save(p,sel)
  print(tier,stats(sel))
 elif cmd=='status':
  for f in sorted(glob.glob(D+'legs_*X.json')):print(os.path.basename(f),stats(json.load(open(f))))
