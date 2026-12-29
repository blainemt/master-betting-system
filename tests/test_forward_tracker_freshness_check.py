import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHK = ROOT / 'research' / 'bugs' / 'forward_tracker_freshness_check.py'


def make(tmp_path, fetched, report_gen):
    (tmp_path / 'results.jsonl').write_text(''.join(json.dumps({'ticker': f'T{i}', 'result': 'yes', 'fetched_at': f}) + '\n' for i, f in enumerate(fetched)))
    (tmp_path / 'report_2026-12-08.json').write_text(json.dumps({'generated_at': report_gen}))
    return tmp_path


def run(d, now, *extra):
    p = subprocess.run([sys.executable, str(CHK), '--dir', str(d), '--now', now, *extra], capture_output=True, text=True)
    return p.returncode, p.stdout


def test_stale_like_dec9_early(tmp_path):
    # reproduces BUG-011: last results batch Dec 8 2:10 AM, last report Dec 8 10:02 AM, checked Dec 9 1:00 AM
    d = make(tmp_path, ['2026-12-07T02:10:00-08:00', '2026-12-08T02:10:31-08:00'], '2026-12-08T10:02:13-08:00')
    # pre-cron 2 AM schedule: the old 14 h limit, passed explicitly since the default is now 26 h (daily 6:20 AM cron)
    rc, out = run(d, '2026-12-09T01:00:00-08:00', '--max-results-age-h', '14')
    assert rc == 1 and 'STALE results.jsonl' in out and 'OK report' in out  # results 22.8 h old, report 15.0 h old


def test_healthy_daily_cron_not_stale_overnight(tmp_path):
    # Dec 9: grader cron 6:20 AM PT, fetched_at 7:55 AM; checked 11 PM and 6 AM next day must be OK (14 h default said STALE)
    d = make(tmp_path, ['2026-12-09T07:55:13-08:00'], '2026-12-09T10:07:21-08:00')
    for now in ('2026-12-09T23:00:00-08:00', '2026-12-10T06:15:00-08:00'):
        rc, out = run(d, now)
        assert rc == 0 and 'STALE' not in out, out


def test_results_over_26h(tmp_path):
    d = make(tmp_path, ['2026-12-08T02:10:31-08:00'], '2026-12-08T10:02:13-08:00')
    rc, out = run(d, '2026-12-09T06:00:00-08:00')
    assert rc == 1 and 'STALE results.jsonl' in out


def test_fresh_after_catchup(tmp_path):
    d = make(tmp_path, ['2026-12-08T02:10:31-08:00', '2026-12-09T01:15:15-08:00'], '2026-12-09T01:13:39-08:00')
    rc, out = run(d, '2026-12-09T01:20:00-08:00')
    assert rc == 0 and 'STALE' not in out


def test_uses_newest_fetched_not_last_line(tmp_path):
    d = make(tmp_path, ['2026-12-09T01:15:15-08:00', '2026-12-08T02:10:31-08:00'], '2026-12-09T01:13:39-08:00')
    rc, out = run(d, '2026-12-09T01:20:00-08:00')
    assert rc == 0
