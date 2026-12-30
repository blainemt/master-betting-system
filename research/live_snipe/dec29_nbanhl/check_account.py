import sys,json,time,os
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
PT=ZoneInfo('America/Los_Angeles')
cut=int(datetime(2026,12,29,15,15,tzinfo=PT).timestamp())
def get(path,params=''):
 for i in range(4):
  s,b=kq.req('GET','/trade-api/v2'+path+params)
  if s==429:
   time.sleep(1+i);continue
  return s,b
 return s,b
def pages(path,key,params=''):
 out=[];cur=''
 while True:
  sep='&' if params else '?'
  s,b=get(path,params+(sep+'cursor='+cur if cur else ''))
  if s!=200: raise RuntimeError((path,s,str(b)[:300]))
  out+=b.get(key,[]) or [];cur=b.get('cursor')
  if not cur:return out
def check():
 bal=get('/portfolio/balance')[1]
 orders=pages('/portfolio/orders','orders',f'?limit=200&min_ts={cut}')
 fills=pages('/portfolio/fills','fills',f'?limit=200&min_ts={cut}')
 resting=pages('/portfolio/orders','orders','?limit=200&status=resting')
 return dict(balance=bal,orders=orders,fills=fills,resting=resting)
if __name__=='__main__':
 r=check()
 pos=pages('/portfolio/positions','market_positions','?limit=200&count_filter=position')
 r['positions']=pos
 r['recent_positions']=[p for p in pos if p.get('last_updated_ts') and datetime.fromisoformat(p['last_updated_ts'].replace('Z','+00:00')).timestamp()>=cut]
 json.dump(r,open(D+'account_before.json','w'),indent=1)
 print('balance',r['balance'])
 for k in ['orders','fills','resting','recent_positions']:
  print(k,len(r[k]))
  for x in r[k]:
   print({a:x.get(a) for a in ['ticker','market_ticker','order_id','status','created_time','last_updated_ts','fill_count_fp','position_fp'] if a in x})
 print('positions total',len(pos))
 for root,_,fs in os.walk('/workspace/master-betting/data/real_bets'):
  for f in fs:
   p=os.path.join(root,f)
   if 'D29_PM' in f or '2026-12-29' in f and os.path.getmtime(p)>=cut:print('recent receipt',p)
