import requests, time, threading, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
OUT='research/freebuff_runs/fbq529_work'
B='https://api.elections.kalshi.com/trade-api/v2'
meta=pd.read_parquet(f'{OUT}/kalshi_k_meta_mapped.parquet')
tsess={}
def get_sess():
    tid=threading.get_ident()
    if tid not in tsess:
        s=requests.Session(); s.headers['User-Agent']='research; fbq529'; tsess[tid]=s
    return tsess[tid]
def job(row):
    t=row.ticker
    try:
        ct=int(pd.Timestamp(row.close_time).timestamp()); ot=int(pd.Timestamp(row.open_time).timestamp())
        start=max(ot-3600, ct-48*3600)
        s=get_sess(); u=f'{B}/historical/markets/{t}/candlesticks'
        r=None
        for i in range(4):
            try:
                r=s.get(u,params={'start_ts':start,'end_ts':ct,'period_interval':60},timeout=20)
                if r.status_code==200: break
                if r.status_code==404: return (t,None,None,None,None,None,None,None)
                time.sleep(1.0*(i+1))
            except Exception: time.sleep(1.0*(i+1))
        if r is None or r.status_code!=200: return (t,None,None,None,None,None,None,None)
        cs=r.json().get('candlesticks',[])
        tip=row.tip_ts if row.tip_ts is not None else ct-3*3600
        pre=[]
        for x in cs:
            ts=int(x['end_period_ts'])
            if ts<=tip-60:
                yb=(x.get('yes_bid') or {}).get('close'); ya=(x.get('yes_ask') or {}).get('close')
                pre.append((ts, float(yb) if yb not in (None,'') else np.nan, float(ya) if ya not in (None,'') else np.nan))
        if not pre: return (t,None,None,None,None,None,None,None)
        pre.sort(); ts_last,yb,ya=pre[-1]
        ya_vals=[p[2] for p in pre if np.isfinite(p[2])]; yb_vals=[p[1] for p in pre if np.isfinite(p[1])]
        def snap(delta):
            c=[p for p in pre if p[0]<=tip-delta]
            return (c[-1][1],c[-1][2]) if c else (np.nan,np.nan)
        b60,a60=snap(3600); b6,a6=snap(6*3600)
        return (t,ts_last,yb,ya,min(ya_vals) if ya_vals else np.nan,min(yb_vals) if yb_vals else np.nan,a60,a6)
    except Exception:
        return (t,None,None,None,None,None,None,None)
rows=[]; t0=time.time()
todo=list(meta.itertuples())
with ThreadPoolExecutor(32) as ex:
    for n,res in enumerate(ex.map(job,todo),1):
        rows.append(res)
        if n%1000==0: print('candles',n,'/',len(todo),round(time.time()-t0),'s',flush=True)
q=pd.DataFrame(rows,columns=['ticker','quote_ts','yes_bid_pre','yes_ask_pre','min_yes_ask_pre','min_yes_bid_pre','yes_ask_60m','yes_ask_6h'])
out=meta.merge(q,on='ticker',how='left')
out.to_parquet(f'{OUT}/kalshi_k_quotes.parquet',compression='zstd',index=False)
print('DONE markets',len(out),'with_ask',out.yes_ask_pre.notna().sum(),'spread<=.05',((out.yes_ask_pre-out.yes_bid_pre)<=0.05+1e-9).sum(),'sec',round(time.time()-t0),flush=True)
