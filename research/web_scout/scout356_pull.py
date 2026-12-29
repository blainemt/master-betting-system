# scout356: CFB bowl games: do open-to-close line moves (opt-out/portal news) fully price in? ESPN public APIs, read-only, exploratory.
import json, urllib.request, os, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
C='research/web_scout/scout356_bowl_cache.json'
cache=json.load(open(C)) if os.path.exists(C) else {}
def get(u):
    if u in cache: return cache[u]
    for k in range(3):
        try:
            req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
            v=json.loads(urllib.request.urlopen(req,timeout=30).read()); cache[u]=v; return v
        except Exception as e:
            err=str(e); time.sleep(1+k)
    cache[u]=None; return None
def slim_sb(j):
    out=[]
    for e in (j or {}).get('events',[]):
        c=e['competitions'][0]
        if e.get('season',{}).get('type')!=3 or not c['status']['type'].get('completed'): continue
        h=[x for x in c['competitors'] if x['homeAway']=='home'][0]; a=[x for x in c['competitors'] if x['homeAway']=='away'][0]
        out.append(dict(id=e['id'],season=e['season']['year'],date=e['date'],name=e['shortName'],note=(c.get('notes') or [{}])[0].get('headline',''),hs=float(h['score']),as_=float(a['score'])))
    return out
dates=[]
for y in (2021,2022,2023,2024,2025):
    d0=dt.date(y,12,13)
    for k in range(32): dates.append((d0+dt.timedelta(days=k)).strftime('%Y%m%d'))
urls=['https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates=%s&groups=80'%d for d in dates]
with ThreadPoolExecutor(8) as ex: sbs=list(ex.map(get,urls))
for u,j in zip(urls,sbs):
    if j is not None and 'events' in j: cache[u]={'events':[e for e in j['events']]} if False else j
games={}
for j in sbs:
    for g in slim_sb(j): games[g['id']]=g
games=list(games.values())
ou=['https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/events/%s/competitions/%s/odds'%(g['id'],g['id']) for g in games]
with ThreadPoolExecutor(8) as ex: ods=list(ex.map(get,ou))
def f(s):
    try: return float(str(s).replace('PK','0').replace('EVEN','0'))
    except: return None
rows=[]
for g,o in zip(games,ods):
    for it in (o or {}).get('items',[]):
        ho=it.get('homeTeamOdds',{})
        so=f(((ho.get('open') or {}).get('pointSpread') or {}).get('american')); sc=f(((ho.get('close') or {}).get('pointSpread') or {}).get('american'))
        to=f(((it.get('open') or {}).get('total') or {}).get('american')); tc=f(((it.get('close') or {}).get('total') or {}).get('american'))
        if so is not None and sc is not None:
            g.update(prov=it.get('provider',{}).get('name'),so=so,sc=sc,to=to,tc=tc); rows.append(g); break
# slim the cache: keep only what we use
json.dump({u:v for u,v in cache.items()},open(C,'w'))
json.dump(rows,open('research/web_scout/scout356_bowl_rows.json','w'))
print('games',len(games),'with open/close spread',len(rows))
from collections import Counter
print(Counter((r['season'],r['prov']) for r in rows))
print(Counter(g['season'] for g in games))
