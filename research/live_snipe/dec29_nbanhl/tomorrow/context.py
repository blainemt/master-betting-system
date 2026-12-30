import json,glob,collections,re,sys,os
from bs4 import BeautifulSoup
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl/tomorrow')
from mapping import *
UNRES=re.compile(r'questionable|doubtful|day.to.day|game.time|gtd|dtd|undecided|unknown|tbd',re.I)
BAD=re.compile(r'out|doubtful|questionable|day.to.day|game.time|gtd|dtd|injured reserve|\bir\b|suspend|inactive',re.I)

def load_context():
 injured={'NBA':{},'NHL':{},'NCAAB':{}}
 rosters={'NBA':{},'NHL':{}}
 leaders={'NBA':{},'NHL':{}}
 for sp in ['NBA','NHL']:
  k=SP[sp]
  def add(i,team):
   a=i.get('athlete') or {}
   n=a.get('displayName') or a.get('fullName')
   st=i.get('status') or ''
   if isinstance(st,dict):st=st.get('description') or st.get('name') or ''
   if not n:return
   typ=i.get('type') or {}
   fantasy=((i.get('details') or {}).get('fantasyStatus') or {}).get('description') or ''
   combined=' '.join([str(st),str(typ.get('description') or typ.get('name') or '') if isinstance(typ,dict) else str(typ),str(fantasy)])
   # Active players occasionally remain in feed; only exclude unavailable statuses.
   if BAD.search(str(st)) or UNRES.search(combined) or (not st and BAD.search(combined)):
    old=injured[sp].get(norm(n))
    unresolved=bool(UNRES.search(str(st)) or UNRES.search(str(fantasy)))
    if old and old['unresolved']:unresolved=True
    injured[sp][norm(n)]=dict(name=n,status=st,team=team,date=i.get('date'),comment=i.get('shortComment'),unresolved=unresolved)
  d=json.load(open(D+'inj_'+k+'.json'))
  for t in d.get('injuries',[]):
   for i in t.get('injuries',[]):add(i,t.get('displayName'))
  for f in glob.glob(D+f'details/summary_{k}_*.json'):
   s=json.load(open(f))
   for t in s.get('injuries') or []:
    for i in t.get('injuries') or []:add(i,(t.get('team') or {}).get('displayName'))
   for t in s.get('leaders') or []:
    team=(t.get('team') or {}).get('displayName')
    for cat in t.get('leaders') or []:
     for l in (cat.get('leaders') or [])[:1]:
      a=l.get('athlete') or {}
      if a.get('displayName'):
       leaders[sp].setdefault(team,{})[norm(a['displayName'])]=a['displayName']
  for f in glob.glob(D+f'details/roster_{k}_*.json'):
   r=json.load(open(f));team=r['team']['displayName']
   for a0 in r.get('athletes',[]):
    for a in (a0['items'] if 'items' in a0 else [a0]):
     n=a.get('displayName')
     rosters[sp].setdefault(norm(n),[]).append(dict(name=n,team=team,status=(a.get('status') or {}).get('name'),abbr=r['team'].get('abbreviation')))
     for i in a.get('injuries') or []:
      i=dict(i);i['athlete']=i.get('athlete') or {'displayName':n};add(i,team)
 # CBS injuries
 for sp in ['NBA','NHL']:
  k=SP[sp]
  try:s=BeautifulSoup(open(D+'cbs_'+k+'.html').read(),'html.parser')
  except FileNotFoundError:continue
  for tr in s.select('tr'):
   cells=tr.find_all('td')
   if len(cells)<4:continue
   vals=[c.get_text(' ',strip=True) for c in cells]
   if not BAD.search(vals[-1]): 
    continue
   a=cells[0].find('a')
   n=None
   long=cells[0].select('[class*=Long],[class*=long]')
   if long:n=long[0].get_text(' ',strip=True)
   if not n and a:
    href=a.get('href') or ''
    m=re.search(r'/(?:nba|nhl)/players/\d+/([^/]+)',href)
    if m:n=m.group(1).replace('-',' ')
   if not n:n=vals[0]
   status=vals[-1]
   team=next((v['team'] for v in rosters[sp].get(norm(n),[])),None)
   if norm(n) not in injured[sp]:
    injured[sp][norm(n)]=dict(name=n,status=status,team=team,date=vals[1],comment=vals[-1],unresolved=bool(UNRES.search(status)),source='CBS')
 return injured,rosters,leaders

if __name__=='__main__':
 for sp in ['nba','nhl']:
  s=BeautifulSoup(open(D+'cbs_'+sp+'.html').read(),'html.parser')
  rows=s.select('table tr')
  print('CBS',sp,len(rows))
  for r in rows[:3]:print(str(r)[:1000])
 injured,rosters,leaders=load_context()
 f=sorted(glob.glob(D+'details/summary_nba_*.json'))[0]
 print('leaders sample',list(leaders['NBA'].items())[:3])
 mapping=json.load(open(D+'mapping.json'))
 for k,v in mapping.items():
  sp=k.split(':')[0]
  if sp=='NCAAB':continue
  for t in v['teams']:
   for n,i in injured[sp].items():
    if i['team']==t['displayName'] and i['unresolved']:
     print(k,t['abbreviation'],i['name'],i['status'],'LEADER' if n in leaders[sp].get(t['displayName'],{}) else '',str(i.get('comment'))[:220])
 print('injured counts',{k:len(v) for k,v in injured.items()})
