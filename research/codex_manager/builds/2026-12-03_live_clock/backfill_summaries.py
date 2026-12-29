#!/usr/bin/env python3
"""Fetch only ESPN-final NBA games after the v1 freeze. Safe to rerun."""
import json, sqlite3, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path('/workspace/master-betting')
DEST = ROOT / 'data/raw/nba_v2/summary'
CUTOFF = datetime.fromisoformat('2026-12-01T05:55:00+00:00')

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(timezone.utc)

def main():
    conn = sqlite3.connect(f'file:{ROOT / "data/master.db"}?mode=ro', uri=True)
    conn.execute('PRAGMA query_only=ON')
    events = conn.execute("SELECT event_id,start_utc FROM events WHERE league='nba' AND completed=1 AND start_utc IS NOT NULL").fetchall()
    conn.close()
    count = existing = errors = 0
    for eid, start in sorted(events, key=lambda x:x[1]):
        if dt(start) <= CUTOFF: continue
        path = DEST / f'{eid}.json'
        if path.exists(): existing += 1; continue
        try:
            req = urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+eid, headers={'User-Agent':'Mozilla/5.0 (research; public NBA summaries)'})
            with urllib.request.urlopen(req, timeout=30) as response: raw = response.read()
            summary = json.loads(raw)
            comp = summary['header']['competitions'][0]
            status = comp.get('status', {}).get('type', {})
            if not status.get('completed') or dt(comp['date']) <= CUTOFF or str(summary['header']['id']) != eid:
                print('SKIP nonfinal or mismatched', eid, flush=True); continue
            # Exclusive creation ensures existing files are never overwritten.
            with path.open('xb') as out: out.write(raw)
            count += 1; print('SAVED', eid, len(raw), flush=True)
        except FileExistsError:
            existing += 1
        except Exception as exc:
            errors += 1; print('ERROR', eid, str(exc), flush=True)
        time.sleep(1.0)
    print(json.dumps({'saved':count,'already_present':existing,'errors':errors}),flush=True)
if __name__ == '__main__': main()
