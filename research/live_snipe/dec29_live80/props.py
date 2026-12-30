import sys,json,math,re,collections,time
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0,'/workspace/master-betting')
from data import *
from datetime import date
from pathlib import Path

def load_context():
 from research.live_snipe import prewarm_pool as pw
 models=pw.load_models([date(2026,12,29)])
 mdl=(models.get('nba') or {}).get('2026-12-29') or {}
 players={}
 for n,p in (mdl.get('players') or {}).items():
  players[mp.norm(p.get('display') or n)]=p
 inj={}
 d=INJURY_DATA if INJURY_DATA is not None else json.load(open(D+'injuries.json'))
 for t in d.get('NBA',{}).get('injuries',[]):
  for i in t.get('injuries',[]):
   st=str(i.get('status') or '')
   comment=(str(i.get('shortComment') or '')+' '+str(i.get('longComment') or ''))
   if re.search(r'minutes restriction|minute restriction|restricted minutes|limited minutes|on a minutes limit',comment,re.I):
    inj[mp.norm((i.get('athlete') or {}).get('displayName'))]='minutes restriction' 
   if re.search('out|doubtful|questionable|day.to.day|game.time|gtd|dtd|injured reserve|suspend',st,re.I):
    inj[mp.norm((i.get('athlete') or {}).get('displayName'))]=st
 return players,inj

INJURY_DATA=None; CTX=None
def context():
 global CTX
 if CTX is None:CTX=load_context()
 return CTX

TRADED={mp.norm(x) for x in [
'Moses Moody','Draymond Green','Kristaps Porzingis','Anthony Davis','DeMar DeRozan',
'Kobe Bufkin','Chucky Hepburn','Gary Trent Jr.','Drew Peterson']}

STAT={'PTSPROT':'points','REBPROT':'rebounds','ASTPROT':'assists','3PTPROT':'threePointFieldGoalsMade-threePointFieldGoalsAttempted',
'STLPROT':'steals','BLKPROT':'blocks','PRAPROT':'pra','STOCKPROT':'stocks'}

def poisson_cdf(k,lam):
 if k<0:return 0.
 if lam<=0:return 1.
 # stable enough for these stat ranges
 term=math.exp(-lam);s=term
 for i in range(1,int(k)+1):
  term*=lam/i;s+=term
 return min(1.,s)

def player_check(l,m,g,summary):
 players,inj=context()
 name=l['player'];n=mp.norm(name)
 if 'designated as protected' not in (m.get('rules_secondary') or ''):return False,'unprotected',{}
 if n in TRADED:return False,'traded',{}
 if n in inj:return False,'injury '+inj[n],{}
 if not summary or summary.get('_error'):return False,'summary unavailable',{}
 for t in summary.get('injuries') or []:
  for i in t.get('injuries') or []:
   if mp.norm((i.get('athlete') or {}).get('displayName'))==n:
    st=str(i.get('status') or '')
    if re.search('out|doubtful|questionable|day.to.day|game.time|gtd|dtd|injured reserve|suspend',st,re.I):
     return False,'injury '+st,{}
 text=(json.dumps((i.get('shortComment') or '')+' '+(i.get('longComment') or '')) for t in summary.get('injuries') or [] for i in t.get('injuries') or [] if mp.norm((i.get('athlete') or {}).get('displayName'))==n)
 if any(re.search(r'minutes restriction|limited minutes|minute restriction',x,re.I) for x in text):
  return False,'minutes restriction',{}

 p=players.get(n) or {}
 projected=num(p.get('projected_minutes'))
 adjusted=num(p.get('projected_minutes_adjusted',projected))
 if projected<25 or adjusted<25:return False,f'projected minutes {projected}',{}
 if str(p.get('event_id') or '')!=str(l.get('espn_id')):return False,'player model game mismatch',{}
 for field in ['injury_status','injury_raw_status','injury_effective_status']:
  if re.search('restrict|limited minutes',str(p.get(field) or ''),re.I):return False,'minutes restriction',{}
 pst=str(p.get('injury_status') or '')
 if g['state']=='pre' and re.search('out|doubtful|questionable|day.to.day|gtd|dtd|restrict',pst,re.I):
  return False,'pregame player previously listed '+pst,{}

 code=l['series'].replace('KXNBA','')
 stat=STAT.get(code)
 if not stat:return False,'unsupported prop',{}
 tail=m['ticker'].split('-')[-1]
 if not tail.isdigit():return False,'no numeric prop line',{}
 rung=int(tail)
 markets=p.get('markets') or {}
 market_key={'PTSPROT':'player_points','REBPROT':'player_rebounds','ASTPROT':'player_assists','3PTPROT':'player_threes','STLPROT':'player_steals','BLKPROT':'player_blocks','PRAPROT':'player_points_rebounds_assists','STOCKPROT':'player_stocks'}[code]
 mm=markets.get(market_key) or {}
 mean=mm.get('mean')

 last=name.split()[-1].lower()
 for play in summary.get('plays') or []:
  tx=str(play.get('text') or '')
  if re.search('injur|fouled out|ejected',tx,re.I) and (name.lower() in tx.lower() or last in tx.lower()):
   return False,'injury/foul event during game',{}

 if g['state']=='pre':
  return True,'',dict(projected_minutes=projected,player_current=None)

 found=None;teamid=None
 for team in (summary.get('boxscore') or {}).get('players') or []:
  for st in team.get('statistics') or []:
   for a in st.get('athletes') or []:
    if mp.norm((a.get('athlete') or {}).get('displayName'))==n:
     found=a;teamid=str((team.get('team') or {}).get('id'))
     vals=dict(zip(st.get('keys') or [],a.get('stats') or []))
 if not found:return False,'player not in boxscore',{}
 if found.get('active') is not True:return False,'not currently on floor',{}
 if found.get('ejected') or found.get('didNotPlay'):return False,'ejected or did not play',{}
 # Confirm with substitution history.
 on=bool(found.get('starter'))
 aid=str(found['athlete'].get('id'))
 seen=False
 for play in summary.get('plays') or []:
  if (play.get('type') or {}).get('text')=='Substitution':
   ps=play.get('participants') or []
   if len(ps)>=2:
    inn=str((ps[0].get('athlete') or {}).get('id'));out=str((ps[1].get('athlete') or {}).get('id'))
    if inn==aid:on=True;seen=True
    if out==aid:on=False;seen=True
 if seen and not on:return False,'substitution history shows bench',{}

 minutes=num(vals.get('minutes'))
 fouls=num(vals.get('fouls'))
 elapsed=48-g['remaining'] if g['period']<=4 else 48
 if fouls>=4 or (g['period']<=2 and fouls>=3) or (g['period']==1 and fouls>=2):
  return False,f'foul trouble {fouls}',{}
 if elapsed>=5 and minutes<elapsed*.58:return False,f'low current minutes {minutes}/{elapsed:.1f}',{}
 scores=[c['score'] for c in g['teams'].values()]
 if g['period']>=4 and abs(scores[0]-scores[1])>=15 and g['remaining']<=8:
  return False,'late blowout; starters may sit',{}

 def value(k):
  v=vals.get(k,0)
  return num(str(v).split('-')[0])
 if stat=='pra':cur=value('points')+value('rebounds')+value('assists')
 elif stat=='stocks':cur=value('steals')+value('blocks')
 else:cur=value(stat)

 return True,'',dict(projected_minutes=projected,current_minutes=minutes,fouls=fouls,on_floor=True,
                    player_current=cur,player_team_id=teamid,starter=bool(found.get('starter')))

if __name__=='__main__':
 players,inj=context()
 print('modeled players',len(players))
 for n in ['lukadoncic','deniavdija','tyresemaxey']:
  p=players.get(n,{})
  print(n,{k:p.get(k) for k in ['display','projected_minutes','injury_status','team']})
  print({k:v.get('mean') for k,v in (p.get('markets') or {}).items() if isinstance(v,dict)})
