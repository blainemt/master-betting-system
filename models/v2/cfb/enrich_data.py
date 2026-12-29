"""Cache supplemental public odds/venue/weather metadata. No authenticated calls."""
import concurrent.futures as cf
import datetime as dt
import json
from pathlib import Path
import urllib.parse
from models.v2.cfb.data import RAW,fetch,build

CORE='https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/'
STATES=dict(zip('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(),'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming'.split('|')))

def run():
    paths=[p for p in list((RAW/'summary').glob('*.json')) + list((RAW/'summary_snapshots').glob('*/*.json')) if '.receipt.' not in p.name]
    ids=sorted({p.parent.name if p.parent.parent.name == 'summary_snapshots' else p.stem for p in paths});venues={};errors=[]
    for p in paths:
        v=json.loads(p.read_text()).get('gameInfo',{}).get('venue',{})
        if v.get('id'):venues[v['id']]=v
    games, _ = build()
    now = dt.datetime.now(dt.timezone.utc)
    upcoming = {g['event'] for g in games if not g['completed'] and dt.datetime.fromisoformat(g['kickoff'].replace('Z','+00:00')) > now}
    stamp = now.strftime('%Y%m%dT%H%M%S%fZ')
    jobs=[((f'odds_snapshots/{eid}/{stamp}.json' if eid in upcoming else f'core_odds/{eid}.json'),CORE+f'events/{eid}/competitions/{eid}/odds') for eid in ids]
    jobs.extend((f'venues/{vid}.json',CORE+f'venues/{vid}') for vid in venues)
    group_pairs=set()
    for bp in (RAW/'scoreboard').glob('*.json'):
        if '.receipt.' in bp.name:continue
        for e in json.loads(bp.read_text()).get('events',[]):
            year=e.get('season',{}).get('year',int(e['date'][:4]))
            for comp in e.get('competitions',[]):
                for t in comp.get('competitors',[]):
                    cid=t.get('team',{}).get('conferenceId')
                    if cid:group_pairs.add((year,str(cid)))
    jobs.extend((f'groups/{year}_{cid}.json',CORE+f'seasons/{year}/types/2/groups/{cid}') for year,cid in sorted(group_pairs))
    def get(job):
        try:return fetch(*job)
        except Exception as exc:errors.append({'file':job[0],'error':str(exc)});return {}
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for i,_ in enumerate(pool.map(get,jobs)):
            if i%200==0:print('supplement',i,'/',len(jobs),flush=True)
    games, _ = build()
    today = dt.datetime.now(dt.timezone.utc)
    roster_pairs = {(g['season'], t['id']) for g in games if not g['completed'] and dt.datetime.fromisoformat(g['kickoff'].replace('Z','+00:00')) > today for t in g['teams'] if str(t['id']).isdigit()}
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    roster_jobs = [(f'roster_snapshots/{year}_{tid}/{stamp}.json', f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams/{tid}/roster?season={year}') for year, tid in sorted(roster_pairs)]
    with cf.ThreadPoolExecutor(max_workers=4) as pool: list(pool.map(get, roster_jobs))
    weather=[]  # Existing cached weather remains available; no non-ESPN requests.
    (RAW/'supplement_audit.json').write_text(json.dumps({'odds_requested':len(ids),'venues_requested':len(venues),'weekend_weather_requested':len(weather),'errors':errors,'historical_weather_use':'excluded: historical merged forecast issue-time not certified'},indent=2))
    build()

if __name__=='__main__':run()
