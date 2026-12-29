import json,urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
for s,p in (('nba','basketball/nba'),('nhl','hockey/nhl'),('nfl','football/nfl')):
    u=f'https://site.api.espn.com/apis/site/v2/sports/{p}/injuries'
    d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
    json.dump(dict(captured_at_pt=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),url=u,data=d),open(f'espn_injuries_{s}.json','w'))
