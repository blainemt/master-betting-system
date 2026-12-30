from pathlib import Path
import json,glob,re
D=Path('/workspace/master-betting/research/live_snipe/dec29_nbanhl')
p=D/'execpm.py';s=p.read_text()
s=s.replace('D29_PM_','D29_NBANHL_')
s=s.replace('stake=5.0','stake=3.0').replace('if stake==5:save(path,used)','if stake==3:save(path,used)')

a=s.index('def compatible(');b=s.index('def usage(')
compat=r'''POOL={m['ticker']:m for ms in json.load(open(D+'pool_markets.json')).values() for m in ms}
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

def conflict(x,l):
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
 if l['sport'] not in ('NBA','NHL'):return False
 if not (l['ticker'].startswith('KXNBA') or l['ticker'].startswith('KXNHL')):return False
 if any(x['ticker']==l['ticker'] for x in sel):return False
 if l.get('player') and any(x.get('player') and norm(x['player'])==norm(l['player']) for x in sel):return False
 same=[x for x in sel if x['game']==l['game'] or x['espn_id']==l['espn_id']]
 if len(same)>=max_per_game:return False
 for x in same:
  if conflict(x,l):return True and False
  # Limit opposite-team spread pairs to the later, higher-leg rounds.
  if max_per_game<6 and spread_info(x) and spread_info(l):return False
 return True

'''
compat=compat.replace("if conflict(x,l):return True and False","if conflict(x,l):return False")
s=s[:a]+compat+s[b:]
a=s.index('def usage(');b=s.index(chr(10)+'C=json.load')
new=r'''PM=set()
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
 for maxg in range(1,13):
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
'''
s=s[:a]+new+s[b:]
a=s.index("if __name__=='__main__':")
s=s[:a]+r'''if __name__=='__main__':
 cmd=sys.argv[1]
 if cmd=='build':
  for idx,tier in enumerate([50,100,250,500,1000]):
   factor={50:1.03,100:1.03,250:1.08,500:1.12,1000:1.15}[tier]
   sel=add_to([],C['legs'],tier*factor,usage(),seed=56+idx,maxlegs=130)
   save(D+f'legs_{tier}X.json',sel)
   print(tier,stats(sel),'PM overlap',sum(key(l) in PM for l in sel),'max/game',max(collections.Counter(l['game'] for l in sel).values()))
'''
# Ensure NHL goalie matching handles St. Louis naming.
p.write_text(s)

p=D/'place.py';s=p.read_text()
s=s.replace('D29_PM_','D29_NBANHL_')
s=s.replace('>5.12:', '>3.06:')
s=s.replace(",5)", ",3)") if False else s
s=s.replace("get('quotes'),5)","get('quotes'),3)")
s=s.replace("rec['legs'],5)","rec['legs'],3)")
s=s.replace('remaining=round(5-spent,4)','remaining=round(3-spent,4)')
s=s.replace('Blaine requested afternoon ladder Dec 29;','Blaine requested $3 NBA/NHL ladder Dec 29;')
needle=' now=datetime.now(timezone.utc)'+chr(10)+' for l in legs:'+chr(10)
assert needle in s
s=s.replace(needle,needle+"  if l['sport'] not in ('NBA','NHL') or not l['ticker'].startswith(('KXNBA','KXNHL')):"+chr(10)+"   raise RuntimeError('Non NBA/NHL leg '+l['ticker'])"+chr(10),1)
p.write_text(s)

# Exclude games starting at 4 PM PT; there isn't enough time to place safely.
p=D/'candidates.json';d=json.loads(p.read_text())
d['legs']=[l for l in d['legs'] if l['sport'] in ('NBA','NHL') and l['start_utc']>'2026-12-30T00:30']
p.write_text(json.dumps(d,indent=1))
print('adapted')
for f in ['place.py','execpm.py']:
 for i,line in enumerate((D/f).read_text().splitlines(),1):
  if re.search(r'D29_PM|stake=5|5-spent|>5|choose.*5)|3.06|round(3',line):print(f,i,line)
