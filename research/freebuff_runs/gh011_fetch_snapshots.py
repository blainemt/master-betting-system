#!/usr/bin/env python3
"""Download official NBA injury-report snapshots (public NBA static PDFs) for the
GH-011 historical and forward game dates, parse to a compact status table, and
delete the raw PDFs immediately. Read-only on local project data.

Usage:
  python3 gh011_fetch_snapshots.py            # full run (cached per date)
  python3 gh011_fetch_snapshots.py --test     # 2-date smoke test
"""
import argparse
import gzip
import io
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gh011_common import parse_report_text, ET  # noqa: E402

WORK = os.path.join(HERE, 'gh011_work')
CACHE = os.path.join(WORK, 'snap_cache')
URL = 'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{}_{}.pdf'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/144 Safari/537.36'
NEW_FMT_START = date(2025, 12, 22)


def slot_urls(fetch_date, hour, minute):
    """Return candidate URL stem time strings for a fetch date/slot."""
    if fetch_date < NEW_FMT_START:
        # legacy hourly URL label; header timestamp is usually +30 min
        h12 = hour % 12 or 12
        ap = 'AM' if hour < 12 else 'PM'
        out = [f'{h12:02d}{ap}']
        if fetch_date >= date(2025, 12, 19):
            out.append(f'{h12:02d}_{minute:02d}{ap}')
        return out
    h12 = hour % 12 or 12
    ap = 'AM' if hour < 12 else 'PM'
    return [f'{h12:02d}_{minute:02d}{ap}']


def fetch_one(task):
    fetch_date, hour, minute, label = task
    for stem_time in slot_urls(fetch_date, hour, minute):
        url = URL.format(fetch_date.isoformat(), stem_time)
        try:
            req = Request(url, headers={'User-Agent': UA})
            with urlopen(req, timeout=25) as resp:
                data = resp.read()
            if len(data) < 500 or data[:4] != b'%PDF':
                continue
            fd, path = tempfile.mkstemp(suffix='.pdf', dir=os.path.join(WORK, 'tmp'))
            with os.fdopen(fd, 'wb') as fh:
                fh.write(data)
            try:
                proc = subprocess.run(['pdftotext', '-layout', path, '-'],
                                      capture_output=True, timeout=25)
                text = proc.stdout.decode('utf-8', errors='replace')
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
            ts, rows = parse_report_text(text)
            for r in rows:
                r['fetch_date'] = fetch_date.isoformat()
                r['slot'] = label
                r['url'] = url
            return fetch_date, label, url, rows, None
        except HTTPError as e:
            last = f'HTTP {e.code}'
            continue
        except (URLError, TimeoutError, subprocess.TimeoutExpired) as e:
            last = type(e).__name__
            continue
    return fetch_date, label, None, [], last


def build_tasks(game_dates):
    tasks = []
    days = set()
    for d in game_dates:
        days.add(d)
        days.add(d - timedelta(days=1))
    slot_dates = {}
    for d in days:
        is_game = d in game_dates
        slots = []
        if is_game:
            for hr in range(11, 24):
                if d >= NEW_FMT_START:
                    slots.append((hr, 0, f'{hr:02d}:00'))
                    slots.append((hr, 30, f'{hr:02d}:30'))
                else:
                    slots.append((hr, 0, f'{hr:02d}:00'))
        if (d + timedelta(days=1)) in game_dates:
            slots.append((17, 0, '17:00'))
        slot_dates[d] = sorted(set(slots))
    for d, slots in sorted(slot_dates.items()):
        for hr, mn, label in slots:
            tasks.append((d, hr, mn, label))
    return tasks, slot_dates


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--test', action='store_true')
    ap.add_argument('--workers', type=int, default=10)
    args = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(os.path.join(WORK, 'tmp'), exist_ok=True)

    base = pd.read_parquet(os.path.join(HERE, 'fs_nba_base.parquet'), columns=['date_et'])
    game_dates = sorted({datetime.strptime(x, '%Y-%m-%d').date() for x in base.date_et.unique()})
    fwd = [date(2026, 12, d) for d in range(1, 17)]
    game_dates = sorted(set(game_dates) | set(fwd))
    if args.test:
        game_dates = [date(2024, 1, 30), date(2026, 12, 9)]
    tasks, slot_dates = build_tasks(game_dates)
    print(f'game dates={len(game_dates)} tasks={len(tasks)}', flush=True)

    by_date = {}
    for t in tasks:
        by_date.setdefault(t[0], []).append(t)

    # Skip fully cached dates unless test
    todo_dates = []
    for d, ts in sorted(by_date.items()):
        p = os.path.join(CACHE, f'{d.isoformat()}.csv.gz')
        if os.path.exists(p) and os.path.getsize(p) > 0 and not args.test:
            continue
        todo_dates.append(d)
    print(f'dates to fetch={len(todo_dates)} cached={len(by_date)-len(todo_dates)}', flush=True)

    missing = []
    t0 = time.time()
    for batch_i in range(0, len(todo_dates), 40):
        batch = todo_dates[batch_i:batch_i + 40]
        batch_tasks = [t for d in batch for t in by_date[d]]
        results = {d: [] for d in batch}
        status = {d: [0, 0] for d in batch}
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(fetch_one, t) for t in batch_tasks]
            for fut in as_completed(futs):
                d, label, url, rows, err = fut.result()
                if url is None:
                    status[d][1] += 1
                    missing.append({'fetch_date': d.isoformat(), 'slot': label, 'error': err or 'unavailable'})
                else:
                    status[d][0] += 1
                    results[d].extend(rows)
        for d in batch:
            rows = results[d]
            p = os.path.join(CACHE, f'{d.isoformat()}.csv.gz')
            if rows:
                df = pd.DataFrame(rows)
                df.to_csv(p, index=False, compression='gzip')
            else:
                with gzip.open(p, 'wt') as fh:
                    fh.write('report_utc,game_date,tip_utc,matchup,team,player,status,fetch_date,slot,url\n')
        done = min(batch_i + 40, len(todo_dates))
        el = time.time() - t0
        print(f'[{done}/{len(todo_dates)} dates] slots_ok={sum(s[0] for s in status.values())} '
              f'slots_missing={sum(s[1] for s in status.values())} elapsed={el:.0f}s', flush=True)
        if missing:
            pd.DataFrame(missing).to_csv(os.path.join(WORK, 'snapshot_missing.csv'), index=False)

    # Combine caches into one compact table
    files = sorted(f for f in os.listdir(CACHE) if f.endswith('.csv.gz'))
    dfs = []
    max_days = 0
    for f in files:
        try:
            df = pd.read_csv(os.path.join(CACHE, f), dtype=str)
            if len(df):
                dfs.append(df)
        except Exception:
            pass
    if dfs:
        all_df = pd.concat(dfs, ignore_index=True).drop_duplicates(
            ['report_utc', 'game_date', 'matchup', 'team', 'player', 'status'])
        # Keep only reports for game dates in our study window
        keep_gd = set(d.isoformat() for d in game_dates) | set(
            (d - timedelta(days=1)).isoformat() for d in game_dates)
        all_df = all_df[all_df.game_date.isin(keep_gd)]
        # Coverage summary
        snap = all_df[['report_utc', 'url']].drop_duplicates()
        cov = all_df.groupby('game_date').agg(n_snapshots=('report_utc', 'nunique'),
                                              n_rows=('player', 'size')).reset_index()
        cov.to_csv(os.path.join(WORK, 'snapshot_coverage.csv'), index=False)
        out = os.path.join(WORK, 'gh011_injury_snapshots.parquet')
        all_df.to_parquet(out, index=False)
        print(f'saved {out} rows={len(all_df)} snapshots={len(snap)} dates={all_df.game_date.nunique()}', flush=True)
        if os.path.exists(os.path.join(WORK, 'snapshot_missing.csv')):
            m = pd.read_csv(os.path.join(WORK, 'snapshot_missing.csv'))
            if args.test:
                print(m.to_string())
    else:
        print('no rows parsed')


if __name__ == '__main__':
    main()
