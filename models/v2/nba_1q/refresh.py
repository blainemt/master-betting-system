"""Low-rate completed-game refresh; all new caches live in this task's directory."""
import argparse,json,time,urllib.request
from datetime import date,timedelta
from .data import ROOT,OUT
BASE='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
def get(url):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'nba-1q-research/1.0'}),timeout=40) as f: return json.load(f)
def refresh(start,end):
    d=date.fromisoformat(start); report=[]; (OUT/'summary').mkdir(parents=True,exist_ok=True)
    while d<=date.fromisoformat(end):
        sb=get(BASE+'scoreboard?dates='+d.strftime('%Y%m%d')+'&limit=100'); (OUT/('scoreboard_'+d.isoformat()+'.json')).write_text(json.dumps(sb))
        for e in sb.get('events',[]):
            gid=e['id']; complete=e['status']['type'].get('completed',False)
            exists=any((p/(gid+'.json')).exists() for p in [OUT/'summary',ROOT/'data/raw/nba_v2/summary',ROOT/'data/nba_factors/summary_slim'])
            if complete and not exists:
                obj=get(BASE+'summary?event='+gid); (OUT/'summary'/(gid+'.json')).write_text(json.dumps(obj)); report.append(gid)
        d+=timedelta(days=1)
    print(json.dumps({'downloaded':report}))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--start',default='2026-10-21'); p.add_argument('--end',default='2026-10-30'); a=p.parse_args(); refresh(a.start,a.end)
