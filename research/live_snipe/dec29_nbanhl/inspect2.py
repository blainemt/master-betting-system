import json,os,re,collections
from bs4 import BeautifulSoup
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
print(open(D+'fetched.json').read() if os.path.exists(D+'fetched.json') else 'fetch not done')
for sp in ['nba','nhl']:
 d=json.load(open(D+'tr_'+sp+'.json'))
 print(sp,'transactions', {k:v for k,v in d.items() if k!='transactions'})
 print(collections.Counter(x['date'][:7] for x in d['transactions']))
 print('latest',sorted(set(x['date'] for x in d['transactions']))[-8:])
 if sp=='nba':
  for x in sorted(d['transactions'],key=lambda x:x['date'],reverse=True)[:25]:
   print(x['date'],x['team'].get('abbreviation'),x['description'])
for name in ['nba_transactions','nhl_transactions','goalies']:
 p=D+name+'.html'
 if not os.path.exists(p):continue
 s=BeautifulSoup(open(p).read(),'html.parser')
 for t in s(['script','style','nav','footer','header']):t.decompose()
 text=s.get_text(' | ',strip=True)
 print('=====',name,len(text))
 print(text[:3500])
