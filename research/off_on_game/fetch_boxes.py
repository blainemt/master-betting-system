import json,os,sys,time,datetime as dt,urllib.request
from concurrent.futures import ThreadPoolExecutor
LG={'nba':'basketball/nba','nhl':'hockey/nhl'}
def get(u,tries=4):
    for i in range(tries):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read())
        except Exception as e:
            time.sleep(2*(i+1))
    return None
os.makedirs('cache/sum',exist_ok=True)
evs=[]
d=dt.date(2026,10,1)
while d<=dt.date(2026,12,10):
    for n,p in LG.items():
        f=f'cache/sb_{n}_{d:%Y%m%d}.json'
        if not os.path.exists(f) or d>=dt.date(2026,12,10):
            j=get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates={d:%Y%m%d}')
            if j: json.dump(j,open(f,'w'))
        j=json.load(open(f)) if os.path.exists(f) else {'events':[]}
        for e in j.get('events',[]):
            if e['status']['type'].get('completed') and e.get('season',{}).get('type',2) in (2,3,6) :
                evs.append((n,p,e['id'],str(d)))
    d+=dt.timedelta(days=1)
print('events',len(evs))
def one(x):
    n,p,i,d=x; f=f'cache/sum/{n}_{i}.json'
    if os.path.exists(f): return
    j=get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/summary?event={i}')
    if j:
        j['_date']=d; json.dump({k:j.get(k) for k in ['boxscore','header','pickcenter','gameInfo','_date','injuries']},open(f,'w'))
with ThreadPoolExecutor(6) as ex: list(ex.map(one,evs))
print('done',len(os.listdir('cache/sum')))
