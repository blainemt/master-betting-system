import json
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_offline_report_exit_codes(tmp_path):
    db = tmp_path / 'test.db'
    cmd = [sys.executable, str(ROOT / 'scripts/daily_top_bets.py'), '--dry-run', '--date', '2026-10-28', '--db', str(db)]
    assert subprocess.run(cmd, capture_output=True).returncode == 3
    assert not db.exists()
    with sqlite3.connect(db) as c:
        c.execute('CREATE TABLE list_snapshots(tag,list_date,version,created_at,rows_json,params_json)')
        c.execute('INSERT INTO list_snapshots VALUES (?,?,?,?,?,?)', ('list:daily_top50','2026-10-28',1,'then','[]','{"excluded":{"missing":7}}'))
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 4
    assert json.loads(r.stdout)['evidence']['excluded']['missing'] == 7
    with sqlite3.connect(db) as c:
        c.execute("UPDATE list_snapshots SET rows_json='[{}]'")
    assert subprocess.run(cmd, capture_output=True).returncode == 0
    with sqlite3.connect(db) as c:
        c.execute("UPDATE list_snapshots SET rows_json='broken'")
    assert subprocess.run(cmd, capture_output=True).returncode == 5
    assert subprocess.run(cmd + ['--date','bad'], capture_output=True).returncode == 2


def test_supervisor_preflight():
    for script in ('ensure_running.sh', 'supervisor_example.sh'):
        r = subprocess.run(['bash', str(ROOT / 'scripts' / script), '--dry-run'], capture_output=True, text=True)
        assert r.returncode == 0
        assert 'not started' in r.stdout
