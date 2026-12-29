import json,re,time,requests,datetime as dt
B="https://api.elections.kalshi.com/trade-api/v2"
ev=json.load(open('/tmp/open_events.json'))
keep={}
for x in ev:
    if x.get('category')!='Sports': continue
    t=x['event_ticker']; p=t.split('-')
    if len(p)>1 and re.match(r'26DEC0[23]',p[1]): keep[t]=x
series=sorted({t.split('-')[0] for t in keep})
print(len(keep),'events',len(series),'series',flush=True)
S=requests.Session()
def get(path,params):
    for i in range(6):
        r=S.get(B+path,params=params,timeout=30)
        if r.status_code==200: return r.json()
        if r.status_code==429: time.sleep(1+i)
        else: time.sleep(0.5)
    raise Exception(r.status_code)
out=[];fetched=dt.datetime.now(dt.timezone.utc).isoformat()
for i,s in enumerate(series):
    cur=None
    while True:
        p={'series_ticker':s,'status':'open','limit':1000}
        if cur:p['cursor']=cur
        d=get('/markets',p)
        for m in d['markets']:
            if m['event_ticker'] in keep: m['_fetched']=dt.datetime.now(dt.timezone.utc).isoformat(); out.append(m)
        cur=d.get('cursor')
        if not cur or not d['markets']:break
    time.sleep(0.08)
    if i%25==0: print(i,len(out),flush=True)
json.dump({'fetched_at':fetched,'markets':out},open('/tmp/markets_raw.json','w'))
print('done',len(out))
