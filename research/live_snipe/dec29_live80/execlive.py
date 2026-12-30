import sys,json,time,math,collections,os,random,fcntl,glob
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0,'/workspace/master-betting')
from model import *
from model import D
from research.live_snipe import fast_parlay_placer as fp
from scripts import requote_loop as rq
PT=ZoneInfo('America/Los_Angeles')
ROOT='/workspace/master-betting/'
dt=mp.dt
norm=mp.norm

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
 return dict(n=len(ls),games=len(set(l['game'] for l in ls)),posted=round(posted(ls),1),
 min=min(ps) if ps else None,avg=round(sum(ps)/len(ps),4) if ps else None,
 sports=dict(collections.Counter(l['sport'] for l in ls)),
 live=sum(l.get('phase')=='live' for l in ls),pregame=sum(l.get('phase')=='pregame' for l in ls))

C=json.load(open(D+'candidates.json'))

def refresh(t,ls):
 import fullmodel,props
 assess=fullmodel.assess
 from concurrent.futures import ThreadPoolExecutor
 inj_pool=ThreadPoolExecutor(1)
 inj_future=inj_pool.submit(getj,'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
 with ThreadPoolExecutor(2) as ex:
  a=ex.submit(fp.fetch_markets,t,[l['ticker'] for l in ls],workers=16)
  b=ex.submit(build_snapshot)
  ms,errs=a.result()
  _,_,mapping,states=b.result()
 props.INJURY_DATA={'NBA':inj_future.result()}
 props.CTX=None
 inj_pool.shutdown(wait=False)
 good=[];bad=[]
 for l in ls:
  m=ms.get(l['ticker'])
  if not m:
   bad.append(dict(ticker=l['ticker'],side=l['side'],reason='market unavailable'));continue
  ok,why,info=assess(l,m,states,mapping)
  if not ok:bad.append(dict(ticker=l['ticker'],side=l['side'],reason=why))
  else:
   z=dict(l);z.update(info);good.append(z)
 return good,bad

def category(l):
 if l['kind'] in ('GAME','SPREAD','1H','1Q','1P',''):return 'margin'
 return l['kind']

def direction(l):
 # Directional support for a team.
 if category(l)!='margin':return None
 if l['side']=='yes':return ('team',l.get('subject_id'))
 return ('against',l.get('subject_id'))

def conflict(a,b):
 if a['game']!=b['game']:return False
 if a['ticker']==b['ticker']:return True
 if a.get('player') or b.get('player'):
  return bool(a.get('player') and b.get('player') and norm(a['player'])==norm(b['player']))
 ca,cb=category(a),category(b)
 if a['segment']==b['segment'] and ca==cb:
  if ca=='TEAMTOTAL':
   return a.get('subject_id')==b.get('subject_id')
  return True
 if ca==cb=='margin':
  da,db=direction(a),direction(b)
  if da[0]=='team' and db[0]=='team' and da[1]!=db[1]:return True
  if da[0]=='against' and db[0]=='team' and da[1]==db[1]:return True
  if da[0]=='team' and db[0]=='against' and da[1]==db[1]:return True
 # Partial over cannot require more points than a full-game under allows.
 for x,y in [(a,b),(b,a)]:
  if x['kind']=='TOTAL' and y['kind']=='TOTAL' and x.get('line') is not None and y.get('line') is not None:
   if x['side']=='yes' and y['side']=='no':
    if x['segment']!='full' and y['segment']=='full' and float(x['line'])>=float(y['line']):return True
  if x['kind']=='TEAMTOTAL' and y['kind']=='TOTAL':
   if x['segment']==y['segment'] and x['side']=='yes' and y['side']=='no' and float(x['line'])>=float(y['line']):return True
 return False

def compatible(sel,l,maxg=12):
 same=[x for x in sel if x['game']==l['game']]
 if len(same)>=maxg:return False
 if any(conflict(x,l) for x in same):return False
 # Avoid redundant combinations of two team unders and a game under.
 group=[x for x in same+[l] if x['segment']==l['segment'] and x['side']=='no']
 teams=[x for x in group if x['kind']=='TEAMTOTAL']
 totals=[x for x in group if x['kind']=='TOTAL']
 if len(teams)>=2 and totals:
  if sum(math.floor(float(x['line'])) for x in teams)<=float(totals[0]['line']):return False
 return True

def usage():
 u=collections.Counter()
 for f in glob.glob(D+'legs_*X.json'):
  for l in json.load(open(f)):u[key(l)]+=1
 return u

def add_to(sel,cands,target,u=None,seed=0,maxlegs=100):
 sel=list(sel);u=u or collections.Counter();rng=random.Random(seed)
 noise={key(l):rng.random() for l in cands}
 # Spread across games first, then add different market types.
 for maxg in range(1,13):
  while posted(sel)<target and len(sel)<maxlegs:
   best=None;bs=1e9
   for l in cands:
    if not compatible(sel,l,maxg):continue
    p=l['side_ask'];spread=p-l['side_bid']
    score=(p-.9)*100+spread*35
    score+=.8*u[key(l)]
    if l.get('live_p') is not None:
     edge=l['live_p']-p
     score-=max(-1,min(1,edge*10))*.8
     score-=max(0,l['live_p']-.95)*8
    else:score+=.5
    if l['segment']!='full':score+=.4
    for x in sel:
     if x['game']==l['game'] and x['kind'] in ('TOTAL','TEAMTOTAL') and l['kind'] in ('TOTAL','TEAMTOTAL') and x['side']!=l['side']:
      score+=1.2
    score+=noise[key(l)]*.7
    if score<bs:best,bs=l,score
   if best is None:break
   sel.append(dict(best))
  if posted(sel)>=target or len(sel)>=maxlegs:break
 return sel

def quote_info(q):
 try:
  nb=float(q.get('no_bid_dollars') or 0)
  n=float(q.get('no_contracts_fp') or q.get('contracts_fp') or 0)
 except:return None
 if not(0<nb<1) or n<=0 or q.get('status') not in (None,'open'):return None
 yes=round(1-nb,4)
 return dict(id=q['id'],yes=yes,n=n,cost=round(yes*n,6),mult=round(1/yes,3),fee=round(.07*yes*(1-yes)*n,6))

def ranked(qs):
 out=[]
 for q in qs or []:
  i=quote_info(q)
  if i:out.append((i,q))
 return sorted(out,key=lambda z:(-z[0]['mult'],-z[0]['cost']))

def choose(qs,remaining=None):
 if remaining is None:remaining=fp.default_ticket_stake()
 rr=[z for z in ranked(qs) if z[0]['cost']+z[0]['fee']<=remaining+.06]
 if not rr:return None
 substantial=[z for z in rr if z[0]['cost']>=min(1.,remaining*.4)]
 return (substantial or rr)[0]

def ask_quote(tier,legs,stake=None,wait=7):
 if stake is None:stake=fp.default_ticket_stake()
 t=transport();label=f'D29_LIVE80_{tier}X'
 good,bad=list(legs),[]
 if bad:
  print('DROPPED',bad,flush=True)
  bk={b['ticker']+':'+b['side'] for b in bad}
  C['legs']=[l for l in C['legs'] if key(l) not in bk]
 out=fp._open_rfq_round(t,good,stake=stake,quote_wait_s=wait)
 used=out.get('legs') or good
 rec=dict(label=label,tier=tier,stake=stake,legs=used,bad=bad,rfq=out,quoted_at=time.time())
 n=len(glob.glob(D+f'quote_{tier}X_*.json'))
 save(D+f'quote_{tier}X_{n}.json',rec);save(D+f'latest_{tier}X.json',rec)
 if stake==fp.default_ticket_stake():save(D+f'legs_{tier}X.json',used)
 print(label,stats(used),'error',out.get('error'),str(out.get('collection_error') or out.get('rfq_error') or '')[:300],flush=True)
 if out.get('collection_conflict_log'):print('conflicts',json.dumps(out['collection_conflict_log'])[:1200],flush=True)
 print('quotes',[i for i,q in ranked(out.get('quotes'))][:5],flush=True)
 return rec

if __name__=='__main__':
 m=add_to([],C['legs'],1e12,seed=1,maxlegs=150)
 print('capacity',stats(m))
