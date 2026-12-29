import json,urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
out={'ts_pt':datetime.now(PT).isoformat(timespec='seconds'),'games':{}}
FIX={'WSH':'WAS','SA':'SAS','NY':'NYK','GS':'GSW','NO':'NOP','UTAH':'UTA','NJ':'NJD','LA':'LAK','TB':'TBL','SJ':'SJS'}
for sp in ('football/nfl','basketball/nba','hockey/nhl'):
    sb=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261130')
    for e in sb['events']:
        c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
        st=e['status']; d=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(PT)
        out['games'][e['id']]=dict(sport=sp,away=t['away'],home=t['home'],tip_pt=d.strftime('%I:%M %p'),state=st['type']['state'],status=st['type']['shortDetail'])
        print(sp,e['id'],t['away'],'@',t['home'],d.strftime('%I:%M %p PT'),st['type']['shortDetail'])
json.dump(out,open('espn_sb.json','w'),indent=0)
for sp,f in (('basketball/nba','espn_nba_inj.json'),('hockey/nhl','espn_nhl_inj.json'),('football/nfl','espn_nfl_inj.json')):
    json.dump(J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/injuries'),open(f,'w'))
