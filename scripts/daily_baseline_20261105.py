"""Compact read-only integrity/provenance baseline; never copy the databases."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'research/daily_grading_2026-11-05'


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    target = WORK / 'baseline_resume.json'
    if target.exists():
        raise SystemExit('Baseline exists; keep the original baseline.')
    doc = dict(at=datetime.now(timezone.utc).isoformat(), quick_check={}, tables={}, counts={})
    for name in ('master', 'snapshots'):
        c = sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro', uri=True, timeout=120)
        c.row_factory = sqlite3.Row
        doc['quick_check'][name] = [r[0] for r in c.execute('PRAGMA quick_check')]
        print(name, doc['quick_check'][name], flush=True)
        if name != 'master':
            continue
        for table in ('pick_log', 'forecasts', 'list_snapshots'):
            mutable = {'result', 'actual', 'graded_at', 'close_fair', 'close_nv', 'close_quotes_json',
                       'clv', 'clv_vs', 'y', 'status'}
            cols = [r[1] for r in c.execute(f'PRAGMA table_info({table})') if r[1] not in mutable]
            hashes = {}
            for r in c.execute('SELECT ' + ','.join('"'+k+'"' for k in cols) + ' FROM ' + table):
                hashes[str(r['id'])] = hashlib.sha256(json.dumps([r[k] for k in cols], default=str).encode()).hexdigest()
            doc['tables'][table] = dict(columns=cols, hashes=hashes)
        for table, col in [('pick_log', 'result'), ('ticket_log', 'result'), ('forecasts', 'y')]:
            doc['counts'][table] = dict(max_id=c.execute(f'SELECT max(id) FROM {table}').fetchone()[0],
                                       pending_ids=[r[0] for r in c.execute(f'SELECT id FROM {table} WHERE {col} IS NULL')])
        doc['counts']['list_grades'] = c.execute('SELECT count(*) FROM list_grades').fetchone()[0]
    target.write_text(json.dumps(doc, separators=(',', ':'))+'\n')
    manifest = {}
    for directory in ('data/real_bets', 'data/lists', 'research/dabble_tracking/slips'):
        for p in (ROOT / directory).rglob('*'):
            if p.is_file():
                manifest[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    (WORK / 'protected_manifest_resume.json').write_text(json.dumps(manifest, indent=1)+'\n')
    (WORK / 'registry_before.json').write_bytes((ROOT/'data/iteration/registry.json').read_bytes())
    (WORK / 'cal_blend_before.json').write_bytes((ROOT/'data/iteration/cal_blend_v1.json').read_bytes())
    print('Baseline saved; protected files', len(manifest), flush=True)


if __name__ == '__main__':
    main()
