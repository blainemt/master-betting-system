import json,urllib.request
UA={'User-Agent':'Mozilla/5.0','Accept':'application/json'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
c=get('https://api.dabble.com/competitions/active'); json.dump(c,open('comps.json','w'))
want={'NBA':'nba','NHL':'nhl','NFL':'nfl','CFB':'cfb'}
for comp in c['data']['activeCompetitions']:
    lg=want.get(comp.get('code'))
    if lg:
        d=get(f"https://api.dabble.com/frontend-api/competitions/{comp['id']}/sport-fixtures")
        json.dump(d,open(f'raw_{lg}.json','w')); print(lg,len(d.get('data',[])),[e['name']+' '+e['advertisedStart'] for e in d.get('data',[])][:20])
