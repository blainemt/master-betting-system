import sys,json,collections,concurrent.futures as cf,requests,os,re
sys.path.insert(0,'/workspace/master-betting')
sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
T=D+'tomorrow/'
os.makedirs(T+'details',exist_ok=True)
import kq
H={'User-Agent':'Mozilla/5.0'}
def get(url):
 r=requests.get(url,headers=H,timeout=25);r.raise_for_status()
 return r.json()
paths={'nba':'basketball/nba','nhl':'hockey/nhl'}
series=[s for s in json.load(open(D+'pool_markets.json'))]
def markets(s_):
 ms=[];cur=''
 while True:
  s,b=kq.req('GET','/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000'%s_+(('&cursor='+cur) if cur else ''))
  if s!=200:
   print('ERR',s_,s,str(b)[:150]);break
  ms+=b.get('markets',[]);cur=b.get('cursor')
  if not cur:break
 return s_,[m for m in ms if '26DEC30' in m.get('event_ticker','')]
 ESPN=None

with cf.ThreadPoolExecutor(10) as ex:
 pool=dict((s,[]) for s in series)
for sp,p in paths.items():
 d=get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates=20261230&limit=1000')
 json.dump(d,open(T+'espn_'+sp+'.json','w'))
 print(sp,len(d['events']),[(e['date'],e['shortName']) for e in d['events']])
json.dump({'events':[]},open(T+'espn_ncaab.json','w'))
active=[s for s in series if not s.startswith('KXNHL') or any(s.endswith(x) for x in ['GAME','SPREAD','TOTAL'])]
active=[s for s in series if s in ['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTSPROT','KXNBAREBPROT','KXNBAASTPROT','KXNBA3PTPROT','KXNBAPRAPROT','KXNBASTLPROT','KXNBABLKPROT','KXNBA2DPROT','KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL']]
with cf.ThreadPoolExecutor(10) as ex:
 pool.update(dict(ex.map(markets,active)))
json.dump(pool,open(T+'pool_markets.json','w'))
for s,ms in pool.items():
 if ms:print(s,len(ms))

jobs={}
for sp,p in paths.items():
 for e in json.load(open(T+'espn_'+sp+'.json'))['events']:
  jobs[f'summary_{sp}_{e["id"]}']=f'https://site.api.espn.com/apis/site/v2/sports/{p}/summary?event={e["id"]}'
  for c in e['competitions'][0]['competitors']:
   t=c['team'];jobs[f'roster_{sp}_{t["id"]}']=f'https://site.api.espn.com/apis/site/v2/sports/{p}/teams/{t["id"]}/roster'
def run(kv):
 k,u=kv
 try:
  d=get(u);json.dump(d,open(T+'details/'+k+'.json','w'));return k,True
 except Exception as e:return k,str(e)
with cf.ThreadPoolExecutor(12) as ex:
 rs=list(ex.map(run,jobs.items()))
print('details',len(rs),[r for r in rs if r[1] is not True])
for fn in ['inj_nba.json','inj_nhl.json','cbs_nba.html','cbs_nhl.html','cbs_transactions.json']:
 open(T+fn,'wb').write(open(D+fn,'rb').read())
r=requests.get('https://www.dailyfaceoff.com/starting-goalies/2026-12-30',headers=H,timeout=25)
open(T+'goalies.html','w').write(r.text)
print('goalies',r.status_code,len(r.text))
