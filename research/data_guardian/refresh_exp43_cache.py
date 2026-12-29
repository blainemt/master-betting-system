#!/usr/bin/env python3
"""Add-only refresh of research/strategy_lab/exp43_cache.

Reuses the public, unauthenticated Kalshi GET path, series set, S-2h hourly
candle rule, and helpers from research/strategy_lab/exp43_idea59_highask.py
(fetch). This wrapper exists because that script's fetch():

  * hard-codes event dates 2026-11-06..2026-11-30
  * skips mk_<SERIES>.json when the file already exists (so new days never appear)
  * overwrites snapshots.json
  * and analyze() (the default argv) rewrites exp43_idea59_results.json
    and graded_sides.csv

This script never runs analyze(), never touches the results JSON or
graded_sides.csv, and never deletes a cache file. New candlestick files are
written only when the path does not already exist (deterministic names, not
PYTHONHASHSEED). mk_<SERIES>.json and snapshots.json are rewritten only after
a timestamped backup; existing tickers and snap keys are kept unchanged and
only missing keys are added.

ESPN start times are read from exp37_cache, then leg_selection_grid_data/periods,
then research/data_guardian/espn_scoreboards/ (fetched add-only if missing).
Nothing in exp37_cache is written.

Usage (from repo root or any cwd):
  python3 research/data_guardian/refresh_exp43_cache.py
      default date window: day after the newest snapshot start (PT) through
      yesterday PT (settled/finalized games only)
  python3 research/data_guardian/refresh_exp43_cache.py --from 2026-12-01 --to 2026-12-03
  python3 research/data_guardian/refresh_exp43_cache.py --dry-run --from 2026-12-01 --to 2026-12-03
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
LAB = os.path.join(ROOT, 'research', 'strategy_lab')
CACHE = os.path.join(LAB, 'exp43_cache')
E37 = os.path.join(LAB, 'exp37_cache')
PERIODS = os.path.join(LAB, 'leg_selection_grid_data', 'periods')
ESPN_SUP = os.path.join(HERE, 'espn_scoreboards')
BACKUP_ROOT = os.path.join(HERE, 'backups')
PT = dt.timezone(dt.timedelta(hours=-8))
ESPN_PATHS = {
    'nba': 'basketball/nba',
    'nhl': 'hockey/nhl',
}


def _load_exp43():
    path = os.path.join(LAB, 'exp43_idea59_highask.py')
    spec = importlib.util.spec_from_file_location('exp43_idea59_highask', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E43 = _load_exp43()
SERIES = E43.SERIES
get = E43.get
ev_date = E43.ev_date
B = E43.B
MAP = E43.MAP


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def today_pt() -> dt.date:
    return dt.datetime.now(PT).date()


def newest_snap_date_pt(snaps: dict) -> dt.date | None:
    if not snaps:
        return None
    return max(dt.datetime.fromtimestamp(v['S'], PT).date() for v in snaps.values())


def atomic_dump(obj, path: str) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def backup_file(path: str, backup_dir: str) -> str | None:
    if not os.path.exists(path):
        return None
    dest = os.path.join(backup_dir, os.path.basename(path))
    # copy2 preserves mtime; write via raw read to avoid mutating source
    with open(path, 'rb') as src, open(dest, 'wb') as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)
        dst.flush()
        os.fsync(dst.fileno())
    return dest


def espn_file(lg: str, d: dt.date) -> str | None:
    fn = f'espn_{lg.upper()}_{d:%Y%m%d}.json'
    for folder in (E37, PERIODS, ESPN_SUP):
        p = os.path.join(folder, fn)
        if os.path.exists(p):
            return p
    return None


def fetch_espn_board(lg: str, d: dt.date) -> str | None:
    os.makedirs(ESPN_SUP, exist_ok=True)
    dest = os.path.join(ESPN_SUP, f'espn_{lg.upper()}_{d:%Y%m%d}.json')
    if os.path.exists(dest):
        return dest
    url = f'https://site.api.espn.com/apis/site/v2/sports/{ESPN_PATHS[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200'
    try:
        j = get(url)
        time.sleep(0.3)
    except Exception as e:
        log(f'espn fetch failed {lg} {d}: {e}')
        return None
    gs = []
    for e in j.get('events', []):
        cp = e['competitions'][0]['competitors']
        hm = [c for c in cp if c['homeAway'] == 'home'][0]['team']['abbreviation']
        aw = [c for c in cp if c['homeAway'] == 'away'][0]['team']['abbreviation']
        gs.append(dict(
            id=e['id'],
            date=e['date'],
            season_type=e.get('season', {}).get('type'),
            home=hm,
            away=aw,
            neutral=bool(e['competitions'][0].get('neutralSite')),
        ))
    atomic_dump(gs, dest)
    log(f'wrote ESPN board {dest} ({len(gs)} games)')
    return dest


def espn_games(lg: str, d: dt.date) -> list:
    out = []
    for dd in (d - dt.timedelta(days=1), d, d + dt.timedelta(days=1)):
        p = espn_file(lg, dd)
        if p is None:
            p = fetch_espn_board(lg, dd)
        if p:
            out += json.load(open(p))
    return out


def start_of(lg: str, ev: str):
    d, suf = ev_date(ev)
    best = None
    for g in espn_games(lg, d):
        aw = {g['away'], MAP.get(g['away'], g['away'])}
        hm = {g['home'], MAP.get(g['home'], g['home'])}
        if any(suf == a + h for a in aw for h in hm):
            S = dt.datetime.fromisoformat(g['date'].replace('Z', '+00:00'))
            loc = (S - dt.timedelta(hours=8)).date()
            if abs((loc - d).days) <= 1 and (best is None or abs((loc - d).days) < abs((best[1] - d).days)):
                best = (S, loc)
    return best[0] if best else None


def candle_path(tickers: list[str], a: int, b: int) -> str:
    digest = hashlib.sha256(','.join(tickers).encode()).hexdigest()[:16]
    return os.path.join(CACHE, f'cb_{a}_{b}_{digest}.json')


def candles_batch(tickers: list[str], a: int, b: int, dry_run: bool) -> dict:
    path = candle_path(tickers, a, b)
    if os.path.exists(path):
        return json.load(open(path))
    if dry_run:
        return {}
    d = get(
        f'{B}/markets/candlesticks?market_tickers={",".join(tickers)}'
        f'&start_ts={a}&end_ts={b}&period_interval=60'
    )
    time.sleep(0.4)
    out = {
        m['market_ticker']: [
            {
                'ts': c['end_period_ts'],
                'bid': (c.get('yes_bid') or {}).get('close_dollars'),
                'ask': (c.get('yes_ask') or {}).get('close_dollars'),
            }
            for c in m.get('candlesticks', [])
        ]
        for m in d.get('markets', [])
    }
    if not os.path.exists(path):
        atomic_dump(out, path)
        log(f'  wrote {os.path.basename(path)} tickers={len(tickers)}')
    return out


def fetch_new_markets(series: str, min_close_ts: int, dry_run: bool) -> list[dict]:
    out = []
    cur = ''
    if dry_run:
        return out
    while True:
        url = (
            f'{B}/markets?series_ticker={series}&status=settled&limit=1000'
            f'&min_close_ts={min_close_ts}' + (f'&cursor={cur}' if cur else '')
        )
        d = get(url)
        out += [
            {k: m.get(k) for k in (
                'ticker', 'event_ticker', 'open_time', 'close_time',
                'result', 'settlement_value_dollars', 'status', 'floor_strike',
            )}
            for m in d['markets']
        ]
        cur = d.get('cursor')
        time.sleep(0.35)
        if not cur or not d['markets']:
            break
    return out


def load_snaps() -> dict:
    p = os.path.join(CACHE, 'snapshots.json')
    if os.path.exists(p):
        return json.load(open(p))
    return dict(snaps={}, unmatched_games=0, n_games_planned=0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--from', dest='date_from', type=parse_date, default=None,
                    help='first event date inclusive (YYYY-MM-DD, Kalshi event-ticker date)')
    ap.add_argument('--to', dest='date_to', type=parse_date, default=None,
                    help='last event date inclusive (YYYY-MM-DD)')
    ap.add_argument('--dry-run', action='store_true', help='plan only; no API market/candle writes, no cache updates')
    args = ap.parse_args()

    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(ESPN_SUP, exist_ok=True)
    st = load_snaps()
    snaps = st.setdefault('snaps', {})
    last = newest_snap_date_pt(snaps)
    yesterday = today_pt() - dt.timedelta(days=1)
    date_from = args.date_from or ((last + dt.timedelta(days=1)) if last else dt.date(2026, 11, 6))
    date_to = args.date_to or yesterday
    if date_from > date_to:
        log(f'nothing to do: window {date_from}..{date_to} (newest snap PT={last})')
        print(json.dumps(dict(
            status='up_to_date', date_from=str(date_from), date_to=str(date_to),
            newest_snap_pt=str(last), n_snaps=len(snaps),
            n_cb=sum(1 for n in os.listdir(CACHE) if n.startswith('cb_') and n.endswith('.json')),
        ), indent=2))
        return 0

    log(f'refresh window event dates {date_from}..{date_to} (newest existing snap PT={last}); dry_run={args.dry_run}')
    # close times lag event date; start a day early so late previous-night settles are visible
    min_close = int(dt.datetime.combine(date_from - dt.timedelta(days=1), dt.time.min, tzinfo=dt.timezone.utc).timestamp())

    backup_dir = os.path.join(
        BACKUP_ROOT,
        'exp43_cache_pre_' + dt.datetime.now(PT).strftime('%Y-%m-%dT%H%M%S') + 'PT',
    )
    backed = []
    if not args.dry_run:
        os.makedirs(backup_dir, exist_ok=True)
        for name in ['snapshots.json'] + [f'mk_{s}.json' for ss in SERIES.values() for s in ss]:
            p = os.path.join(CACHE, name)
            if os.path.exists(p):
                backup_file(p, backup_dir)
                backed.append(name)
        log(f'backed up {len(backed)} files to {backup_dir}')

    plan = {}
    added_mk = {}
    for lg, ss in SERIES.items():
        for s in ss:
            path = os.path.join(CACHE, f'mk_{s}.json')
            old_list = json.load(open(path)) if os.path.exists(path) else []
            by_ticker = {m['ticker']: m for m in old_list}
            n_old = len(by_ticker)
            incoming = fetch_new_markets(s, min_close, args.dry_run)
            n_new = 0
            for m in incoming:
                if m['ticker'] not in by_ticker:
                    by_ticker[m['ticker']] = m
                    n_new += 1
            added_mk[s] = n_new
            log(f'{s}: cached={n_old} fetched={len(incoming)} added={n_new}')
            if n_new and not args.dry_run:
                atomic_dump(list(by_ticker.values()), path)
            for m in by_ticker.values():
                try:
                    d, _ = ev_date(m['event_ticker'])
                except Exception:
                    continue
                if not (date_from <= d <= date_to) or m.get('status') != 'finalized':
                    continue
                if m['ticker'] in snaps:
                    continue
                plan.setdefault((lg, m['event_ticker'].split('-')[1]), []).append((s, m))

    unmatched = 0
    new_snaps = 0
    new_cb = 0
    games_ok = 0
    for (lg, seg), lst in sorted(plan.items()):
        ev = lst[0][1]['event_ticker']
        S = start_of(lg, ev)
        if S is None:
            unmatched += 1
            log(f'unmatched {lg} {seg}')
            continue
        T = int((S - dt.timedelta(hours=2)).timestamp())
        a = T - 3 * 3600
        tick = sorted(
            m['ticker'] for _, m in lst
            if m.get('open_time') and dt.datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp() < T
            and m['ticker'] not in snaps
        )
        if not tick:
            continue
        games_ok += 1
        log(f'game {lg}:{seg} S={S.isoformat()} tickers={len(tick)}')
        for i in range(0, len(tick), 100):
            batch = tick[i:i + 100]
            path = candle_path(batch, a, T)
            existed = os.path.exists(path)
            cb = candles_batch(batch, a, T, args.dry_run)
            if not existed and not args.dry_run and os.path.exists(path):
                new_cb += 1
            for t, cs in cb.items():
                if t in snaps:
                    continue
                cs = [c for c in cs if c['ts'] <= T]
                if cs:
                    snaps[t] = dict(T=T, S=int(S.timestamp()), c=max(cs, key=lambda c: c['ts']))
                    new_snaps += 1

    if not args.dry_run and (new_snaps or unmatched):
        # preserve historical unmatched/planned; add this window's unmatched
        st['snaps'] = snaps
        st['unmatched_games'] = int(st.get('unmatched_games') or 0) + unmatched
        st['n_games_planned'] = int(st.get('n_games_planned') or 0) + games_ok + unmatched
        atomic_dump(dict(snaps=st['snaps'], unmatched_games=st['unmatched_games'], n_games_planned=st['n_games_planned']),
                    os.path.join(CACHE, 'snapshots.json'))

    newest = newest_snap_date_pt(snaps)
    n_cb = sum(1 for n in os.listdir(CACHE) if n.startswith('cb_') and n.endswith('.json'))
    n_all = len([n for n in os.listdir(CACHE) if not n.startswith('.')])
    summary = dict(
        status='dry_run' if args.dry_run else 'ok',
        date_from=str(date_from),
        date_to=str(date_to),
        newest_snap_pt=str(newest) if newest else None,
        games_in_plan=len(plan),
        games_matched=games_ok,
        unmatched_games_this_window=unmatched,
        mk_tickers_added=added_mk,
        new_snaps=new_snaps,
        new_cb_files=new_cb,
        n_snaps=len(snaps),
        n_cb_files=n_cb,
        n_cache_files=n_all,
        backup_dir=backup_dir if not args.dry_run else None,
        backed_up=backed if not args.dry_run else [],
    )
    log('done ' + json.dumps(summary))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
