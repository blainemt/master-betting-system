import json,urllib.request,time
UA={'User-Agent':'Mozilla/5.0'}
SP={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl','cfb':'football/college-football'}
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
ros={}
for lg,sp in SP.items():
    extra='&groups=80&limit=300' if lg=='cfb' else ''
    sb=get(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261216{extra}')
    json.dump(sb,open(f'sb_{lg}.json','w'))
    if lg not in ('cfb',):
        json.dump(get(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/injuries'),open(f'inj_{lg}.json','w'))
    ros[lg]=[]
    if not sb['events']: continue
    for e in sb['events']:
        for c in e['competitions'][0]['competitors']:
            tid=c['team']['id']; ab=c['team']['abbreviation']
            try: r=get(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/teams/{tid}/roster')
            except Exception as ex: print('ROSTER FAIL',lg,ab,tid,ex); continue
            ath=r.get('athletes',[])
            if ath and isinstance(ath[0],dict) and 'items' in ath[0]: ath=[a for g in ath for a in g['items']]
            for a in ath:
                ros[lg].append(dict(event_id=e['id'],team=ab,name=a.get('displayName') or a.get('fullName'),pos=(a.get('position') or {}).get('abbreviation'),
                    status=(a.get('status') or {}).get('name','Active'),inj=[(i.get('status'),(i.get('details') or {}).get('type') or i.get('shortComment','')[:80]) for i in a.get('injuries',[])]))
            time.sleep(0.2)
    print(lg,len(sb['events']),len(ros[lg]))
json.dump(ros,open('rosters.json','w'))
