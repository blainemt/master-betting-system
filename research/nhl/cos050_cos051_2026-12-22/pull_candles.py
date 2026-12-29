import json,urllib.request,datetime as dt,time,os
from concurrent.futures import ThreadPoolExecutor
os.makedirs('candles',exist_ok=True)
sp=json.load(open('all_KXNHLSPREAD.json')); gm=json.load(open('all_KXNHLGAME.json'))
todo=[(x,'KXNHLSPREAD') for x in sp if x.get('floor_strike')==1.5]+[(x,'KXNHLGAME') for x in gm if x['status']=='finalized']
def ts(s): return int(dt.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp())
def go(a):
    x,s=a; f=f"candles/{x['ticker']}.json"
    if os.path.exists(f): return
    st=ts(x['startTimeUTC'] if 'startTimeUTC' in x else x['occurrence_datetime'])
    u=f"https://api.elections.kalshi.com/trade-api/v2/series/{s}/markets/{x['ticker']}/candlesticks?start_ts={st-36*3600}&end_ts={st+4*3600}&period_interval=1"
    for k in range(4):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research'}),timeout=40).read()
            open(f,'wb').write(b); return
        except Exception as e:
            time.sleep(2+3*k)
    print('fail',x['ticker'])
with ThreadPoolExecutor(4) as ex: list(ex.map(go,todo))
print(len(todo), len(os.listdir('candles')))
