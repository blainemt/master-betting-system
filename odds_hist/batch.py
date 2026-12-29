"""Authorized pilot-following allocation. Runs serial subprocesses under nohup.
Persistent ledger caps include pilot, survive reruns, and never spend the reserve.
"""
import json
import subprocess
import sys
from .pull import data_dir, database

RUN_SET='odds-hist-2026-10-21'
ALLOCATIONS={'basketball_nba':54000,'americanfootball_nfl':18000,'icehockey_nhl':9000}
JOBS=[
 ('basketball_nba',s,'player_points,player_rebounds,player_assists,player_threes',440,17872) for s in ('2023-24','2024-25','2025-26')
]+[
 ('americanfootball_nfl',s,'player_reception_yds,player_receptions,player_rush_yds',195,6000) for s in ('2023','2024','2025')
]+[
 ('icehockey_nhl',s,'player_shots_on_goal,player_points',105,2250) for s in ('2023-24','2024-25','2025-26','2026-27')
]


def main():
    root=data_dir();db=database(root)
    # Adopt the authorized pilot ledger, never double-count it on resume.
    for (run,) in db.execute('SELECT DISTINCT run_id FROM ledger WHERE run_id NOT IN (SELECT run_id FROM runs)').fetchall():
        endpoints=[r[0] for r in db.execute('SELECT endpoint FROM ledger WHERE run_id=?',(run,))]
        if not all('/basketball_nba/' in e for e in endpoints):raise ValueError('Unassigned non-pilot ledger; refusing ambiguous run-set accounting')
        db.execute('INSERT OR IGNORE INTO runs VALUES(?,?,?)',(run,'basketball_nba',RUN_SET))
    db.commit()
    folder=root/'logs/odds_hist';folder.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for sport,season,markets,sample,cap in JOBS:
        # Season cap persists across reruns, in addition to CLI per-run and sport caps.
        label=sport+'_'+season
        state=root/'raw/odds_hist'/('budget_'+label+'.json')
        # Ledger id range stored BEFORE launch recovers even if driver is interrupted.
        if state.exists():start_id=json.loads(state.read_text())['start_id']
        else:
            start_id=db.execute('SELECT COALESCE(MAX(id),0) FROM ledger').fetchone()[0]
            state.parent.mkdir(parents=True,exist_ok=True);state.write_text(json.dumps({'start_id':start_id}))
        # Each job's ledger is associated with its run IDs via the manifest below.
        # Earlier interrupted job can include later jobs: conservative attribution is safe.
        already=db.execute('SELECT COALESCE(SUM(cost),0) FROM ledger WHERE id>? AND endpoint LIKE ?',(start_id,'%/'+sport+'/%')).fetchone()[0]
        left=max(0,cap-already)
        command=[sys.executable,'-m','odds_hist','pull','--sport',sport,'--season',season,'--markets',markets,'--sample-games',str(sample),'--schedule-dates','--max-spend',str(left),'--floor','10000','--run-set',RUN_SET,'--sport-cap',str(ALLOCATIONS[sport]),'--set-cap','90000']
        print('Starting',label,'cap',left,flush=True)
        with (folder/(label+'.log')).open('a') as log:
            status=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT).returncode
        manifest.append(dict(sport=sport,season=season,command=command,status=status))
        (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
        if status:raise SystemExit('Pull failed; inspect '+str(folder/(label+'.log'))+'; no automatic retry')
    print('All pull jobs completed',flush=True)


if __name__=='__main__':main()
