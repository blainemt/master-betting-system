import json,time,urllib.request,datetime
K='https://api.elections.kalshi.com/trade-api/v2'
R='/workspace/master-betting/research/live_snipe/dec09_hp/'
def J(u):
    for i in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30).read()
        except Exception as e:
            if i==3: raise
            time.sleep(2)
d=json.load(open(R+'placed_DEC09A.json'))
for l in d['legs']:
    raw=J(f"{K}/markets/{l['ticker']}"); open(f"raw/legs/{l['ticker']}.json",'wb').write(raw); time.sleep(.1)
C=json.load(open(R+'cbbpool.json')); F=json.load(open(R+'fw_pool.json'))
evs=sorted({c['ev'] for c in C}|{l['ev'] for l in F['legs']})
print(len(evs))
for e in evs:
    open(f"raw/events/{e}.json",'wb').write(J(f"{K}/markets?event_ticker={e}&limit=1000")); time.sleep(.12)
open('raw/fetched_at.txt','w').write(datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
