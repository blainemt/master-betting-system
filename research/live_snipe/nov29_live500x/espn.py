import json,urllib.request,re
from datetime import datetime
from zoneinfo import ZoneInfo
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
sb=J('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard'); out={'ts_pt':datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds'),'games':{}}
for e in sb['events']:
    c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
    k=(t['away']+t['home']).replace('WSH','WAS')
    if k not in('NELAC','WASARI','SEASF'): continue
    s=J(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={e['id']}")
    pl={}
    for tm in s.get('boxscore',{}).get('players',[]):
        for cat in tm['statistics']:
            for a in cat['athletes']:
                pl.setdefault(a['athlete']['displayName'],{})[cat['name']]=dict(zip(cat['labels'],a['stats']))
    out['games'][k]=dict(status=e['status']['type']['shortDetail'],state=e['status']['type']['state'],score={x['team']['abbreviation']:x.get('score') for x in c['competitors']},players=pl)
    print(k,out['games'][k]['status'],out['games'][k]['score'],len(pl))
    for n,v in pl.items(): print('   ',n,{c:(d.get('YDS'),d.get('REC'),d.get('CAR')) for c,d in v.items()})
json.dump(out,open('espn_live.json','w'))
