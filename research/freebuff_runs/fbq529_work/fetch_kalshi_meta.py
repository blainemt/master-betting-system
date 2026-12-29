import requests, time, pandas as pd, os
B='https://api.elections.kalshi.com/trade-api/v2'
S=requests.Session(); S.headers['User-Agent']='research; fbq529'
rows=[]; cur=None; pages=0
while True:
    params={'series_ticker':'KXMLBKS','limit':1000}
    if cur: params['cursor']=cur
    for attempt in range(6):
        r=S.get(B+'/historical/markets',params=params,timeout=60)
        if r.status_code==200: break
        time.sleep(3*(attempt+1))
    j=r.json(); ms=j.get('markets',[])
    for m in ms:
        rows.append({k:m.get(k) for k in ['ticker','event_ticker','title','yes_sub_title','open_time','close_time','result','floor_strike','strike_type','volume_fp','open_interest']})
    cur=j.get('cursor'); pages+=1
    if pages%5==0: print('pages',pages,'rows',len(rows),flush=True)
    if not cur or not ms: break
    time.sleep(0.25)
df=pd.DataFrame(rows).drop_duplicates('ticker')
df['vol']=pd.to_numeric(df.volume_fp,errors='coerce').fillna(0)
os.makedirs('research/freebuff_runs/fbq529_work',exist_ok=True)
df.to_parquet('research/freebuff_runs/fbq529_work/kalshi_k_meta.parquet',compression='zstd',index=False)
print('TOTAL',len(df),'vol>=100',(df.vol>=100).sum(),'dates',df.close_time.min(),df.close_time.max())
print(df.groupby(df.close_time.str[:7]).size().to_string())
