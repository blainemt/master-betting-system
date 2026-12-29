"""Idempotent offline rebuild. Uses only recent recorder captures, never paid APIs."""
import argparse
import json
from datetime import datetime, timedelta, timezone


from list_guard import safe_write

def captured_markets(tickers=None):
    import top_lists
    c = top_lists.snap_db()
    if c is None:
        return {}
    try:
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        wanted = set(tickers) if tickers is not None else None
        out = {}
        for ticker, raw in c.execute('SELECT ticker,raw_json FROM kalshi_ladder_snapshot WHERE fetched_at>=? ORDER BY fetched_at DESC', (cutoff,)):
            if (wanted is None or ticker in wanted) and ticker not in out:
                out[ticker] = json.loads(raw)
        return out
    finally:
        c.close()


def retain_frozen(data, readiness):
    if data.get('kind') != 'alt50' or data['rows']:
        return False
    dropped = data.get('verification', {}).get('dropped', {})
    # Global freshness says nothing about coverage of this board's tickers.
    # Missing captures are unavailable evidence, not proof contracts disappeared.
    unavailable = bool(dropped) and set(dropped) <= {'missing ticker', 'verification unavailable'}
    age = readiness.get('ladder_age_seconds')
    return bool(readiness.get('backoff_active')) or unavailable or age is None or age > 300



def repair_alt_markdown(c, date):
    """Render retained non-empty evidence, explicitly marked as historical."""
    import alt50, daily_top50 as d
    d.ensure(c)
    folder = d.ROOT / 'data/lists'
    folder.mkdir(parents=True, exist_ok=True)
    for sport in ('all', *alt50.SPORTS):
        snaps = d.snapshots(c, date, alt50.tag(sport))
        if not snaps:
            continue
        snap = next((s for s in snaps if s['n']), snaps[0])
        path = folder / f'alt50_{sport}_{date}.md'
        # Empty frozen snapshots deduplicate, so their metadata can be days old.
        # Keep the latest empty render, which explains the current rebuild.
        if not snap['n'] and path.exists() and path.stat().st_size:
            existing = path.read_text(errors='replace')
            if any(line.startswith('Empty: ') for line in existing.splitlines()):
                continue
        params = snap['params']
        rules = dict(params.get('rules') or {})
        if snap['n']:
            rules['readiness'] = 'Historical frozen board retained; prices and eligibility are not reverified.'
        data = dict(date=date, sport=sport, rows=snap['rows'], rules=rules,
                    as_of=params.get('as_of') or snap['created_at'],
                    verification=params.get('verification') or rules.get('verification') or {})
        safe_write(folder / f'alt50_{sport}_{date}.md', alt50.to_md(data, snap['version']))

def rebuild(date):
    from scripts.freeze_status import report
    readiness = report(date)
    if readiness.get('backoff_active'):
        import app
        with app.db() as c:
            repair_alt_markdown(c, date)
        return [dict(date=date, skipped='Rebuild skipped: ' + readiness['reason'])]
    import app, alt50, daily_top50 as d, top_lists as t, unders_list
    # Fix the capture window before candidate/model work, shared by every sport.
    markets = captured_markets()
    def price_fetch(tickers):
        if readiness.get('backoff_active'):
            raise RuntimeError(readiness['reason'])
        return {ticker: markets[ticker] for ticker in tickers if ticker in markets}
    results = []
    def save(c, data, filename, render):
        # A repeated offline rebuild with no new capture cannot revalidate or
        # invalidate an already frozen board. Retention never invents rows.
        if retain_frozen(data, readiness):
            last = c.execute('SELECT id,n FROM list_snapshots WHERE tag=? AND list_date=? AND n>0 ORDER BY version DESC LIMIT 1', (data['tag'], date)).fetchone()
            if last and last[1] > 0:
                results.append(dict(tag=data['tag'], date=date, rows=last[1], snapshot_id=last[0], created=False, skipped='Capture unavailable for board; retained historical frozen board (not reverified)'))
                return
        data['rules']['readiness'] = readiness['reason']
        sid, version, created = d.freeze(c, data)
        c.commit()
        folder = d.ROOT / 'data/lists'
        folder.mkdir(parents=True, exist_ok=True)
        safe_write(folder / filename, render(data, version))
        results.append(dict(tag=data.get('tag', d.TAG), date=date, rows=len(data['rows']), snapshot_id=sid, created=created))
    with app.db() as c:
        # One all-sport pass avoids repeating expensive model/role checks per sport.
        pool = alt50.candidates(c, date, datetime.now(timezone.utc), 'all')
        all_data = alt50.build(c, date, sport='all', fetch=price_fetch, pool=pool)
        for sport in ('all', *alt50.SPORTS):
            if sport == 'all':
                data = all_data
            else:
                # Build each sport from the same checked pool, including rows below
                # the combined top 50 via a candidate cache installed below.
                data = alt50.build(c, date, sport=sport, fetch=price_fetch, pool=[r for r in pool if r['league'] == sport])
            data['rules']['price_check'] = 'Recorder capture within five minutes of rebuild start; offline rebuild, no live revalidation.'
            save(c, data, f'alt50_{sport}_{date}.md', alt50.to_md)
        save(c, d.build(c, date), f'top50_{date}.md', d.to_md)
        for sport in t.SPORTS:
            for kind in t.LISTS:
                save(c, t.build(c, date, sport, kind), f'{kind}_{sport}_{date}.md', t.to_md)
        repair_alt_markdown(c, date)
        data = unders_list.rebuild(c, date)
        results.append(dict(tag=unders_list.TAG, date=date, rows=len(data['rows']), snapshot_id=data['snapshot_id'], created=data['created']))
    return results


def rebuild_placeable(date):
    """Independent cached-only board; does not refresh any other list or venue."""
    import app, top_lists as t, daily_top50 as d
    from engine.placeable import build
    snapshots = t.snap_db()
    try:
        with app.db() as c:
            data = build(c, snapshots, date)
            # Persist the full diagnostics even when admitted rows do not change.
            from pathlib import Path
            report = Path(__file__).resolve().parents[1] / 'research' / 'cal89' / f'placeable_{date}.json'
            report.parent.mkdir(parents=True, exist_ok=True)
            temporary = report.with_suffix('.json.tmp')
            temporary.write_text(json.dumps(data, indent=2, default=str) + '\n')
            temporary.replace(report)
            sid, version, created = d.freeze(c, data)
            c.commit()
            return dict(data, snapshot_id=sid, version=version, created=created, diagnostics_path=str(report))
    finally:
        if snapshots is not None:
            snapshots.close()


def main():
    import daily_top50 as d
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', action='append')
    ap.add_argument('--unders-only', action='store_true', help='Independent cached-only pregame Less rebuild; run periodically before tip')
    ap.add_argument('--placeable-only', action='store_true', help='Cached ladder/model admission board only; no network')
    args = ap.parse_args()
    today = datetime.now(d.PT).date()
    dates = args.date or [(today + timedelta(days=n)).isoformat() for n in (0, 1) if any((d.ROOT / 'data/predictions' / f'{lg}_{today + timedelta(days=n)}.json').exists() for lg in ('nba', 'nhl', 'nfl'))]
    for date in dates:
        if args.unders_only:
            import app, unders_list
            with app.db() as c:
                data = unders_list.rebuild(c, date)
            print(json.dumps(dict(date=date, rows=len(data['rows']), readiness=data['readiness'])))
        else:
            print(json.dumps(rebuild_placeable(date) if args.placeable_only else rebuild(date), default=str))


if __name__ == '__main__':
    main()
