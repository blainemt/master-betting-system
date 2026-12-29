"""Append-only, free ESPN game lines/finals capture; no recorder imports or trading.

Existing game_lines schema is retained. `source` has a receipt suffix because its
legacy UNIQUE key has no timestamp. Replay the same receipt to insert zero rows.
Historical receipts are never represented as contemporaneous pregame evidence.
"""
import argparse
from datetime import date, datetime, timedelta, timezone
import fcntl
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from zoneinfo import ZoneInfo

import requests
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.lean.cache import LRU, load_cached_json

ROOT = Path(__file__).resolve().parents[1]
SPORTS = {'NBA': 'basketball/nba', 'NHL': 'hockey/nhl', 'NFL': 'football/nfl',
           'CBB': 'basketball/mens-college-basketball'}
BASE = 'https://site.api.espn.com/apis/site/v2/sports/'


def scoreboard_url(sport, day):
    """CBB slates are large; groups=50 is the D-I board and limit must exceed 100."""
    url = BASE + SPORTS[sport] + '/scoreboard?dates=' + day.strftime('%Y%m%d')
    if sport == 'CBB':
        return url + '&groups=50&limit=1000'
    return url + '&limit=100'


def regulation_periods(sport):
    return 3 if sport == 'NHL' else 2 if sport == 'CBB' else 4
LOCAL = ZoneInfo('America/Los_Angeles')
EASTERN = ZoneInfo('America/New_York')
PREFIX = 'espn_game_capture:'


def utc(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('timezone required')
    return result.astimezone(timezone.utc)


def number(value):
    try:
        result = float(str(value).strip().lstrip('ouOU').replace('−', '-'))
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def price(value):
    if str(value).upper() in ('EVEN', 'EV'):
        return 100.0
    result = number(value)
    return result if result is not None and abs(result) >= 100 else None


def parse_odds(odds):
    """Full-game home handicap, matching-side prices; never invent missing juice."""
    rows = []
    for o in odds or []:
        book = o.get('provider', {}).get('name') or 'ESPN unspecified'
        for phase in ('close', 'open'):
            for market, key, sides in [('moneyline', 'moneyline', ('home', 'away')),
                                       ('spread', 'pointSpread', ('home', 'away')),
                                       ('total', 'total', ('over', 'under'))]:
                node = o.get(key, {}) or {}
                def quote(side):
                    side_node = node.get(side, {}) or {}
                    if phase == 'close':
                        return side_node.get('current') or side_node.get('close') or {}
                    return side_node.get('open') or {}
                a, b = [quote(side) for side in sides]
                pa, pb = price(a.get('odds')), price(b.get('odds'))
                line, other = number(a.get('line')), number(b.get('line'))
                if phase == 'close':
                    ha, aa = o.get('homeTeamOdds', {}) or {}, o.get('awayTeamOdds', {}) or {}
                    if market == 'moneyline':
                        pa = pa if pa is not None else price(ha.get('moneyLine'))
                        pb = pb if pb is not None else price(aa.get('moneyLine'))
                    elif market == 'spread':
                        if line is None and other is not None:
                            line = -other
                        if line is None and o.get('spread') is not None:
                            # Legacy spread is not consistently signed; favorite is authoritative.
                            favorite = ha.get('favorite')
                            if favorite is not None:
                                legacy_line = number(o['spread'])
                                if legacy_line is not None:
                                    line = (-1 if favorite else 1) * abs(legacy_line)
                        pa = pa if pa is not None else price(ha.get('spreadOdds'))
                        pb = pb if pb is not None else price(aa.get('spreadOdds'))
                    else:
                        line = line if line is not None else number(o.get('overUnder'))
                        pa = pa if pa is not None else price(o.get('overOdds'))
                        pb = pb if pb is not None else price(o.get('underOdds'))
                if market != 'moneyline':
                    if line is None:
                        continue
                    if other is not None and abs(other - (-line if market == 'spread' else line)) > 1e-8:
                        continue  # Don't pair opposite sides at different thresholds.
                elif pa is None and pb is None:
                    continue
                rows.append(dict(book=book, market=market, phase=phase, line=line,
                                 home_price=pa if market != 'total' else None,
                                 away_price=pb if market != 'total' else None,
                                 over_price=pa if market == 'total' else None,
                                 under_price=pb if market == 'total' else None,
                                 price_assumed=int(pa is None or pb is None)))
    return rows


def parse_event(sport, event, season=None):
    comp = event['competitions'][0]
    sides = {t['homeAway']: t for t in comp['competitors']}
    start = event.get('date') or comp['date']
    status = comp.get('status', event.get('status', {})).get('type', {})
    # Canceled/postponed states do not constitute a final score.
    final = bool(status.get('completed')) and status.get('state') == 'post' and status.get('name', '').startswith('STATUS_FINAL')
    def team(side):
        t = sides[side]['team']
        if sport in ('NFL', 'NHL'):
            abbr = t['abbreviation']
            return {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}.get(abbr, abbr) if sport == 'NHL' else abbr
        return t['displayName'].replace('LA Clippers', 'Los Angeles Clippers')
    day = utc(start).astimezone(EASTERN).date().isoformat()
    home, away = team('home'), team('away')
    slug = lambda s: re.sub('[^a-z0-9]', '', s.lower())
    year = season or event.get('season', {}).get('year') or (utc(start).year + int(sport != 'NFL' and utc(start).month >= 8))
    # CBB season numbers in this repo are ESPN ending years (2027 = 2026-27).
    season_number = int(year) if sport == 'CBB' else int(year) - int(sport != 'NFL')
    result = dict(sport=sport, season=season_number, game_date=day,
                  event_key=f'{sport.lower()}:{day}:{slug(away)}@{slug(home)}',
                  home=home, away=away, source_event_id=str(event['id']), completed=int(final),
                  start_utc=start, state=status.get('state'), status=status.get('name'), odds=comp.get('odds', []))
    if final:
        scores = [number(sides[s].get('score')) for s in ('home', 'away')]
        if None not in scores and all(s >= 0 for s in scores):
            periods = {s: [number(p.get('value', p.get('displayValue'))) for p in sides[s].get('linescores', [])] for s in ('home', 'away')}
            def first_half(side):
                values = periods[side]
                if sport == 'NHL' or not values or values[0] is None:
                    return None
                if sport == 'CBB':
                    return values[0]
                if len(values) >= 4 and None not in values[:2]:
                    return sum(values[:2])
                return None
            h1 = [first_half(s) for s in ('home', 'away')]
            period = int(comp.get('status', event.get('status', {})).get('period', 0) or 0)
            result['result'] = (sport, result['event_key'], *scores, *h1, json.dumps(periods),
                                int(period > regulation_periods(sport)))
    return result


def insert(c, table, row):
    keys = ','.join(row)
    return c.execute(f'INSERT OR IGNORE INTO {table} ({keys}) VALUES ({",".join("?" for _ in row)})', tuple(row.values())).rowcount


def ingest(c, event, odds, receipt):
    """A receipt is immutable URL/body hash/actual retrieval timestamp metadata."""
    before = c.total_changes
    e = event.copy()
    existing = c.execute('SELECT event_key FROM game_events WHERE sport=? AND source_event_id=?', (e['sport'], e['source_event_id'])).fetchall()
    if len(existing) > 1:
        raise ValueError('ambiguous existing native event identity')
    if existing:
        e['event_key'] = existing[0][0]
    insert(c, 'game_events', {k: e[k] for k in ('event_key', 'sport', 'season', 'game_date', 'home', 'away', 'source_event_id', 'completed')})
    if e.get('result'):
        result = list(e['result']); result[1] = e['event_key']
        c.execute('INSERT OR IGNORE INTO game_results VALUES (?,?,?,?,?,?,?,?)', result)
    stamp = receipt['fetched_at']
    if receipt.get('receipt_path'):
        insert(c, 'raw_manifest', dict(path=receipt['receipt_path'], url=receipt['url'], fetched_at=stamp, sha256=receipt['sha256'], status=200))
    insert(c, 'provenance', dict(source='espn_game_capture', url=receipt['url'], robots_status='public ESPN JSON endpoint', terms_note='Free public GET; no sportsbook links followed; raw receipts retained', rows=0, fetched_at=stamp, sha256=receipt['sha256'], price_note='American odds; absent prices NULL; retrospective open/close not as-of evidence'))
    pregame = e['state'] == 'pre' and e['status'] == 'STATUS_SCHEDULED' and utc(stamp) < utc(e['start_utc'])
    # In-play lines are deliberately discarded, while final retrospective fields remain labeled.
    if pregame or e['completed']:
        for q in parse_odds(odds):
            phase = q['phase']
            status = 'observed_pregame' if pregame and phase == 'close' else 'retrospective_' + phase + '_timing_unverified'
            source = PREFIX + ('pregame:' if status == 'observed_pregame' else 'archive:') + hashlib.sha256((receipt['url'] + (stamp if pregame else '') + receipt['sha256']).encode()).hexdigest()[:24]
            row = {k: e[k] for k in ('sport', 'season', 'game_date', 'event_key', 'home', 'away')}
            row.update(book_or_source=q['book'], market=q['market'], line=q['line'],
                       **{k: q[k] for k in ('home_price', 'away_price', 'over_price', 'under_price', 'price_assumed')},
                       is_open=int(phase == 'open'), is_close=0, source=source,
                       source_url=receipt['url'], fetched_at=stamp, sha256=receipt['sha256'], closing_status=status,
                       notes=json.dumps(dict(start_utc=e['start_utc'], espn_field=phase,
                                             source_updated_at=None, receipt_path=receipt.get('path'),
                                             timing='actual retrieval time; ESPN close field is not proof of closing time')))
            insert(c, 'game_lines', row)
    # Only after final, append one last-observed pregame row per book/market.
    # Preserve original retrieval time; do not rewrite prior rows or call archives pregame.
    if e.get('result'):
        c.row_factory = sqlite3.Row
        rows = c.execute("SELECT * FROM game_lines WHERE event_key=? AND source LIKE ? AND closing_status='observed_pregame' ORDER BY julianday(fetched_at) DESC,source DESC", (e['event_key'], PREFIX+'pregame:%'))
        seen = set()
        for old in rows:
            pair = (old['book_or_source'], old['market'])
            if pair in seen:
                continue
            seen.add(pair)
            row = dict(old)
            lag = (utc(e['start_utc']) - utc(row['fetched_at'])).total_seconds()
            if not 0 < lag <= 900:
                continue  # Close-ish means within 15 minutes, not hours stale.
            row.update(is_close=1, source=PREFIX+'last_pregame', closing_status='last_observed_pregame_within_15m')
            insert(c, 'game_lines', row)
        c.row_factory = None
    return c.total_changes - before


class Fetcher:
    def __init__(self, cache):
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers['User-Agent'] = 'master-betting-game-lines/1.0'
        self.receipts = []
        # Keep only bounded receipt/path metadata; raw bodies already live on disk.
        self.recent = LRU(max_entries=4096)

    def get(self, url, ttl=55):
        if not url.startswith(BASE):
            raise ValueError('only public ESPN site endpoints allowed')
        cached = self.recent.get(url)
        if cached and time.monotonic() - cached[0] < ttl:
            try:
                return load_cached_json(cached[1]), cached[2]
            except (OSError, ValueError):
                pass  # Missing/corrupt local cache: use the normal receipted GET.
        response = self.session.get(url, timeout=25)
        response.raise_for_status()
        body = response.content
        data = json.loads(body)
        stamp = datetime.now(timezone.utc).isoformat()
        digest = hashlib.sha256(body).hexdigest()
        body_path = self.cache / (digest + '.json')
        if not body_path.exists():
            body_path.write_bytes(body)
        receipt = dict(url=url, fetched_at=stamp, sha256=digest, path=str(body_path), status=200)
        path = self.cache / (hashlib.sha256((url+stamp).encode()).hexdigest()+'.receipt.json')
        receipt['receipt_path'] = str(path)
        path.write_text(json.dumps(receipt, indent=2)+'\n')
        self.receipts.append(str(path))
        self.recent[url] = (time.monotonic(), body_path, receipt)
        return data, receipt


def capture(c, fetch, start, end, sports):
    report = dict(start=str(start), end=str(end), events=0, errors=[], rows_added=0, receipts=fetch.receipts)
    day = start
    while day <= end:
        for sport in sports:
            url = scoreboard_url(sport, day)
            try:
                data, receipt = fetch.get(url)
            except Exception as ex:
                report['errors'].append(dict(url=url, error=str(ex))); continue
            for raw in data.get('events', []):
                try:
                    e = parse_event(sport, raw, data.get('season', {}).get('year'))
                    with c:
                        report['rows_added'] += ingest(c, e, e['odds'], receipt)
                    report['events'] += 1
                    url2 = BASE + SPORTS[sport] + '/summary?event=' + e['source_event_id']
                    summary, sr = fetch.get(url2, ttl=21600 if e['completed'] else 55)
                    # Summary may be fresher than scoreboard; use its status for admission.
                    header = summary.get('header', {})
                    if header.get('competitions'):
                        e = parse_event(sport, header, header.get('season', {}).get('year'))
                    with c:
                        report['rows_added'] += ingest(c, e, summary.get('pickcenter', []), sr)
                except Exception as ex:
                    report['errors'].append(dict(event=raw.get('id'), sport=sport, error=str(ex)))
        day += timedelta(days=1)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', type=Path, default=ROOT/'data/game_lines.db')
    p.add_argument('--cache-dir', type=Path, default=ROOT/'data/raw/game_lines_capture')
    p.add_argument('--start', type=date.fromisoformat)
    p.add_argument('--end', type=date.fromisoformat)
    p.add_argument('--sports', nargs='+', choices=SPORTS, default=list(SPORTS))
    p.add_argument('--loop', action='store_true')
    p.add_argument('--interval', type=int, default=60)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if args.interval < 30:
        p.error('--interval must be at least 30 seconds')
    if not args.db.exists():
        p.error('existing game_lines.db required; schema is never created or migrated')
    if args.start and args.end and args.start > args.end:
        p.error('--start must precede --end')
    with open(str(args.db)+'.capture.lock', 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.error('another game-lines capture is running')
        c = sqlite3.connect(args.db, timeout=30)
        fetch = Fetcher(args.cache_dir)
        try:
            while True:
                fetch.receipts = []
                today = datetime.now(LOCAL).date()
                start, end = args.start or today-timedelta(days=2), args.end or today+timedelta(days=1)
                report = capture(c, fetch, start, end, args.sports)
                print(json.dumps(report), flush=True)
                if args.report:
                    args.report.write_text(json.dumps(report, indent=2)+'\n')
                if not args.loop:
                    return int(bool(report['errors']))
                time.sleep(args.interval)
        finally:
            c.close()


if __name__ == '__main__':
    raise SystemExit(main())
