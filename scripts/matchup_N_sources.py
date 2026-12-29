"""One-shot unauthenticated public cache collection; sequential, no existing cache writes."""
import json
from pathlib import Path
import time
import urllib.request
import urllib.robotparser
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw/matchup_N'
AGENT='matchup-nba-research/1.0'


def fetch(url,name):
    path=RAW/name
    if path.exists():return path.read_text()
    time.sleep(.5)
    req=urllib.request.Request(url,headers={'User-Agent':AGENT})
    with urllib.request.urlopen(req,timeout=30) as response:text=response.read().decode()
    with path.open('x') as file:file.write(text)
    return text


def run():
    RAW.mkdir(parents=True,exist_ok=True);receipts=[]
    for day in ('2026-10-29','2026-10-30'):
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+day.replace('-','')+'&limit=100'
        try:
            sb=json.loads(fetch(url,'scoreboard_'+day+'.json'))
            completed=[]
            for e in sb.get('events',[]):
                c=e['competitions'][0]
                if not c['status']['type'].get('completed'):continue
                gid=str(e['id']);u='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+gid
                obj=json.loads(fetch(u,'summary_'+gid+'.json'))
                completed.append(dict(event=gid,terminal=obj.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed'),has_pbp=bool(obj.get('plays')),
                                      has_officials=bool(obj.get('gameInfo',{}).get('officials'))))
            receipts.append(dict(url=url,date=day,games=len(sb.get('events',[])),completed=completed))
        except Exception as ex:receipts.append(dict(url=url,error=str(ex)))
    robots='https://official.nba.com/robots.txt';url='https://official.nba.com/referee-assignments/'
    try:
        txt=fetch(robots,'official_robots.txt');rp=urllib.robotparser.RobotFileParser();rp.parse(txt.splitlines())
        allowed=rp.can_fetch(AGENT,url)
        record=dict(url=url,robots=robots,allowed=allowed)
        if allowed:
            html=fetch(url,'official_referee_assignments.html');record.update(bytes=len(html),has_assignment_table='crew' in html.lower(),historical_asof_proven=False)
        receipts.append(record)
    except Exception as ex:receipts.append(dict(url=url,error=str(ex),historical_asof_proven=False))
    path=RAW/'N_SOURCE_RECEIPTS.json'
    with path.open('x') as file:json.dump(dict(fetched_at=datetime.now(timezone.utc).isoformat(),receipts=receipts),file,indent=2)
    print(json.dumps(receipts,indent=2))


if __name__=='__main__':run()
