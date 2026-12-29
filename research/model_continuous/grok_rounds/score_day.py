#!/usr/bin/env python3
"""Leg-level EXPOSED scoring of one tip date (PT) from forward_tracker/log.jsonl (last pre-tip snapshot) + Kalshi public results.
Read-only; writes only grok_rounds/daily/<date>/. Usage: score_day.py --date 2026-12-10
Prints tip-logged_at lead so cohort definitions are visible."""
import argparse, json, time, urllib.request, math, collections
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); LOG='/workspace/master-betting/research/forward_tracker/log.jsonl'; KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--date',required=True); a=ap.parse_args()
out=Path(__file__).resolve().parent/'daily'/a.date; out.mkdir(parents=True,exist_ok=True)
lo=datetime.fromisoformat(a.date).replace(tzinfo=PT); hi=lo+timedelta(days=1); legs={}
with open(LOG) as fh:
    for ln in fh:
        if '"tip":"%s'%a.date not in ln and '"tip":"%s'%hi.strftime('%Y-%m-%d') not in ln: continue
        try: r=json.loads(ln)
        except ValueError: continue
        try: tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        except Exception: continue
        if not(lo<=tip<hi) or la>=tip: continue
        k=r['leg']
        if k not in legs or r['logged_at']>=legs[k]['logged_at']: legs[k]=r
def J(u):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30))
        except Exception:
            if i==2: raise
            time.sleep(2)
res={}
for e in sorted({r['event'] for r in legs.values()}):
    try:
        for m in J(f'{KAL}/markets?event_ticker={e}&limit=1000').get('markets',[]): res[m['ticker']]=(m.get('status'),m.get('result'))
    except Exception as ex: print('warn',e,ex)
    time.sleep(0.12)
rows=[];pend=0
for r in legs.values():
    st,rs=res.get(r['ticker'],(None,None))
    if st!='finalized' or rs not in ('yes','no'): pend+=1; continue
    p=r.get('cal_p') if r.get('cal_p') is not None else r.get('model_p')
    lead=(datetime.fromisoformat(r['tip'])-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(sport=r['sport'],market=r['market'],side=r['side'],game=str(r['game_id']),ticker=r['ticker'],p=p,ask=r['ask'],bid=r.get('bid'),y=int(rs==r['side']),lead_h=lead))
df=pd.DataFrame(rows); df.to_csv(out/'rows.csv',index=False)
lines=[f'# Leg-level scoring {a.date} (exposed, last pre-tip snapshot)',f'scored {len(df)} legs, {df.game.nunique() if len(df) else 0} games; unfinalized/void dropped {pend}. median lead tip-logged_at = {df.lead_h.median():.1f} h' if len(df) else 'no finalized legs','','| segment | n/games | hit | mean p | mean ask | Brier p-ask |','|---|---|---|---|---|---|']
def row(name,s):
    s=s.dropna(subset=['p']); 
    if len(s)==0: return
    d=((s.p-s.y)**2-(s.ask-s.y)**2).mean()
    lines.append(f'| {name} | {len(s)}/{s.game.nunique()} | {s.y.mean():.3f} | {s.p.mean():.3f} | {s.ask.mean():.3f} | {d:+.4f} |')
if len(df):
    row('ALL',df)
    for (sp,m,sd),g in df.groupby(['sport','market','side']): row(f'{sp}/{m}/{sd}',g)
    for lo_,hi_ in [(.5,.8),(.8,.86),(.86,.90),(.90,.93),(.93,.95),(.95,1.01)]: row(f'ask {lo_:.2f}-{hi_:.2f}',df[(df.ask>=lo_)&(df.ask<hi_)])
(out/'REPORT.md').write_text('\n'.join(lines)+'\n'); print('\n'.join(lines))
