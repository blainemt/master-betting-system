import sys,json,collections,concurrent.futures as cf
sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
s,b=kq.req('GET','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
c=b.get('multivariate_contract') or b.get('collection') or b
ae=c.get('associated_events') or []
series=sorted({x['ticker'].split('-')[0] for x in ae if x.get('ticker','').startswith(('KXNBA','KXNHL'))})
print('series',series)
extra=[s for s in series if any(t in s for t in ['1H','2H','1Q','2Q','3Q','4Q','1P','2P','3P']) or 'PROT' in s]
base=set(json.load(open(D+'pool_markets.json')))
extra=[s for s in extra if s not in base]
def fetch(s_):
 ms=[];cur=''
 while True:
  s,b=kq.req('GET','/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000'%s_+(('&cursor='+cur) if cur else ''))
  if s!=200:return s_,[]
  ms+=b.get('markets',[]);cur=b.get('cursor')
  if not cur:break
 return s_,[m for m in ms if '26DEC29' in m.get('event_ticker','') or '26DEC30' in m.get('event_ticker','')]
with cf.ThreadPoolExecutor(10) as ex:out=dict(ex.map(fetch,extra))
json.dump(out,open(D+'extra_markets.json','w'))
for s_,ms in out.items():
 good=0;today=0
 for m in ms:
  if '26DEC29' in m['event_ticker']:today+=1
  for side in ['yes','no']:
   try:
    a=float(m[side+'_ask_dollars']);b=float(m[side+'_bid_dollars'])
    if .9<=a<=.985 and b>=.86 and a-b<=.0601:good+=1
   except:pass
 print(s_,'all',len(ms),'today',today,'priced',good)
 if ms:
  m=ms[0];print(' ',m['ticker'],'|',m.get('title'),'|',m.get('yes_sub_title'),'|',m.get('rules_primary'))
