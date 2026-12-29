"""Read-only capture coverage report, no outcomes or live model calls."""
import json
from pathlib import Path
from collections import defaultdict
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/raw/gap_capture'
REPORT=ROOT/'research/loop_runs/gap_register_2026-10-30'

def main():
    groups=defaultdict(lambda:dict(rows=0,games=set(),dates=set(),last_receipt=None))
    for p in (OUT/'normalized').glob('*.jsonl'):
        with p.open() as f:
            for line in f:
                r=json.loads(line);source=r.get('source','unknown');sport=r.get('sport','unknown')
                # Source import backlog is explicitly separate from new observed capture.
                key=source+' / '+str(sport)
                g=groups[key];g['rows']+=1
                if r.get('event_id'):g['games'].add(r['event_id'])
                if r.get('start_utc'):g['dates'].add(r['start_utc'][:10])
                stamp=r.get('fetched_at')
                if stamp and (g['last_receipt'] is None or stamp>g['last_receipt']):g['last_receipt']=stamp
    result={k:dict(v, games=len(v['games']),dates=sorted(v['dates'])) for k,v in groups.items()}
    (REPORT/'K_COVERAGE.json').write_text(json.dumps(dict(generated_at=datetime.now(timezone.utc).isoformat(),note='Stored rows, including imported recorder history and replay-safe duplicate receipts; not independent graded contracts. Date list uses scheduled UTC day; individual rows retain PT receipts.',sources=result),indent=2)+'\n')
    paths=[ROOT/'scripts/capture_gap_loop.py',ROOT/'scripts/capture_gap_load.py',ROOT/'scripts/capture_gap_report.py',ROOT/'tests/test_capture_gap.py']
    paths+=list(OUT.rglob('*'))
    paths+=list(REPORT.glob('K_*'))
    paths+=list((REPORT/'logs').glob('K_*'))
    paths+=list((ROOT/'scripts/__pycache__').glob('capture_gap*'))
    paths+=list((ROOT/'tests/__pycache__').glob('test_capture_gap*'))
    (REPORT/'K_FILES_CHANGED.txt').write_text('\n'.join(sorted({str(p.relative_to(ROOT)) for p in paths if p.is_file()} | {'research/loop_runs/gap_register_2026-10-30/K_FILES_CHANGED.txt'}))+'\n')
    print(f'K coverage: {len(result)} source/sport groups; manifest refreshed; no model changes or bets.')
if __name__=='__main__':main()
