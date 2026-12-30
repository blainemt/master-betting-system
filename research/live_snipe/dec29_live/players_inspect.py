import sys,json,collections
sys.path.insert(0,'.')
from data import *
ss=json.load(open(D+'summaries.json'))
b=json.load(open(D+'boards.json'))
for e in b['NBA']['events']:
 k='NBA:'+e['id']
 if k not in ss:continue
 s=ss[k]
 print('===',e['shortName'],e['status']['type']['detail'])
 for team in s.get('boxscore',{}).get('players',[]):
  for st in team.get('statistics',[]):
   act=[a for a in st.get('athletes',[]) if a.get('active')]
   print(team['team']['abbreviation'],'active',len(act),[(a['athlete']['displayName'],a.get('stats')) for a in act])
 plays=s.get('plays') or []
 subs=[p for p in plays if 'subst' in str(p.get('type',{})).lower() or 'enters' in str(p.get('text','')).lower()]
 print('subs',len(subs))
 for p in subs[-3:]:print(json.dumps(p)[:1000])
