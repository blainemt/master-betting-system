import sys,json,time,math,collections,os,random,fcntl,glob
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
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
 paths={'NBA':'basketball/nba','NHL':'hockey/nhl'}
 from concurrent.futures import ThreadPoolExecutor
 def one(kv):
  (sp,p),day=kv
  url=f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates={day}&limit=1000'
  r=requests.get(url,timeout=20);r.raise_for_status()
  return sp,r.json()['events']
 jobs=[(kv,day) for kv in paths.items() for day in ['20261229','20261230']]
 with ThreadPoolExecutor(4) as ex:
  for sp,es in ex.map(one,jobs):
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

POOL={m['ticker']:m for ms in json.load(open(D+'pool_markets.json')).values() for m in ms}
def team_code(l):
 return re.sub(r'[0-9.]+$','',l['ticker'].split('-')[2]) if l.get('player') is None and len(l['ticker'].split('-'))>2 else ''

def player_team(l):
 code=l['ticker'].split('-')[1][7:]
 suffix=l['ticker'].split('-')[2]
 # Known codes for the remaining NBA games.
 for t in ['MIL','OKC','MIA','DAL','PHI','SAC','SAS','MEM','HOU','LAL','BKN','POR','CHI','ATL','ORL','CHA','LAC','IND']:
  if t in code and suffix.startswith(t):return t
 return ''

def total_info(l):
 s=l['series']
 if not s.endswith('TOTAL'):return None
 m=POOL.get(l['ticker'],{})
 line=m.get('floor_strike')
 if line is None:return None
 kind='team' if s.endswith('TEAMTOTAL') else 'game'
 team=team_code(l) if kind=='team' else ''
 return dict(kind=kind,team=team,dir=1 if l['side']=='yes' else -1,line=float(line))

def spread_info(l):
 s=l['series']
 if not (s.endswith('SPREAD') or s.endswith('GAME')):return None
 t=team_code(l)
 if s.endswith('GAME'):
  # Treat as a margin statement; keep only one moneyline/spread group when moneyline involved.
  return dict(team=t,dir='moneyline',side=l['side'])
 m=POOL.get(l['ticker'],{})
 line=float(m.get('floor_strike') or 0)
 return dict(team=t,dir='cover' if l['side']=='yes' else 'notcover',line=line)

def period(l):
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
 if x['ticker']==l['ticker']:return True
 if x.get('player') and l.get('player'):
  return norm(x['player'])==norm(l['player'])
 sx,sl=spread_info(x),spread_info(l)
 if sx and sl:
  if sx['dir']=='moneyline' or sl['dir']=='moneyline':return True
  if sx['team']==sl['team']:return True # redundant or contradictory same-team margins
  if sx['dir']=='cover' and sl['dir']=='cover':return True # both teams cannot win
  if 'cover' in (sx['dir'],sl['dir']):return True
  # Two opposite-team NO spreads form a compatible close-game range.
  return False

 tx,tl=total_info(x),total_info(l)
 if tx and tl:
  if tx['kind']==tl['kind'] and tx['team']==tl['team']:return True
  # Avoid impossible combinations between team and game totals.
  for a,b in [(tx,tl),(tl,tx)]:
   if a['kind']=='team' and b['kind']=='game':
    if a['dir']==1 and b['dir']==-1 and a['line']>=b['line']:return True
    if a['dir']==-1 and b['dir']==1:
     # A very low team ceiling can conflict with a game over only in extreme cases.
     pass
  return False

 # A team winning by a large margin and that team's total: keep consistent when extreme.
 for a,b in [(x,l),(l,x)]:
  sp=spread_info(a);tt=total_info(b)
  if sp and tt and sp['dir']=='cover' and tt['kind']=='team' and tt['team']==sp['team']:
   if tt['dir']==-1 and tt['line']<=sp['line']:return True

 # Avoid directly opposing scoring directions for the same team.
 for a,b in [(x,l),(l,x)]:
  if a.get('player') and not b.get('player'):
   tt=total_info(b)
   if not tt:continue
   scoring=a['series'] in ('KXNBAPTSPROT','KXNBAPRAPROT','KXNBA3PTPROT','KXNBAASTPROT')
   if scoring and tt['kind']=='team' and tt['team']==player_team(a):
    if (a['side']=='yes') != (tt['dir']==1):
     # Extreme alternate bounds can coexist; penalize these in scoring instead.
     pass
 return False

def compatible(sel,l,max_per_game=1):
 if margin(l) and any(x['event_ticker']==l['event_ticker'] for x in sel):
  return False
 if l['sport'] not in ('NBA','NHL'):return False
 if not (l['ticker'].startswith('KXNBA') or l['ticker'].startswith('KXNHL')):return False
 if any(x['ticker']==l['ticker'] for x in sel):return False
 if l.get('player') and any(x.get('player') and norm(x['player'])==norm(l['player']) for x in sel):return False
 same=[x for x in sel if x['game']==l['game'] or x['espn_id']==l['espn_id']]
 if len(same)>=max_per_game:return False
 for x in same:
  if conflict(x,l):return False
  # Limit opposite-team spread pairs to the later, higher-leg rounds.
  if max_per_game<6 and spread_info(x) and spread_info(l):return False
 group=[total_info(x) for x in same]+[total_info(l)]
 group=[x for x in group if x and x['kind'] in ('team','game')]
 alllegs=same+[l]
 full=[(x,total_info(x)) for x in alllegs if period(x)=='full' and total_info(x)]
 unders=[(x,z) for x,z in full if z['dir']==-1]
 teams=[z for x,z in unders if z['kind']=='team']
 games=[z for x,z in unders if z['kind']=='game']
 if len(teams)==2 and games:
  # Each team score is integer; team <= floor(team line).
  import math
  cap=sum(math.floor(z['line']) for z in teams)
  if cap<=games[0]['line'] or games[0]['line']<=cap:
   return False
 return True

PM=set()
for f in glob.glob(ROOT+'data/real_bets/2026-12-29_D29_PM_*X.json'):
 for l in json.load(open(f)).get('legs') or []:PM.add(key(l))

def usage():
 u=collections.Counter()
 for f in sorted(glob.glob(D+'legs_*X.json')):
  for l in json.load(open(f)):u[key(l)]+=1
 return u

def add_to(sel,cands,target_posted,u,seed=0,maxlegs=130,exclude=()):
 sel=list(sel);rng=random.Random(seed)
 noise={key(l):rng.random() for l in cands}
 now=datetime.now(timezone.utc)
 cands=[l for l in cands if l['sport'] in ('NBA','NHL') and (dt(l['start_utc'])-now).total_seconds()>180]
 for maxg in range(1,17):
  while posted(sel)<target_posted and len(sel)<maxlegs:
   best=None;bs=None
   for l in cands:
    if key(l) in exclude or not compatible(sel,l,maxg):continue
    p=l['side_ask'];spread=p-l['side_bid']
    score=max(0,p-.90)*110
    if p>.95:score+=2
    score+=1.0 if key(l) in PM else 0
    score+=.30 if l.get('morning') else 0
    score+=.55*min(u[key(l)],4)
    score+=spread*25
    if l.get('model_p') is not None:
     score-=.45+min(.5,max(0,float(l['model_p'])-p)*5)
    if not l.get('player'):score-=.15
    if l.get('partial'):score+=.55
    if l.get('wider'):score+=1.1
    if l.get('player') and l['game'] in BLOCKED:score+=.35
    if l['sport']=='NHL':
     for v in (l.get('goalies') or {}).values():
      if v.get('status')!='Confirmed':score+=.15
     if l.get('game')=='NHL:26DEC29TORANA' and l['series'].endswith('TEAMTOTAL') and team_code(l)=='ANA' and l['side']=='yes':
      score+=.5 # Anaheim goalie Dostal has a weak recent save percentage.
    for x in sel:
     if x['game']!=l['game']:continue
     a,b=total_info(x),total_info(l)
     if a and b:
      if a['dir']!=b['dir']:score+=.65
      # Prefer different market types; lightly compatible.
     for aa,bb in [(x,l),(l,x)]:
      if aa.get('player'):
       tt=total_info(bb)
       if tt and aa['series'] in ('KXNBAPTSPROT','KXNBAPRAPROT','KXNBA3PTPROT','KXNBAASTPROT'):
        if (aa['side']=='yes')!=(tt['dir']==1):score+=.3
    if sel and not any(x['sport']=='NHL' for x in sel) and l['sport']=='NHL':score-=1
    if sel and not any(x['sport']=='NBA' for x in sel) and l['sport']=='NBA':score-=1
    score+=noise[key(l)]*.65
    if bs is None or score<bs:best,bs=l,score
   if best is None:break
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

def ask_quote(tier,legs=None,stake=3.0,wait=7):
 t=transport();label=f'D29_NBANHL_{tier}X'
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
 if stake==3:save(path,used)
 print(label,stats(used),'status',out.get('collection_status'),out.get('error'),str(out.get('collection_error') or out.get('rfq_error') or '')[:300],flush=True)
 if out.get('collection_dropped'):print('collection dropped',[(x.get('ticker'),x.get('reason')) if isinstance(x,dict) else x for x in out['collection_dropped']],flush=True)
 print('quotes',[i for i,q in ranked(out.get('quotes'))][:8],flush=True)
 return rec

if __name__=='__main__':
 cmd=sys.argv[1]
 if cmd=='build':
  for idx,tier in enumerate([50,100,250,500,1000]):
   factor={50:1.03,100:1.03,250:1.08,500:1.12,1000:1.15}[tier]
   sel=add_to([],C['legs'],tier*factor,usage(),seed=56+idx,maxlegs=130)
   save(D+f'legs_{tier}X.json',sel)
   print(tier,stats(sel),'PM overlap',sum(key(l) in PM for l in sel),'max/game',max(collections.Counter(l['game'] for l in sel).values()))
