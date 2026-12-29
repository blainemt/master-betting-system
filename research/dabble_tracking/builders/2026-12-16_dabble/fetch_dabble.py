import json,urllib.request
UA={'User-Agent':'Mozilla/5.0','Accept':'application/json'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
c=get('https://api.dabble.com/competitions/active'); json.dump(c,open('comps.json','w'))
want={'NBA':'nba','NHL':'nhl','NFL':'nfl','CFB':'cfb'}
acc={}
# Nov 21 fix: several competitions can share a code (e.g. two NBA comps); merge instead of overwriting
for comp in c['data']['activeCompetitions']:
    lg=want.get(comp.get('code'))
    if lg:
        d=get(f"https://api.dabble.com/frontend-api/competitions/{comp['id']}/sport-fixtures")
        acc.setdefault(lg,[]).extend(d.get('data',[]))
for lg,L in acc.items():
    json.dump({'data':L},open(f'raw_{lg}.json','w')); print(lg,len(L))
