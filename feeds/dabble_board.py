"""Public Dabble reference board; US app availability and payouts are unverified.

Source: Dabble's public, no-login JSON that its app reads
  GET https://api.dabble.com/competitions/active
  GET https://api.dabble.com/frontend-api/competitions/{id}/sport-fixtures
Low-rate only: 1 + one call per league per snapshot; snapshots are cached
(CACHE_S) so pick builders never hammer it. No auth, no keys.

board rows: league, fixture_id, game, start_utc, player, stat (our key, e.g.
'assists', 'shots_on_goal'), raw_type, line, per-side native selection/price IDs.
check(row, board) -> ('on'|'off'|'line_diff'|'side_off'|'unknown', detail).
An 'on' result means a unique public reference matched, not a verified US offer.
"""
import json, math, re, sqlite3, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / 'data/dabble_board'
DB = ROOT / 'data/dabble_board.db'
CACHE_S = 600
# CoS-083 (Dec 25 2026): Cloudflare returns HTTP 403 for the bare 'Mozilla' browser-stub UA
# (and for urllib's default 'Python-urllib/x.y'); a curl-style UA gets HTTP 200.
# scripts/dabble_1q_capture.py and feeds/football_boards.py send this same UA.
UA = {'User-Agent': 'curl/8.5.0', 'Accept': 'application/json'}
API = 'https://api.dabble.com'
CODES = {'nba': ('NBA',), 'nhl': ('NHL', 'US NHL'), 'nfl': ('NFL',), 'cfb': ('CFB',), 'mlb': ('MLB',)}
# Dabble resultingType -> our stat key (same mapping as feeds/parsers.py, full-game only)
TYPES = {'points': 'points', 'rebounds': 'rebounds', 'assists': 'assists', 'three-made': 'threes',
         'steals': 'steals', 'blocks': 'blocks', 'turnovers': 'turnovers',
         'assists_points': 'points_assists', 'points_rebounds': 'points_rebounds',
         'assists_rebounds': 'rebounds_assists', 'assists_points_rebounds': 'points_rebounds_assists',
         'blocks_steals': 'blocks_steals', 'double-double': 'double_double', 'triple-double': 'triple_double', 'sacks': 'sacks', 'rushing-touchdowns': 'rush_tds', 'receiving-touchdowns': 'rec_tds', 'anytime-touchdown': 'anytime_td', 'blocked-shots': 'blocks', 'goals': 'goals', 'shots': 'shots_on_goal', 'saves': 'saves',
         'passing-yards': 'pass_yds', 'passing_yards': 'pass_yds', 'rushing-yards': 'rush_yds',
         'rushing_yards': 'rush_yds', 'receiving-yards': 'reception_yds', 'receiving_yards': 'reception_yds',
         'receptions': 'receptions', 'rushing-yards_receiving-yards': 'rush_rec_yds',
         'passing-yards_rushing-yards': 'pass_rush_yds', 'passing-touchdowns': 'pass_tds'}


def _get(url, timeout=30):
    # Never allow an unbounded request, including callers passing timeout=None.
    if timeout is None:
        timeout = 30
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Dabble request timeout must be a positive finite number')
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)


def norm(name):
    try:
        from models.harness import norm_name
        return norm_name(name)
    except Exception:
        s = re.sub(r"[.'’]", '', name.lower()); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
        return ' '.join(s.split())


def parse_fixtures(league, data):
    out = []
    for e in data.get('data', []):
        if str(e.get('status', 'open')).lower() not in ('open', 'scheduled', 'not_started', 'prematch') and e.get('actualStart'):
            continue
        prices = {p['selectionId']: p for p in e.get('prices', [])}
        sels_by_m = {}
        for s in e.get('selections', []):
            p = prices.get(s['id'])
            if p: sels_by_m.setdefault(p['marketId'], []).append((s, p))
        for m in e.get('markets', []):
            raw = m.get('resultingType', '')
            if raw not in TYPES or str(m.get('status', 'open')).lower() != 'open' or not m.get('isDisplayed', True):
                continue
            if m.get('isDfsAllowed') is False: continue
            suffix = r'\s*\+\s*'.join(re.escape(x) for x in raw.split('_'))
            by_line = {}
            for s, p in sels_by_m.get(m['id'], []):
                if s.get('isScratched') or not s.get('isDisplayed', True): continue
                sm = re.match(r'(.+)\s+([\d.]+)\s+(over|under)$', s.get('name', ''), re.I)
                if not sm: continue
                player = re.sub(r'\s+' + suffix + r'$', '', sm[1], flags=re.I).strip()
                if '&' in player or re.search(r'\btotal\b', player, re.I): continue
                row = by_line.setdefault((norm(player), float(sm[2])), dict(
                    league=league, fixture_id=e['id'], game=e.get('name', ''), start_utc=e.get('advertisedStart'),
                    player=player, key=norm(player), stat=TYPES[raw], raw_type=raw, line=float(sm[2]),
                    over=False, under=False, over_price=None, under_price=None, market_id=m['id'],
                    over_selection_id=None, under_selection_id=None, over_price_id=None, under_price_id=None))
                side = sm[3].lower(); row[side] = True; row[side + '_price'] = p.get('price')
                row[side + '_selection_id'] = s['id']
                row[side + '_price_id'] = p.get('id')
            for row in by_line.values():
                if row['over'] or row['under']: out.append(row)
    return out


def fetch(leagues=('nba', 'nhl', 'nfl', 'cfb')):
    comps = _get(API + '/competitions/active')['data']['activeCompetitions']
    rows, errors = [], {}
    for lg in leagues:
        ids = [c['id'] for c in comps if str(c.get('code', '')).upper() in CODES[lg] and str(c.get('name', '')).upper() in CODES[lg] + (lg.upper(),)]
        if not ids: errors[lg] = 'no active competition'; continue
        for cid in ids:
            try: rows += parse_fixtures(lg, _get(f'{API}/frontend-api/competitions/{cid}/sport-fixtures'))
            except Exception as ex: errors[lg] = f'{type(ex).__name__}: {ex}'
            time.sleep(1)
    return dict(fetched_at=datetime.now(timezone.utc).isoformat(), source='api.dabble.com public (no login)',
                leagues=list(leagues), errors=errors, rows=rows)


def save(board):
    DIR.mkdir(parents=True, exist_ok=True)
    ts = board['fetched_at'][:19].replace(':', '')
    (DIR / f'board_{ts}.json').write_text(json.dumps(board) + '\n')
    (DIR / 'latest.json').write_text(json.dumps(board) + '\n')
    with sqlite3.connect(DB) as c:
        c.execute('CREATE TABLE IF NOT EXISTS board(fetched_at TEXT, league TEXT, fixture_id TEXT, game TEXT, start_utc TEXT, player TEXT, '
                  'player_key TEXT, stat TEXT, raw_type TEXT, line REAL, over INTEGER, under INTEGER, over_price REAL, under_price REAL)')
        c.execute('CREATE INDEX IF NOT EXISTS board_ix ON board(fetched_at, player_key, stat)')
        c.executemany('INSERT INTO board VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                      [(board['fetched_at'], r['league'], r['fixture_id'], r['game'], r['start_utc'], r['player'], r['key'], r['stat'],
                        r['raw_type'], r['line'], int(r['over']), int(r['under']), r['over_price'], r['under_price']) for r in board['rows']])
    return DIR / 'latest.json'


def latest(max_age_s=CACHE_S, refresh=True):
    """Cached board if fresh, else a new snapshot. Returns None if Dabble is unreachable."""
    p = DIR / 'latest.json'
    if p.exists():
        b = json.loads(p.read_text())
        if time.time() - datetime.fromisoformat(b['fetched_at']).timestamp() < max_age_s: return b
    if not refresh: return None
    try:
        b = fetch(); save(b); return b
    except Exception:
        return None


def index(board):
    ix = {}
    for r in board['rows']: ix.setdefault((r['league'], r['key'], r['stat']), []).append(r)
    return ix


def _instant(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return result.astimezone(timezone.utc) if result.tzinfo is not None else None
    except (AttributeError, TypeError, ValueError):
        return None


def _reference_rows(row, ix):
    """Bind public event/contract requests; never certify a US app offer."""
    stat = str(row.get('stat') or row.get('market', '')).removeprefix('PROP:').removeprefix('player_')
    have = ix.get((row.get('league'), norm(row.get('player') or ''), stat), [])
    native = {str(row[k]) for k in ('dabble_fixture_id', 'fixture_id', 'native_dabble_event_id')
              if row.get(k) not in (None, '')}
    if len(native) > 1:
        return [], ('unknown', 'contradictory native Dabble fixture IDs')
    start_supplied = row.get('start_utc') not in (None, '')
    start = _instant(row.get('start_utc'))
    if start_supplied and start is None:
        return [], ('unknown', 'event start needs a valid timezone-aware timestamp')
    if not native and not start_supplied:
        return [], ('unknown', 'missing native Dabble fixture ID or exact aware event start')
    if not have:
        return [], ('off', f"no {stat} market for {row.get('player')} in public reference")
    if native:
        have = [h for h in have if str(h.get('fixture_id')) in native]
    if start_supplied:
        have = [h for h in have if _instant(h.get('start_utc')) == start]
    if not have:
        return [], ('off', 'no public reference for the supplied event identity')
    fixtures = {(h.get('fixture_id'), _instant(h.get('start_utc'))) for h in have}
    if len(fixtures) != 1:
        return [], ('unknown', 'ambiguous public reference fixtures; explicit native fixture required')
    return _contract_reference_rows(row, have)


def _contract_reference_rows(row, have):
    """Honor explicit periods and Dabble IDs without inferring local ID namespaces.

    TYPES is a full-game public-feed whitelist. An absent query period keeps
    legacy reference matching; it supplies no verified contract-period evidence.
    """
    period = row.get('period')
    if period not in (None, '', 'full_game'):
        return [], ('unknown', 'public reference supports full_game only; requested period is unverified')
    if any(h.get('period') not in (None, '', 'full_game') for h in have):
        return [], ('unknown', 'contradictory public reference period')
    if period == 'full_game' and any(
            h.get('period') != 'full_game' and TYPES.get(h.get('raw_type')) != h.get('stat')
            for h in have):
        return [], ('unknown', 'missing supported full-game public reference type')

    side = row.get('selection')
    for kind, field in (('market', 'market_id'),
                        ('selection', f'{side}_selection_id'),
                        ('price', f'{side}_price_id')):
        requested = {str(row[k]) for k in (f'dabble_{kind}_id', f'native_dabble_{kind}_id')
                     if row.get(k) not in (None, '')}
        if len(requested) > 1:
            return [], ('unknown', f'contradictory native Dabble {kind} IDs')
        if not requested:
            continue
        if kind != 'market' and side not in ('over', 'under'):
            return [], ('unknown', 'selected side required for native Dabble side IDs')
        if any(h.get(field) in (None, '') for h in have):
            return [], ('unknown', f'missing native Dabble {kind} ID in public reference')
        have = [h for h in have if str(h[field]) in requested]
        if not have:
            return [], ('off', f'no public reference for the supplied native Dabble {kind} ID')
    return have, None


def _ambiguous_contract(rows):
    """Conflicting duplicate records and multiple native markets stay unknown."""
    fields = ('market_id', 'over', 'under', 'over_price', 'under_price',
              'over_selection_id', 'under_selection_id', 'over_price_id', 'under_price_id')
    return len({tuple(r.get(k) for k in fields) for r in rows}) > 1


def check(row, board, ix=None):
    """Check an exact-event public reference; this verifies no US app offer.

    row needs league/player/stat, line/selection, and a native Dabble fixture ID
    or an exact timezone-aware start. A supplied ESPN event_id is separate.
    Explicit periods must be full_game. Optional dabble_{market,selection,price}_id
    (or native_dabble_*_id) bind the requested public native contract and side.
    Generic market_id/selection_id are not interpreted as Dabble-native IDs.
    """
    if not board: return 'unknown', 'Dabble board unavailable'
    ix = ix or index(board)
    lg = row['league']
    if lg not in board.get('leagues', []) or lg in board.get('errors', {}): return 'unknown', f'{lg} not fetched'
    have, issue = _reference_rows(row, ix)
    if issue: return issue
    side = row['selection']; line = float(row['line'])
    same = [h for h in have if abs(h['line'] - line) < 1e-9]
    if not same: return 'line_diff', 'Dabble line ' + '/'.join(f"{h['line']:g}" for h in have)
    if _ambiguous_contract(same): return 'unknown', 'ambiguous public reference contracts at the exact strike'
    if not same[0][side]: return 'side_off', f"{'Less' if side == 'under' else 'More'} not offered at {line:g}"
    return 'on', f"public reference: {line:g} {'Less' if side == 'under' else 'More'} @ {same[0][side + '_price']}; US app unverified"


def annotate_line_shift(row, board, ix=None):
    """Report probabilities at a unique offered strike; no availability/ranking change.

    Multiple different offered strikes require an explicit choice; never silently
    select the most favorable probability. Match event identity when available.
    """
    from engine.line_shift import annotate
    if not board:
        return annotate(row)
    ix = ix or index(board)
    have, issue = _reference_rows(row, ix)
    if issue:
        return dict(row)
    strikes = sorted({h['line'] for h in have if h.get(row.get('selection'))})
    if row.get('line') in strikes:
        return dict(row)  # the modeled strike is already offered
    if len(strikes) == 1:
        if _ambiguous_contract([h for h in have if h['line'] == strikes[0]]):
            return dict(row)
        return annotate(row, strikes[0])
    r = dict(row)
    if len(strikes) > 1:
        r['dabble_line_note'] = 'Multiple Dabble strikes; explicit line required for repricing'
    return r
