"""Read-only capture and disk incident audit; no historical backfill or restarts."""
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'data/iteration'
PT = ZoneInfo('America/Los_Angeles')


def main():
    c = sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True, timeout=120)
    c.row_factory = sqlite3.Row
    m = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=120)
    m.row_factory = sqlite3.Row
    start = '2026-11-03T08:00:00+00:00'
    end = '2026-11-04T08:00:00+00:00'
    doc = dict(at=datetime.now(timezone.utc).isoformat(), timezone=str(PT), start_utc=start, end_utc=end,
               quick_check=json.loads((ROOT/'research/daily_grading_2026-11-04/baseline_resume.json').read_text())['quick_check'])
    for table in ('snapshot_run', 'line_snapshot', 'event_snapshot', 'injury_snapshot', 'lineup_snapshot', 'goalie_snapshot', 'kalshi_ladder_snapshot'):
        ts = 'started_at' if table == 'snapshot_run' else 'fetched_at'
        extra = ',status,error' if table == 'snapshot_run' else ''
        rows = [dict(r) for r in c.execute(f'SELECT slot,source,league{extra},count(*) n,min({ts}) first,max({ts}) last FROM {table} WHERE {ts}>=? AND {ts}<? GROUP BY slot,source,league{extra}', (start,end))]
        doc[table] = dict(total=c.execute(f'SELECT count(*) FROM {table}').fetchone()[0],nov3_rows=sum(r['n'] for r in rows),by_slot_source=rows)
    doc['pregame_lines_by_slot'] = [dict(r) for r in c.execute("SELECT slot,count(*) n,min(fetched_at) first,max(fetched_at) last FROM line_snapshot WHERE fetched_at>=? AND fetched_at<? AND slot LIKE 'T-%' GROUP BY slot",(start,end))]
    doc['errors'] = [dict(r) for r in c.execute("SELECT source,league,slot,error,count(*) n,max(finished_at) last FROM snapshot_run WHERE started_at>=? AND started_at<? AND status='error' GROUP BY source,league,slot,error",(start,end))]
    games = [dict(r) for r in m.execute('SELECT * FROM events WHERE start_utc>=? AND start_utc<?',(start,end))]
    coverage=[]
    for e in games:
        slots=[dict(r) for r in c.execute("SELECT slot,min(started_at) first,max(finished_at) last FROM snapshot_run WHERE event_id=? AND source='capture' AND status='ok' AND slot LIKE 'T-%' GROUP BY slot",(e['event_id'],))]
        done={r['slot'] for r in slots}
        coverage.append(dict(event_id=e['event_id'],league=e['league'],start_utc=e['start_utc'],game=e['away']+' @ '+e['home'],slots=slots,missing_slots=sorted({'T-6h','T-2h','T-60m','T-15m','T-3m'}-done)))
    doc['game_slot_coverage']=coverage
    incident_start='2026-11-04T16:08:00+00:00';incident_end='2026-11-04T16:12:00+00:00'
    doc['disk_incident']=dict(window_utc=[incident_start,incident_end],note='Disk-full failure confirmed in attempt1 at 16:09:39 UTC. No deletion or full database backup by resumed run.',
        runs=[dict(r) for r in c.execute('SELECT source,league,slot,started_at,finished_at,status,error,rows_added FROM snapshot_run WHERE started_at>=? AND started_at<?',(incident_start,incident_end))],
        due_games=[dict(e) for e in m.execute('SELECT league,event_id,start_utc,home,away FROM events WHERE start_utc>? AND start_utc<=?',(incident_start,'2026-11-04T22:12:00+00:00'))])
    doc['recent_runs']=[dict(r) for r in c.execute('SELECT source,league,slot,started_at,finished_at,status,error,rows_added FROM snapshot_run ORDER BY id DESC LIMIT 30')]
    doc['log_disk_errors']={}
    for name in ('data/logs/recorder.log','data/logs/app.log','data/kalshi_refresh_loop.log'):
        text=(ROOT/name).read_text(errors='replace')
        doc['log_disk_errors'][name]=[s for s in text.splitlines() if any(x in s.lower() for x in ('no space left','disk is full','database or disk is full'))]
    doc['feed_policy']='Respect blocked hosts/backoff. Historical gaps cannot be repaired retrospectively. Service processes remain running.'
    (OUT/'snapshot_check_2026-11-04.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(dict(quick_check=doc['quick_check'],pregame_lines_by_slot=doc['pregame_lines_by_slot'],errors=doc['errors'],missing_game_slots=[r for r in coverage if r['missing_slots']],disk_incident=doc['disk_incident'],log_disk_errors=doc['log_disk_errors']),indent=2))


if __name__ == '__main__':
    main()
