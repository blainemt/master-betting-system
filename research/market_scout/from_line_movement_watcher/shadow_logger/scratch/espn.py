import json,urllib.request
def g(u):
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
    return json.load(urllib.request.urlopen(r,timeout=30))
for lg in ['basketball/nba','hockey/nhl','basketball/mens-college-basketball']:
    d=g(f'https://site.api.espn.com/apis/site/v2/sports/{lg}/scoreboard?dates=20261208&limit=200')
    ev=d['events']; print(lg,len(ev))
    for e in ev[:3]:
        c=e['competitions'][0]
        print(' ',e['date'],e['shortName'],[t['team']['location'] for t in c['competitors']],e['status']['type']['name'])
    n=g(f'https://site.api.espn.com/apis/site/v2/sports/{lg}/news?limit=5')
    print(' news keys',list(n.keys()),[ (a.get('published'),a.get('headline')[:50]) for a in n['articles'][:3]])
