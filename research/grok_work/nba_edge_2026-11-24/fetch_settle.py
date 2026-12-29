"""Read-only Kalshi public settlement fetch for NBA ladder tickers (games before Nov 24 PT). -> settle_nba.parquet"""
import pandas as pd, requests, time, json
d=pd.read_parquet('ladder_nba.parquet',columns=['ticker','kalshi_event'])
tk=sorted(set(d.ticker))
# date code in event ticker e.g. KXNBAPTS-26NOV13UTAHOU
import re
def dt(t):
    m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',t); return m.groups() if m else None
mon={'OCT':10,'NOV':11,'DEC':12}
tk=[t for t in tk if dt(t) and (mon.get(dt(t)[1],13),int(dt(t)[2]))<(11,24)]
print(len(tk),flush=True)
out=[]
for i in range(0,len(tk),100):
    for a in range(5):
        try:
            r=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(tk[i:i+100]),'limit':1000},timeout=60)
            if r.status_code==429: time.sleep(5); continue
            r.raise_for_status(); break
        except Exception as e: print('err',e,flush=True); time.sleep(5)
    for m in r.json().get('markets',[]):
        out.append(dict(ticker=m['ticker'],status=m.get('status'),result=m.get('result'),exp=m.get('expiration_value'),strike_type=m.get('strike_type'),yes_sub=m.get('yes_sub_title'),title=m.get('title')))
    if i%5000==0: print(i,len(out),flush=True)
    time.sleep(0.25)
pd.DataFrame(out).to_parquet('settle_nba.parquet',index=False); print('done',len(out))
