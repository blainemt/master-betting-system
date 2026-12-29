#!/usr/bin/env python3
"""Date-agnostic nightly Dabble grading entrypoint (added 2026-11-18).

The per-day pipelines (scripts/daily_pipeline_YYYYMMDD.py) hardcode --through and
output dirs, and none exist after 2026-11-15, so slips delivered Nov 16+ were never
graded. This wrapper computes dates from the America/Los_Angeles clock at run time:
  --through = yesterday PT (the slate that just finished), outputs dated today PT.
It reuses the newest grader copy (double/triple-double, sacks, TD aliases) and never
overwrites an existing output directory. Read-only w.r.t. orders/services.

  python3 scripts/nightly_dabble_grade.py [--date YYYY-MM-DD] [--allow-network] [--dry-run]
"""
import argparse, datetime as dt, glob, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo('America/Los_Angeles')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', help='run date in PT (default: today PT); grades through the day before')
    ap.add_argument('--since', default='2026-10-21')
    ap.add_argument('--allow-network', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    run = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(PT).date()
    through = run - dt.timedelta(days=1)
    grader = sorted(glob.glob(str(ROOT / 'scripts/daily_dabble_2026????.py')))[-1]
    out = ROOT / f'data/iteration/dabble_{run.isoformat()}'
    snap = ROOT / f'research/daily_grading_{run.isoformat()}/dabble_snapshot'
    if out.exists() and not a.dry_run:
        sys.exit(f'refusing to overwrite existing {out}')
    cmd = [sys.executable, grader, '--since', a.since, '--through', through.isoformat(),
           '--output-dir', str(out), '--snapshot-dir', str(snap)] + (['--allow-network'] if a.allow_network else [])
    print('run date', run, 'grading through', through, '\n', ' '.join(cmd), flush=True)
    if not a.dry_run:
        snap.parent.mkdir(parents=True, exist_ok=True)
        sys.exit(subprocess.run(cmd, cwd=ROOT).returncode)

if __name__ == '__main__':
    main()
