import sys,json,re,math,collections,time
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
from data import *

def phi(x):return .5*(1+math.erf(x/math.sqrt(2)))

def team_subject(m,g):
 rule=m.get('rules_primary') or ''
 sub=m.get('yes_sub_title') or m.get('title') or ''
 candidates=[]
 for text in [sub,m.get('title') or '',rule[3:] if rule.startswith('If ') else '']:
  x=re.split(r'\s+(?:wins\b|win\b|scores\b|over\b|under\b|by over\b)',text,maxsplit=1)[0].strip()
  if x:candidates.append(x)
 best=None;bs=0
 for text in candidates:
  for tid,c in g['teams'].items():
   t=c['team'];sc=mp.name_score(text,t)
   if sc>bs:best,bs=tid,sc
 if best and bs>=.8:return best
 # fallback to ticker team code
 parts=m['ticker'].split('-')
 if len(parts)>2:
  code=re.sub(r'[0-9]+(?:\.[0-9]+)?$','',parts[2])
  for tid,c in g['teams'].items():
   if c['team']['abbreviation']==code:return tid
 return None

SIG={'NBA':(18.5,13.5,13.3),'NCAAB':(17.0,13.0,12.0),'NHL':(2.45,2.3,1.75),'NCAAF':(16.,16.,11.)}
TOTAL={'NBA':48,'NHL':60,'NCAAB':40,'NCAAF':60}

# Prior base rates per team per minute, used only as a modest anchor.
RATE={'NBA':2.37,'NHL':.051,'NCAAB':1.82,'NCAAF':.45}

def classify(s):
 for p in ['1H','2H','1Q','2Q','3Q','4Q','1P','2P','3P']:
  if p in s[2:]:
   body=s.split(p,1)[1]
   return p,body
 body=s
 for prefix in ['KXNCAAMB','KXNCAAF','KXNBA','KXNHL']:
  if s.startswith(prefix):body=s[len(prefix):];break
 return 'full',body

def partial_score(c,sp,per):
 ls=c.get('linescores') or []
 if per=='full':return c['score']
 idx={ '1H':[0,1] if sp!='NCAAB' else [0], '2H':[2,3] if sp!='NCAAB' else [1],
 '1Q':[0],'2Q':[1],'3Q':[2],'4Q':[3],'1P':[0],'2P':[1],'3P':[2]}[per]
 if not ls:return None
 vals=[]
 for i in idx:
  if i<len(ls):
   x=ls[i]
   vals.append(num(x.get('value',x.get('displayValue',0))))
 return sum(vals)

def segment_remaining(sp,g,per):
 if per=='full':return g['remaining']
 plen=period_minutes(sp)
 if per=='1H':
  end=20 if sp=='NCAAB' else 2*plen
  start=0
 elif per=='1Q':start=0;end=plen
 elif per=='1P':start=0;end=plen
 elif per=='2H':start=TOTAL[sp]/2;end=TOTAL[sp]
 else:return 0
 elapsed=TOTAL[sp]-g['remaining'] if g['state']!='pre' else 0
 return max(0,min(end-start,end-elapsed))

def evaluate(s,m,g):
 """Return conservative-ish probability of YES and description, or None."""
 if 'PROT' in s:return None
 per,kind=classify(s)
 sp=g['sport']
 if per!='full':
  # Only use partial markets while that segment is still in progress.
  pass
 rem=segment_remaining(sp,g,per)
 if rem<=0:return None
 if len(g['teams'])!=2:return None
 scores={tid:partial_score(c,sp,per) for tid,c in g['teams'].items()}
 if any(v is None for v in scores.values()):return None
 ids=list(scores)
 total=sum(scores.values())
 elapsed=TOTAL[sp]-g['remaining'] if g['state']=='in' else 0
 line=m.get('floor_strike')
 noise=.0

 def team_rate(tid):
  base=RATE[sp]
  if g['state']=='in' and elapsed>=5:
   observed=g['teams'][tid]['score']/elapsed
   w=min(.55,elapsed/(TOTAL[sp]*1.4))
   return (1-w)*base+w*observed
  return base

 # Full-game pregame odds can establish a pregame scoring expectation.
 if kind in ('GAME','1H','2H','1Q','1P','2P','3P'):
  if m['ticker'].endswith('-TIE'):return None
  tid=team_subject(m,g)
  if not tid:return None
  other=next(i for i in ids if i!=tid)
  if g['state']=='pre':return None
  margin=scores[tid]-scores[other]
  # Dampen momentum; current margin dominates.
  sd=SIG[sp][1]*math.sqrt(rem/TOTAL[sp])
  if sp=='NHL':
   # Empty-net dynamics make late two/three-goal leads somewhat safer.
   if rem<=3 and margin>=2:sd*=.85
  p=phi(margin/max(sd,.35))
  return p,dict(margin=margin,remaining=round(rem,2),team=g['teams'][tid]['team']['abbreviation'])
 if kind=='SPREAD':
  tid=team_subject(m,g)
  if not tid or line is None:return None
  other=next(i for i in ids if i!=tid)
  if g['state']=='pre':return None
  margin=scores[tid]-scores[other]
  sd=SIG[sp][1]*math.sqrt(rem/TOTAL[sp])
  p=phi((margin-float(line))/max(sd,.35))
  return p,dict(margin=margin,line=float(line),remaining=round(rem,2),team=g['teams'][tid]['team']['abbreviation'])
 if kind in ('TOTAL','TEAMTOTAL'):
  if line is None:return None
  line=float(line)
  if kind=='TOTAL':
   cur=total;rate=sum(team_rate(t) for t in ids);sd0=SIG[sp][0]
   team=None
  else:
   tid=team_subject(m,g)
   if not tid:return None
   cur=scores[tid];rate=team_rate(tid);sd0=SIG[sp][2]
   team=g['teams'][tid]['team']['abbreviation']
  if cur>line:return .999,dict(current=cur,line=line,remaining=round(rem,2),already_hit=True,team=team)
  if g['state']=='pre':return None
  expected=cur+rate*rem
  sd=sd0*math.sqrt(rem/TOTAL[sp])
  p=phi((expected-line)/max(sd,.35))
  return p,dict(current=cur,line=line,expected=round(expected,1),remaining=round(rem,2),team=team)
 return None

def snapshot(b,ss):
 out={}
 events={(sp,e['id']):e for sp,d in b.items() for e in d['events']}
 return events

CURRENT_SUMMARIES={}
def build_snapshot():
 global CURRENT_SUMMARIES
 b=boards()
 ss=summaries(b)
 CURRENT_SUMMARIES=ss
 pool=json.load(open(D+'pool_markets.json'))
 mapping,_=map_games(pool,b)
 states={}
 for sp,d in b.items():
  for e in d['events']:
   if e['status']['type']['state'] in ('in','pre'):
    states[sp+':'+e['id']]=game_state(sp,e,ss.get(sp+':'+e['id']))
 return b,ss,mapping,states

def assess(l,m,states,mapping):
 sp=l.get('sport') or sport(l['ticker'])
 game=sp+':'+m.get('event_ticker',l.get('event_ticker','')).split('-')[1]
 mp0=mapping.get(game)
 if not mp0:return False,'unmapped',{}
 g=states.get(sp+':'+mp0['id'])
 if not g:return False,'game finished or unavailable',{}
 if '-26DEC29' not in m.get('event_ticker',''):return False,'not today',{}
 if m.get('status') not in ('active','open'):return False,'market closed',{}
 side=l['side']
 try:ask=float(m[side+'_ask_dollars']);bid=float(m[side+'_bid_dollars'])
 except:return False,'no price',{}
 if ask<.90-1e-9:return False,f'below 90%: {ask}',{}
 if ask>=.999:return False,'no payout',{}
 if bid<.85 or ask-bid>.0601:return False,f'weak bid/spread {bid}/{ask}',{}
 info=dict(side_ask=ask,side_bid=bid,phase='live' if g['state']=='in' else 'pregame',
   game_state=score_text(g),quoted_state_at=datetime.now(timezone.utc).isoformat())
 if 'PROT' in l.get('series',''):
  from props import player_check
  if not l.get('player'):return False,'missing player',{}
  if l.get('pregame_block') and g['state']=='pre':return False,'pregame block',{}
  ok,why,pi=player_check(l,m,g,CURRENT_SUMMARIES.get(sp+':'+mp0['id']))
  if not ok:return False,why,{}
  info.update(pi)
  return True,'',info
 if g['state']=='live':pass
 if g['state']=='in':
  ev=evaluate(l['series'],m,g)
  if ev is None:return False,'no live state model',{}
  py,detail=ev
  p=py if side=='yes' else 1-py
  if p<.90:return False,f'live state {p:.3f}',{}
  info.update(live_p=round(p,4),live_detail=detail)
 elif g['state']=='pre':
  if mp0.get('time_valid') is False:return False,'invalid start',{}
  # The delayed Houston-Lakers game is still pregame according to ESPN.
  if l.get('pregame_block'):return False,'pregame block',{}
 else:return False,'finished',{}
 return True,'',info

def score_text(g):
 return ' / '.join(f"{c['team']['abbreviation']} {int(c['score'])}" for c in g['teams'].values())+' ; '+str(g['detail'])
