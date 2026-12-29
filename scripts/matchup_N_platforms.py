"""Attach platform coverage to frozen primary receipts without changing selection."""
import json
import sqlite3
import sys
from pathlib import Path
from collections import Counter,defaultdict

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_N_run import OUT


def run():
    pred=json.loads((OUT/'N_PREDICTIONS.json').read_text())
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    c.execute('BEGIN');by=defaultdict(list);unknown=Counter()
    for r in pred:
        if r['route']=='pick_log_raw':
            rr=c.execute('select venue,ranking_source,model_version from pick_log where id=?',(r['id'],)).fetchone()
            venue=rr['venue'] if rr else 'missing_original_row'
            by[venue].append(r)
        elif r['route'].startswith('list:'):
            # The canonical list ID names the immutable snapshot and row index.
            _,sid,idx=r['id'].split(':');rr=c.execute('select rows_json from list_snapshots where id=?',(int(sid),)).fetchone()
            row=json.loads(rr[0])[int(idx)] if rr else {}
            by[r['route']+'/'+str(row.get('venue','unknown'))].append(r)
        else:unknown['locked_forecasts_without_executable_venue']+=1
    c.close();result={}
    for venue,rs in by.items():
        result[venue]=dict(n=len(rs),games=len({r['event_id'] for r in rs}),dates=sorted({r['date'] for r in rs}),
                          sides=dict(Counter(r['side'] for r in rs)),markets=dict(Counter(r['market'] for r in rs)))
    payload=dict(cohorts=result,other=dict(unknown),dedup='Earliest canonical contract across venues; do not count repeated venue snapshots as independent legs.',
                 note='No DK/PrizePicks calibration claim without venue-specific saved incumbent and exact grade. Dabble/market-specific payoff is separate from selected outcome probability.')
    (OUT/'N_PLATFORM_COVERAGE.json').write_text(json.dumps(payload,indent=2))
    print(json.dumps(payload,indent=2))


if __name__=='__main__':run()
