import json,re
from bs4 import BeautifulSoup
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
allrows={}
for sp in ['nba','nhl']:
 c=BeautifulSoup(open(D+f'details/cbs_tr_{sp}.html').read(),'html.parser')
 rows=[];date=''
 for el in c.find_all(['h4','tr']):
  if el.name=='h4':
   t=el.get_text(' ',strip=True)
   if re.search(r'\d{4}',t):date=t
  else:
   cells=[x.get_text(' ',strip=True) for x in el.find_all('td')]
   if len(cells)>=3:
    player=el.find_all('td')[1]
    long=player.select_one('.CellPlayerName--long, [class*=long]')
    a=player.find('a')
    names=[x.get_text(' ',strip=True) for x in player.find_all('span')]
    rows.append(dict(date=date,team=cells[0],player=cells[1],transaction=cells[2],links=a.get('href') if a else None))
 seen=[];keep=[]
 for r in rows:
  if r['date'] not in seen:seen.append(r['date'])
  if seen.index(r['date'])<8:keep.append(r)
 allrows[sp]=keep
 print('=====',sp,'dates',seen[:12],'rows',len(keep))
 for r in keep:
  if sp=='nba' or not re.search('called up|sent to minors',r['transaction'],re.I):
   print(r['date'],'|',r['team'],'|',r['player'],'|',r['transaction'])
json.dump(allrows,open(D+'cbs_transactions.json','w'),indent=1)
