"""Read-only Nov 1 operator evidence export; never reconstructs frozen forecasts."""
import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import fit_cal_blend as fc
import daily_top50

OUT = ROOT / 'data/iteration'
DATE = '2026-11-02'
BACKUP = '/workspace/backups/master-betting/master.db.bak-20261103-preloop'


def main():
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=120)
    c.row_factory = sqlite3.Row
    c.execute('ATTACH DATABASE ? AS before', (BACKUP,))
    audit = {}
    for table, excluded in {
        'pick_log': {'result', 'actual', 'graded_at', 'close_fair', 'close_captured_at', 'close_status'},
        'forecasts': {'status', 'y', 'actual', 'graded_at', 'close_nv'},
        'list_snapshots': set(),
    }.items():
        cols = [r[1] for r in c.execute(f'PRAGMA table_info({table})') if r[1] not in excluded]
        # Detect changes to all original fields, including original frozen probabilities.
        condition = ' OR '.join(f'a."{col}" IS NOT b."{col}"' for col in cols if col != 'id')
        changes = [r[0] for r in c.execute(f'SELECT a.id FROM before.{table} a LEFT JOIN main.{table} b ON a.id=b.id WHERE b.id IS NULL OR {condition}')]
        audit[table] = dict(original_rows=c.execute(f'SELECT count(*) FROM before.{table}').fetchone()[0], changed_original_ids=changes)
    paths = json.loads(Path('/workspace/backups/master-betting/daily-20261103/immutable_manifest.json').read_text())
    audit['frozen_files_changed'] = [p for p, h in paths.items() if hashlib.sha256((ROOT/p).read_bytes()).hexdigest() != h]
    audit['historical_frozen_files_changed']=[p for p in audit['frozen_files_changed'] if '2026-11-03' not in p and '2026-11-04' not in p]
    audit['frozen_files_diff_vs_git'] = subprocess.check_output(['git','diff','HEAD','--',*[p for p in paths if p.startswith('data/lists/')]], cwd=ROOT).decode()
    counts = {}
    for table, field in [('pick_log','result'),('ticket_log','result'),('forecasts','y')]:
        counts[table] = dict(newly_graded_existing=c.execute(f'SELECT count(*) FROM {table} a JOIN before.{table} b USING(id) WHERE b.{field} IS NULL AND a.{field} IS NOT NULL').fetchone()[0],
                             new_rows=c.execute(f'SELECT count(*) FROM {table} WHERE id NOT IN (SELECT id FROM before.{table})').fetchone()[0])
    counts['list_grades_added'] = c.execute('SELECT (SELECT count(*) FROM main.list_grades)-(SELECT count(*) FROM before.list_grades)').fetchone()[0]
    counts['new_pick_results'] = dict(c.execute('SELECT result,count(*) FROM pick_log WHERE id NOT IN (SELECT id FROM before.pick_log) GROUP BY result').fetchall())
    unresolved = [dict(r) for r in c.execute('SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND e.completed=1')]
    (OUT/'unresolved_2026-11-03.json').write_text(json.dumps(unresolved, indent=1))
    audit.update(grading=counts, unresolved_finished=dict(Counter(r['league'] for r in unresolved)))
    (OUT/'audit_2026-11-03.json').write_text(json.dumps(audit, indent=2))
    lists = []
    for s in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND (tag LIKE 'list:top50_props:%' OR tag LIKE 'list:top100_all:%') ORDER BY list_date,tag"):
        grades = daily_top50.grades(c, s['id'])
        lists.append(dict(snapshot_id=s['id'],tag=s['tag'],date=s['list_date'],n=s['n'],results=dict(Counter(grades.values())),pending=s['n']-len(grades)))
    (OUT/'list_results_2026-11-03.json').write_text(json.dumps(lists, indent=2))
    print(json.dumps({k:v for k,v in audit.items() if k!='frozen_files_diff_vs_git'},indent=2))

if __name__ == '__main__':
    main()
