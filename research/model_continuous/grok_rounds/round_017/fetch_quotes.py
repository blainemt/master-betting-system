#!/usr/bin/env python3
"""Round 017 fetch: Kalshi public settled markets + 1-min candlesticks -> last pre-tip NO quote per market.
Writes quotes_<SERIES>.jsonl (append, resumable). Read-only public GETs."""
import json, sys, time, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ET=ZoneInfo('America/New_York'); H=Path(__file__).resolve().parent
K='https://api.elections.kalshi.com/trade-api/v2'
ALIAS={'NOP':'NO','NYK':'NY','WAS':'WSH','GSW':'GS','SAS':'SA','UTA':'UTAH'}
SER={'KXNHLAST':'nhl','KXNHLPTS':'nhl','KXNBAPTS':'nba','KXNBA3PT':'nba'}
games={}
for lg in ['nhl','nba']:
    for gid,sn,d,st,status in json.load(open(H/f'espn_{lg}.json')):
        a,h=sn.split(' @ ') if ' @ ' in sn else sn.split(' VS ')
        dt=datetime.fromisoformat(d.replace('Z','+00:00'))
        games[(lg,dt.astimezone(ET).strftime('%y%b%d').upper(),a+h)]=(gid,dt,status,st)
def match(lg,ev):
    dd,teams=ev.split('-')[1][:7],ev.split('-')[1][7:]
    for i in range(2,len(teams)-1):
        a,h=teams[:i],teams[i:]
        if lg=='nba': a=ALIAS.get(a,a); h=ALIAS.get(h,h)
        if (lg,dd,a+h) in games: return games[(lg,dd,a+h)]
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
def run(ser):
    lg=SER[ser]; out=H/f'quotes_{ser}.jsonl'
    done=set()
    if out.exists():
        for ln in open(out): done.add(json.loads(ln)['ticker'])
    ms=json.load(open(H/f'{ser}_settled.json'))
    byev={}
    for m in ms:
        dd=m['event_ticker'].split('-')[1][:7]
        if dd[2:5]=='DEC' and int(dd[5:])>=15: continue   # held-out Dec 15+
        if m['ticker'] in done: continue
        byev.setdefault(m['event_ticker'],[]).append(m)
    jobs=[]
    for ev,lst in byev.items():
        g=match(lg,ev)
        if g is None: print('nomatch',ev); continue
        tip=int(g[1].timestamp())
        for i in range(0,len(lst),20): jobs.append((ev,g,tip,lst[i:i+20]))
    print(ser,'events',len(byev),'batches',len(jobs),flush=True)
    def work(job):
        ev,g,tip,lst=job; res={}
        # primary window tip-3h .. tip
        pend=[m['ticker'] for m in lst]
        for (a,b) in [(tip-3*3600,tip),(tip-26*3600,tip-3*3600)]:
            if not pend: break
            xs=[]; step=20 if a==tip-3*3600 else 6   # 23 h x 60 x 6 < 10000 candle cap
            for q in range(0,len(pend),step):
                d=J(K+f'/markets/candlesticks?market_tickers={",".join(pend[q:q+step])}&start_ts={a}&end_ts={b}&period_interval=1')
                xs+=d.get('markets',[]); time.sleep(0.1)
            for x in xs:
                cs=sorted(x.get('candlesticks',[]),key=lambda c:c['end_period_ts'])
                pre=[c for c in cs if c['end_period_ts']<=tip-300]
                if pre:
                    c=pre[-1]
                    res[x['market_ticker']]=dict(c_ts=c['end_period_ts'],yb=f(c['yes_bid'].get('close_dollars')),ya=f(c['yes_ask'].get('close_dollars')),win=('3h' if a==tip-3*3600 else '26h'))
            pend=[t for t in pend if t not in res]
            time.sleep(0.15)
        rows=[]
        for m in lst:
            r=res.get(m['ticker'],{})
            rows.append(dict(ticker=m['ticker'],event=ev,gid=g[0],tip=g[1].isoformat(),espn_status=g[2],season_type=g[3],
                k=m['ticker'].rsplit('-',1)[1],status=m.get('status'),result=m.get('result'),open_time=m.get('open_time'),
                title=m.get('yes_sub_title') or m.get('title'),**r))
        return rows
    n=0
    with ThreadPoolExecutor(3) as ex, open(out,'a') as fh:
        for rows in ex.map(work,jobs):
            for r in rows: fh.write(json.dumps(r)+'\n')
            n+=1
            if n%50==0: print(ser,'batch',n,'/',len(jobs),flush=True); fh.flush()
    print(ser,'done',flush=True)
if __name__=='__main__':
    for s in sys.argv[1:]: run(s)
