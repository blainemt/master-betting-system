import json,urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
out={'ts_pt':datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds'),'games':{}}
FIX={'WSH':'WAS','SA':'SAS'}
for sp,want in (('football/nfl',('NELAC','WASARI','SEASF')),('basketball/nba',('MIACLE','LALMEM','BOSSAS'))):
    sb=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard')
    for e in sb['events']:
        c=e['competitions'][0]; t={x['homeAway']:FIX.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in c['competitors']}
        k=t['away']+t['home']
        if k not in want: continue
        s=J(f"https://site.api.espn.com/apis/site/v2/sports/{sp}/summary?event={e['id']}")
        pl={}
        for tm in s.get('boxscore',{}).get('players',[]):
            for cat in tm['statistics']:
                labels=cat.get('labels') or cat.get('names') or []
                for a in cat['athletes']:
                    if not a.get('stats'): continue
                    if sp.endswith('nba'):
                        d=dict(zip(labels,a['stats'])); d['active']=a.get('active'); d['didNotPlay']=a.get('didNotPlay'); d['starter']=a.get('starter'); pl[a['athlete']['displayName']]=d
                    else: pl.setdefault(a['athlete']['displayName'],{})[cat['name']]=dict(zip(labels,a['stats']))
        out['games'][k]=dict(status=e['status']['type']['shortDetail'],state=e['status']['type']['state'],period=e['status'].get('period'),clock=e['status'].get('displayClock'),score={x['team']['abbreviation']:x.get('score') for x in c['competitors']},players=pl)
        print(k,out['games'][k]['status'],out['games'][k]['score'],len(pl))
json.dump(out,open('espn_live.json','w'))
