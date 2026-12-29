"""Probe which free book sources are fetchable at 60s resolution. Writes probe_books.jsonl (append-only)."""
import json,time,urllib.request,datetime as dt,sys
SRC={'pinnacle_nba':'https://guest.api.arcadia.pinnacle.com/0.1/leagues/487/markets/straight',
'pinnacle_nhl':'https://guest.api.arcadia.pinnacle.com/0.1/leagues/1456/markets/straight',
'pinnacle_ncaab':'https://guest.api.arcadia.pinnacle.com/0.1/leagues/493/markets/straight',
'dk_nba':'https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/42648',
'dk_nhl':'https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/42133',
'fd_nba':'https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=nba&pbHorizontal=false&timezone=America/New_York&_ak=FhMFpcPWXMeyZxOx',
'espn_nba_scoreboard':'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard'}
n=int(sys.argv[1]) if len(sys.argv)>1 else 5
for i in range(n):
    t0=time.time()
    for k,u in SRC.items():
        t=time.time()
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=30).read(); st=200
        except urllib.error.HTTPError as e: st=e.code; b=b''
        except Exception as e: st=str(e)[:60]; b=b''
        import hashlib
        with open('probe_books.jsonl','a') as f: f.write(json.dumps(dict(ts_utc=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),src=k,cycle=i,status=st,bytes=len(b),secs=round(time.time()-t,2),sha=hashlib.md5(b).hexdigest()[:8]))+'\n')
        time.sleep(1.5)
    time.sleep(max(0,60-(time.time()-t0)))
