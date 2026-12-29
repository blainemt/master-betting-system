"""Exp 37 fetch step (scout-2026-11-30-82). READ-ONLY public GETs: Kalshi settled game markets + 1-min candles, ESPN scoreboards.
No orders, no RFQs, no auth. Caches to exp37_cache/. Outcomes are NOT analysed here."""
import json, os, time, urllib.request, datetime as dt
B='https://api.elections.kalshi.com/trade-api/v2'
H=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(H,'exp37_cache'); os.makedirs(C,exist_ok=True)
def get(u):
    err=None
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
        except Exception as e: err=e; time.sleep(1.5*(i+1))
    raise err
def cached(name,fn):
    f=os.path.join(C,name)
    if os.path.exists(f): return json.load(open(f))
    v=fn(); json.dump(v,open(f,'w')); return v
def markets(series):
    def fn():
        out=[];cur=''
        while True:
            d=get(f'{B}/markets?series_ticker={series}&status=settled&limit=1000'+(f'&cursor={cur}' if cur else ''))
            out+=d['markets'];cur=d.get('cursor')
            if not cur or not d['markets']: break
        return out
    return cached(f'mk_{series}.json',fn)
ESPN={'NBA':'basketball/nba','NHL':'hockey/nhl','NFL':'football/nfl'}
def espn(lg,d):
    def fn():
        j=get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200')
        out=[]
        for e in j.get('events',[]):
            cs=e['competitions'][0]['competitors']
            out.append(dict(id=e['id'],date=e['date'],season_type=e.get('season',{}).get('type'),
                            home=[c['team']['abbreviation'] for c in cs if c['homeAway']=='home'][0],
                            away=[c['team']['abbreviation'] for c in cs if c['homeAway']=='away'][0],
                            neutral=e['competitions'][0].get('neutralSite')))
        time.sleep(0.05); return out
    return cached(f'espn_{lg}_{d:%Y%m%d}.json',fn)
def candles(series,t,a,b):
    def fn():
        d=get(f'{B}/series/{series}/markets/{t}/candlesticks?start_ts={a}&end_ts={b}&period_interval=1')
        time.sleep(0.06)
        return [{'ts':c['end_period_ts'],'bid':(c.get('yes_bid') or {}).get('close_dollars'),'ask':(c.get('yes_ask') or {}).get('close_dollars'),
                 'vol':c.get('volume_fp')} for c in d.get('candlesticks',[])]
    return cached(f'cd1_{t}_{a}.json',fn)
if __name__=='__main__':
    import sys
    for s in ('KXNBAGAME','KXNHLGAME','KXNFLGAME'): print(s,len(markets(s)),file=sys.stderr)
    d=dt.date(2026,9,20)
    while d<=dt.date(2026,11,30):
        for lg in ESPN: espn(lg,d)
        d+=dt.timedelta(days=1)
    print('espn done',file=sys.stderr)
