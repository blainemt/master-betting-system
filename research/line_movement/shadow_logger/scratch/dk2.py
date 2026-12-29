import json,urllib.request
def g(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
for lid in ['92483','41021','42648']:
    try:
        d=g(f'https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/{lid}')
        print(lid,[l['name'] for l in d['leagues']],len(d['events']),len(d['markets']))
    except Exception as e: print(lid,e)
s=g('https://api-web.nhle.com/v1/schedule/2026-12-08')
gm=[x for d in s['gameWeek'] if d['date']=='2026-12-08' for x in d['games']][0]
print(gm['id'],gm['startTimeUTC'],gm['awayTeam']['abbrev'],gm['homeTeam']['abbrev'])
l=g(f"https://api-web.nhle.com/v1/gamecenter/{gm['id']}/landing")
print(list(l.keys())); print(json.dumps(l.get('matchup',{}))[:300] if 'matchup' in l else '')
