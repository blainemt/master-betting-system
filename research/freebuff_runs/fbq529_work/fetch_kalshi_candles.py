import requests, time, re, json, os, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
OUT='research/freebuff_runs/fbq529_work'
B='https://api.elections.kalshi.com/trade-api/v2'
ET=ZoneInfo('America/New_York')
meta=pd.read_parquet(f'{OUT}/kalshi_k_meta.parquet')
meta=meta[(meta.vol>=100)&(meta.result.isin(['yes','no']))].copy()
# team abbreviations from Stats API
r=requests.get('https://statsapi.mlb.com/api/v1/teams?sportId=1',timeout=30).json()
abbr={t['id']:t['abbreviation'] for t in r['teams']}
games=pd.read_parquet(f'{OUT}/games_2026.parquet').copy()
games['away_ab']=games.away_id.map(abbr); games['home_ab']=games.home_id.map(abbr)
games['start_utc']=pd.to_datetime(games.game_utc, utc=True)
pat=re.compile(r'^KXMLBKS-(\d\d)([A-Z]{3})(\d\d)(\d\d)(\d\d)([A-Z]+)$')
MON={'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
event_map={}
for ev in meta.event_ticker.unique():
    m=pat.match(ev)
    if not m: continue
    yy,mon,dd,hh,mm,ts=m.groups()
    try:
        dt_et=datetime(2000+int(yy),MON[mon],int(dd),int(hh),int(mm),tzinfo=ET)
    except Exception: continue
    utc_guess=dt_et.astimezone(timezone.utc)
    cand=[]
    for i,(_,g) in enumerate(games.iterrows()):
        if g.away_ab+g.home_ab!=ts: continue
        d=abs((g.start_utc-utc_guess).total_seconds())
        if d<=8*3600: cand.append((d,int(g.game_pk)))
    if cand:
        cand.sort(); event_map[ev]=(cand[0][1], 'schedule_match', cand[0][0]/3600.0)
    else:
        # fallback: team pair + same ET date
        cand2=[]
        for _,g in games.iterrows():
            if g.away_ab+g.home_ab!=ts: continue
            gd=pd.Timestamp(g.official_date)
            if abs((gd.date()-dt_et.date()).days)<=1:
                d=abs((g.start_utc-utc_guess).total_seconds()); cand2.append((d,int(g.game_pk)))
        if cand2:
            cand2.sort(); event_map[ev]=(cand2[0][1],'date_match',cand2[0][0]/3600.0)
        else:
            event_map[ev]=(None,'unmatched',None)
print('events mapped',sum(1 for v in event_map.values() if v[0] is not None),'/',len(event_map),flush=True)
tip_map={}
for ev,v in event_map.items():
    if v[0] is not None:
        row=games[games.game_pk==v[0]].iloc[0]
        tip_map[ev]=int(pd.Timestamp(row.game_utc).timestamp())
    else:
        m=pat.match(ev); yy,mon,dd,hh,mm,ts=m.groups()
        try: tip_map[ev]=int(datetime(2000+int(yy),MON[mon],int(dd),int(hh),int(mm),tzinfo=ET).timestamp())
        except Exception: tip_map[ev]=None
meta['game_pk']=[event_map.get(ev,(None,None,None))[0] for ev in meta.event_ticker]
meta['map_src']=[event_map.get(ev,(None,None,None))[1] for ev in meta.event_ticker]
meta['tip_ts']=[tip_map.get(ev) for ev in meta.event_ticker]
meta['match_hours']=[event_map.get(ev,(None,None,None))[2] for ev in meta.event_ticker]
meta.to_parquet(f'{OUT}/kalshi_k_meta_mapped.parquet',compression='zstd',index=False)
print('game_pk mapped rows',meta.game_pk.notna().sum(),'/',len(meta),'src',meta.map_src.value_counts().to_dict(),flush=True)
# candlestick fetch
tsess={}
def get_sess():
    import threading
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
        for i in range(5):
            try:
                r=s.get(u,params={'start_ts':start,'end_ts':ct,'period_interval':60},timeout=30)
                if r.status_code==200: break
                if r.status_code==404: return (t,None,None,None,None,None,None,None,None)
                time.sleep(1.5*(i+1))
            except Exception: time.sleep(1.5*(i+1))
        else: return (t,None,None,None,None,None,None,None,None)
        cs=r.json().get('candlesticks',[])
        tip=row.tip_ts
        if tip is None: tip=ct-3*3600
        pre=[]
        for x in cs:
            ts=int(x['end_period_ts'])
            if ts<=tip-60:
                yb=(x.get('yes_bid') or {}).get('close'); ya=(x.get('yes_ask') or {}).get('close')
                pre.append((ts, float(yb) if yb not in (None,'') else np.nan, float(ya) if ya not in (None,'') else np.nan))
        if not pre: return (t,None,None,None,None,None,None,None,None)
        pre.sort()
        ts_last,yb,ya=pre[-1]
        ya_vals=[p[2] for p in pre if not np.isnan(p[2])]
        yb_vals=[p[1] for p in pre if not np.isnan(p[1])]
        # snapshot 6h and 60m before tip
        def snap(delta):
            c=[p for p in pre if p[0]<=tip-delta]
            if not c: return (np.nan,np.nan)
            return (c[-1][1],c[-1][2])
        b60,a60=snap(3600); b6,a6=snap(6*3600)
        return (t,ts_last,yb,ya,min(ya_vals) if ya_vals else np.nan, min(yb_vals) if yb_vals else np.nan, a60, a6)
    except Exception:
        return (t,None,None,None,None,None,None,None,None)
rows=[]; t0=time.time()
todo=[x for x in meta.itertuples()]
with ThreadPoolExecutor(12) as ex:
    for n,res in enumerate(ex.map(job,todo),1):
        rows.append(res)
        if n%2000==0: print('candles',n,'/',len(todo),round(time.time()-t0),'s',flush=True)
q=pd.DataFrame(rows,columns=['ticker','quote_ts','yes_bid_pre','yes_ask_pre','min_yes_ask_pre','min_yes_bid_pre','yes_ask_60m','yes_ask_6h'])
out=meta.merge(q,on='ticker',how='left')
out.to_parquet(f'{OUT}/kalshi_k_quotes.parquet',compression='zstd',index=False)
print('DONE markets',len(out),'with_ask',out.yes_ask_pre.notna().sum(),'spread<=.05',((out.yes_ask_pre-out.yes_bid_pre)<=0.05+1e-9).sum(),'sec',round(time.time()-t0),flush=True)
