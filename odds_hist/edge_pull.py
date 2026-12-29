"""Resumable early snapshots of covered events only; never lists event IDs."""
import fcntl
import json
import os
from datetime import timedelta
from .pull import Client, database, data_dir, iso, parse, MissingEvent, StopBudget
from .eval import utc

RUN_SET='edge-search-2026-10-21'
SPECS={'americanfootball_nfl':(4000,['player_reception_yds','player_receptions']),
       'icehockey_nhl':(2000,['player_shots_on_goal']),
       'basketball_nba':(4000,['player_points','player_threes'])}


def manifest(db):
    jobs=[]
    for sport,(cap,markets) in SPECS.items():
        events=db.execute("SELECT event_id,MIN(commence_time) FROM prop_lines WHERE sport=? AND commence_time>='2025-01-01' GROUP BY event_id ORDER BY MIN(commence_time),event_id",(sport,)).fetchall()
        n=min(100,len(events))
        chosen=[events[round(i*(len(events)-1)/max(1,n-1))] for i in range(n)]
        jobs.append(dict(sport=sport,cap=cap,markets=sorted(markets),events=chosen))
    return dict(run_set=RUN_SET,set_cap=10000,floor=10000,jobs=jobs,
                thresholds=dict(model_edge=.05,disagreement_ev=[.02,.05,.10]),
                policy='100 evenly spaced covered 2025+ events/sport; T24 then T6. If T24 has no target quotes, try T18 then T12 within the same cap. Earliest available is an opening proxy, not a verified first listing. No outcome-based selection or re-listing.')


def main():
    root=data_dir();folder=root/'logs/edge_search';folder.mkdir(parents=True,exist_ok=True)
    path=folder/'manifest.json'
    with (root/'odds_hist.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        db=database(root)
        if path.exists():plan=json.loads(path.read_text())
        else:plan=manifest(db);path.write_text(json.dumps(plan,indent=2))
        if not os.environ.get('ODDS_API_KEY'):
            from pathlib import Path
            for line in (Path(__file__).resolve().parents[1]/'config.env').read_text().splitlines():
                k,sep,v=line.strip().removeprefix('export ').partition('=')
                if sep and k.strip()=='ODDS_API_KEY':os.environ[k.strip()]=v.strip().strip('\"').strip("'")
        for job in plan['jobs']:
            c=Client(root,db,job['cap'],10000,run_set=RUN_SET,sport_cap=job['cap'],set_cap=10000)
            last=db.execute('SELECT remaining,used FROM ledger WHERE remaining IS NOT NULL ORDER BY id DESC LIMIT 1').fetchone()
            if last:c.remaining,c.used=last
            try:
                for eid,start in job['events']:
                    # T6 is always attempted; fallback requests cannot consume its own event's reservation.
                    for hours in [24,6]:
                        targets=[hours] if hours==6 else [24,18,12]
                        for h in targets:
                            params=dict(regions='us',markets=','.join(job['markets']),oddsFormat='american',date=iso(utc(start)-timedelta(hours=h)))
                            try:p=c.get(job['sport'],'/'+eid+'/odds',params,10*len(job['markets']))
                            except MissingEvent:continue
                            parse(db,job['sport'],p)
                            if any(m.get('outcomes') for b in p['data'].get('bookmakers',[]) for m in b.get('markets',[]) if m.get('key') in job['markets']):break
            except StopBudget as exc:print('Stopped',job['sport'],str(exc),flush=True)
            print('Finished',job['sport'],'spent',c.spent,'remaining',c.remaining,flush=True)
        db.close()

if __name__=='__main__':main()
