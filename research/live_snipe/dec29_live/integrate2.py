from pathlib import Path
import re
D=Path('/workspace/master-betting/research/live_snipe/dec29_live')
p=D/'props.py'
s=p.read_text()
s=re.sub(r"^ market_key=.*$", " market_key={'PTSPROT':'player_points','REBPROT':'player_rebounds','ASTPROT':'player_assists','3PTPROT':'player_threes','STLPROT':'player_steals','BLKPROT':'player_blocks','PRAPROT':'player_points_rebounds_assists','STOCKPROT':'player_stocks'}[code]",s,flags=re.M)
s=s.replace("if projected<25:return False,f'projected minutes {projected}',{}", 
"""adjusted=num(p.get('projected_minutes_adjusted',projected))
 if projected<25 or adjusted<25:return False,f'projected minutes {projected}',{}
 if str(p.get('event_id') or '')!=str(l.get('espn_id')):return False,'player model game mismatch',{}
 for field in ['injury_status','injury_raw_status','injury_effective_status']:
  if re.search('restrict|limited minutes',str(p.get(field) or ''),re.I):return False,'minutes restriction',{}""")
a=s.index(" pst=str(p.get('injury_status') or '')")
b=s.index(" code=l['series']")
s=s[:a]+""" pst=str(p.get('injury_status') or '')
 if g['state']=='pre' and re.search('out|doubtful|questionable|day.to.day|gtd|dtd|restrict',pst,re.I):
  return False,'pregame player previously listed '+pst,{}

"""+s[b:]
s=s.replace("if prob<.88:return False,f'pregame prop estimate","if prob<.90:return False,f'pregame prop estimate")
p.write_text(s)

p=D/'model.py'
s=p.read_text()
# Speed: summaries are only needed for NBA, NHL, football and college live games.
a=s.index("def build_snapshot():")
b=s.index("def assess(")
s=s[:a]+'''CURRENT_SUMMARIES={}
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

'''+s[b:]
needle=" if g['state']=='live':pass"
s=s.replace(needle,""" if 'PROT' in l.get('series',''):
  from props import player_check
  if not l.get('player'):return False,'missing player',{}
  if l.get('pregame_block') and g['state']=='pre':return False,'pregame block',{}
  ok,why,pi=player_check(l,m,g,CURRENT_SUMMARIES.get(sp+':'+mp0['id']))
  if not ok:return False,why,{}
  info.update(pi)
  return True,'',info
 if g['state']=='live':pass""")
p.write_text(s)

p=D/'execlive.py'
s=p.read_text()
needle=" if a['ticker']==b['ticker']:return True"
s=s.replace(needle,needle+"""
 if a.get('player') or b.get('player'):
  return bool(a.get('player') and b.get('player') and norm(a['player'])==norm(b['player']))""")
# Replace gradual expansion limits to allow more props.
s=s.replace("for maxg in range(1,7):","for maxg in range(1,13):")
s=s.replace("def compatible(sel,l,maxg=6):","def compatible(sel,l,maxg=12):")
s=s.replace("def add_to(sel,cands,target,u=None,seed=0,maxlegs=100):","def add_to(sel,cands,target,u=None,seed=0,maxlegs=100):")
# Refresh output: drop already-hit legs that add virtually no value.
s=s.replace("  else:\n   z=dict(l);z.update(info);good.append(z)","  else:\n   z=dict(l);z.update(info);good.append(z)")
p.write_text(s)
