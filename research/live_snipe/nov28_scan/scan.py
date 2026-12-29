import json,sys,datetime as dt,urllib.request
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
s,b=kq.req('GET',P+'/portfolio/balance'); print('BAL',s,b.get('balance_dollars'),b.get('portfolio_value'))
s,o=kq.req('GET',P+'/portfolio/orders?limit=5'); print('LAST_ORDER',[(x.get('created_time'),x.get('ticker','')[-9:]) for x in (o.get('orders') or [])[:2]])
s,o=kq.req('GET',P+'/portfolio/orders?status=resting'); print('RESTING',len(o.get('orders') or []))
NOW=datetime.now(timezone.utc); print('NOWUTC',NOW.isoformat())
R=json.load(open('tmrw/scored.json'))
C=[]
for r in R:
    if r.get('kind')!='GAME' or r.get('raw_p') is None or r.get('push_p',0)>0: continue
    st=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    if (st-NOW).total_seconds()<45*60: continue
    py=min(r['raw_p'],r['cal_p']); pn=1-max(r['raw_p'],r['cal_p'])
    for side,p in (('yes',py),('no',pn)):
        if p>=0.90: C.append(dict(r,side=side,p=p))
T=sorted({c['ticker'] for c in C}); Q={}
for i in range(0,len(T),80):
    s,j=kq.req('GET',P+'/markets?tickers='+','.join(T[i:i+80])+'&limit=100')
    for m in j.get('markets') or []: Q[m['ticker']]=m
out=[]
for c in C:
    m=Q.get(c['ticker'],{}); ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    a= ya if c['side']=='yes' else (round(1-yb,4) if yb>0 else 0)
    c['ask_now']=a
    if m.get('status')=='active' and a>=0.90 and a+0.07*a*(1-a)<c['p']: out.append(c)
print('model90',len(C),'qualifying',len(out),'games',len({c['game'] for c in out}))
for c in sorted(out,key=lambda c:(c['game'],-(c['p']-c['ask_now']))):
    print(c['sport'],c['tip_pt'][5:16],c['game'],c['market'],c['side'],c['leg'][:50],'ask',c['ask_now'],'p',round(c['p'],3))
json.dump(out,open('/tmp/scan_cands.json','w'),default=str)
