#!/usr/bin/env python3
"""Read-only freshness check for the Forward Tracker grader output (BUG-011).

results.jsonl is an append-only cache of Kalshi yes/no settlements written only when
research/forward_tracker/grader.py runs with fetching on. Nothing in the code warns when
the grader stops being run, so a missed schedule looks the same as "nothing settled".
Default 26 h for results: the only grader cron runs once a day at 6:20 AM PT (crontab, Data Guardian),
so fetched_at is ~6:20-8 AM and a fresh cache reaches ~24 h just before the next run. One missed
run is flagged by ~8-10 AM the next day. (Was 14 h, which flagged a healthy cache STALE every night
from ~10 PM to the 6:20 AM run; Bugs Dec 9 2026.)

Checks (no network, no writes):
  1. age of the newest results.jsonl fetched_at vs --max-results-age-h
  2. age of the newest report_<date>.json generated_at vs --max-report-age-h
Exit 0 = fresh, 1 = stale (prints STALE lines), 2 = missing files.
Also prints the void count (BUG-018: Kalshi scalar results stored as final status 'void') from results.jsonl and the newest report.
"""
import argparse, json, re, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
HERE = Path(__file__).resolve().parents[1] / 'forward_tracker'


def ts(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=PT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=str(HERE))
    ap.add_argument('--max-results-age-h', type=float, default=26.0)
    ap.add_argument('--max-report-age-h', type=float, default=26.0)
    ap.add_argument('--now', help='ISO time override (tests)')
    a = ap.parse_args()
    d = Path(a.dir)
    now = ts(a.now) if a.now else datetime.now(PT)
    res = d / 'results.jsonl'
    if not res.exists():
        print(f'MISSING {res}'); return 2
    last = None; n = 0; n_void = 0; n_yesno = 0
    with open(res) as fh:
        for line in fh:
            if not line.strip(): continue
            n += 1
            try: row = json.loads(line)
            except ValueError: continue
            f = row.get('fetched_at')
            if row.get('status') == 'void' or row.get('result') == 'scalar': n_void += 1
            elif row.get('result') in ('yes', 'no'): n_yesno += 1
            if f and (last is None or ts(f) > ts(last)): last = f
    rc = 0
    if last is None:
        print('STALE results.jsonl has no fetched_at'); rc = 1
    else:
        age = (now - ts(last)).total_seconds() / 3600
        tag = 'STALE' if age > a.max_results_age_h else 'OK'
        rc |= tag == 'STALE'
        print(f'{tag} results.jsonl rows={n} settled_yes_no={n_yesno} void={n_void} last_fetched_at={last} age_h={age:.1f} (max {a.max_results_age_h})')
    reps = sorted(p for p in d.glob('report_*.json') if re.fullmatch(r'report_\d{4}-\d{2}-\d{2}\.json', p.name))
    if not reps:
        print('STALE no report_YYYY-MM-DD.json'); rc = 1
    else:
        try: rj = json.loads(reps[-1].read_text())
        except ValueError: rj = {}
        g = rj.get('generated_at')
        rep_counts = f" graded={rj.get('graded')} pending={rj.get('pending')} void={rj.get('void', 'n/a (report before BUG-018)')} void_with_sv={rj.get('void_with_sv', 'n/a (report before BUG-019)')} void_pnl_total={rj.get('void_pnl_total', 'n/a')}"
        if not g:
            print(f'STALE {reps[-1].name} has no generated_at'); rc = 1
        else:
            age = (now - ts(g)).total_seconds() / 3600
            tag = 'STALE' if age > a.max_report_age_h else 'OK'
            rc |= tag == 'STALE'
            print(f'{tag} {reps[-1].name} generated_at={g} age_h={age:.1f} (max {a.max_report_age_h}){rep_counts}')
    return int(rc)


if __name__ == '__main__':
    sys.exit(main())
