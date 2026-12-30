import sys,json,time,concurrent.futures as cf,requests,os
sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
H={'User-Agent':'Mozilla/5.0'}
SERIES=['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTSPROT','KXNBAREBPROT','KXNBAASTPROT','KXNBA3PTPROT',
'KXNBAPRAPROT','KXNBASTLPROT','KXNBABLKPROT','KXNBASTOCKPROT','KXNBA2DPROT','KXNBA3DPROT',
'KXNHLPTSPROT','KXNHLASTPROT','KXNHLGOALPROT','KXNHLSAVEPROT','KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL']
def markets(s_):
 ms=[];cur=''
 while True:
  for i in range(5):
   s,b=kq.req('GET','/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000'%s_+(('&cursor='+cur) if cur else ''))
   if s in (429,500,502,503,504):time.sleep(1+i);continue
   break
  if s!=200:
   print(s_,'ERR',s,str(b)[:200],flush=True);break
  ms+=b.get('markets',[]);cur=b.get('cursor')
  if not cur:break
 today=[m for m in ms if '26DEC29' in m.get('event_ticker','')]
 print(s_,'today',len(today),flush=True)
 return s_,today
def ext(item):
 name,url=item
 try:
  r=requests.get(url,headers=H,timeout=30)
  suffix='.json' if 'json' in r.headers.get('content-type','') else '.html'
  open(D+name+suffix,'w').write(r.text)
  return name,r.status_code,len(r.content),suffix
 except Exception as e:return name,str(e)
urls={
'espn_nba':'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261229&limit=1000',
'espn_nhl':'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261229&limit=1000',
'espn_ncaab':'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261229&groups=50&limit=1000',
'inj_nba':'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries',
'inj_nhl':'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries',
'inj_ncaab':'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/injuries',
'tr_nba':'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/transactions?limit=1000',
'tr_nhl':'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/transactions?limit=1000',
'nba_transactions':'https://www.nba.com/players/transactions',
'nhl_transactions':'https://www.nhl.com/player/transactions',
'nhl_score':'https://api-web.nhle.com/v1/score/2026-12-29',
'goalies':'https://www.dailyfaceoff.com/starting-goalies/2026-12-29',
'cbs_nba':'https://www.cbssports.com/nba/injuries/',
'cbs_nhl':'https://www.cbssports.com/nhl/injuries/',
'news_nba':'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/news?limit=100',
'news_nhl':'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/news?limit=100',
'roto_nba':'https://www.rotowire.com/basketball/nba-lineups.php',
'roto_nhl':'https://www.rotowire.com/hockey/nhl-lineups.php',
}
if __name__=='__main__':
 with cf.ThreadPoolExecutor(10) as ex:
  futs=list(ex.map(ext,urls.items()))
  for x in futs:print(x,flush=True)
  out=dict(ex.map(markets,SERIES))
 json.dump(out,open(D+'pool_markets.json','w'))
 json.dump({'fetched_at':time.time()},open(D+'fetched.json','w'))
