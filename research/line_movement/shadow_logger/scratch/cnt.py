import sys,json,urllib.request,time
B='https://api.elections.kalshi.com/trade-api/v2'
for s in sys.argv[1:]:
    try:
        d=json.load(urllib.request.urlopen(f"{B}/markets?series_ticker={s}&status=open&limit=1000",timeout=30))
        m=[x for x in d['markets'] if '26DEC08' in x['event_ticker']]
        print(s,len(d['markets']),len(m),len(set(x['event_ticker'] for x in m)),bool(d['cursor']),flush=True)
    except Exception as e: print(s,'ERR',e)
    time.sleep(0.4)
