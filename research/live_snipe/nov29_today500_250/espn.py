import json,urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
out={'ts_pt':datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds'),'games':{}}
FIX={'WSH':'WAS','SA':'SAS','NY':'NYK','GS':'GSW','NO':'NOP','UTAH':'UTA'}
for sp in ('football/nfl','basketball/nba','hockey/nhl'):
    sb=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261129')
    for e in sb['events']:
        c=e['competitions'][0]; t={x['homeAway']:FIX.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in c['competitors']}
        k=t['away']+t['home']; st=e['status']
        g=dict(sport=sp,date=e['date'],status=st['type']['shortDetail'],state=st['type']['state'],period=st.get('period'),clock=st.get('displayClock'),score={FIX.get(x['team']['abbreviation'],x['team']['abbreviation']):x.get('score') for x in c['competitors']},players={})
        if st['type']['state']=='in' and sp!='hockey/nhl':
            s=J(f"https://site.api.espn.com/apis/site/v2/sports/{sp}/summary?event={e['id']}")
            for tm in s.get('boxscore',{}).get('players',[]):
                for cat in tm['statistics']:
                    labels=cat.get('labels') or cat.get('names') or []
                    for a in cat['athletes']:
                        if not a.get('stats'): continue
                        if sp.endswith('nba'):
                            d=dict(zip(labels,a['stats'])); d['didNotPlay']=a.get('didNotPlay'); g['players'][a['athlete']['displayName']]=d
                        else: g['players'].setdefault(a['athlete']['displayName'],{})[cat['name']]=dict(zip(labels,a['stats']))
        out['games'][k]=g; print(k,g['status'],g['score'],len(g['players']))
json.dump(out,open('espn_live.json','w'))
