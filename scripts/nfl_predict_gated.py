#!/usr/bin/env python3
"""Gated NFL v2 forecast: refresh inputs, verify freshness, THEN run models/v2/nfl/predict_daily.py.

Why (Issues Bot, Dec 8 2026): predict_daily/core.py treat missing snap counts as snap=0, which
suppressed receptions/yards projections to ~0.55x season average on Nov 15-22. See
research/issues_bot/nfl_rec_rootcause/README.md.

Steps (any failure aborts: nothing is forecast, nothing is served, exit code 3, one line in
data/logs/issues_nfl_gate.log):
  1. nice -n 10 ionice -c2 -n7 python3 scripts/nfl_inputs_refresh.py --pbp     (non-zero exit => abort)
  2. freshness: slate NFL week W comes from data/raw/nfl_games.csv for --date. The 2026 snap counts,
     the weekly player stats (nfl_week_2026.csv) and the weekly roster must each reach week >= W-1,
     i.e. lag by at most 1, else abort.
  3. run predict_daily.py --date D with the same python (skipped with --dry-run).

Usage:  python3 scripts/nfl_predict_gated.py --date 2026-12-13 [--dry-run] [--no-refresh]
Env (tests only): NFL_INPUTS_DATA_ROOT=<temp root holding data/raw/...>, NFL_GATE_LOG=<log path>.
"""
import argparse, os, subprocess, sys
from datetime import datetime
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get('NFL_INPUTS_DATA_ROOT', ROOT))
LOG = Path(os.environ.get('NFL_GATE_LOG', ROOT / 'data/logs/issues_nfl_gate.log'))
MAX_LAG = 1


def log(msg):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')} {msg}"
    with LOG.open('a') as f:
        f.write(line + '\n')
    print(line, file=sys.stderr)


def abort(msg):
    log('ABORT nfl forecast not served: ' + msg)
    sys.exit(3)


def slate_week(date):
    g = pd.read_csv(DATA_ROOT / 'data/raw/nfl_games.csv', usecols=['gameday', 'week', 'season'])
    x = g[g.gameday == date]
    if x.empty:
        return None, None
    return int(x.season.iloc[0]), int(x.week.min())


def freshness(date, season):
    s, w = slate_week(date)
    if w is None:
        return None, 'no scheduled NFL games for ' + date + ' (predict_daily will exit by itself)'
    season = s
    snap = pd.read_csv(DATA_ROOT / f'data/raw/nfl_v2/snap_counts_{season}.csv', usecols=['week'])
    stats = pd.read_csv(DATA_ROOT / f'data/raw/nfl_week_{season}.csv', usecols=['week'])
    rp = DATA_ROOT / f'data/raw/nfl_v4/roster_weekly_{season}.csv'
    roster_wk = int(pd.read_csv(rp, usecols=['week']).week.max()) if rp.exists() else None
    have = dict(snap_counts=int(snap.week.max()), player_stats=int(stats.week.max()), roster=roster_wk)
    bad = [f'{k} max week {v} lags slate week {w} by {w - v} (> {MAX_LAG})' for k, v in have.items()
           if v is None or w - v > MAX_LAG]
    return dict(slate_week=w, **have), '; '.join(bad) if bad else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    ap.add_argument('--dry-run', action='store_true', help='run steps 1-2 only; do not forecast')
    ap.add_argument('--no-refresh', action='store_true', help='skip downloads, still verify freshness (check-only)')
    a = ap.parse_args()
    cmd = ['nice', '-n', '10', 'ionice', '-c2', '-n7', sys.executable, str(ROOT / 'scripts/nfl_inputs_refresh.py')]
    cmd += ['--check-only'] if a.no_refresh else ['--pbp']
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        abort(f'inputs refresh failed rc={r.returncode} date={a.date}: ' + (((r.stderr or r.stdout).strip().splitlines() or ['no output'])[-1][-300:]))
    try:
        info, bad = freshness(a.date, 2026)
    except Exception as e:
        abort(f'freshness check error date={a.date}: {type(e).__name__}: {e}')
    if bad and info is not None:
        abort(f'date={a.date} {bad}')
    if info is None:
        log(f'PASS (no games) date={a.date}: {bad}')
    else:
        log(f'PASS date={a.date} inputs {info}' + (' [dry-run: forecast not run]' if a.dry_run else ''))
    if a.dry_run:
        return 0
    p = subprocess.run([sys.executable, str(ROOT / 'models/v2/nfl/predict_daily.py'), '--date', a.date], cwd=ROOT)
    if p.returncode != 0:
        log(f'predict_daily.py rc={p.returncode} date={a.date}')
    return p.returncode


if __name__ == '__main__':
    sys.exit(main())
