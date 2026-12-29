import json,urllib.request,sqlite3
def g(u,raw=False):
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
    b=urllib.request.urlopen(r,timeout=30).read()
    return b if raw else json.loads(b)
d=g('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
print(d.keys(), len(d['injuries']))
t=d['injuries'][0]; print(t['displayName'], json.dumps(t['injuries'][0])[:600])
d=g('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries'); print(len(d['injuries']))
for u in ['https://api-web.nhle.com/v1/schedule/2026-12-08','https://official.nba.com/nba-injury-report-2026-27-season/','https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json']:
    try:
        b=g(u,True); print(u,len(b),b[:200])
    except Exception as e: print(u,'ERR',e)
c=sqlite3.connect('file:../../../data/snapshots.db?mode=ro&immutable=0',uri=True,timeout=1)
print(c.execute("select sql from sqlite_master where name like '%news%'").fetchall())
