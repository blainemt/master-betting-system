#!/usr/bin/env python3
"""Round 060 fetch: last pre-tip NO quote (1-min candle, end <= tip-5min, window [tip-3h, tip-5min] ONLY) for settled
NBA prop markets. Copy of round_017/fetch_quotes.py logic with: NBA only, no 26 h fallback, ET dates <= Dec 15
(Dec 16+ excluded: unplayed / future held-out). Optional --only-date YYMMMDD restricts to one ET date.
Read-only public GETs. Writes quotes_<SERIES>.jsonl (append, resumable)."""
import json, sys, time, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ET=ZoneInfo('America/New_York'); H=Path(__file__).resolve().parent
K='https://api.elections.kalshi.com/trade-api/v2'
ALIAS={'NOP':'NO','NYK':'NY','WAS':'WSH','GSW':'GS','SAS':'SA','UTA':'UTAH'}
games={}
for gid,sn,d,st,status in json.load(open(H.parent/'round_017'/'espn_nba.json')):
    a,h=sn.split(' @ ') if ' @ ' in sn else sn.split(' VS ')
    dt=datetime.fromisoformat(d.replace('Z','+00:00'))
    games[(dt.astimezone(ET).strftime('%y%b%d').upper(),a+h)]=(gid,dt,status,st)
def match(ev):
    dd,teams=ev.split('-')[1][:7],ev.split('-')[1][7:]
    for i in range(2,len(teams)-1):
        a,h=ALIAS.get(teams[:i],teams[:i]),ALIAS.get(teams[i:],teams[i:])
        if (dd,a+h) in games: return games[(dd,a+h)]
    return None
def J(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=60))
        except urllib.error.HTTPError as e:
            if e.code in (429,500,502,503,504): time.sleep(3+4*i); continue
            raise
        except Exception: time.sleep(3+3*i)
    raise RuntimeError('failed '+u)
def f(v):
    try: return float(v)
    except (TypeError,ValueError): return None
def run(ser,only=None):
    out=H/f'quotes_{ser}.jsonl'; done=set()
    if out.exists():
        for ln in open(out): done.add(json.loads(ln)['ticker'])
    byev={}
    for m in json.load(open(H/f'{ser}_settled.json')):
        dd=m['event_ticker'].split('-')[1][:7]
        if dd[2:5]=='DEC' and int(dd[5:])>=16: continue
        if only and dd!=only: continue
        if m['ticker'] in done: continue
        byev.setdefault(m['event_ticker'],[]).append(m)
    jobs=[]
    for ev,lst in byev.items():
        g=match(ev)
        if g is None: print('nomatch',ev); continue
        if g[3]!=2: continue   # regular season only
        tip=int(g[1].timestamp())
        for i in range(0,len(lst),20): jobs.append((ev,g,tip,lst[i:i+20]))
    print(ser,'events',len(byev),'batches',len(jobs),flush=True)
    def work(job):
        ev,g,tip,lst=job; res={}
        d=J(K+f'/markets/candlesticks?market_tickers={",".join(m["ticker"] for m in lst)}&start_ts={tip-3*3600}&end_ts={tip}&period_interval=1')
        for x in d.get('markets',[]):
            pre=[c for c in sorted(x.get('candlesticks',[]),key=lambda c:c['end_period_ts']) if c['end_period_ts']<=tip-300]
            if pre:
                c=pre[-1]; res[x['market_ticker']]=dict(c_ts=c['end_period_ts'],yb=f(c['yes_bid'].get('close_dollars')),ya=f(c['yes_ask'].get('close_dollars')))
        time.sleep(0.1)
        return [dict(ticker=m['ticker'],event=ev,gid=g[0],tip=g[1].isoformat(),k=m['ticker'].rsplit('-',1)[1],result=m.get('result'),
                     player=m['ticker'].rsplit('-',2)[1],title=m.get('yes_sub_title'),**res.get(m['ticker'],{})) for m in lst]
    n=0
    with ThreadPoolExecutor(4) as ex, open(out,'a') as fh:
        for rows in ex.map(work,jobs):
            for r in rows: fh.write(json.dumps(r)+'\n')
            n+=1
            if n%200==0: print(ser,'batch',n,'/',len(jobs),flush=True); fh.flush()
    print(ser,'done',flush=True)
if __name__=='__main__':
    a=sys.argv[1:]; only=None
    if a and a[0]=='--only-date': only=a[1]; a=a[2:]
    for s in a: run(s,only)
