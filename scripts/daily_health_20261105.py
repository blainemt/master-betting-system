"""Read-only Nov 4 capture and Nov 5 network-incident audit; no restarts."""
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
    start = '2026-11-04T08:00:00+00:00'
    end = '2026-11-05T08:00:00+00:00'
    doc = dict(at=datetime.now(timezone.utc).isoformat(), timezone=str(PT), start_utc=start, end_utc=end,
               quick_check=json.loads((ROOT/'research/daily_grading_2026-11-05/baseline_resume.json').read_text())['quick_check'])
    for table in ('snapshot_run', 'line_snapshot', 'event_snapshot', 'injury_snapshot', 'lineup_snapshot', 'goalie_snapshot', 'kalshi_ladder_snapshot'):
        ts = 'started_at' if table == 'snapshot_run' else 'fetched_at'
        extra = ',status,error' if table == 'snapshot_run' else ''
        rows = [dict(r) for r in c.execute(f'SELECT slot,source,league{extra},count(*) n,min({ts}) first,max({ts}) last FROM {table} WHERE {ts}>=? AND {ts}<? GROUP BY slot,source,league{extra}', (start,end))]
        doc[table] = dict(total=c.execute(f'SELECT count(*) FROM {table}').fetchone()[0],nov4_rows=sum(r['n'] for r in rows),by_slot_source=rows)
    doc['pregame_lines_by_slot'] = [dict(r) for r in c.execute("SELECT slot,count(*) n,min(fetched_at) first,max(fetched_at) last FROM line_snapshot WHERE fetched_at>=? AND fetched_at<? AND slot LIKE 'T-%' GROUP BY slot",(start,end))]
    doc['errors'] = [dict(r) for r in c.execute("SELECT source,league,slot,error,count(*) n,max(finished_at) last FROM snapshot_run WHERE started_at>=? AND started_at<? AND status='error' GROUP BY source,league,slot,error",(start,end))]
    games = [dict(r) for r in m.execute('SELECT * FROM events WHERE start_utc>=? AND start_utc<?',(start,end))]
    coverage=[]
    for e in games:
        slots=[dict(r) for r in c.execute("SELECT slot,min(started_at) first,max(finished_at) last FROM snapshot_run WHERE event_id=? AND source='capture' AND status='ok' AND slot LIKE 'T-%' GROUP BY slot",(e['event_id'],))]
        done={r['slot'] for r in slots}
        coverage.append(dict(event_id=e['event_id'],league=e['league'],start_utc=e['start_utc'],game=e['away']+' @ '+e['home'],slots=slots,missing_slots=sorted({'T-6h','T-2h','T-60m','T-15m','T-3m'}-done)))
    doc['game_slot_coverage']=coverage
    incident_start='2026-11-05T11:00:00+00:00';incident_end='2026-11-05T12:30:00+00:00'
    doc['network_incident']=dict(window_utc=[incident_start,incident_end],reported_drop_utc='2026-11-05T11:09:00+00:00',
        note='03:09 AM PST network drop; actual recorded operations below. No retrospective captures fabricated.',
        runs=[dict(r) for r in c.execute('SELECT source,league,slot,started_at,finished_at,status,error,rows_added FROM snapshot_run WHERE started_at>=? AND started_at<?',(incident_start,incident_end))],
        due_games=[dict(e) for e in m.execute('SELECT league,event_id,start_utc,home,away FROM events WHERE start_utc>? AND start_utc<=?',(incident_start,'2026-11-05T18:30:00+00:00'))])
    stamps=sorted({r['started_at'] for r in doc['network_incident']['runs']})
    gaps=[dict(start=a,end=b,seconds=(datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds()) for a,b in zip(stamps,stamps[1:])]
    doc['network_incident']['largest_observed_gap']=max(gaps,key=lambda r:r['seconds']) if gaps else None
    doc['network_incident']['source_http_rows']=[dict(r) for r in c.execute("SELECT source,started_at,finished_at,status,error,rows_added FROM snapshot_run WHERE started_at>=? AND started_at<? AND source IN ('ESPN scoreboard','news RotoWire','news FanDuel','news polling')",(incident_start,incident_end))]
    doc['t3m']=dict(line_rows=sum(r['n'] for r in doc['pregame_lines_by_slot'] if r['slot']=='T-3m'),
        runs=[dict(r) for r in c.execute("SELECT source,league,event_id,status,count(*) n FROM snapshot_run WHERE started_at>=? AND started_at<? AND slot='T-3m' GROUP BY 1,2,3,4",(start,end))],
        missing_events=sum('T-3m' in r['missing_slots'] for r in coverage))
    # A successful job marker may complete after tip. Keep actual timing visible.
    doc['late_capture_jobs']=[dict(r) for r in c.execute("SELECT s.event_id,s.league,s.slot,s.started_at,s.finished_at,e.start_utc FROM snapshot_run s JOIN event_snapshot e ON e.id=(SELECT max(id) FROM event_snapshot WHERE event_id=s.event_id) WHERE s.source='capture' AND s.started_at>=? AND s.started_at<? AND s.slot LIKE 'T-%' AND s.finished_at>=e.start_utc",(start,end))]
    doc['feed_disposition']={
        'DraftKings':'Intentionally blocked; no bypass or credentials attempted.',
        'Dabble/Underdog':'HTTP 403 and retained shared backoff; no repeated probes or bypass.',
        'RotoWire':'Unpublished/date-mismatch failures are explicit; later successful jobs remain separate.',
        'deadline_fix':'Concurrent recorder/run.py already contains independent background worker and urgent T-3m capture; this task does not edit that dirty file or reload a service.'}
    doc['recent_runs']=[dict(r) for r in c.execute('SELECT source,league,slot,started_at,finished_at,status,error,rows_added FROM snapshot_run ORDER BY id DESC LIMIT 30')]
    doc['log_disk_errors']={}
    for name in ('data/logs/recorder.log','data/logs/app.log','data/kalshi_refresh_loop.log'):
        text=(ROOT/name).read_text(errors='replace')
        doc['log_disk_errors'][name]=[s for s in text.splitlines() if any(x in s.lower() for x in ('no space left','disk is full','database or disk is full'))]
    doc['feed_policy']='Respect blocked hosts/backoff. Historical gaps cannot be repaired retrospectively. Service processes remain running.'
    (OUT/'snapshot_check_2026-11-05.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(dict(quick_check=doc['quick_check'],pregame_lines_by_slot=doc['pregame_lines_by_slot'],t3m=doc['t3m'],missing_game_slots=len([r for r in coverage if r['missing_slots']]),incident_gap=doc['network_incident']['largest_observed_gap'],error_groups=len(doc['errors'])),indent=2))


if __name__ == '__main__':
    main()
