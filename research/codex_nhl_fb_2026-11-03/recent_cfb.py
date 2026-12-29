"""Fill recent CFB result gaps with public summaries in this folder only."""
from datetime import date,timedelta,datetime,timezone
import gzip
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from common import HERE,ROOT
from feeds.football_boards import Cache


def refresh(day,cache=None):
    cache=cache or Cache(root=HERE/'sources',capture=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S'))
    path=HERE/'recent_cfb_summaries.json.gz';docs={}
    if path.exists():
        with gzip.open(path,'rt') as f:docs={d['header']['id']:d for d in json.load(f)}
    known={g['event'] for g in map(json.loads,(ROOT/'data/raw/cfb/games.jsonl').read_text().splitlines()) if g.get('completed')}
    for p in (ROOT/'research/codex_allsports_2026-11-02/sources/cfb_summary').glob('*.json'):
        if '.receipt.' not in p.name:
            d=json.loads(p.read_text());comp=d.get('header',{}).get('competitions',[{}])[0]
            if comp.get('status',{}).get('type',{}).get('completed'):known.add(str(comp['id']))
    known.update(docs)
    for lag in range(1,8):
        when=(date.fromisoformat(day)-timedelta(days=lag)).strftime('%Y%m%d')
        r=cache.get('https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates='+when+'&groups=80&limit=1000')
        for event in r['data'].get('events',[]):
            if str(event['id']) in known or not event.get('status',{}).get('type',{}).get('completed'):continue
            result=cache.get('https://site.api.espn.com/apis/site/v2/sports/football/college-football/summary?event='+event['id'])
            d=result['data'];comp=d.get('header',{}).get('competitions',[{}])[0]
            if comp.get('status',{}).get('type',{}).get('completed'):
                docs[str(event['id'])]=d;known.add(str(event['id']))
    with gzip.open(path,'wt') as f:json.dump(list(docs.values()),f)
    return len(docs)


if __name__=='__main__':
    import sys
    print('Local recent CFB summaries:',refresh(sys.argv[1]))
