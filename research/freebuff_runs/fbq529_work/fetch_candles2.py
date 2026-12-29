import requests, time, re, json, os, threading, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
OUT='research/freebuff_runs/fbq529_work'
B='https://api.elections.kalshi.com/trade-api/v2'
ET=ZoneInfo('America/New_York')
meta=pd.read_parquet(f'{OUT}/kalshi_k_meta.parquet')
meta=meta[(meta.vol>=100)&(meta.result.isin(['yes','no']))].copy()
r=requests.get('https://statsapi.mlb.com/api/v1/teams?sportId=1',timeout=30).json()
abbr={t['id']:t['abbreviation'] for t in r['teams']}
games=pd.read_parquet(f'{OUT}/games_2026.parquet').copy()
games['pair']=games.away_id.map(abbr)+games.home_id.map(abbr)
ts=pd.to_datetime(games.game_utc, utc=True)
um = (ts - pd.Timestamp('1970-01-01', tz='UTC')).dt.total_seconds()
games['start_utc_s']=um.round().astype('int64')
pat=re.compile(r'^KXMLBKS-(\d\d)([A-Z]{3})(\d\d)(\d\d)(\d\d)([A-Z]+?)(?:G\d+)?$')
MON={'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
evs=pd.DataFrame({'event_ticker':meta.event_ticker.unique()})
parsed=[]
for ev in evs.event_ticker:
    m=pat.match(ev)
    if not m: parsed.append((ev,None,None)); continue
    yy,mon,dd,hh,mm,pair=m.groups()
    try:
        dt_et=datetime(2000+int(yy),MON[mon],int(dd),int(hh),int(mm),tzinfo=ET)
        parsed.append((ev,int(dt_et.timestamp()),pair))
    except Exception: parsed.append((ev,None,pair))
pd_parsed=pd.DataFrame(parsed,columns=['event_ticker','utc_guess_s','pair'])
evs=evs.merge(pd_parsed,on='event_ticker',how='left')
evs['utc_guess_s']=pd.to_numeric(evs.utc_guess_s,errors='coerce').astype('Int64')
mg=evs.merge(games[['game_pk','pair','start_utc_s','official_date','game_utc']],on='pair',how='left')
mg['dt_h']=(mg.start_utc_s-mg.utc_guess_s).abs()/3600.0
best=mg[mg.dt_h<=8].sort_values('dt_h').drop_duplicates('event_ticker')[['event_ticker','game_pk','start_utc_s','dt_h']]
un=set(evs.event_ticker)-set(best.event_ticker)
if un:
    g2=games.copy(); g2['od']=pd.to_datetime(g2.official_date)
    evu=evs[evs.event_ticker.isin(un)].copy()
    evu['od_guess']=pd.to_datetime(evu.utc_guess_s.fillna(0).astype('int64'),unit='s',utc=True).dt.tz_convert(ET).dt.tz_localize(None).dt.normalize()
    m2=evu.merge(g2[['game_pk','pair','start_utc_s','od']],on='pair',how='left')
    m2['daydiff']=(m2.od-m2.od_guess).abs().dt.days
    m2['dt_h']=(m2.start_utc_s-m2.utc_guess_s).abs()/3600.0
    m2=m2[m2.daydiff<=1].sort_values(['daydiff','dt_h'])
    b2=m2.drop_duplicates('event_ticker')[['event_ticker','game_pk','start_utc_s','dt_h']]
    best=pd.concat([best,b2],ignore_index=True)
emap=best.set_index('event_ticker')
print('events mapped',len(best),'/',len(evs),'median_h',round(best.dt_h.median(),2),'max_h',round(best.dt_h.max(),2),flush=True)
meta['game_pk']=[int(emap.loc[ev,'game_pk']) if ev in emap.index else None for ev in meta.event_ticker]
meta['tip_ts']=[int(emap.loc[ev,'start_utc_s']) if ev in emap.index else None for ev in meta.event_ticker]
print('rows mapped',meta.game_pk.notna().sum(),'/',len(meta),flush=True)
meta.to_parquet(f'{OUT}/kalshi_k_meta_mapped.parquet',compression='zstd',index=False)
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
with ThreadPoolExecutor(12) as ex:
    for n,res in enumerate(ex.map(job,todo),1):
        rows.append(res)
        if n%3000==0: print('candles',n,'/',len(todo),round(time.time()-t0),'s',flush=True)
q=pd.DataFrame(rows,columns=['ticker','quote_ts','yes_bid_pre','yes_ask_pre','min_yes_ask_pre','min_yes_bid_pre','yes_ask_60m','yes_ask_6h'])
out=meta.merge(q,on='ticker',how='left')
out.to_parquet(f'{OUT}/kalshi_k_quotes.parquet',compression='zstd',index=False)
print('DONE markets',len(out),'with_ask',out.yes_ask_pre.notna().sum(),'spread<=.05',((out.yes_ask_pre-out.yes_bid_pre)<=0.05+1e-9).sum(),'sec',round(time.time()-t0),flush=True)
