import requests,json,re,concurrent.futures as cf
from bs4 import BeautifulSoup
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'}
def get(sp):
 try:
  r=requests.get(f'https://www.spotrac.com/{sp}/transactions/_/days/7',headers=H,timeout=25)
  open(D+f'spotrac_{sp}.html','w').write(r.text)
  return sp,r.status_code,len(r.text)
 except Exception as e:return sp,str(e),0
for res in cf.ThreadPoolExecutor(2).map(get,['nba','nhl']):print(res)
for sp in ['nba','nhl']:
 p=D+f'spotrac_{sp}.html'
 try:s=BeautifulSoup(open(p).read(),'html.parser')
 except:continue
 print('===== spotrac',sp)
 rows=[]
 for tr in s.select('table tr'):
  cells=[c.get_text(' ',strip=True) for c in tr.find_all(['td','th'])]
  if cells:rows.append(cells)
 print('rows',len(rows))
 for r in rows[:120]:print(' | '.join(r))
 for csp in [sp]:
  c=BeautifulSoup(open(D+f'details/cbs_tr_{sp}.html').read(),'html.parser')
  print('===== cbs',sp)
  for el in c.select('h4')[:1]:print(el.get_text(' ',strip=True))
