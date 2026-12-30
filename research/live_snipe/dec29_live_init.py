import sys,json,glob,collections
sys.path.insert(0,'/workspace/master-betting')
from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_live')
D.mkdir(exist_ok=True)
from research.live_snipe import kq
s,b=kq.req('GET','/trade-api/v2/portfolio/balance')
print('balance',s,b)
import datetime
from zoneinfo import ZoneInfo
print(datetime.datetime.now(ZoneInfo('America/Los_Angeles')))
for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
 try:d=json.loads(l)
 except:continue
 if str(d.get('ts_pt',''))>='2026-12-29T16:06' or 'D29_LIVE_' in str(d.get('ticket')):
  print('late',d.get('ts_pt'),d.get('ticket'),d.get('stake'),d.get('payout'))

import requests,concurrent.futures as cf
paths={
'NBA':'basketball/nba','NHL':'hockey/nhl','NCAAB':'basketball/mens-college-basketball',
'NFL':'football/nfl','NCAAF':'football/college-football','MLB':'baseball/mlb',
'NCAAW':'basketball/womens-college-basketball'}
def get(kv):
 sp,p=kv
 url=f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates=20261229&limit=1000'
 if sp in ('NCAAB','NCAAW'):url+='&groups='+('50' if sp=='NCAAB' else '50')
 try:
  r=requests.get(url,timeout=25);r.raise_for_status();d=r.json()
  json.dump(d,open(D/f'espn_{sp.lower()}.json','w'))
  return sp,d
 except Exception as e:return sp,str(e)
with cf.ThreadPoolExecutor(7) as ex:
 for sp,d in ex.map(get,paths.items()):
  if isinstance(d,str):print(sp,d);continue
  es=d.get('events',[])
  print('===',sp,len(es),collections.Counter(e['status']['type']['state'] for e in es))
  for e in es:
   st=e['status']
   if st['type']['state']=='post':continue
   cs=e['competitions'][0]['competitors']
   score=' '.join(c['team']['abbreviation']+' '+str(c.get('score')) for c in cs)
   print(e['id'],e['date'],score,st['type'].get('shortDetail'))
