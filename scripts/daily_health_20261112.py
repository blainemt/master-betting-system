"""Read-only audit of a PT slate (argv[1]=YYYY-MM-DD) scheduled snapshot slots; no service actions."""
import json, sqlite3, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'data/iteration'
PT=ZoneInfo('America/Los_Angeles')
from datetime import timedelta as _td
SLATE=sys.argv[1] if len(sys.argv)>1 else '2026-11-11'
_d=datetime.fromisoformat(SLATE).replace(tzinfo=PT)
START=_d.astimezone(timezone.utc).isoformat()
END=(_d+_td(days=1)).astimezone(timezone.utc).isoformat()
SLOTS=['T-6h','T-2h','T-60m','T-15m','T-3m']
def main():
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
    m=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120);m.row_factory=sqlite3.Row
    doc=dict(at=datetime.now(timezone.utc).isoformat(),timezone=str(PT),start_utc=START,end_utc=END,
             method='Read-only bounded timestamp queries; no quick_check rerun, writes, backfill, network calls, or service actions.')
    for table in ('snapshot_run','line_snapshot','event_snapshot','injury_snapshot','lineup_snapshot','goalie_snapshot','kalshi_ladder_snapshot'):
        ts='started_at' if table=='snapshot_run' else 'fetched_at'
        extra=',status,error' if table=='snapshot_run' else ''
        rows=[dict(r) for r in c.execute(f'SELECT slot,source,league{extra},count(*) n,min({ts}) first,max({ts}) last FROM {table} WHERE {ts}>=? AND {ts}<? GROUP BY slot,source,league{extra}',(START,END))]
        doc[table]=dict(total=c.execute(f'SELECT count(*) FROM {table}').fetchone()[0],nov5_pt_rows=sum(r['n'] for r in rows),by_slot_source=rows)
    doc['pregame_lines_by_slot']=[dict(r) for r in c.execute("SELECT slot,count(*) n,min(fetched_at) first,max(fetched_at) last FROM line_snapshot WHERE fetched_at>=? AND fetched_at<? AND slot IN ('T-6h','T-2h','T-60m','T-15m','T-3m') GROUP BY slot ORDER BY CASE slot WHEN 'T-6h' THEN 1 WHEN 'T-2h' THEN 2 WHEN 'T-60m' THEN 3 WHEN 'T-15m' THEN 4 ELSE 5 END",(START,END))]
    doc['errors']=[dict(r) for r in c.execute("SELECT source,league,slot,error,count(*) n,max(finished_at) last FROM snapshot_run WHERE started_at>=? AND started_at<? AND status='error' GROUP BY source,league,slot,error ORDER BY source,league,slot",(START,END))]
    games=[dict(r) for r in m.execute('SELECT * FROM events WHERE start_utc>=? AND start_utc<? ORDER BY start_utc',(START,END))]
    coverage=[]
    for e in games:
        slots=[dict(r) for r in c.execute("SELECT slot,min(started_at) first,max(finished_at) last FROM snapshot_run WHERE event_id=? AND source='capture' AND status='ok' AND slot IN ('T-6h','T-2h','T-60m','T-15m','T-3m') GROUP BY slot",(e['event_id'],))]
        done={r['slot'] for r in slots}
        coverage.append(dict(event_id=e['event_id'],league=e['league'],start_utc=e['start_utc'],game=e['away']+' @ '+e['home'],slots=slots,missing_slots=[s for s in SLOTS if s not in done]))
    doc['game_slot_coverage']=coverage
    doc['slot_coverage_missing_counts']=dict(Counter(s for g in coverage for s in g['missing_slots']))
    doc['t3m']=dict(line_rows=sum(r['n'] for r in doc['pregame_lines_by_slot'] if r['slot']=='T-3m'),capture_runs=[dict(r) for r in c.execute("SELECT source,league,event_id,status,count(*) n FROM snapshot_run WHERE started_at>=? AND started_at<? AND slot='T-3m' GROUP BY 1,2,3,4",(START,END))],missing_events=sum('T-3m' in r['missing_slots'] for r in coverage))
    doc['feed_disposition']={
      'DraftKings':'Blocked by existing source policy; no credentials or bypass attempted.',
      'Dabble/Underdog':'HTTP 403 / retained shared backoff where recorded; no repeated probes or bypass.',
      'RotoWire':'Unmatched published starters/date mismatches retained as errors; no stale lineup substituted.',
      'T-3m':'Measured event coverage is reported below. Any scheduler gap remains historical and is not backfilled.',
      'services':'App and recorder left running; no restart or reload.'}
    doc['log_disk_errors']={}
    for name in ('data/logs/recorder.log','data/logs/app.log','data/kalshi_refresh_loop.log'):
        p=ROOT/name; lines=p.read_text(errors='replace').splitlines() if p.exists() else []
        doc['log_disk_errors'][name]=[s for s in lines if any(x in s.lower() for x in ('no space left','disk is full','database or disk is full'))]
    (OUT/f'snapshot_check_slate_{SLATE}.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(dict(pregame_lines_by_slot=doc['pregame_lines_by_slot'],game_count=len(games),missing=doc['slot_coverage_missing_counts'],errors=len(doc['errors']),t3m=doc['t3m']),indent=2))
if __name__=='__main__':main()
