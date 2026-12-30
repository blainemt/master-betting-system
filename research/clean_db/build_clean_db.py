#!/usr/bin/env python3
"""Build betting_clean.db, a read-only-derived SQLite star schema of the betting system.

Sources are opened strictly read-only (file:...?mode=ro, uri=True, PRAGMA query_only=ON).
The output is rebuilt from scratch into a temp file and swapped in atomically, so repeated
runs are idempotent. Missing sources are skipped (and reported), which lets the same script
build a bets-only database inside a GitHub Codespace.

Usage: build_clean_db.py [--root DIR] [--out FILE] [--report FILE] [--lite] [--wait-mem SECONDS]
"""
import argparse, collections, csv, datetime as dt, fcntl, glob, json, math, os, re, shutil
import sqlite3, sys, time, unicodedata
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
ET = ZoneInfo('America/New_York')
UTC = dt.timezone.utc
HOLDOUT_START = '2026-12-27'   # research ETL cutoff is 2026-12-26 (research/ops/build_feature_mart.py)

ap = argparse.ArgumentParser()
ap.add_argument('--root', default=os.environ.get('CLEAN_DB_ROOT', '/workspace/master-betting'))
ap.add_argument('--overlay', default=None, help='directory checked before --root for unpacked snapshots')
ap.add_argument('--out', default=os.environ.get('CLEAN_DB_PATH', '/var/tmp/clean_db/betting_clean.db'))
ap.add_argument('--report', default=None)
ap.add_argument('--lite', action='store_true', help='skip bulk odds (keep a small recent sample)')
ap.add_argument('--recent-quotes', type=int, default=600000)
ap.add_argument('--parquet-budget', type=int, default=600, help='seconds per run spent filling the Odds API parquet cache')
ap.add_argument('--wait-mem', type=int, default=0, help='seconds to wait for 3 GiB MemAvailable before bulk work')
A = ap.parse_args()
ROOT = os.path.abspath(A.root)
CACHE = os.path.join(os.path.dirname(os.path.abspath(A.out)), 'cache')

TODAY = dt.datetime.now(PT).date().isoformat()

def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def path(rel):
    if A.overlay and os.path.exists(os.path.join(A.overlay, rel)):
        return os.path.join(A.overlay, rel)
    return os.path.join(ROOT, rel)

def have(rel):
    p = path(rel)
    ok = os.path.exists(p) and (os.path.isdir(p) or os.path.getsize(p) > 0)
    SOURCES[rel] = 'ok' if ok else 'missing'
    return ok

SOURCES = collections.OrderedDict()
DQ = []          # (check, sport, severity, n, total, detail)
UNMAPPED = collections.Counter()

def dq(check, sport, sev, n, total=None, detail=''):
    DQ.append((check, sport or 'all', sev, n, total, detail))

def ro(rel):
    p = os.path.realpath(path(rel))
    c = sqlite3.connect('file:%s?mode=ro' % p, uri=True, timeout=30, isolation_level=None)
    c.execute('PRAGMA query_only=ON')
    c.execute('PRAGMA cache_size=-16000')
    return c

def mem_gib():
    try:
        for l in open('/proc/meminfo'):
            if l.startswith('MemAvailable:'):
                return int(l.split()[1]) / 1048576
    except OSError:
        pass
    return 99.0

def wait_mem():
    end = time.time() + A.wait_mem
    while A.wait_mem and mem_gib() < 3.0:
        if time.time() > end:
            raise SystemExit('MemAvailable below 3 GiB; build postponed')
        time.sleep(30)

def chunks(c, table, cols, where='', step=50000, start=0, end=None):
    """Stream a rowid table in short read transactions so live WAL checkpoints are never pinned."""
    hi = end if end is not None else (c.execute('select max(rowid) from %s' % table).fetchone()[0] or 0)
    lo = start if start else (c.execute('select min(rowid) from %s' % table).fetchone()[0] or 0) - 1
    w = (' and ' + where) if where else ''
    q = 'select %s from %s where rowid>? and rowid<=?%s' % (cols, table, w)
    while lo < hi:
        rows = c.execute(q, (lo, min(lo + step, hi))).fetchall()
        lo += step
        yield from rows

def fnum(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        try:
            f = float(v.strip().replace('$', '').replace(',', '').rstrip('x+'))
            return f if math.isfinite(f) else None
        except ValueError:
            return None
    return None

def prob(v):
    f = fnum(v)
    return f if f is not None and 0 < f <= 1 else None

def first(d, keys, fn=fnum):
    for k in keys:
        v = fn(d.get(k)) if fn else d.get(k)
        if v not in (None, '', [], {}):
            return v
    return None

def ts(v, naive=PT):
    if v is None or v == '':
        return None
    if isinstance(v, dt.datetime):
        return v if v.tzinfo else v.replace(tzinfo=naive)
    if isinstance(v, (int, float)):
        return dt.datetime.fromtimestamp(v, UTC) if 1e9 < v < 4e9 else None
    s = str(v).strip()
    if s.endswith(' PT'):
        s = s[:-3]
    s = s.replace('Z', '+00:00')
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        m = re.match(r'(.*T\d\d:\d\d:\d\d)\.(\d+)(.*)', s)
        if not m:
            return None
        try:
            d = dt.datetime.fromisoformat('%s.%s%s' % (m.group(1), (m.group(2) + '000000')[:6], m.group(3)))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=naive)

def utc(v):
    d = ts(v, UTC) if not isinstance(v, dt.datetime) else ts(v)
    return d.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ') if d else None

def pt(v):
    d = v if isinstance(v, dt.datetime) else ts(v)
    return d.astimezone(PT).strftime('%Y-%m-%d %H:%M:%S') if d else None

def et_date(v):
    d = ts(v, UTC)
    return d.astimezone(ET).strftime('%Y-%m-%d') if d else None

def slug(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)

def holdout(d):
    return 1 if d and d >= HOLDOUT_START else 0

# ------------------------------------------------------------------ sports
SPORTS = {
    'nba': ('NBA', 'basketball'), 'nfl': ('NFL', 'football'), 'nhl': ('NHL', 'hockey'),
    'mlb': ('MLB', 'baseball'), 'cbb': ("NCAA men's basketball", 'basketball'),
    'cwbb': ("NCAA women's basketball", 'basketball'), 'cfb': ('NCAA football', 'football'),
    'wnba': ('WNBA', 'basketball'),
    'multi': ('Multi-sport ticket (bets only)', 'mixed'), 'unknown': ('Unknown', 'unknown'),
}
SPORT_ALIAS = {
    'basketball_nba': 'nba', 'americanfootball_nfl': 'nfl', 'icehockey_nhl': 'nhl', 'baseball_mlb': 'mlb',
    'basketball_ncaab': 'cbb', 'ncaab': 'cbb', 'ncaamb': 'cbb', 'mens-college-basketball': 'cbb',
    'college basketball': 'cbb', 'basketball_wncaab': 'cwbb', 'ncaaw': 'cwbb', 'ncaawb': 'cwbb', 'wcbb': 'cwbb',
    'americanfootball_ncaaf': 'cfb', 'ncaaf': 'cfb', 'college-football': 'cfb', 'college football': 'cfb',
    'basketball_wnba': 'wnba', 'hockey': 'nhl',
}
for _s in SPORTS:
    SPORT_ALIAS[_s] = _s
SEEN_ALIAS = {}

def sport(v):
    k = str(v or '').strip()
    if k in SEEN_ALIAS:
        return SEEN_ALIAS[k]
    s = SPORT_ALIAS.get(k.lower().replace('_preseason', ''))
    if not s:
        s = 'unknown'
        if k:
            UNMAPPED[('sport', 'unknown', 'sport_label', k)] += 1
    SEEN_ALIAS[k] = s
    return s

SERIES = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cwbb'), ('KXNCAAF', 'cfb'), ('KXWNBA', 'wnba'),
          ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXMLB', 'mlb')]

def k_series(t):
    ser = (t or '').split('-')[0]
    for pre, s in SERIES:
        if ser.startswith(pre):
            return s, ser[len(pre):]
    return None, ser

MONTHS = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}

def k_game(t):
    """(game key '26DEC28MINDEN', date, teams code) from a Kalshi ticker."""
    p = (t or '').split('-')
    if len(p) < 2:
        return None, None, None
    m = re.match(r'^(\d\d)([A-Z]{3})(\d\d)(\d{4})?([A-Z][A-Z0-9&]*)$', p[1])
    if not m or m.group(2) not in MONTHS:
        return None, None, None
    return p[1], '20%s-%02d-%s' % (m.group(1), MONTHS[m.group(2)], m.group(3)), m.group(5)

# ------------------------------------------------------------------ teams
PRO = {
'nba': 'ATL Atlanta Hawks;BOS Boston Celtics;BKN Brooklyn Nets;CHA Charlotte Hornets;CHI Chicago Bulls;CLE Cleveland Cavaliers;DAL Dallas Mavericks;DEN Denver Nuggets;DET Detroit Pistons;GSW Golden State Warriors;HOU Houston Rockets;IND Indiana Pacers;LAC LA Clippers;LAL Los Angeles Lakers;MEM Memphis Grizzlies;MIA Miami Heat;MIL Milwaukee Bucks;MIN Minnesota Timberwolves;NOP New Orleans Pelicans;NYK New York Knicks;OKC Oklahoma City Thunder;ORL Orlando Magic;PHI Philadelphia 76ers;PHX Phoenix Suns;POR Portland Trail Blazers;SAC Sacramento Kings;SAS San Antonio Spurs;TOR Toronto Raptors;UTA Utah Jazz;WAS Washington Wizards',
'nfl': 'ARI Arizona Cardinals;ATL Atlanta Falcons;BAL Baltimore Ravens;BUF Buffalo Bills;CAR Carolina Panthers;CHI Chicago Bears;CIN Cincinnati Bengals;CLE Cleveland Browns;DAL Dallas Cowboys;DEN Denver Broncos;DET Detroit Lions;GB Green Bay Packers;HOU Houston Texans;IND Indianapolis Colts;JAX Jacksonville Jaguars;KC Kansas City Chiefs;LV Las Vegas Raiders;OAK Oakland Raiders;LAC Los Angeles Chargers;SD San Diego Chargers;LAR Los Angeles Rams;STL St. Louis Rams;MIA Miami Dolphins;MIN Minnesota Vikings;NE New England Patriots;NO New Orleans Saints;NYG New York Giants;NYJ New York Jets;PHI Philadelphia Eagles;PIT Pittsburgh Steelers;SF San Francisco 49ers;SEA Seattle Seahawks;TB Tampa Bay Buccaneers;TEN Tennessee Titans;WAS Washington Commanders',
'nhl': 'ANA Anaheim Ducks;ARI Arizona Coyotes;BOS Boston Bruins;BUF Buffalo Sabres;CGY Calgary Flames;CAR Carolina Hurricanes;CHI Chicago Blackhawks;COL Colorado Avalanche;CBJ Columbus Blue Jackets;DAL Dallas Stars;DET Detroit Red Wings;EDM Edmonton Oilers;FLA Florida Panthers;LAK Los Angeles Kings;MIN Minnesota Wild;MTL Montreal Canadiens;NSH Nashville Predators;NJD New Jersey Devils;NYI New York Islanders;NYR New York Rangers;OTT Ottawa Senators;PHI Philadelphia Flyers;PIT Pittsburgh Penguins;SJS San Jose Sharks;SEA Seattle Kraken;STL St. Louis Blues;TBL Tampa Bay Lightning;TOR Toronto Maple Leafs;UTA Utah Mammoth;VAN Vancouver Canucks;VGK Vegas Golden Knights;WSH Washington Capitals;WPG Winnipeg Jets',
}
PRO_ALIAS = {
'nba': {'GS': 'GSW', 'NO': 'NOP', 'NOR': 'NOP', 'NY': 'NYK', 'PHO': 'PHX', 'SA': 'SAS', 'UTAH': 'UTA', 'UTH': 'UTA', 'WSH': 'WAS',
        'BRK': 'BKN', 'BK': 'BKN', 'CHO': 'CHA', 'Los Angeles Clippers': 'LAC'},
'nfl': {'JAC': 'JAX', 'LA': 'LAR', 'WSH': 'WAS', 'LVR': 'LV', 'GNB': 'GB', 'KAN': 'KC', 'NWE': 'NE', 'NOR': 'NO', 'SFO': 'SF',
        'TAM': 'TB', 'ARZ': 'ARI', 'Washington Football Team': 'WAS', 'Washington Redskins': 'WAS', 'Washington': 'WAS'},
'nhl': {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL', 'WAS': 'WSH', 'UTAH': 'UTA', 'MON': 'MTL', 'VEG': 'VGK', 'CLB': 'CBJ',
        'NAS': 'NSH', 'CAL': 'CGY', 'Utah Hockey Club': 'UTA', 'Utah HC': 'UTA'},
}
TEAMS = {}        # team_id -> [sport, abbr, name, espn_id]
TALIAS = {}       # (sport, slug) -> team_id
TCODE = collections.defaultdict(dict)   # sport -> {UPPERCODE: team_id}

def add_alias(s, alias, tid, code=False):
    if not alias or not tid:
        return
    TALIAS.setdefault((s, slug(alias)), tid)
    if code:
        TCODE[s].setdefault(str(alias).upper(), tid)

for _s, _txt in PRO.items():
    for _e in _txt.split(';'):
        ab, nm = _e.split(' ', 1)
        tid = '%s:%s' % (_s, ab)
        TEAMS[tid] = [_s, ab, nm, None]
        add_alias(_s, ab, tid, True); add_alias(_s, nm, tid)
    for al, ab in PRO_ALIAS[_s].items():
        add_alias(_s, al, '%s:%s' % (_s, ab), ' ' not in al)

def team(s, name, abbr=None, espn=None):
    name = (str(name).strip() if name is not None else '') or (abbr or '')
    if not name or name.upper() == 'TBD':
        return None
    tid = TALIAS.get((s, slug(name)))
    if tid is None and abbr and s in PRO:
        tid = TALIAS.get((s, slug(abbr)))
    if tid is None:
        if s in PRO:
            UNMAPPED[('team', s, 'team_name', name)] += 1
        tid = '%s:%s' % (s, slug(name) if s not in PRO else name.upper().replace(' ', '')[:12] if len(name) <= 5 else slug(name))
        TEAMS.setdefault(tid, [s, abbr, name, None])
        add_alias(s, name, tid, len(name) <= 4 and ' ' not in name)
    t = TEAMS[tid]
    if abbr:
        t[1] = t[1] or abbr
        if s not in PRO:
            TCODE[s].setdefault(str(abbr).upper(), tid)
    if espn and not t[3]:
        t[3] = str(espn)
    return tid

def tshort(tid):
    return tid.split(':', 1)[1].lower()

# ------------------------------------------------------------------ events
EVENTS = {}       # event_id -> dict
XREF = collections.OrderedDict()   # (scheme, source_id) -> (sport, event_id, method, conf, store)
PAIR = {}         # (sport, date, frozenset(teams)) -> [event_ids]
BYDAY = collections.defaultdict(list)

def scheme_of(x):
    x = str(x)
    if re.fullmatch(r'\d{8,10}', x): return 'espn'
    if re.fullmatch(r'[0-9a-f]{32}', x): return 'oddsapi'
    if re.fullmatch(r'\d{4}_\d\d_[A-Z]+_[A-Z]+', x): return 'nflverse'
    if re.match(r'^[a-z]+:\d{4}-\d\d-\d\d:', x): return 'gameline'
    return 'other'

def xref_get(src, s=None, scheme=None):
    if src in (None, ''):
        return None
    src = str(src)
    sc = scheme or scheme_of(src)
    if sc == 'kalshi':
        src = '%s|%s' % (s, src)
    r = XREF.get((sc, src))
    if r and (s is None or r[0] == s):
        return r[1]
    return None

def xref_put(sc, src, s, eid, method, conf, store):
    src = str(src)
    if sc == 'kalshi':
        src = '%s|%s' % (s, src)
    XREF.setdefault((sc, src), (s, eid, method, conf, store))

def season_of(s, d):
    y, m = int(d[:4]), int(d[5:7])
    if s in ('nba', 'cbb', 'cwbb'):
        return y + 1 if m >= 8 else y        # ending year
    if s in ('nfl', 'nhl', 'cfb'):
        return y if m >= 7 else y - 1        # starting year
    return y

def shift(d, n):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()

def find_pair(s, d, h, a, sc, fuzzy=True):
    key = frozenset((h, a))
    for dd in [d, shift(d, -1), shift(d, 1)]:
        for eid in PAIR.get((s, dd, key), []):
            if sc not in EVENTS[eid]['schemes']:
                return eid, ('teams_date' if dd == d else 'teams_date_pm1')
    # Odds API re-issues ids for the same game; outside MLB one team pair plays at most once a day
    if sc in ('oddsapi', 'gameline') and s in PRO:
        same = PAIR.get((s, d, key), [])
        if len(same) == 1:
            return same[0], 'duplicate_%s_id' % sc
    return None, None

def add_event(s, src, d, h, a, store, start=None, sc=None, extra=()):
    sc = sc or scheme_of(src)
    eid = xref_get(src, s, sc)
    method = 'source_id'
    if eid is None:
        for xsc, xid in extra:
            eid = xref_get(xid, s, xsc)
            if eid:
                method = 'shared_%s_id' % xsc
                break
    if eid is None:
        if not (d and h and a) or h == a or s == 'unknown':
            UNMAPPED[('event', s, sc, str(src))] += 1
            return None
        eid, method = find_pair(s, d, h, a, sc)
    if eid is None:
        base = '%s:%s:%s@%s' % (s, d, tshort(a), tshort(h))
        eid, n = base, 1
        while eid in EVENTS:
            n += 1
            eid = '%s:%d' % (base, n)
        EVENTS[eid] = dict(sport=s, date=d, start=None, home=h, away=a, store=store, schemes=set())
        PAIR.setdefault((s, d, frozenset((h, a))), []).append(eid)
        BYDAY[(s, d)].append(eid)
        method = 'anchor'
    e = EVENTS[eid]
    if start and not e['start']:
        e['start'] = utc(start)
    xref_put(sc, src, s, eid, method, 0.8 if method == 'teams_date_pm1' else 1.0, store)
    e['schemes'].add(sc)
    for xsc, xid in extra:
        xref_put(xsc, xid, s, eid, 'shared_id' if method != 'anchor' else 'source_link', 1.0, store)
        e['schemes'].add(xsc)
    return eid

def flipped(eid, h):
    return EVENTS[eid]['away'] == h and EVENTS[eid]['home'] != h

RESULTS = {}

def add_result(eid, h, hs, as_, store, h1h=None, h1a=None, ot=None):
    hs, as_ = fnum(hs), fnum(as_)
    if not eid or hs is None or as_ is None:
        return
    if flipped(eid, h):
        hs, as_, h1h, h1a = as_, hs, h1a, h1h
    old = RESULTS.get(eid)
    if old:
        if (old[0], old[1]) != (hs, as_):
            CONFLICTS.append((eid, old, (hs, as_, store)))
        elif old[3] is None and h1h is not None:
            RESULTS[eid] = (old[0], old[1], old[2], h1h, h1a, ot if ot is not None else old[5])
        return
    RESULTS[eid] = (hs, as_, store, fnum(h1h), fnum(h1a), ot)

CONFLICTS = []

# ------------------------------------------------------------------ Kalshi crosswalk
KHINT = {}   # (sport, gamekey) -> (espn_or_other, method, store)

def k_hint(t, ref, method, store):
    s, _ = k_series(t)
    g, _, _ = k_game(t)
    if s and g and ref and (s, g) not in KHINT:
        KHINT[(s, g)] = (str(ref), method, store)

KMISS = set()

def k_event(t):
    s, _ = k_series(t)
    g, d, code = k_game(t)
    if not s or not g:
        return None
    eid = xref_get(g, s, 'kalshi')
    if eid or (s, g) in KMISS:
        return eid
    hint = KHINT.get((s, g))
    match = None
    for dd in (d, shift(d, -1), shift(d, 1)):
        cands = []
        for e in BYDAY.get((s, dd), []):
            ev = EVENTS[e]
            for i in range(2, len(code) - 1):
                x, y = TCODE[s].get(code[:i]), TCODE[s].get(code[i:])
                if x and y and {x, y} == {ev['home'], ev['away']}:
                    cands.append(e)
                    break
        if len(cands) == 1:
            match = (cands[0], 'kalshi_code_date' if dd == d else 'kalshi_code_date_pm1')
            break
        if cands or dd != d:
            break
    if hint:
        h = xref_get(hint[0], s)
        if h:
            if match and match[0] != h:
                dq('kalshi_hint_conflict', s, 'warn', 1, None, '%s: %s=%s vs codes=%s (codes win on exact date, else unmapped)' % (g, hint[1], h, match[0]))
                if match[1] == 'kalshi_code_date' and (s in PRO or EVENTS[h]['date'] != d):
                    xref_put('kalshi', g, s, match[0], match[1], 0.9, 'derived')
                    return match[0]
                KMISS.add((s, g))
                return None
            xref_put('kalshi', g, s, h, hint[1], 1.0 if hint[1] != 'pm_map_events' else 0.95, hint[2])
            return h
    if match:
        xref_put('kalshi', g, s, match[0], match[1], 0.95 if match[1] == 'kalshi_code_date' else 0.8, 'derived')
        return match[0]
    KMISS.add((s, g))
    return None

KSEEN = set()

def learn_kcodes():
    """Learn Kalshi college team codes from already-linked games."""
    votes = collections.defaultdict(collections.Counter)
    for t in sorted(KSEEN):
        s, _ = k_series(t); g, d, code = k_game(t); p = t.split('-')
        if s in PRO or not g or len(p) != 3 or not re.search('(GAME|SPREAD|TEAMTOTAL)$', p[0]):
            continue
        e = xref_get(g, s, 'kalshi')
        m = re.match(r'^([A-Z&]+)\d*$', p[2])
        if not e or not m:
            continue
        c = m.group(1)
        if len(code) - len(c) < 2:
            continue
        if code.startswith(c) and not code.endswith(c):
            votes[(s, c)][EVENTS[e]['away']] += 1; votes[(s, code[len(c):])][EVENTS[e]['home']] += 1
        elif code.endswith(c) and not code.startswith(c):
            votes[(s, c)][EVENTS[e]['home']] += 1; votes[(s, code[:-len(c)])][EVENTS[e]['away']] += 1
    for (s, c), v in votes.items():
        if len(v) == 1:
            TCODE[s][c] = next(iter(v))

# ------------------------------------------------------------------ players & markets
PLAYERS = {}

def player(s, name):
    if not name or not isinstance(name, str):
        return None
    name = ' '.join(name.split())
    k = slug(re.sub(r'\b(jr|sr|ii|iii|iv)\.?$', '', name, flags=re.I)) or slug(name)
    if not k:
        return None
    pid = '%s:%s' % (s, k)
    if pid not in PLAYERS:
        PLAYERS[pid] = (s, name)
    return pid

MARKETS = {}
MK_ALIAS = {'ml': 'moneyline', 'h2h': 'moneyline', 'game': 'moneyline', 'spreads': 'spread', 'totals': 'total'}
MK_CACHE = {}

def market(s, raw):
    key = (s, raw)
    if key in MK_CACHE:
        return MK_CACHE[key]
    r = str(raw or 'unknown')
    m = re.sub(r'^prop:', '', r.lower())
    m = MK_ALIAS.get(m, m)
    cat = 'game' if m in ('moneyline', 'spread', 'total', 'team_total') or m[:3] in ('1h_', '1q_') else ('prop' if m.startswith('player_') else 'other')
    mid = '%s:%s' % (s, m)
    MARKETS.setdefault(mid, (s, m, cat, 1 if 'protected' in m else 0))
    MK_CACHE[key] = mid
    return mid

KM = {
 'common': {'GAME': 'moneyline', 'SPREAD': 'spread', 'TOTAL': 'total', 'TEAMTOTAL': 'team_total', '1H': '1h_moneyline',
            '1HSPREAD': '1h_spread', '1HTOTAL': '1h_total', '1QSPREAD': '1q_spread', '1QTOTAL': '1q_total'},
 'nba': {'PTS': 'player_points', 'REB': 'player_rebounds', 'AST': 'player_assists', '3PT': 'player_threes',
         'PRA': 'player_points_rebounds_assists', 'PR': 'player_points_rebounds', 'PA': 'player_points_assists',
         'RA': 'player_rebounds_assists', 'STL': 'player_steals', 'BLK': 'player_blocks', 'STOCK': 'player_blocks_steals', '2D': 'player_double_double', '3D': 'player_triple_double'},
 'nhl': {'PTS': 'player_points', 'GOAL': 'player_goals', 'AST': 'player_assists', 'SOG': 'player_shots_on_goal',
         'SAVE': 'player_saves', 'SAVES': 'player_saves'},
 'nfl': {'RECYDS': 'player_reception_yds', 'RSHYDS': 'player_rush_yds', 'PASSYDS': 'player_pass_yds',
         'REC': 'player_receptions', 'PASSTDS': 'player_pass_tds', 'ANYTD': 'player_anytime_td',
         'PASSATT': 'player_pass_attempts', 'TD': 'player_touchdowns', 'RRYDS': 'player_rush_reception_yds', 'PASSINT': 'player_pass_interceptions', 'FIRSTTD': 'player_1st_td', 'PASSCOMP': 'player_pass_completions'},
}
KSERIES = {}

def k_market(t):
    s, rest = k_series(t)
    s = s or 'unknown'
    ser = (t or '').split('-')[0]
    if ser in KSERIES:
        return KSERIES[ser]
    base, prot = (rest[:-4], 1) if rest.endswith('PROT') and len(rest) > 4 else (rest, 0)
    m = KM['common'].get(base) or KM.get(s, {}).get(base)
    if m:
        mid = market(s, m + ('_protected' if prot else ''))
        if base in KM['common'] and prot:
            MARKETS[mid] = (s, m + '_protected', 'game', 1)
    else:
        m = 'kalshi_' + rest.lower()
        mid = '%s:%s' % (s, m)
        MARKETS.setdefault(mid, (s, m, 'other', prot))
    KSERIES[ser] = (mid, ser, s, prot)
    return KSERIES[ser]

# ================================================================== LEDGERS
PLACE_EV = {None, 'combo_fill', 'accept_fill', 'accept_fill_reconstructed', 'combo_placed'}
SETTLE_EV = {'settlement', 'close'}
STAKE_K = ('api_all_in', 'actual_allin_cost', 'all_in', 'allin', 'stake_allin', 'total_cost', 'cost_dollars', 'stake')
PAY_K = ('max_payout', 'payout_if_won', 'payout_if_win', 'contracts', 'payout_dollars')
CAL_K = ('cal_joint_corrected', 'cal_joint', 'cal_joint_p', 'cal_hit_prob', 'joint_calibrated', 'joint_shrunk')
MOD_K = ('model_joint', 'model_joint_p', 'joint_model', 'raw_joint', 'model_p')
TS_K = ('placed_at', 'ts_pt', 'placed_pt', 'fill_time_utc', 'created_time', 'executed_ts', 'ts_rfq', 'logged_at_pt', 'ledgered_at')
KEEP = set(STAKE_K + PAY_K + CAL_K + MOD_K + TS_K) | {
    'event', 'row_type', 'ticker', 'market_ticker', 'mve', 'market', 'order_id', 'order_ids', 'id', 'ref_id', 'tag', 'ticket',
    'ticket_id', 'slate_date', 'side', 'result', 'won', 'revenue', 'payout', 'pnl', 'cost', 'fee', 'fees', 'posted_mult',
    'fair_mult', 'fill_to_fair', 'fill_over_fair', 'ask_joint', 'prod_ask', 'target_multiple', 'n_legs', 'leg_count', 'size',
    'n_hit', 'n_hit_final', 'n_miss', 'n_missed', 'n_missed_final', 'n_void', 'n_voided_legs', 'n_unfinalized', 'graded_complete',
    'settled_time', 'closed_time', 'graded_at', 'settled_pt', 'legs_file', 'placement_sources', 'source', 'placer', 'status',
    'ticket_result', 'ticket_won', 'yes_price', 'price', 'prebet_audit_verdict', 'untracked_fill', 'sports_mix', 'wave_id',
    'protected_picks', 'is_correction', 'supersedes_ref_id', 'corrects_ref_id', 'placed', 'paper', 'fill_multiple',
    'filled_allin_mult', 'potential', 'multiplier', 'combined_payout', 'topup_of', 'decision', 'venue', 'placed_pt'}
LEG_KEEP = ('ticker', 'market_ticker', 'kalshi_ticker', 't', 'side', 'outcome', 'result', 'expiration_value', 'model_p', 'p_adj',
            'cal_use', 'p_cal', 'cal_p', 'p_cal_ask_fallback', 'placement_p_alt', 'p', 'raw_p', 'hit_prob', 'model', 'side_ask',
            'ask', 'live_ask', 'price', 'market_ask', 'yes_ask', 'sport', 'league', 'lg', 'sport_from_series', 'model_source',
            'prob_source', 'p_source', 'player', 'who', 'title', 'market_title', 'leg', 'name', 'yes_sub_title', 'sub', 'pick',
            'label', 'desc', 'line', 'floor_strike', 'strike', 'market', 'espn_event_id', 'espn_game_id', 'event_id', 'game',
            'game_id', 'espn_id', 'expiration_value', 'actual', 'stat', 'selection', 'model_prob', 'fair_prob', 'est', 'shrunk')

def slim_leg(l):
    o = {}
    for k in LEG_KEEP:
        v = l.get(k)
        if v is not None and v != '' and not (isinstance(v, (dict, list)) and k != 'placement_p_alt'):
            o[k] = v[:160] if isinstance(v, str) else v
    return o

def leg_t(l):
    if not isinstance(l, dict):
        return None
    for k in ('ticker', 'market_ticker', 'kalshi_ticker', 't'):
        v = l.get(k)
        if isinstance(v, str) and v.startswith('KX') and not v.startswith('KXMVE'):
            return v
    return None

def row_t(r):
    for k in ('ticker', 'market_ticker', 'mve', 'market'):
        v = r.get(k)
        if isinstance(v, dict):
            v = v.get('market_ticker') or v.get('ticker')
        if isinstance(v, str) and v.startswith('KX'):
            return v
    return None

def row_oid(r):
    o = r.get('order_id')
    if not o and isinstance(r.get('order_ids'), list) and r['order_ids']:
        o = r['order_ids'][0]
    if not o and isinstance(r.get('order'), dict):
        o = r['order'].get('order_id')
    fl = r.get('fills')
    if not o and isinstance(fl, list) and fl and isinstance(fl[0], dict):
        o = fl[0].get('order_id')
    return o if isinstance(o, str) else None

EXTRA_LEGS = ('missed_legs_detail', 'missed_legs_final', 'voided_legs', 'dead_legs', 'unfinalized_legs', 'hit_legs_final', 'missed_legs')

def slim(r, src):
    o = {k: r[k] for k in KEEP if r.get(k) is not None and not (isinstance(r[k], list) and k not in ('placement_sources', 'tag'))}
    o['_src'] = src
    o['_t'] = row_t(r)
    o['_oid'] = row_oid(r)
    od = r.get('order') if isinstance(r.get('order'), dict) else {}
    if od:
        o['_ocost'], o['_ofee'] = fnum(od.get('taker_fill_cost_dollars')), fnum(od.get('taker_fees_dollars'))
        o.setdefault('created_time', od.get('created_time'))
    fl = r.get('fills')
    if isinstance(fl, list) and fl and isinstance(fl[0], dict) and fl[0].get('created_time'):
        o.setdefault('created_time', fl[0]['created_time'])
    legs = r.get('legs')
    if isinstance(legs, list):
        o['_legs'] = [slim_leg(l) for l in legs if leg_t(l)]
    ex = []
    for k in EXTRA_LEGS:
        v = r.get(k)
        if isinstance(v, list):
            ex += [slim_leg(l) for l in v if leg_t(l)]
    o['_ex'] = ex
    if r.get('row_type') == 'leg_grades':
        o['placement_sources'] = [p.get('name') for p in (r.get('placement_sources') or []) if isinstance(p, dict)]
    return o

def jsonl(rel):
    bad = 0
    with open(path(rel), encoding='utf-8', errors='replace') as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if isinstance(r, dict):
                yield i, r
    if bad:
        dq('malformed_jsonl_lines', 'all', 'warn', bad, None, rel)

def leglists(o, d=0):
    if d > 5:
        return []
    if isinstance(o, list):
        if o and all(isinstance(x, dict) for x in o) and sum(1 for x in o if leg_t(x)) >= max(1, len(o) // 2):
            return [[slim_leg(x) for x in o if leg_t(x)]]
        return [l for x in o if isinstance(x, (dict, list)) for l in leglists(x, d + 1)]
    if isinstance(o, dict):
        if isinstance(o.get('legs'), list) and o['legs'] and leg_t(o['legs'][0]):
            return [[slim_leg(x) for x in o['legs'] if leg_t(x)]]
        return [l for k, x in o.items() if isinstance(x, (dict, list)) and k not in ('fills', 'order') for l in leglists(x, d + 1)]
    return []

LEDG = collections.OrderedDict()
FILES = {}        # rel -> list of leg lists
DABBLE_RAW = []

def load_ledgers():
    if have('data/real_kalshi_combos.jsonl'):
        n = 0
        for i, r in jsonl('data/real_kalshi_combos.jsonl'):
            n += 1
            if r.get('paper') is True:
                continue
            s = slim(r, 'data/real_kalshi_combos.jsonl#%d' % i)
            if not s['_t']:
                dq('ledger_row_without_ticker', 'all', 'warn', 1, None, s['_src'])
                continue
            LEDG.setdefault(s['_t'], []).append(s)
        dq('ledger_rows_read', 'all', 'info', n)
    by_oid = {}
    for t, rows in LEDG.items():
        for r in rows:
            if r['_oid']:
                by_oid.setdefault(r['_oid'], t)
    if have('data/real_entries.jsonl'):
        for i, r in jsonl('data/real_entries.jsonl'):
            if 'abble' in str(r.get('venue')):
                r['_legs'] = [slim_leg(l) for l in r.get('legs') or []]
                r.pop('legs', None)
                DABBLE_RAW.append(r)
                continue
            s = slim(r, 'data/real_entries.jsonl#%d' % i)
            if s['_t'] in LEDG:
                LEDG[s['_t']].append(s)
            elif s['_t']:
                LEDG[s['_t']] = [s]
    only = []
    linked = 0
    suffix = {t.rsplit('-', 1)[-1]: t for t in LEDG if t.startswith('KXMVE')}
    base = path('data/real_bets')
    if os.path.isdir(base):
        SOURCES['data/real_bets'] = 'ok'
        for fn in sorted(os.listdir(base)):
            if not fn.endswith('.json'):
                continue
            rel = 'data/real_bets/' + fn
            try:
                with open(os.path.join(base, fn)) as f:
                    d = json.load(f)
            except ValueError:
                dq('malformed_receipt', 'all', 'warn', 1, None, rel)
                continue
            ll = leglists(d)
            if ll:
                FILES[rel] = ll
            if isinstance(d, dict):
                s = slim(d, rel)
                t = s['_t'] if s['_t'] in LEDG else by_oid.get(s['_oid'])
                if t:
                    s['_receipt'] = 1
                    s['_t'] = t
                    if not s.get('_legs') and len(ll) == 1:
                        s['_legs'] = ll[0]
                    LEDG[t].append(s)
                    linked += 1
                    continue
                if s['_t'] and s['_oid'] and s.get('event') in PLACE_EV and not s.get('row_type') and \
                        (s.get('placed') is True or s.get('decision') == 'PLACED') and not re.search('declin|refus|skip', fn):
                    LEDG[s['_t']] = [s]
                    only.append(rel)
                    continue
            for tok in re.findall(r'_([A-Z0-9]{9})(?=[_.])', fn):
                if tok in suffix and len(ll) == 1:
                    LEDG[suffix[tok]].append({'_src': rel, '_t': suffix[tok], '_oid': None, '_legs': ll[0], '_ex': [], '_receipt': 1, '_legs_only': 1})
                    linked += 1
                    break
        dq('real_bets_files_linked', 'all', 'info', linked, None, 'receipts/leg files tied to a ledger ticket by ticker, order id or filename')
        dq('receipt_only_bets_added', 'all', 'warn' if only else 'info', len(only), None, '; '.join(only[:10]))
    # secondary hit sources for hints
    for t, rows in LEDG.items():
        for r in rows:
            for l in r.get('_legs', []) + r.get('_ex', []):
                KSEEN.add(leg_t(l))
                for k in ('espn_event_id', 'espn_game_id', 'espn_id', 'event_id', 'game_id', 'game'):
                    v = str(l.get(k, ''))
                    if re.fullmatch(r'40\d{7}', v):
                        k_hint(leg_t(l), v, 'ledger_leg', 'ledger')
                        break

GLABEL, GPLAYER, GCODE = {}, {}, {}

def clean_label(l):
    for k in ('market_title', 'title', 'name', 'label', 'desc', 'pick', 'leg', 'yes_sub_title', 'sub'):
        v = l.get(k)
        if isinstance(v, str) and len(v) > 3 and not v.startswith('KX') and ' ' in v or (k in ('title', 'market_title') and isinstance(v, str)):
            return v
    return None

def leg_player(l, t):
    mid = k_market(t)[0]
    if MARKETS[mid][2] == 'game':
        return None
    v = l.get('player')
    if isinstance(v, str) and 2 < len(v) < 40 and not re.search(r'\d|:', v):
        return v
    if len(t.split('-')) >= 4 or MARKETS[mid][2] == 'prop':
        v = l.get('who')
        if isinstance(v, str) and not re.search(r'\d|:|\+| by ', v):
            return v
        lab = clean_label(l) or ''
        m = re.match(r"^([A-Z][^:\d+]{2,35}):\s*\d", lab)
        if m:
            return m.group(1).strip()
        v = l.get('leg')
        if isinstance(v, str) and re.fullmatch(r"[^\W\d_][\w.'\- ]{3,30}", v) and ' ' in v:
            return v
    return None

def leg_ask(l, side):
    for k in ('side_ask', 'ask', 'live_ask', 'price', 'market_ask'):
        v = prob(l.get(k))
        if v is not None:
            return v
    if side == 'yes':
        v = fnum(l.get('yes_ask'))
        if v and v > 1:
            v /= 100
        return prob(v)
    return None

def norm_side(v):
    v = str(v).lower() if v is not None else None
    return {'true': 'yes', 'false': 'no'}.get(v, v)

def stake_of(r):
    v = first(r, STAKE_K[:-1])
    if v:
        return v
    c, f = r.get('_ocost') or fnum(r.get('cost')), r.get('_ofee') or first(r, ('fee', 'fees'))
    if c and f is not None:
        return c + f
    return fnum(r.get('stake')) or c

BETS, LEGS = [], []

def gs(rows, keys, fn=fnum):
    for r in rows:
        v = first(r, keys, fn)
        if v is not None:
            return v
    return None

def sstr(v):
    return v if isinstance(v, str) and v else None

def bet_sport(sports):
    c = collections.Counter(s for s in sports if s)
    known = [s for s in c if s != 'unknown']
    mix = ','.join('%s:%d' % kv for kv in c.most_common())
    if not known:
        return 'unknown', mix
    return (known[0] if len(c) == 1 else 'multi'), mix

def g6(v):
    return None if v is None else float('%.6g' % v)

def pcode(t):
    p = t.split('-')
    return (k_series(t)[0], re.sub(r'\d+$', '', p[2])) if len(p) >= 3 else None

PIDX = {}
def resolve_player(s, t):
    """Recover a player name from the ticker code (TEAM + initial + LASTNAME) when exactly one known player fits."""
    m = re.match(r'^([A-Z]+?)(\d*)$', t.split('-')[2] if t.count('-') >= 2 else '')
    if not m or s not in PRO:
        return None
    _, _, code = k_game(t)
    if s not in PIDX:
        ix = collections.defaultdict(set)
        for sp, nm in PLAYERS.values():
            w = re.sub(r'\b(jr|sr|ii|iii|iv)\.?$', '', nm, flags=re.I).split()
            if sp == s and len(w) >= 2:
                ix[(slug(w[0])[:1] + slug(''.join(w[1:]))).upper()].add(nm)
        PIDX[s] = ix
    hits = set()
    for i in (2, 3):
        tm = m.group(1)[:i]
        if code and (code.startswith(tm) or code.endswith(tm)):
            hits |= {slug(re.sub(r'\b(jr|sr|ii|iii|iv)\.?$', '', h, flags=re.I)): h for h in PIDX[s].get(m.group(1)[i:], ())}.keys()
    if len(hits) == 1:
        return PLAYERS['%s:%s' % (s, hits.pop())][1]
    return None

def describe(s, t, m, pname, label, line):
    """Return (line, label) for the YES contract. line is the over/under threshold."""
    p = t.split('-')[2:]
    base = m.replace('_protected', '')
    src = label or ''
    mm = re.search(r'(?:over|by over|Over|\(|[+-])\s*(\d+\.5)\b', src)
    def tname(c):
        tid = TCODE[s].get(c)
        return c if s in PRO or not tid else TEAMS[tid][2]
    unit = 'goals' if s == 'nhl' else 'points'
    if base.startswith('player_'):
        stat = base[7:].replace('points_rebounds_assists', 'PRA').replace('reception_yds', 'receiving yds').replace('rush_yds', 'rushing yds').replace('pass_yds', 'passing yds').replace('_', ' ')
        if len(p) >= 2 and fnum(p[-1]) is not None:
            thr = fnum(p[-1]); line = thr - 0.5
        elif line is not None:
            thr = float(int(line) + 1); line = thr - 0.5
        else:
            thr = None
        who = pname
        if not who and p:
            code = re.sub(r'\d+$', '', p[0]); g = k_game(t)[2] or ''
            for i in (3, 2):
                if g.startswith(code[:i]) or g.endswith(code[:i]):
                    who = '%s (%s)' % (code[i:].title(), code[:i]); break
            who = who or code
        return line, ('%s %g+ %s' % (who, thr, stat) if thr is not None else '%s %s' % (who, stat))
    pre = base[:2].upper() + ' ' if base[:3] in ('1h_', '1q_') else ''
    b = base[len(pre):]
    if len(p) == 1:
        x = re.match(r'^([A-Z&]*)(\d*\.?\d*)$', p[0])
        if x:
            c, num = x.group(1), fnum(x.group(2))
            ln = fnum(mm.group(1)) if mm and b != 'total' else None
            if ln is None and mm and b == 'total':
                ln = fnum(mm.group(1))
            if line is not None and line % 1 == 0.5 and abs(line) == line and (ln is None):
                ln = line
            if ln is None and num is not None and b != 'moneyline':
                ln = num - 0.5 if num == int(num) else num
            if b == 'moneyline' and c:
                return None, pre + ('Tie' if c == 'TIE' else '%s wins' % tname(c))
            if ln is not None:
                if b == 'spread' and c: return ln, '%s%s wins by over %g %s' % (pre, tname(c), ln, unit)
                if b == 'total': return ln, '%sOver %g %s' % (pre, ln, unit)
                if b == 'team_total' and c: return ln, '%s%s over %g %s' % (pre, tname(c), ln, unit)
    return line, label or '%s %s' % (base.replace('kalshi_', ''), ' '.join(p))

def rnd(v, n=4):
    return None if v is None else round(v, n)

def build_kalshi():
    tracker = {}
    if have('research/live_tracker/latest.json'):
        try:
            j = json.load(open(path('research/live_tracker/latest.json')))
            tracker = {r['ticker']: r for r in j.get('rows', []) if r.get('ticker')}
            TRACK['at'] = j.get('generated_at')
        except Exception as e:
            SOURCES['research/live_tracker/latest.json'] = 'error: %s' % e
    # global label/player cache per leg ticker
    pools = [r.get('_legs', []) + r.get('_ex', []) for rows in LEDG.values() for r in rows]
    pools += [ll for fl in FILES.values() for ll in fl]
    for pool in pools:
        for l in pool:
            t = leg_t(l)
            if t not in GLABEL:
                lab = clean_label(l)
                if lab:
                    GLABEL[t] = lab
            if t not in GPLAYER:
                p = leg_player(l, t)
                if p:
                    GPLAYER[t] = p
                    if MARKETS[k_market(t)[0]][2] == 'prop':
                        GCODE.setdefault(pcode(t), p); player(k_series(t)[0], p)
    skipped = 0
    for t, rows in LEDG.items():
        ev = lambda r: r.get('row_type') or r.get('event')
        led = [r for r in rows if not r.get('_receipt')]
        rec = [r for r in rows if r.get('_receipt')]
        place = [r for r in led if ev(r) in PLACE_EV]
        corr = [r for r in led if ev(r) in ('correction', 'ev_correction', 'fill_reconciliation')][::-1]
        closes = [r for r in led if ev(r) == 'close']
        setts = [r for r in led if ev(r) == 'settlement']
        regr = [r for r in led if ev(r) in ('missed_legs_final_regrade', 'leg_grades_update')][::-1]
        grades = [r for r in led if ev(r) == 'leg_grades']
        if not (closes or setts or grades) and place and all(str(r.get('status')).lower() in ('resting', 'canceled', 'cancelled') for r in place):
            skipped += 1
            continue
        # priority for placement attributes
        P = corr + place + rec + setts[::-1] + closes + regr + grades
        # distinct orders on the same market
        orders = collections.OrderedDict()
        for r in place:
            orders.setdefault(r['_oid'] or 'none', []).append(r)
        if 'none' in orders and len(orders) > 1:
            orders[next(iter(orders))] += orders.pop('none')
        if len(orders) > 1:
            os_ = [next((stake_of(r) for r in v if stake_of(r)), 0) for v in orders.values()]
            oc_ = [gs(v, PAY_K) or 0 for v in orders.values()]
            p_stake, p_pay = sum(os_) or None, sum(oc_) or None
            fees = [next((r.get('_ofee') or first(r, ('fee', 'fees')) for r in v if (r.get('_ofee') or first(r, ('fee', 'fees'))) is not None), 0) for v in orders.values()]
            fee = sum(fees) if any(fees) else None
        else:
            p_stake = next((stake_of(r) for r in corr + place + rec if stake_of(r)), None)
            p_pay = gs(place + rec, PAY_K + ('payout', 'potential'))
            fee = next((r.get('_ofee') or first(r, ('fee', 'fees')) for r in place + rec if (r.get('_ofee') or first(r, ('fee', 'fees'))) is not None), None)
        # settlement: a cash-out (close) wins over the companion settlement row; else latest complete row
        S = closes[-1] if closes else (sorted(setts, key=lambda r: (r.get('pnl') is not None, setts.index(r)))[-1] if setts else None)
        SS = ([S] + setts[::-1]) if S else []
        stake = (fnum(S.get('stake')) if S else None) or p_stake or gs(SS + regr, ('stake',))
        maxpay = gs(SS, ('max_payout', 'contracts', 'payout_if_won', 'payout_if_win')) or p_pay
        side = norm_side(gs(place + SS, ('side',), sstr)) or 'yes'
        payout = pnl = None
        settled_at = None
        if S:
            payout = first(S, ('revenue', 'payout'))
            if payout is None and closes == []:
                payout = gs(SS, ('revenue', 'payout'))
            pnl = fnum(S.get('pnl'))
            if payout is None and pnl is not None and stake is not None:
                payout = pnl + stake
            if pnl is None and payout is not None and stake is not None:
                pnl = payout - stake
            res = str(S.get('result') or '').lower()
            if closes or res == 'sold':
                result = 'cashed_out'
            elif res == 'scalar':
                result = 'void'
            else:
                won = S.get('won') if isinstance(S.get('won'), bool) else (res == side if res in ('yes', 'no') else None)
                result = 'won' if won else ('lost' if won is False else 'settled')
        else:
            result = 'open'
        for r in SS:
            settled_at = pt(first(r, ('closed_time', 'settled_time'), sstr))
            if settled_at:
                break
        if S and not settled_at:
            settled_at = pt(gs(SS, ('graded_at', 'ts_pt'), sstr))

        # ---- legs
        src_legs = []
        for r in place + corr + rec:
            if r.get('_legs'):
                src_legs.append((r['_src'], r['_legs']))
            lf = sstr(r.get('legs_file'))
            if lf:
                lf = lf[len(ROOT) + 1:] if lf.startswith(ROOT) else lf[lf.find('data/real_bets'):] if 'data/real_bets' in lf else 'data/real_bets/' + os.path.basename(lf)
                for ll in FILES.get(lf, []):
                    src_legs.append((lf, ll))
        G = grades[-1] if grades else None
        if G:
            for nm in G.get('placement_sources') or []:
                for ll in FILES.get(str(nm), []) if isinstance(nm, str) else []:
                    src_legs.append((nm, ll))
            base = [(leg_t(l), norm_side(l.get('side')), l) for l in G.get('_legs', [])]
            legs_src = 'leg_grades'
        elif src_legs:
            seen_l, base = set(), []
            best = max(src_legs, key=lambda x: len(x[1]))
            legs_src = best[0].split('#')[0]
            for l in best[1]:
                k = (leg_t(l), norm_side(l.get('side')) or 'yes')
                if k not in seen_l:
                    seen_l.add(k); base.append((k[0], k[1], {}))
        elif not t.startswith('KXMVE'):
            o = {'outcome': {'won': 'hit', 'lost': 'miss', 'void': 'void'}.get(result, 'open'),
                 'model_p': gs(place, ('model_p',)), 'side_ask': gs(place, ('side_ask', 'price'))}
            base, legs_src = [(t, side, o)], 'single_market'
        else:
            base, legs_src = [], None
        idx = collections.defaultdict(list)
        for _, ll in src_legs + [('', r.get('_ex', [])) for r in rows]:
            for l in ll:
                idx[(leg_t(l), norm_side(l.get('side')))].append(l)
        idx_any = collections.defaultdict(list)
        for _, ll in [('', r.get('_ex', [])) for r in rows] + src_legs:
            for l in ll:
                idx_any[leg_t(l)].append(l)

        my = []
        for n, (lt, sd, g) in enumerate(base, 1):
            cand = [g] + idx.get((lt, sd), []) + (idx.get((lt, None), []) if sd == 'yes' else [])
            s = k_series(lt)[0] or sport(gs(cand, ('sport', 'league', 'lg', 'sport_from_series'), sstr))
            mid, ser, _, prot = k_market(lt)
            if MARKETS[mid][0] != s:
                mid = None
            ask = next((a for a in (leg_ask(c, sd) for c in cand) if a is not None), None)
            mp, msrc = None, None
            msrc_txt = gs(cand, ('model_source', 'prob_source', 'p_source'), sstr)
            for c in cand:
                if prob(c.get('model_p')) is not None:
                    mp, msrc = prob(c['model_p']), 'model_p'
                    break
            if mp is None:
                for c in cand:
                    alt = c.get('placement_p_alt') if isinstance(c.get('placement_p_alt'), dict) else c
                    for k in ('p', 'model', 'raw_p', 'hit_prob'):
                        if prob(alt.get(k)) is not None:
                            mp, msrc = prob(alt[k]), k
                            break
                    if mp is not None:
                        break
            if msrc_txt and 'market_fallback' in msrc_txt:
                msrc = 'market_fallback'
            cp = None
            for c in cand:
                v = first(c, ('cal_use', 'p_cal', 'cal_p'), prob)
                if v is not None and not (ask is not None and abs(v - ask) < 1e-9):
                    cp = v
                    break
            out = g.get('outcome') or 'open'
            out = 'open' if out == 'unfinalized' else out
            anyc = idx_any.get(lt, [])
            pname = next((p for p in (leg_player(c, lt) for c in anyc) if p), None) or GPLAYER.get(lt)
            label = gs(anyc, ('market_title',), sstr) or next((x for x in map(clean_label, anyc) if x), None) or GLABEL.get(lt)
            parts = lt.split('-')
            line = gs(anyc, ('floor_strike',))
            if not pname and MARKETS.get(mid, ('', '', ''))[2] == 'prop':
                pname = GCODE.get(pcode(lt)) or resolve_player(s, lt)
            eid = k_event(lt)
            if eid is None:
                UNMAPPED[('bet_legs', s, 'kalshi', k_game(lt)[0] or lt)] += 1
            mname = MARKETS[mid][1] if mid else ser
            line, label = describe(s, lt, mname, pname, label, line)
            my.append(dict(sport=s, event_id=eid, market_id=mid, player_id=player(s, pname), kalshi_ticker=lt, side=sd,
                           label=label, player_name=pname, market=mname, game=matchup(eid) if eid else (k_game(lt)[2]),
                           game_date=k_game(lt)[1], line=line, is_protected=prot, ask=ask, model_p=rnd(mp, 5),
                           model_p_field=msrc, cal_p=rnd(cp, 5), model_source=(msrc_txt or '')[:100] or None, result=out,
                           actual=re.match(r'-?\d+(\.\d+)?', str(g.get('expiration_value'))).group(0) if re.match(r'-?\d+(\.\d+)?( [A-Za-z ]+)?$', str(g.get('expiration_value'))) else None))
        if my:
            sp, mix = bet_sport([m['sport'] for m in my])
        else:
            mx = next((r['sports_mix'] for r in rows if isinstance(r.get('sports_mix'), dict)), {})
            sp, mix = bet_sport([sport(k) for k, v in mx.items() for _ in range(int(fnum(v) or 0))])
        placed = None
        for r in place + rec:
            for k in TS_K:
                d_ = ts(r.get(k))
                if d_ and (placed is None):
                    placed = d_
                if placed:
                    break
            if placed:
                break
        gdates = sorted(m['game_date'] for m in my if m['game_date'])
        slate = gs(place + SS + rec, ('slate_date',), lambda v: v if isinstance(v, str) and re.fullmatch(r'\d{4}-\d\d-\d\d', v) else None)
        slate = slate or (gdates[0] if gdates else None) or (pt(placed)[:10] if placed else None) or (settled_at[:10] if settled_at else None)
        # pricing
        fm = (maxpay / stake) if stake and maxpay else gs(P, ('filled_allin_mult', 'fill_multiple'))
        fair, basis = gs(corr + place + rec + SS, ('posted_mult', 'fair_mult')), 'posted_mult'
        if not fair:
            j_ = gs(place + rec, ('ask_joint', 'prod_ask'), prob)
            if j_:
                fair, basis = 1 / j_, 'ask_joint'
            elif my and len(my) > 1 and all(m['ask'] for m in my) and all(m['ask'] < 1 for m in my):
                fair, basis = 1 / math.prod(m['ask'] for m in my), 'leg_asks'
            else:
                basis = None
        ratio = (fm / fair) if fm and fair else None
        logged = gs(place + rec + SS, ('fill_to_fair', 'fill_over_fair'))
        if ratio is None and logged:
            ratio, basis = logged, 'logged_only'
        tag = gs(place + rec + SS + grades, ('ticket', 'ticket_id', 'tag'), lambda v: v if isinstance(v, str) and v and not v.startswith('real:') else None)
        cnt = collections.Counter(m['result'] for m in my)
        n_legs = int(len(my) or gs(P, ('n_legs', 'leg_count', 'size')) or 0) or None
        h, mi, vo, op = cnt['hit'], cnt['miss'], cnt['void'], cnt['open']
        if G is None and len(my) != 1:
            last = regr + SS
            last = [r for r in last if r.get('n_hit') is not None or r.get('n_hit_final') is not None][:1]
            if last:
                h = first(last[0], ('n_hit_final', 'n_hit')); mi = first(last[0], ('n_missed_final', 'n_missed', 'n_miss'))
                vo = first(last[0], ('n_void', 'n_voided_legs')); op = fnum(last[0].get('n_unfinalized'))
            elif t in tracker:
                tr = tracker[t]; h, mi, vo, op = tr.get('won'), tr.get('lost'), None, tr.get('open')
            else:
                h = mi = vo = None
                op = n_legs if result == 'open' else None
        src = gs(place + rec, ('placer', 'source'), sstr) or gs(SS, ('source',), sstr)
        src = (src or '').replace('/workspace/master-betting/', '')[:120] or None
        bid = t
        for n, m in enumerate(my, 1):
            m['bet_id'], m['leg_no'] = bid, n
        LEGS.extend(my)
        BETS.append(dict(bet_id=bid, sport=sp, sport_mix=mix, venue='kalshi', bet_type='combo' if t.startswith('KXMVE') else 'single',
            tag=tag or t.rsplit('-', 1)[-1], slate_date=slate, placed_at_pt=pt(placed) if placed else None, settled_at_pt=settled_at,
            result=result, stake_usd=rnd(stake), fee_usd=rnd(fee), max_payout_usd=rnd(maxpay), payout_usd=rnd(payout), pnl_usd=rnd(pnl),
            target_multiple=gs(corr + place + rec + SS, ('target_multiple',)), fill_multiple=rnd(fm, 2), fair_multiple=rnd(fair, 2),
            fill_vs_fair=rnd(ratio), fair_basis=basis, fill_vs_fair_logged=logged,
            model_p=g6(gs(place + rec, MOD_K[:-1] if t.startswith('KXMVE') else ('model_p',), prob)), cal_p=g6(gs(corr + place + rec, CAL_K, prob)),
            n_legs=n_legs, n_hit=h, n_miss=mi, n_void=vo, n_open=op, placed_status='confirmed', count_in_pnl=1 if pnl is not None else 0,
            prebet_verdict=gs(place + SS + rec, ('prebet_audit_verdict',), sstr),
            order_id=next((r['_oid'] for r in rows if r.get('_oid')), None), n_orders=max(1, len(orders)), source=src, legs_source=legs_src,
            ledger_rows=len(led)))
    dq('unfilled_resting_orders_excluded', 'all', 'info', skipped)

TRACK = {}

def matchup(eid):
    e = EVENTS[eid]
    f = lambda t: (TEAMS[t][1] if e['sport'] in PRO and TEAMS[t][1] else TEAMS[t][2])
    return '%s @ %s' % (f(e['away']), f(e['home']))

DRES = {'win': 'hit', 'won': 'hit', 'hit': 'hit', 'loss': 'miss', 'lost': 'miss', 'miss': 'miss', 'void': 'void', 'push': 'void'}
DMK = {'points': 'player_points', 'pts': 'player_points', 'rebounds': 'player_rebounds', 'reb': 'player_rebounds', 'assists': 'player_assists',
       'ast': 'player_assists', 'threes': 'player_threes', 'pra': 'player_points_rebounds_assists', 'goals': 'player_goals',
       'shots_on_goal': 'player_shots_on_goal', 'sog': 'player_shots_on_goal', 'anytime_td': 'player_anytime_td'}

def read_csv(p):
    with open(p, newline='', encoding='utf-8', errors='replace') as f:
        return list(csv.DictReader(f))

def dleg(l, date):
    s = sport(l.get('league') or l.get('sport'))
    raw = str(l.get('event_id') or l.get('espn_event_id') or l.get('game_id') or '')
    eid = xref_get(raw, s)
    if raw and not eid:
        UNMAPPED[('bet_legs', s, scheme_of(raw), raw)] += 1
    m = str(l.get('market') or l.get('stat') or 'unknown')
    m = DMK.get(m, m if m.startswith(('player_', 'PROP')) or DMK.get(m) else 'player_' + m.lower().replace(' ', '_'))
    mid = market(s, m)
    line = fnum(l.get('line'))
    sd = str(l.get('side') or l.get('selection') or '').lower()
    return dict(sport=s, event_id=eid, market_id=mid, player_id=player(s, l.get('player')), kalshi_ticker=None, side=sd,
                label='%s %s %s %s' % (l.get('player'), sd, l.get('line'), MARKETS[mid][1].replace('player_', '').replace('_', ' ')), player_name=l.get('player'),
                market=MARKETS[mid][1], game=matchup(eid) if eid else sstr(l.get('short') or l.get('game')),
                game_date=EVENTS[eid]['date'] if eid else (l.get('event_date') or date), line=line, is_protected=0, ask=None,
                model_p=rnd(first(l, ('model_p', 'model_prob'), prob), 5), model_p_field='model_p' if first(l, ('model_p', 'model_prob'), prob) else None,
                cal_p=rnd(first(l, ('cal_p', 'blend_p'), prob), 5), model_source=None, result=DRES.get(str(l.get('result') or '').lower(), 'open' if not l.get('result') else 'unknown'),
                actual=str(l['actual']) if l.get('actual') not in (None, '') else None)

def push_dabble(bid, tag, date, placed, settled, stake, maxpay, payout, pnl, mult, legs, n_legs, n_miss, status, src, mode, res=None):
    sp, mix = bet_sport([l['sport'] for l in legs])
    c = collections.Counter(l['result'] for l in legs)
    graded = c['hit'] + c['miss'] + c['void']
    if n_miss is not None and n_legs:
        h, mi, vo, op = n_legs - n_miss, n_miss, None, 0
    elif graded:
        h, mi, vo, op = c['hit'], c['miss'], c['void'], c['open'] + c['unknown']
    else:
        h = mi = vo = op = None
    if res is None:
        if pnl is not None:
            res = 'won' if pnl > 0 else ('lost' if pnl < 0 else 'push')
        elif graded and not op:
            res = 'won' if not c['miss'] else 'lost'
        else:
            res = 'unknown'
    for n, l in enumerate(legs, 1):
        l['bet_id'], l['leg_no'] = bid, n
    LEGS.extend(legs)
    BETS.append(dict(bet_id=bid, sport=sp, sport_mix=mix, venue='dabble', bet_type='dabble_' + (mode or 'slip'), tag=tag, slate_date=date,
        placed_at_pt=placed, settled_at_pt=settled, result=res, stake_usd=rnd(stake), fee_usd=None, max_payout_usd=rnd(maxpay),
        payout_usd=rnd(payout), pnl_usd=rnd(pnl), target_multiple=mult, fill_multiple=mult, fair_multiple=None, fill_vs_fair=None,
        fair_basis=None, fill_vs_fair_logged=None, model_p=None, cal_p=None, n_legs=n_legs or len(legs), n_hit=h, n_miss=mi, n_void=vo,
        n_open=op, placed_status=status, count_in_pnl=1 if pnl is not None else 0, prebet_verdict=None, order_id=None, n_orders=1,
        source=src, legs_source=src if legs else None, ledger_rows=None))

def build_dabble():
    graded = collections.OrderedDict()
    if have('data/real_bets/dabble_ledger.csv'):
        for r in read_csv(path('data/real_bets/dabble_ledger.csv')):
            graded.setdefault(r['slip_id'], []).append(r)
    used = set()
    pre = [k for k, v in graded.items() if v[0]['cohort'] == 'pre_window']
    for i, r in enumerate(DABBLE_RAW):
        d = pt(r.get('placed_at'))
        sid = pre[i] if i < len(pre) and graded[pre[i]][0]['player'] == (r['_legs'][0].get('player') if r['_legs'] else None) else None
        used.add(sid)
        legs = [dleg(l, d[:10]) for l in (graded[sid] if sid else r['_legs'])]
        push_dabble('dabble:' + r['id'], sid or r['id'], d[:10], d, None, fnum(r.get('stake')), fnum(r.get('potential')), None, None,
                    fnum(r.get('multiplier')), legs, len(legs), None, 'confirmed', 'data/real_entries.jsonl', r.get('mode'))
    skipped = 0
    for sid, v in graded.items():
        if sid in used:
            continue
        if v[0]['cohort'] != 'delivered':
            skipped += 1
            continue
        legs = [dleg(l, v[0]['date']) for l in v]
        push_dabble('dabble:' + sid, sid, v[0]['date'], None, None, None, None, None, None, None, legs, len(legs), None,
                    'delivered_assumed_placed', 'data/real_bets/dabble_ledger.csv', None)
    dq('dabble_non_ticket_groups_excluded', 'all', 'info', skipped, None, 'drafts, variants and candidate pools in dabble_ledger.csv')
    led = {r['entry_id']: r for r in read_csv(path('research/dabble_tracking/results_ledger.csv'))} if have('research/dabble_tracking/results_ledger.csv') else {}
    ents = []
    if have('research/live_tracker/dabble_entries.json'):
        j = json.load(open(path('research/live_tracker/dabble_entries.json')))
        ents = [dict(e, date=e.get('date') or j.get('date')) for e in j.get('entries', [])]
    done = set()
    extra = {}
    for f in sorted(glob.glob(path('research/dabble_tracking/builders/*/*/dabble_ledger.csv'))):
        try:
            tmp = collections.defaultdict(list)
            for r in read_csv(f):
                tmp[r.get('slip_id')].append(r)
            extra.update(tmp)
        except Exception:
            pass
    for e in ents + [None] * len(led):
        if e is None:
            rest = [k for k in led if k not in done]
            if not rest:
                break
            L = led[rest[0]]
            e = dict(id=rest[0], slip=rest[0], date=L['date'], stake=L['stake'], mult=L['mult'], picks=L['picks'], mode=L['mode'])
        key = e['id'] if e['id'] in led else (e.get('slip') if e.get('slip') in led else None)
        L = led.get(key, {})
        done.add(key)
        slip, legs = e.get('slip'), []
        if slip and re.fullmatch(r'[\w\-]+', str(slip)):
            f = path('research/dabble_tracking/slips/%s.json' % slip)
            raw = extra.get(slip)
            if not raw and os.path.exists(f):
                try:
                    raw = json.load(open(f)).get('legs')
                except ValueError:
                    raw = None
            legs = [dleg(l, e['date']) for l in (raw or []) if isinstance(l, dict)]
            for l in legs:
                if key and l['result'] == 'open':
                    l['result'] = 'unknown'
        stake, mult = fnum(L.get('stake') or e.get('stake')), fnum(L.get('mult') or e.get('mult'))
        placed = None
        try:
            placed = dt.datetime.strptime('%s %s' % (e['date'], e.get('entered')), '%Y-%m-%d %I:%M %p').strftime('%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
        push_dabble('dabble:' + e['id'], e.get('name') or e['id'], e['date'], placed, pt(L.get('settled_at_pt')) if L else None, stake,
                    fnum(e.get('payout')) or ((stake or 0) * (mult or 0) or None), fnum(L.get('payout')), fnum(L.get('profit')), mult, legs,
                    int(fnum(L.get('picks') or e.get('picks')) or 0), int(fnum(L['misses'])) if L.get('misses') else None,
                    'confirmed', 'research/dabble_tracking/results_ledger.csv' if L else 'research/live_tracker/dabble_entries.json', e.get('mode'))

# ================================================================== EVENTS
GL_DBS = ['data/game_lines.db', 'data/raw/gap_capture/game_lines.sqlite3', 'data/raw/gap_capture/cbb_game_lines.sqlite3']
GL_HOME, AMBIG = {}, set()

def guarded(rel, fn):
    if not have(rel):
        return
    log('load', rel, fn.__name__)
    try:
        fn(rel)
    except Exception as e:
        import traceback; traceback.print_exc()
        SOURCES[rel] = 'error: %s: %s' % (type(e).__name__, e)

def pq_rows(p, cols):
    import pyarrow.parquet as pq
    f = pq.ParquetFile(p)
    cols = [c for c in cols if c in f.schema_arrow.names]
    for b in f.iter_batches(batch_size=20000, columns=cols, use_threads=False):
        yield from b.to_pylist()

def ev_master(rel):
    c = ro(rel)
    for eid, lg, st, h, a, ha, aa, comp, hs, as_ in c.execute('select event_id,league,start_utc,home,away,home_abbr,away_abbr,completed,home_score,away_score from events').fetchall():
        s = sport(lg); H, Aw = team(s, h, ha), team(s, a, aa)
        e = add_event(s, eid, et_date(st), H, Aw, 'master.events', st)
        if comp:
            add_result(e, H, hs, as_, 'master.events')
    c.close()

def ev_snap(rel):
    c = ro(rel)
    for eid, lg, st, h, a, ha, aa in c.execute('select event_id,league,start_utc,home,away,home_abbr,away_abbr from event_snapshot').fetchall():
        s = sport(lg)
        add_event(s, eid, et_date(st), team(s, h, ha), team(s, a, aa), 'snapshots.event_snapshot', st)
    c.close()

def cbb_team(tid, disp, abbr):
    try:
        if tid is None or float(tid) <= 0:
            return None
        tid = int(float(tid))
    except (TypeError, ValueError):
        return None
    t = CBB_T.get(tid)
    if t is None:
        t = CBB_T[tid] = team('cbb', disp, abbr, tid)
    return t
CBB_T = {}

def ev_cbb(rel):
    rows = list(pq_rows(path(rel), 'game_id start_utc game_day final state home_id home_abbr home_display home_score home_h1 away_id away_abbr away_display away_score away_h1'.split()))
    rows.sort(key=lambda r: str(r['game_id']))
    for r in rows:
        H, Aw = cbb_team(r['home_id'], r['home_display'], r['home_abbr']), cbb_team(r['away_id'], r['away_display'], r['away_abbr'])
        if not H or not Aw:
            continue
        d = et_date(r['start_utc']) or str(r['game_day'])[:10]
        if d > shift(TODAY, 14):
            continue
        e = add_event('cbb', r['game_id'], d, H, Aw, 'cbb.games', r['start_utc'])
        if r.get('final'):
            add_result(e, H, r['home_score'], r['away_score'], 'cbb.games', r.get('home_h1'), r.get('away_h1'))

def ev_cbb_sched(rel):
    cols = 'game_id date status_type_completed home_id home_abbreviation home_display_name home_score away_id away_abbreviation away_display_name away_score'.split()
    horizon = shift(TODAY, 14)
    for r in pq_rows(path(rel), cols):
        d = et_date(r.get('date'))
        if not d or d > horizon or r.get('game_id') is None:
            continue
        gid = str(int(r['game_id']))
        if xref_get(gid, 'cbb'):
            continue
        H, Aw = cbb_team(r['home_id'], r['home_display_name'], r['home_abbreviation']), cbb_team(r['away_id'], r['away_display_name'], r['away_abbreviation'])
        if not H or not Aw:
            continue
        e = add_event('cbb', gid, d, H, Aw, 'cbb.schedule', r['date'])
        if r.get('status_type_completed'):
            add_result(e, H, r['home_score'], r['away_score'], 'cbb.schedule')

def ev_gl(rel):
    store = gl_store(rel)
    c = ro(rel)
    for key, sp, d, h, a, src in c.execute('select event_key,sport,game_date,home,away,source_event_id from game_events order by event_key').fetchall():
        s = sport(sp)
        H, Aw = team(s, h), team(s, a)
        extra = [(scheme_of(src), src)] if src and scheme_of(src) != 'other' else []
        e = add_event(s, key, d, H, Aw, store, sc='gameline', extra=extra)
        if e:
            GL_HOME[(rel, key)] = (s, e, H)
            if flipped(e, H):   # neutral-site rows here mix two orientations; do not import their sided values
                AMBIG.add((rel, key))
                dq('flipped_orientation_excluded', s, 'warn', 1, None, 'game_lines rows whose home/away disagree with ESPN; scores and odds from that key skipped')
    for key, hs, as_, h1h, h1a, ot in c.execute('select event_key,home_score,away_score,h1_home,h1_away,ot from game_results').fetchall():
        if (rel, key) in GL_HOME:
            s, e, H = GL_HOME[(rel, key)]
            if (rel, key) not in AMBIG:
                add_result(e, H, hs, as_, store, h1h, h1a, ot)
    c.close()

def gl_store(rel):
    return {'data/game_lines.db': 'game_lines', 'data/raw/gap_capture/game_lines.sqlite3': 'gap_capture',
            'data/raw/gap_capture/cbb_game_lines.sqlite3': 'gap_capture_cbb'}[rel]

def ev_off(rel):
    c = ro(rel)
    names = {str(g): (a, h) for g, a, h in c.execute('select game_id,away_names,home_names from team_names')}
    for gid, sp, st, a, h in c.execute('select game_id,sport,kickoff_utc,away,home from games order by kickoff_utc, game_id').fetchall():
        s = sport(sp)
        if 'TBD' in (h, a):
            continue
        ids = []
        for ab, nm in zip((h, a), reversed(names.get(str(gid), ('', '')))):
            if s in PRO:
                ids.append(team(s, ab, ab)); continue
            al = [x for x in (nm or '').split('|') if x and x != ab]
            full = max(al, key=len) if al else ab
            known = next((TALIAS[(s, slug(x))] for x in [full] + al if (s, slug(x)) in TALIAS), None)
            t = known or team(s, full, ab)
            for x in al:
                add_alias(s, x, t)
            add_alias(s, ab, t, True)
            ids.append(t)
        add_event(s, gid, et_date(st), ids[0], ids[1], 'offfeed.games', st)
    c.close()

OA_HOME = {}

def cnorm(n):
    n = re.sub(r"[.']", '', str(n).lower())
    w = n.replace('-', ' ').split()
    w = [('state' if (x == 'st' and i > 0) else 'saint' if x == 'st' else x) for i, x in enumerate(w)]
    return slug(' '.join(w))

def learn_college(rows):
    """Map college team names from another feed using normalisation, then votes from shared opponents on the same date."""
    norm = {}
    for t, v in TEAMS.items():
        if v[0] not in PRO:
            norm.setdefault((v[0], cnorm(v[2])), t)
    idx = collections.defaultdict(set)
    for e in EVENTS.values():
        if e['sport'] not in PRO and 'espn' in e['schemes'] and 'oddsapi' not in e['schemes']:
            idx[(e['sport'], e['date'], e['home'])].add(e['away']); idx[(e['sport'], e['date'], e['away'])].add(e['home'])
    rr = [(sport(sp), et_date(st), h, a) for sp, _, st, h, a in rows if sport(sp) not in PRO]
    for s, d, h, a in rr:
        for n in (h, a):
            if n and (s, cnorm(n)) in norm:
                add_alias(s, n, norm[(s, cnorm(n))])
    for _ in range(3):
        votes = collections.defaultdict(collections.Counter)
        for s, d, h, a in rr:
            for x, y in ((h, a), (a, h)):
                tx, ty = TALIAS.get((s, slug(x))), TALIAS.get((s, slug(y)))
                if tx and not ty and y and len(idx.get((s, d, tx), ())) == 1:
                    votes[(s, y)][next(iter(idx[(s, d, tx)]))] += 1
        for (s, y), c in votes.items():
            (t, n), tot = c.most_common(1)[0], sum(c.values())
            similar = str(y).split()[-1].lower() == TEAMS[t][2].split()[-1].lower() or slug(y)[:5] == slug(TEAMS[t][2])[:5]
            if n == tot and (n >= 2 or similar):
                add_alias(s, y, t)

def ev_oa(rel):
    c = ro(rel)
    rows = c.execute('select sport,event_id,commence_time,home,away from events order by commence_time,event_id').fetchall()
    c.close()
    store = 'odds_hist' if 'odds_hist' in rel else 'odds_api_historical'
    learn_college(rows)
    # first pass exact-date, then fuzzy, so a neighbour day cannot steal a match
    later = []
    for sp, eid, st, h, a in rows:
        s = sport(sp); H, Aw = team(s, h), team(s, a); d = et_date(st)
        if xref_get(eid, s) or (d and H and Aw and PAIR.get((s, d, frozenset((H, Aw))))):
            e = add_event(s, eid, d, H, Aw, store, st)
            OA_HOME[eid] = (s, e, H, h, a)
        else:
            later.append((s, eid, d, H, Aw, st, h, a))
    for s, eid, d, H, Aw, st, h, a in later:
        OA_HOME[eid] = (s, add_event(s, eid, d, H, Aw, store, st), H, h, a)

def hints_pm(rel):
    c = ro(rel)
    seen = set()
    for mid, key in c.execute("select market_id, our_event_key from map_events where venue='kalshi'").fetchall():
        g = mid.split('-')[1] if '-' in mid else ''
        k = (k_series(mid)[0], g)
        if k not in seen:
            seen.add(k)
            k_hint(mid, key, 'pm_map_events', 'pm.map_events')
    c.close()

def hints_cbb(rel):
    d = json.load(open(path(rel)))
    if isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, (int, str)):
                k_hint(k, v, 'cbb_kalshi_event_map', 'cbb.kalshi_event_map')

def hints_ladder(rel):
    c = ro(rel)
    cur = ''
    # skip-scan the (event_id, ...) index: one probe per event
    while True:
        r = c.execute('select event_id, ticker from kalshi_ladder_snapshot where event_id > ? order by event_id limit 1', (cur,)).fetchone()
        if not r:
            break
        cur = r[0]
        k_hint(r[1], r[0], 'snapshots_ladder', 'snapshots.kalshi_ladder_snapshot')
    c.close()

# ================================================================== SCHEMA
SCHEMA = """
CREATE TABLE sports(sport TEXT PRIMARY KEY, name TEXT NOT NULL, family TEXT NOT NULL, is_research_sport INTEGER NOT NULL);
CREATE TABLE sport_aliases(alias TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport));
CREATE TABLE teams(team_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), abbr TEXT, name TEXT NOT NULL, espn_team_id TEXT,
  UNIQUE(sport, team_id));
CREATE TABLE team_aliases(sport TEXT NOT NULL, alias_key TEXT NOT NULL, team_id TEXT NOT NULL, PRIMARY KEY(sport, alias_key),
  FOREIGN KEY(sport, team_id) REFERENCES teams(sport, team_id));
CREATE TABLE players(player_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), name TEXT NOT NULL);
CREATE TABLE events(event_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), event_date TEXT NOT NULL, season INTEGER NOT NULL,
  start_utc TEXT, away_team_id TEXT NOT NULL, home_team_id TEXT NOT NULL, matchup TEXT NOT NULL, completed INTEGER NOT NULL,
  in_holdout INTEGER NOT NULL, anchor_source TEXT NOT NULL,
  FOREIGN KEY(sport, away_team_id) REFERENCES teams(sport, team_id), FOREIGN KEY(sport, home_team_id) REFERENCES teams(sport, team_id));
CREATE TABLE event_xref(scheme TEXT NOT NULL CHECK(scheme IN ('espn','oddsapi','gameline','nflverse','kalshi','other')),
  source_id TEXT NOT NULL, sport TEXT NOT NULL REFERENCES sports(sport), event_id TEXT NOT NULL REFERENCES events(event_id),
  match_method TEXT NOT NULL, confidence REAL NOT NULL, source_store TEXT NOT NULL, PRIMARY KEY(scheme, sport, source_id));
CREATE TABLE markets(market_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), market TEXT NOT NULL,
  category TEXT NOT NULL, is_protected INTEGER NOT NULL);
CREATE TABLE kalshi_series(series TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport),
  market_id TEXT NOT NULL REFERENCES markets(market_id), is_protected INTEGER NOT NULL);
CREATE TABLE results(event_id TEXT PRIMARY KEY REFERENCES events(event_id), sport TEXT NOT NULL REFERENCES sports(sport),
  event_date TEXT NOT NULL, away_score REAL NOT NULL, home_score REAL NOT NULL, winner TEXT NOT NULL CHECK(winner IN ('home','away','tie')),
  winner_team_id TEXT REFERENCES teams(team_id), total_points REAL NOT NULL, home_h1 REAL, away_h1 REAL, overtime INTEGER,
  in_holdout INTEGER NOT NULL, source_store TEXT NOT NULL);
CREATE TABLE odds_quotes(quote_id INTEGER PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport),
  event_id TEXT NOT NULL REFERENCES events(event_id), event_date TEXT NOT NULL, market_id TEXT NOT NULL REFERENCES markets(market_id),
  player_id TEXT REFERENCES players(player_id), book TEXT, selection TEXT NOT NULL, line REAL, price_american REAL,
  implied_prob REAL, phase TEXT NOT NULL, quoted_at_utc TEXT, price_assumed INTEGER, source_store TEXT NOT NULL);
CREATE TABLE model_predictions(prediction_id INTEGER PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport),
  event_id TEXT REFERENCES events(event_id), source_event_id TEXT, event_date TEXT, market_id TEXT REFERENCES markets(market_id),
  player_id TEXT REFERENCES players(player_id), player_name TEXT, market TEXT, selection TEXT NOT NULL, line REAL, model TEXT,
  model_p REAL CHECK(model_p IS NULL OR (model_p>=0 AND model_p<=1)), cal_p REAL, market_p REAL, projected_mean REAL,
  kalshi_ticker TEXT, predicted_at_utc TEXT, status TEXT, actual REAL, outcome INTEGER, in_holdout INTEGER NOT NULL,
  source_store TEXT NOT NULL, source_row TEXT);
CREATE TABLE bets(bet_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), sport_mix TEXT,
  venue TEXT NOT NULL CHECK(venue IN ('kalshi','dabble')), bet_type TEXT NOT NULL, tag TEXT, slate_date TEXT,
  placed_at_pt TEXT, settled_at_pt TEXT,
  result TEXT NOT NULL CHECK(result IN ('won','lost','void','push','cashed_out','settled','open','unknown')),
  stake_usd REAL, fee_usd REAL, max_payout_usd REAL, payout_usd REAL, pnl_usd REAL, target_multiple REAL, fill_multiple REAL,
  fair_multiple REAL, fill_vs_fair REAL, fair_basis TEXT, fill_vs_fair_logged REAL, model_p REAL, cal_p REAL,
  n_legs INTEGER, n_hit INTEGER, n_miss INTEGER, n_void INTEGER, n_open INTEGER, placed_status TEXT NOT NULL,
  count_in_pnl INTEGER NOT NULL, prebet_verdict TEXT, order_id TEXT, n_orders INTEGER, source TEXT, legs_source TEXT, ledger_rows INTEGER);
CREATE TABLE bet_legs(bet_id TEXT NOT NULL REFERENCES bets(bet_id), leg_no INTEGER NOT NULL, sport TEXT NOT NULL REFERENCES sports(sport),
  event_id TEXT REFERENCES events(event_id), market_id TEXT REFERENCES markets(market_id), player_id TEXT REFERENCES players(player_id),
  game_date TEXT, game TEXT, label TEXT, player_name TEXT, market TEXT, side TEXT, line REAL, is_protected INTEGER,
  ask REAL, model_p REAL, model_p_field TEXT, cal_p REAL, model_source TEXT,
  result TEXT NOT NULL CHECK(result IN ('hit','miss','void','open','unknown')), actual TEXT, kalshi_ticker TEXT,
  PRIMARY KEY(bet_id, leg_no));
CREATE TABLE unmapped_ids(context TEXT NOT NULL, sport TEXT NOT NULL, scheme TEXT NOT NULL, source_id TEXT NOT NULL, n_rows INTEGER NOT NULL,
  PRIMARY KEY(context, sport, scheme, source_id));
CREATE TABLE data_quality(check_name TEXT NOT NULL, sport TEXT NOT NULL, severity TEXT NOT NULL, n INTEGER, total INTEGER, pct REAL, detail TEXT);
CREATE TABLE build_info(key TEXT PRIMARY KEY, value TEXT);
"""
BET_COLS = [m for m in re.findall(r'(\w+) (?:TEXT|REAL|INTEGER)', SCHEMA.split('CREATE TABLE bets(')[1].split('CREATE TABLE')[0])]
LEG_COLS = re.findall(r'(\w+) (?:TEXT|REAL|INTEGER)', SCHEMA.split('CREATE TABLE bet_legs(')[1].split('CREATE TABLE')[0])
INDEXES = """
CREATE INDEX ix_events_sport_date ON events(sport, event_date);
CREATE INDEX ix_events_date ON events(event_date);
CREATE INDEX ix_xref_event ON event_xref(event_id);
CREATE INDEX ix_results_sport_date ON results(sport, event_date);
CREATE INDEX ix_players_name ON players(sport, name);
CREATE INDEX ix_odds_event ON odds_quotes(event_id, market_id);
CREATE INDEX ix_odds_sport_date ON odds_quotes(sport, event_date);
CREATE INDEX ix_odds_player ON odds_quotes(player_id) WHERE player_id IS NOT NULL;
CREATE INDEX ix_pred_event ON model_predictions(event_id);
CREATE INDEX ix_pred_sport_date ON model_predictions(sport, event_date);
CREATE INDEX ix_pred_player ON model_predictions(player_id) WHERE player_id IS NOT NULL;
CREATE INDEX ix_pred_ticker ON model_predictions(kalshi_ticker) WHERE kalshi_ticker IS NOT NULL;
CREATE INDEX ix_bets_date ON bets(slate_date);
CREATE INDEX ix_bets_sport ON bets(sport, slate_date);
CREATE INDEX ix_legs_sport ON bet_legs(sport, game_date);
CREATE INDEX ix_legs_event ON bet_legs(event_id);
CREATE INDEX ix_legs_ticker ON bet_legs(kalshi_ticker);
CREATE INDEX ix_legs_player ON bet_legs(player_id);
"""
PNL_VIEW = """SELECT slate_date AS date, sport, count(*) AS bets,
  sum(result='won') AS won, sum(result='lost') AS lost, sum(result='cashed_out') AS cashed_out, sum(result='open') AS open,
  round(coalesce(sum(CASE WHEN count_in_pnl THEN stake_usd END),0),2) AS settled_stake_usd,
  round(coalesce(sum(CASE WHEN count_in_pnl THEN payout_usd END),0),2) AS returned_usd,
  round(coalesce(sum(CASE WHEN count_in_pnl THEN pnl_usd END),0),2) AS pnl_usd,
  round(coalesce(sum(CASE WHEN result='open' THEN stake_usd END),0),2) AS open_stake_usd,
  sum(count_in_pnl=0 AND result!='open') AS bets_without_pnl
  FROM bets WHERE %s GROUP BY slate_date, sport"""

def views(db):
    db.execute('CREATE VIEW v_daily_pnl AS ' + PNL_VIEW % '1' + ' ORDER BY slate_date DESC, sport')
    db.execute("""CREATE VIEW v_pnl_by_sport AS SELECT sport, venue, count(*) bets, sum(result='won') won, sum(result='lost') lost,
      sum(result='cashed_out') cashed_out, round(sum(CASE WHEN count_in_pnl THEN stake_usd END),2) settled_stake_usd,
      round(sum(CASE WHEN count_in_pnl THEN pnl_usd END),2) pnl_usd FROM bets GROUP BY sport, venue ORDER BY pnl_usd DESC""")
    db.execute("""CREATE VIEW v_bets_with_legs AS SELECT b.slate_date, b.tag, b.venue, b.result AS bet_result, b.stake_usd, b.pnl_usd,
      l.* FROM bet_legs l JOIN bets b USING(bet_id)""")
    db.execute("""CREATE VIEW v_leg_hit_rate AS SELECT sport, market, side, CASE WHEN coalesce(model_p,ask)>=0.95 THEN '95+'
      WHEN coalesce(model_p,ask)>=0.9 THEN '90-95' WHEN coalesce(model_p,ask)>=0.85 THEN '85-90' WHEN coalesce(model_p,ask)>=0.8 THEN '80-85'
      WHEN coalesce(model_p,ask) IS NULL THEN 'none' ELSE '<80' END AS band, count(*) graded, sum(result='hit') hits,
      round(avg(result='hit'),4) hit_rate, round(avg(model_p),4) avg_model_p, round(avg(ask),4) avg_ask
      FROM (SELECT * FROM bet_legs WHERE result IN ('hit','miss') GROUP BY coalesce(kalshi_ticker, bet_id||':'||leg_no), side)
      GROUP BY 1,2,3,4""")
    db.execute("""CREATE VIEW v_events AS SELECT e.event_id, e.sport, e.event_date, e.matchup, e.start_utc, r.away_score, r.home_score,
      (SELECT group_concat(source_id) FROM event_xref x WHERE x.event_id=e.event_id AND scheme='espn') espn_id,
      (SELECT group_concat(source_id) FROM event_xref x WHERE x.event_id=e.event_id AND scheme='oddsapi') oddsapi_id,
      (SELECT group_concat(source_id) FROM event_xref x WHERE x.event_id=e.event_id AND scheme='gameline') gameline_key,
      (SELECT group_concat(source_id) FROM event_xref x WHERE x.event_id=e.event_id AND scheme='kalshi') kalshi_key,
      (SELECT group_concat(source_id) FROM event_xref x WHERE x.event_id=e.event_id AND scheme='nflverse') nflverse_id
      FROM events e LEFT JOIN results r USING(event_id)""")
    db.execute("""CREATE VIEW v_event_coverage AS SELECT sport, count(*) events, min(event_date) first_date, max(event_date) last_date,
      sum(completed) completed FROM events GROUP BY sport""")
    present = [r[0] for r in db.execute("select sport from sports where is_research_sport=1 and sport in (select distinct sport from events union select distinct sport from bet_legs union select distinct sport from model_predictions)")]
    for s in present:
        for t in ('teams', 'players', 'events', 'event_xref', 'markets', 'results', 'odds_quotes', 'model_predictions', 'bets', 'bet_legs'):
            db.execute("CREATE VIEW %s_%s AS SELECT * FROM %s WHERE sport='%s'" % (s, t, t, s))
        db.execute("CREATE VIEW %s_research_predictions AS SELECT * FROM model_predictions WHERE sport='%s' AND in_holdout=0" % (s, s))
    return present

# ================================================================== FACTS
def implied(p):
    if p is None or p == 0:
        return None
    if p >= 100:
        return round(100 / (p + 100), 5)
    if p <= -100:
        return round(-p / (-p + 100), 5)
    return None

OQ = 'INSERT INTO odds_quotes(sport,event_id,event_date,market_id,player_id,book,selection,line,price_american,implied_prob,phase,quoted_at_utc,price_assumed,source_store) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)'
BUF = []

def q(s, e, mid, pid, book, sel, line, price, phase, at, store, assum=None, imp=None):
    price = fnum(price)
    line = fnum(line)
    if price is None and imp is None and line is None:
        return
    BUF.append((s, e, EVENTS[e]['date'], mid, pid, book, sel, line, price, imp if imp is not None else implied(price), phase, at, assum, store))
    if len(BUF) > 20000:
        flush()

def flush():
    DB.executemany(OQ, BUF)
    BUF.clear()

def ts_norm(v):
    if not v:
        return None
    v = str(v)
    if v.endswith('Z') and len(v) == 20:
        return v
    if v.endswith('+00:00'):
        return v[:19] + 'Z'
    return utc(v)

PQ_ = 'INSERT INTO model_predictions(sport,event_id,source_event_id,event_date,market_id,player_id,player_name,market,selection,line,model,model_p,cal_p,market_p,projected_mean,kalshi_ticker,predicted_at_utc,status,actual,outcome,in_holdout,source_store,source_row) VALUES(' + ','.join('?' * 23) + ')'

def clip01(v):
    v = fnum(v)
    return v if v is not None and 0 <= v <= 1 else None

def seed_players(rel):
    c = ro(rel)
    for lg, pl in c.execute('select distinct league, player from forecasts').fetchall():
        player(sport(lg), pl)
    c.close()

def pred_forecasts(rel):
    c = ro(rel)
    out = []
    for i, model, lg, ev, pl, mk, line, p, mean, nv, at, st, act, y, status in chunks(c, 'forecasts', 'id,model,league,event_id,player,market,line,prob,mean,nv_prob,locked_at,start_utc,actual,y,status', step=20000):
        s = sport(lg); e = xref_get(ev, s)
        if not e:
            UNMAPPED[('model_predictions', s, scheme_of(ev), str(ev))] += 1
        d = EVENTS[e]['date'] if e else et_date(st)
        mid = market(s, mk)
        out.append((s, e, str(ev), d, mid, player(s, pl), pl, MARKETS[mid][1], 'over', fnum(line), model, clip01(p), None, clip01(nv),
                    fnum(mean), None, ts_norm(at), status, fnum(act), y, holdout(d), 'master.forecasts', str(i)))
        if len(out) > 20000:
            DB.executemany(PQ_, out); out.clear()
    DB.executemany(PQ_, out)
    c.close()

def pred_sidecar(rel):
    latest, other, n = {}, collections.Counter(), 0
    for i, r in jsonl(rel):
        n += 1
        t = r.get('ticker')
        if not isinstance(t, str) or (r.get('model_p') is None and r.get('cal_p') is None):
            other[str(r.get('kind'))] += 1
            continue
        g, d, _ = k_game(t)
        KSEEN.add(t)
        s = k_series(t)[0] or sport(r.get('sport'))
        if r.get('game_id') and re.fullmatch(r'40\d{7}', str(r['game_id'])):
            k_hint(t, r['game_id'], 'sidecar', 'leg_prob_sidecar')
        at = utc(r.get('computed_at') or r.get('captured_at')) or ''
        tip = utc(r.get('tip')) or 'z'
        k = (t, norm_side(r.get('side')) or '?')
        pre = at <= tip
        old = latest.get(k)
        if old is None or (pre, at) >= (old[0], old[1]):
            latest[k] = (pre, at, s, d, r.get('model_p'), r.get('cal_p'), r.get('ask'), str(r.get('source') or 'sidecar')[-80:], t)
    SIDE.update(latest)
    dq('sidecar_snapshots_collapsed', 'all', 'info', n, n, 'kept latest pre-tip snapshot per ticker+side (%d); skipped %s' % (len(latest), dict(other)))
SIDE = {}

def write_sidecar():
    out = []
    for (t, sd), (pre, at, s, d, mp, cp, ask, src, _) in sorted(SIDE.items()):
        e = k_event(t)
        if not e:
            UNMAPPED[('model_predictions', s, 'kalshi', k_game(t)[0] or t)] += 1
        mid = k_market(t)[0]
        if MARKETS[mid][0] != s:
            mid = market(s, MARKETS[mid][1])
        d = EVENTS[e]['date'] if e else d
        parts = t.split('-')
        pn = GPLAYER.get(t)
        if not pn and MARKETS[mid][2] == 'prop':
            pn = GCODE.get(pcode(t)) or resolve_player(s, t)
        ln, _ = describe(s, t, MARKETS[mid][1], pn, None, None)
        out.append((s, e, k_game(t)[0], d, mid, player(s, pn), pn, MARKETS[mid][1], sd, ln, src,
                    clip01(mp), clip01(cp), clip01(ask), None, t, at or None, 'pregame' if pre else 'post_tip', None, None, holdout(d), 'leg_prob_sidecar', None))
    DB.executemany(PQ_, out)
    SIDE.clear()

GL_SEEN = set()

def odds_gl(rel):
    store = gl_store(rel)
    c = ro(rel)
    # collapse repeated captures: earliest 'open', latest 'close', latest other observation
    agg = {}
    n = 0
    for key, book, mk, line, hp, ap_, op, up, io, ic, at, assum, cst in chunks(c, 'game_lines',
            'event_key,book_or_source,market,line,home_price,away_price,over_price,under_price,is_open,is_close,fetched_at,price_assumed,closing_status', step=40000):
        n += 1
        ph = 'close' if ic else 'open' if io else ('close_unverified' if 'close' in (cst or '') else 'latest')
        g = GL_HOME.get((rel, key))
        if g and (rel, key) in AMBIG:
            continue
        if not g:
            UNMAPPED[('odds_quotes', sport(key.split(':')[0]), 'gameline', key)] += 1
            continue
        k = (g[1], book, mk, ph)
        if k in GL_SEEN:
            continue
        o = agg.get(k)
        at = at or ''
        if o is None or (at < o[0] if ph == 'open' else at >= o[0]):
            agg[k] = (at, g, line, hp, ap_, op, up, assum)
    c.close()
    GL_SEEN.update(agg)
    for (e, book, mk, ph), (at, (s, _, H), line, hp, ap_, op, up, assum) in sorted(agg.items(), key=lambda x: (x[0][0], str(x[0][1]), str(x[0][2]), x[0][3])):
        mid = market(s, mk); m = MARKETS[mid][1]; at = ts_norm(at)
        if m == 'total' or (op is not None or up is not None):
            q(s, e, mid, None, book, 'over', line, op, ph, at, store, assum); q(s, e, mid, None, book, 'under', line, up, ph, at, store, assum)
        else:
            line = fnum(line)
            if flipped(e, H):
                hp, ap_ = ap_, hp; line = -line if line is not None else None
            if m == 'moneyline':
                line = None
            q(s, e, mid, None, book, 'home', line, hp, ph, at, store, assum)
            q(s, e, mid, None, book, 'away', (-line if line is not None else None), ap_, ph, at, store, assum)
    flush()
    dq('game_lines_collapsed_' + store, 'all', 'info', len(agg), n, 'distinct (event, book, market, phase) kept out of source rows')

def odds_cbb(rel):
    cols = 'game_id book phase home_spread away_spread home_spread_odds away_spread_odds home_ml away_ml total over_odds under_odds fetched_at'.split()
    for r in pq_rows(path(rel), cols):
        e = xref_get(r['game_id'], 'cbb')
        if not e:
            UNMAPPED[('odds_quotes', 'cbb', 'espn', str(r['game_id']))] += 1; continue
        b, ph, at = r.get('book'), 'close' if r.get('phase') in (None, 'explicit_close') else str(r['phase']), utc(r.get('fetched_at'))
        sp, ml, to = market('cbb', 'spread'), market('cbb', 'moneyline'), market('cbb', 'total')
        st = 'cbb.closing_lines'
        q('cbb', e, sp, None, b, 'home', r.get('home_spread'), r.get('home_spread_odds'), ph, at, st)
        q('cbb', e, sp, None, b, 'away', r.get('away_spread'), r.get('away_spread_odds'), ph, at, st)
        q('cbb', e, ml, None, b, 'home', None, r.get('home_ml'), ph, at, st)
        q('cbb', e, ml, None, b, 'away', None, r.get('away_ml'), ph, at, st)
        q('cbb', e, to, None, b, 'over', r.get('total'), r.get('over_odds'), ph, at, st)
        q('cbb', e, to, None, b, 'under', r.get('total'), r.get('under_odds'), ph, at, st)
    flush()

def odds_hist(rel):
    c = ro(rel)
    # one snapshot per (event, book, market, player): the latest at or before commence
    hold, cur = collections.OrderedDict(), None
    def emit():
        for (s, e, mk, pl, book), (at, line, o, u, d_) in hold.items():
            mid, pid = market(s, mk), player(s, pl)
            if o is not None: q(s, e, mid, pid, book, 'over', line, o, 'close', ts_norm(at), 'odds_hist')
            if u is not None: q(s, e, mid, pid, book, 'under', line, u, 'close', ts_norm(at), 'odds_hist')
        hold.clear()
    cur_rows = c.execute('select sport,event_id,commence_time,home,away,snapshot_ts,book,market,player,line,over_price,under_price from prop_lines order by event_id,book,market,player,snapshot_ts')
    for sp, ev, ct, h, a, at, book, mk, pl, line, o, u in cur_rows:
        if ev != cur:
            emit(); cur = ev
            info = OA_HOME.get(ev)
            if not info:
                s = sport(sp); H = team(s, h)
                info = (s, add_event(s, ev, et_date(ct), H, team(s, a), 'odds_hist', ct), H)
        s, e = info[0], info[1]
        if not e:
            UNMAPPED[('odds_quotes', s, 'oddsapi', ev)] += 1; continue
        k = (s, e, mk, pl, book)
        if at <= ct or k not in hold:
            hold[k] = (at, line, o, u, None)
    emit(); flush(); c.close()

def odds_recent(rel):
    c = ro(rel)
    hi = c.execute('select max(id) from quotes').fetchone()[0] or 0
    lo = max(0, hi - (600000 if A.lite else A.recent_quotes))
    agg = {}
    for ev, lg, book, mk, sel, line, price, ask, pl, at in chunks(c, 'quotes', 'event_id,league,book,market,selection,line,price,ask,player,fetched_at', 'pregame=1', 50000, lo, hi):
        agg[(ev, lg, book, mk, pl or '', sel, line)] = (price, ask, at)
    c.close()
    for (ev, lg, book, mk, pl, sel, line), (price, ask, at) in sorted(agg.items(), key=lambda x: tuple(str(v) for v in x[0])):
        s = sport(lg); e = xref_get(ev, s)
        if not e:
            UNMAPPED[('odds_quotes', s, scheme_of(ev), str(ev))] += 1; continue
        q(s, e, market(s, mk), player(s, pl), book, str(sel), line, price, 'latest_pregame', ts_norm(at), 'master.quotes', None, prob(ask))
    flush()
    dq('master_quotes_window', 'all', 'info', hi - lo, hi, 'latest pregame quote per (event,book,market,player,line,selection) from the newest %d source rows' % (hi - lo))

PQ_BOOKS = {'pinnacle', 'draftkings', 'fanduel', 'betmgm', 'williamhill_us'}

def odds_parquet(rel):
    """Closing game lines from the Odds API historical Parquet harvest, five major books, cached incrementally."""
    try:
        import pyarrow.parquet
    except ImportError:
        SOURCES[rel] = 'skipped (pyarrow not installed)'; return
    cc = sqlite3.connect(os.path.join(CACHE, 'odds_api_close_v1.sqlite'))
    cc.execute('create table if not exists done(f primary key)')
    cc.execute('create table if not exists o(ev,book,mk,oc,pt,price,at,home,away)')
    done = {r[0] for r in cc.execute('select f from done')}
    want = {}
    for f in sorted(glob.glob(path(rel) + '/targets/*/game_snapshot_targets.parquet')):
        for r in pq_rows(f, ['sport', 'event_id', 'role', 'snapshot_ts']):
            if r['role'] == 'close' and r['snapshot_ts']:
                want.setdefault((r['sport'], r['snapshot_ts']), set()).add(r['event_id'])
    n = 0
    t_end, left = time.time() + A.parquet_budget, 0
    cols = ['event_id', 'bookmaker', 'market', 'outcome', 'point', 'price', 'home_team', 'away_team']
    for (sp, st), evs in sorted(want.items(), key=lambda x: x[0][1], reverse=True):   # newest first
        k = 'sport=%s/snap_%s.parquet' % (sp, re.sub('[-:]', '', st))
        f = path(rel) + '/game_snapshots/' + k
        if k in done:
            continue
        if time.time() > t_end:   # the rest is picked up by the next rebuild
            left += 1; continue
        if not os.path.exists(f):
            continue
        tb = pyarrow.parquet.read_table(f, columns=cols, use_threads=False,
                filters=[('event_id', 'in', sorted(evs)), ('bookmaker', 'in', sorted(PQ_BOOKS)), ('market', 'in', ['h2h', 'spreads', 'totals'])])
        cc.executemany('insert into o values(?,?,?,?,?,?,?,?,?)', [(*r[:6], st, *r[6:]) for r in zip(*(tb.column(c).to_pylist() for c in cols))])
        cc.execute('insert into done values(?)', (k,))
        n += 1
        if n % 500 == 0:
            cc.commit()
    cc.commit()
    dq('odds_api_snapshots_pending', 'all', 'info', left, len(want), 'snapshots left for later rebuilds by --parquet-budget')
    for ev, b, mk, oc, line, price, at, h, a in cc.execute('select * from o order by ev,book,mk,oc,at desc'):
        e = xref_get(ev, None, 'oddsapi')
        if not e:
            UNMAPPED[('odds_quotes', 'unknown', 'oddsapi', ev)] += 1; continue
        s = EVENTS[e]['sport']
        if mk == 'totals':
            sel = str(oc).lower()
        else:
            if oc not in (h, a):
                continue
            info = OA_HOME.get(ev)
            home_flip = flipped(e, info[2]) if info and info[2] else False
            sel = 'home' if (oc == h) != home_flip else 'away'
        q(s, e, market(s, mk), None, b, sel, line, price, 'close', at, 'odds_api_historical')
    flush(); cc.close()

# ================================================================== QUALITY + MAIN
COUNTS = {}

def one(sql, *a):
    return DB.execute(sql, a).fetchone()[0] or 0

def quality():
    tables = [r[0] for r in DB.execute("select name from sqlite_master where type='table' and name!='data_quality' order by name")]
    COUNTS.update({t: one('select count(*) from %s' % t) for t in tables})
    for t, n in COUNTS.items():
        dq('rows_' + t, 'all', 'info', n)
    fk = DB.execute('PRAGMA foreign_key_check').fetchall()
    dq('foreign_key_orphans', 'all', 'error' if fk else 'ok', len(fk), None, 'PRAGMA foreign_key_check clean')
    if fk:
        raise SystemExit('FK violations: %r' % fk[:10])
    for t in ('odds_quotes', 'model_predictions', 'bet_legs', 'event_xref', 'results'):
        n = one("select count(*) from %s x join events e using(event_id) where e.sport!=x.sport" % t)
        dq('cross_sport_links_' + t, 'all', 'error' if n else 'ok', n)
        if n:
            raise SystemExit('cross-sport links in ' + t)
    for t in ('model_predictions', 'bet_legs'):
        for s, n, tot in DB.execute('select sport, sum(event_id is null), count(*) from %s group by sport' % t).fetchall():
            dq('unmapped_event_' + t, s, 'warn' if n else 'ok', n, tot, 'rows kept with event_id NULL')
    for ctx, sch, n, r in DB.execute('select context, scheme, count(*), sum(n_rows) from unmapped_ids group by 1,2').fetchall():
        dq('unmapped_ids_%s_%s' % (ctx, sch), 'all', 'warn', n, None, '%d distinct ids, %d affected rows; see table unmapped_ids' % (n, r))
    for sch, m, n in DB.execute('select scheme, match_method, count(*) from event_xref group by 1,2').fetchall():
        dq('xref_%s_%s' % (sch, m), 'all', 'info', n)
    for s, n in DB.execute("""select a.sport, count(*) from events a join events b on a.sport=b.sport and a.event_date=b.event_date
            and a.home_team_id=b.home_team_id and a.event_id<b.event_id and a.anchor_source!=b.anchor_source group by 1""").fetchall():
        dq('possible_duplicate_events', s, 'warn', n, None, 'same home team on the same date from different sources, left unmerged')
    dq('score_conflicts_between_sources', 'all', 'warn' if CONFLICTS else 'ok', len(CONFLICTS), len(RESULTS),
       '; '.join('%s: kept %g-%g [%s], other %g-%g [%s]' % (e, o[1], o[0], o[2], n[1], n[0], n[2]) for e, o, n in CONFLICTS[:8]))
    today = dt.datetime.now(PT).date().isoformat()
    checks = (('missing_stake', 'stake_usd is null', 'warn', ''),
            ('settled_missing_pnl', "result!='open' and pnl_usd is null", 'warn', 'excluded from $ P&L'),
            ('stale_open', "result='open' and slate_date<'%s'" % shift(today, -2), 'warn', 'open ticket older than 2 days'),
            ('no_legs', 'bet_id not in (select bet_id from bet_legs)', 'warn', ''),
            ('missing_fill_vs_fair', 'fill_vs_fair is null', 'info', ''),
            ('fill_vs_fair_gt_1_5', 'fill_vs_fair>1.5', 'warn', 'execution audit treats >1.5 as suspect'),
            ('missing_joint_prob', 'model_p is null and cal_p is null', 'info', ''),
            ('missing_placed_at', 'placed_at_pt is null', 'info', ''),
            ('unknown_sport', "sport='unknown'", 'warn', ''),
            ('pnl_mismatch', "abs(payout_usd-stake_usd-pnl_usd)>0.05 and result!='cashed_out'", 'warn', ''),
            ('won_with_missed_leg', "result='won' and n_miss>0", 'warn', ''))
    for v in ('kalshi', 'dabble'):
        tot = one('select count(*) from bets where venue=?', v)
        if not tot:
            continue
        for name, cond, sev, det in checks:
            if v == 'dabble' and name in ('missing_fill_vs_fair', 'fill_vs_fair_gt_1_5', 'missing_joint_prob', 'won_with_missed_leg'):
                continue
            n = one('select count(*) from bets where venue=? and (%s)' % cond, v)
            dq('bets_%s_%s' % (v, name), 'all', sev if n else 'ok', n, tot, det)
    tot = COUNTS['bet_legs']
    for name, cond in (('missing_model_p', 'model_p is null'), ('missing_ask', 'ask is null and kalshi_ticker is not null'),
                       ('no_readable_label', 'label is null'), ('result_open_or_unknown', "result in ('open','unknown')"),
                       ('prop_without_player', "player_id is null and market_id in (select market_id from markets where category='prop')")):
        dq('legs_' + name, 'all', 'info', one('select count(*) from bet_legs where ' + cond), tot)
    for k, v in SOURCES.items():
        if v != 'ok':
            dq('source_unavailable', 'all', 'error' if v.startswith('error') else 'info', 1, None, '%s: %s' % (k, v))
    agg = collections.OrderedDict()
    for c, s, sev, n, t, d in DQ:
        k = (c, s, sev, d if c == 'source_unavailable' else '')
        if k in agg:
            o = agg[k]
            agg[k] = (o[0] + n, t, o[2] if d in o[2] else (o[2] + '; ' + d)[:600])
        else:
            agg[k] = (n, t, d)
    DB.executemany('insert into data_quality values(?,?,?,?,?,?,?)',
        [(c, s, sev, n, t, round(100.0 * n / t, 2) if t else None, d) for (c, s, sev, _), (n, t, d) in agg.items()])

def write_report(fn, built):
    L = ['# Clean DB data-quality report', '', 'Built %s PT. Database: %s (%.1f MB).' % (built, A.out, os.path.getsize(A.out) / 1e6), '',
         '## Row counts', '', '| Table | Rows |', '|---|---:|']
    L += ['| %s | %s |' % (t, format(n, ',')) for t, n in COUNTS.items()]
    L += ['', '## Event coverage by sport', '', '| Sport | Events | First | Last | Final |', '|---|---:|---|---|---:|']
    L += ['| %s | %s | %s | %s | %s |' % r for r in DB.execute('select * from v_event_coverage')]
    L += ['', '## Crosswalk coverage (IDs per scheme)', '', '| Sport | espn | oddsapi | gameline | nflverse | kalshi | events with 2+ schemes |', '|---|---:|---:|---:|---:|---:|---:|']
    for (s,) in DB.execute('select distinct sport from event_xref order by 1').fetchall():
        c = dict(DB.execute('select scheme,count(*) from event_xref where sport=? group by 1', (s,)).fetchall())
        m = one('select count(*) from (select event_id from event_xref where sport=? group by 1 having count(distinct scheme)>1)', s)
        L.append('| %s | %s | %d |' % (s, ' | '.join(str(c.get(k, 0)) for k in ('espn', 'oddsapi', 'gameline', 'nflverse', 'kalshi')), m))
    L += ['', '## Checks', '', '| Severity | Check | Sport | n | of | Detail |', '|---|---|---|---:|---:|---|']
    for c, s, sev, n, t, d in DB.execute("select check_name,sport,severity,n,total,detail from data_quality where check_name not like 'rows_%' order by case severity when 'error' then 0 when 'warn' then 1 when 'ok' then 2 else 3 end, check_name, sport"):
        L.append('| %s | %s | %s | %s | %s | %s |' % (sev, c, s, n, '' if t is None else t, (d or '').replace('|', '/')[:400]))
    with open(fn + '.tmp', 'w') as f:
        f.write('\n'.join(L) + '\n')
    os.replace(fn + '.tmp', fn)

def main():
    global DB
    t0 = time.time()
    os.makedirs(CACHE, exist_ok=True)
    lock = open(A.out + '.lock', 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit('another build is running')
    if shutil.disk_usage(CACHE).free < 4 * 2**30 and not A.lite:
        raise SystemExit('less than 4 GiB free at output location')
    wait_mem()
    tmp = A.out + '.building'
    if os.path.exists(tmp):
        os.remove(tmp)
    log('load ledgers')
    load_ledgers()
    guarded('data/master.db', ev_master)
    guarded('data/snapshots.db', ev_snap)
    guarded('data/cbb/games.parquet', ev_cbb)
    for f in sorted(glob.glob(path('data/cbb') + '/schedule_*.parquet'))[-1:]:
        guarded('data/cbb/' + os.path.basename(f), ev_cbb_sched)
    for g in GL_DBS:
        guarded(g, ev_gl)
    guarded('research/offfeed_edges/data/offfeed.db', ev_off)
    guarded('data/odds_hist.db', ev_oa)
    guarded('data/odds_api_historical/checkpoint.sqlite', ev_oa)
    guarded('data/cbb/kalshi_event_map.json', hints_cbb)
    guarded('data/snapshots.db', hints_ladder)
    guarded('data/pm.db', hints_pm)
    guarded('data/leg_prob_sidecar.jsonl', pred_sidecar)
    for (s, g) in sorted(KHINT):
        pre = next((p for p, x in SERIES if x == s), None)
        k_event('%sGAME-%s' % (pre, g))
    learn_kcodes()
    KMISS.clear()
    guarded('data/master.db', seed_players)
    log('build bets')
    build_kalshi()
    build_dabble()
    LEDG.clear(); FILES.clear()
    DB = sqlite3.connect(tmp)
    os.environ['SQLITE_TMPDIR'] = CACHE
    DB.executescript("PRAGMA temp_store_directory='%s'; " % CACHE + 'PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA foreign_keys=OFF; PRAGMA cache_size=-64000; PRAGMA temp_store=FILE;' + SCHEMA)
    guarded('data/master.db', pred_forecasts)
    write_sidecar()
    wait_mem()
    guarded('data/master.db', odds_recent)
    flush()
    if not A.lite:
        for g in GL_DBS:
            guarded(g, odds_gl)
        guarded('data/cbb/closing_lines.parquet', odds_cbb)
        guarded('data/odds_hist.db', odds_hist)
        guarded('data/odds_api_historical', odds_parquet)
    flush()
    log('write dimensions')
    X = DB.executemany
    X('insert into sports values(?,?,?,?)', [(s, n, f, 0 if s in ('multi', 'unknown') else 1) for s, (n, f) in SPORTS.items()])
    al = dict(SPORT_ALIAS); al.update({k: v for k, v in SEEN_ALIAS.items() if k})
    X('insert into sport_aliases values(?,?)', sorted(al.items()))
    X('insert into teams values(?,?,?,?,?)', [(k, *v) for k, v in sorted(TEAMS.items())])
    X('insert into team_aliases values(?,?,?)', [(s, a, t) for (s, a), t in sorted(TALIAS.items())])
    X('insert into players values(?,?,?)', [(k, *v) for k, v in sorted(PLAYERS.items())])
    X('insert into markets values(?,?,?,?,?)', [(k, *v) for k, v in sorted(MARKETS.items())])
    X('insert into kalshi_series values(?,?,?,?)', [(ser, s, mid, p) for mid, ser, s, p in sorted(KSERIES.values())])
    X('insert into events values(?,?,?,?,?,?,?,?,?,?,?)', [(k, e['sport'], e['date'], season_of(e['sport'], e['date']), e['start'], e['away'], e['home'],
        matchup(k), int(k in RESULTS), holdout(e['date']), e['store']) for k, e in sorted(EVENTS.items())])
    X('insert into event_xref values(?,?,?,?,?,?,?)', [(sc, src.split('|', 1)[1] if sc == 'kalshi' else src, *v) for (sc, src), v in XREF.items()])
    R = []
    for k, (h, a, st, hh, ha, ot) in sorted(RESULTS.items()):
        e = EVENTS[k]
        w = 'home' if h > a else 'away' if a > h else 'tie'
        R.append((k, e['sport'], e['date'], a, h, w, None if w == 'tie' else e[w], h + a, hh, ha, ot, holdout(e['date']), st))
    X('insert into results values(?,?,?,?,?,?,?,?,?,?,?,?,?)', R)
    ins = lambda t, cols, rows: X('insert into %s(%s) values(%s)' % (t, ','.join(cols), ','.join('?' * len(cols))), [tuple(r[c] for c in cols) for r in rows])
    ins('bets', BET_COLS, sorted(BETS, key=lambda b: (b['slate_date'] or '', b['placed_at_pt'] or '', b['bet_id']), reverse=True))
    for l in LEGS:
        if l['result'] not in ('hit', 'miss', 'void', 'open', 'unknown'):
            l['result'] = 'unknown'
    ins('bet_legs', LEG_COLS, LEGS)
    X('insert into unmapped_ids values(?,?,?,?,?)', [(*k, n) for k, n in sorted(UNMAPPED.items())])
    DB.commit()
    log('index')
    DB.executescript(INDEXES)
    views(DB)
    built = dt.datetime.now(PT).strftime('%Y-%m-%d %H:%M')
    X('insert into build_info values(?,?)', [('built_at_pt', built), ('mode', 'lite' if A.lite else 'full'), ('holdout_start', HOLDOUT_START),
        ('tracker_generated_at', str(TRACK.get('at'))), ('build_seconds', str(int(time.time() - t0)))] + [('source:' + k, v) for k, v in SOURCES.items()])
    quality()
    for t in ('events', 'event_xref', 'bets', 'bet_legs'):
        DB.execute('ANALYZE ' + t)
    DB.execute('PRAGMA user_version=1')
    DB.commit()
    DB.close()
    errs = [k for k, v in SOURCES.items() if v.startswith('error')]
    if errs and os.environ.get('CLEAN_DB_STRICT') and os.path.exists(A.out):
        raise SystemExit('source errors, keeping previous DB: %s' % errs)
    os.replace(tmp, A.out)
    DB = sqlite3.connect('file:%s?mode=ro' % A.out, uri=True)
    write_report(A.report or os.path.join(os.path.dirname(os.path.abspath(A.out)), 'DATA_QUALITY.md'), built)
    DB.close()
    log('done', A.out, '%.1f MB' % (os.path.getsize(A.out) / 1e6), json.dumps(COUNTS))

if __name__ == '__main__':
    main()
