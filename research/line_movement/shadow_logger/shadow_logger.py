#!/usr/bin/env python3
"""Shadow quote logger (Line Movement Watcher). Multi-night daemon, Dec 8-21 2026 (PT).

Writes ONLY to files in this folder (shadow_quotes.db = NEW sqlite, WAL, append-only tables; shadow_logger.log; state.json).
Reads (read-only): data/real_kalshi_combos.jsonl, research/line_movement/clv/clv_ledger.csv, data/snapshots.db news_event (mode=ro).
Network: Kalshi public market data (GET only, no auth), free public book JSON (FanDuel, DraftKings, Pinnacle guest), ESPN/NHL/NBA public files.
Firecrawl: fallback ONLY inside +-15 min release windows, <=1 scrape per league per minute, exponential backoff, credits logged. No cap (Blaine, Dec 8).
No Odds API, no paid APIs, no order endpoints, no keys other than the public frontend parameter FanDuel's own website sends (same default the repo uses).
"""
import os, sys, re, json, time, sqlite3, signal, fcntl, subprocess, hashlib, traceback, random, shutil
import urllib.request, urllib.error, datetime as dt, collections
from zoneinfo import ZoneInfo
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
DB = os.path.join(HERE, 'shadow_quotes.db')
LOG = os.path.join(HERE, 'shadow_logger.log')
PID = os.path.join(HERE, 'shadow_logger.pid')
LOCK = os.path.join(HERE, 'shadow_logger.lock')
STATE = os.path.join(HERE, 'state.json')
STATUS = os.path.join(HERE, 'STATUS.md')
FC_LOG = os.path.join(HERE, 'firecrawl_credits.jsonl')
PT = ZoneInfo('America/Los_Angeles'); ET = ZoneInfo('America/New_York'); UTC = dt.timezone.utc

FIRST_NIGHT, LAST_NIGHT = '2026-12-08', '2026-12-21'      # PT dates, 14 nights
HARD_END = dt.datetime(2026, 12, 22, 12, 0, tzinfo=UTC).timestamp()   # failsafe
LEAD = 3 * 3600                 # Kalshi capture starts T-3h
TIP_GRACE = 60                  # stop Kalshi capture at tip+60s
WINDOW = 15 * 60                # book capture +-15 min around releases
TICK = 60
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
UA = {'User-Agent': 'Mozilla/5.0 (shadow-logger research; read-only)', 'Accept': 'application/json'}
FD_AK = os.environ.get('FD_PUBLIC_KEY', 'FhMFpcPWXMeyZxOx')   # same public default the repo's feeds/__init__.py uses
MAX_TICKERS_PER_NIGHT = 1600
MIN_FREE_BYTES = 250 * 1024 * 1024
# --- v2 (Dec 10 2026, Kalshi Market Scout; prereg_2026-12-10_sweep21_shadow_booklead_addendum2.md change 1) ---
# Window-start Kalshi capture: when a news window links to a game (same rule as analyze_book_lead_v2: tip in
# [anchor-1h, anchor+6h], team token match or no-token window), every tracked ticker of that game is polled from then
# to tip+60s, and an in-memory 30-min look-back of that game's game/line tickers is dumped from window start.
# The original T-3h capture is unchanged; this only adds rows.
EXT_HORIZON = 6 * 3600          # link games tipping <= anchor+6h (and >= anchor-1h)
KBUF_SECS = 30 * 60             # Kalshi look-back buffer (memory only) for not-yet-live game/line tickers
KBUF_KINDS = ('game', 'line')
MAX_BUF_REQ = 30                # <= 3000 buffered tickers per tick
EXT_MIN_FREE = 1024 ** 3        # extension (buffer + extra polls) pauses below 1 GB free; base capture keeps running
NICK = {'nba': dict(ATL='hawks', BKN='nets', BOS='celtics', CHA='hornets', CHI='bulls', CLE='cavaliers', DAL='mavericks', DEN='nuggets', DET='pistons', GSW='warriors', HOU='rockets', IND='pacers', LAC='clippers', LAL='lakers', MEM='grizzlies', MIA='heat', MIL='bucks', MIN='timberwolves', NOP='pelicans', NYK='knicks', OKC='thunder', ORL='magic', PHI='76ers', PHX='suns', POR='trail blazers', SAC='kings', SAS='spurs', TOR='raptors', UTA='jazz', WAS='wizards'),
        'nhl': dict(ANA='ducks', BOS='bruins', BUF='sabres', CAR='hurricanes', CBJ='blue jackets', CGY='flames', CHI='blackhawks', COL='avalanche', DAL='stars', DET='red wings', EDM='oilers', FLA='panthers', LA='kings', MIN='wild', MTL='canadiens', NJ='devils', NSH='predators', NYI='islanders', NYR='rangers', OTT='senators', PHI='flyers', PIT='penguins', SEA='kraken', SJ='sharks', STL='blues', TB='lightning', TOR='maple leafs', UTA='mammoth', VAN='canucks', VGK='golden knights', WPG='jets', WSH='capitals')}
SERIES = {  # sport: {series: kind}
    'nba': {'KXNBAGAME': 'game', 'KXNBASPREAD': 'line', 'KXNBATOTAL': 'line', 'KXNBATEAMTOTAL': 'line', 'KXNBAPTS': 'prop', 'KXNBAREB': 'prop', 'KXNBAAST': 'prop', 'KXNBA3PT': 'prop', 'KXNBAPRA': 'prop'},
    'nhl': {'KXNHLGAME': 'game', 'KXNHLSPREAD': 'line', 'KXNHLTOTAL': 'line', 'KXNHLPTS': 'prop', 'KXNHLGOAL': 'prop', 'KXNHLAST': 'prop', 'KXNHLSOG': 'prop'},
    'ncaab': {'KXNCAAMBGAME': 'game', 'KXNCAAMBSPREAD': 'line', 'KXNCAAMBTOTAL': 'line'},
}
SERIES_SPORT = {s: sp for sp, d in SERIES.items() for s in d}
SERIES_KIND = {s: k for d in SERIES.values() for s, k in d.items()}
FD_PAGE = {'nba': 'nba', 'nhl': 'nhl', 'ncaab': 'ncaab'}
DK_LEAGUE = {'nba': '42648', 'nhl': '42133'}            # NCAAB league id not found (documented)
PIN_LEAGUE = {'nba': 487, 'nhl': 1456, 'ncaab': 493}
ESPN_PATH = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'ncaab': 'basketball/mens-college-basketball'}
STOP = False

def now(): return time.time()
def iso(t): return dt.datetime.fromtimestamp(t, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
def pt_str(t): return dt.datetime.fromtimestamp(t, PT).strftime('%Y-%m-%d %I:%M %p PT')
def pt_date(t): return dt.datetime.fromtimestamp(t, PT).strftime('%Y-%m-%d')
def parse_iso(s):
    s = s.replace('Z', '+00:00')
    if '.' in s:
        a, b = s.split('.', 1); frac = re.match(r'\d+', b).group(0); rest = b[len(frac):]
        s = a + '.' + frac[:6].ljust(6, '0') + rest
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None: d = d.replace(tzinfo=UTC)
    return d.timestamp()

def log(msg):
    line = f'{iso(now())} {msg}'
    try:
        with open(LOG, 'a') as f: f.write(line + '\n')
        if os.path.getsize(LOG) > 20_000_000: os.rename(LOG, LOG + '.1')
    except Exception: pass

# ---------------------------------------------------------------- http with per-host backoff
class Backoff:
    def __init__(self): self.until = {}; self.fails = collections.Counter(); self.req_times = collections.defaultdict(list)
    def ok_to_call(self, host): return now() >= self.until.get(host, 0)
    def fail(self, host, code=None):
        self.fails[host] += 1
        base = 60 if code in (429, 403) else 20
        d = min(900, base * (2 ** min(self.fails[host] - 1, 5))) * (0.8 + 0.4 * random.random())
        self.until[host] = now() + d; log(f'backoff {host} code={code} fails={self.fails[host]} wait={int(d)}s')
    def success(self, host): self.fails[host] = 0; self.until.pop(host, None)
BO = Backoff()
_last_req = {}
def http(url, host, timeout=25, raw=False, headers=None, min_gap=0.22):
    """GET with rate pacing + backoff. Returns (data, status, resp_headers) ; data None on failure."""
    if not BO.ok_to_call(host): return None, 'backoff', {}
    gap = now() - _last_req.get(host, 0)
    if gap < min_gap: time.sleep(min_gap - gap)
    _last_req[host] = now()
    try:
        req = urllib.request.Request(url, headers={**UA, **(headers or {})})
        r = urllib.request.urlopen(req, timeout=timeout)
        b = r.read(); h = {k.lower(): v for k, v in r.getheaders()}
        BO.success(host)
        return (b if raw else json.loads(b)), 200, h
    except urllib.error.HTTPError as e:
        if e.code in (429, 403, 500, 502, 503, 504): BO.fail(host, e.code)
        return None, e.code, {}
    except Exception as e:
        BO.fail(host, None); return None, str(e)[:60], {}

# ---------------------------------------------------------------- db
SCHEMA = """
create table if not exists meta_ticker(tid integer primary key, ticker text unique, series text, sport text, kind text, event_ticker text, tip_utc text, tip_ts integer, night text, priced integer, title text, strike text, first_seen text);
create table if not exists kalshi_quotes(ts integer, tid integer, yes_bid real, yes_ask real, no_bid real, no_ask real, yes_bid_size real, yes_ask_size real, last_price real, volume real, volume_24h real, open_interest real, status text);
create index if not exists ix_kq on kalshi_quotes(tid, ts);
create table if not exists poll_log(ts integer, what text, n integer, requests integer, secs real, errors integer, note text);
create table if not exists news_events(id integer primary key autoincrement, detect_ts integer, publish_ts integer, publish_quality text, source text, sport text, team text, player text, kind text, old text, new text, detail text, window_id integer);
create table if not exists windows(id integer primary key autoincrement, sport text, tokens text, anchor_ts integer, start_ts integer, end_ts integer, source text, news_id integer);
create table if not exists book_quotes(ts integer, src_age integer, book text, sport text, home text, away text, start_utc text, kind text, mkey text, side text, points real, price real, flag text);
create index if not exists ix_bq on book_quotes(sport, ts);
create table if not exists fc_credits(ts integer, night text, tag text, credits real, ok integer);
create table if not exists kalshi_ext(id integer primary key autoincrement, ts integer, game_key text, sport text, window_id integer, ext_start integer, tip_ts integer, n_tickers integer, buffer_rows integer, note text);
"""
def db():
    c = sqlite3.connect(DB, timeout=30); c.execute('pragma journal_mode=wal'); c.execute('pragma synchronous=normal'); c.executescript(SCHEMA); return c

def free_bytes(): return shutil.disk_usage(HERE).free

# ---------------------------------------------------------------- state
def load_state():
    try: return json.load(open(STATE))
    except Exception: return {}
def save_state(s):
    tmp = STATE + '.tmp'; json.dump(s, open(tmp, 'w')); os.replace(tmp, STATE)

# ---------------------------------------------------------------- Kalshi
def dollars(x):
    try: return None if x in (None, '') else float(x)
    except Exception: return None

def priced_tickers():
    """Tickers we price/bet: today's+future date codes in combos jsonl and clv ledger (read-only; plain file reads)."""
    out = set(); pat = re.compile(r'KX[A-Z0-9]+-2[0-9][A-Z]{3}\d\d[A-Z0-9]*-[A-Z0-9.\-]+')
    try:
        with open(os.path.join(REPO, 'data', 'real_kalshi_combos.jsonl'), errors='ignore') as f:
            for ln in f:
                if '26DEC' not in ln: continue
                for t in pat.findall(ln):
                    if '26DEC' in t and t.split('-')[0] in SERIES_SPORT: out.add(t)
    except Exception as e: log(f'priced combos read fail {e}')
    try:
        import csv
        with open(os.path.join(REPO, 'research', 'line_movement', 'clv', 'clv_ledger.csv')) as f:
            for r in csv.DictReader(f):
                k = r.get('event_key', '')
                if r.get('platform') == 'kalshi' and k.startswith('KX') and '26DEC' in k and k.split('-')[0] in SERIES_SPORT: out.add(k)
    except Exception as e: log(f'priced ledger read fail {e}')
    return out

def strike_of(m):
    t = m['ticker']; return t.rsplit('-', 1)[-1]

def discover(conn, tracked, priced):
    """Find open Kalshi markets for tonight/next 36h; add to tracked (never removes). Returns number added."""
    t0 = now(); added = 0; nreq = 0
    cands = collections.defaultdict(list)
    for series, kind in SERIES_KIND.items():
        cursor = ''; pages = 0
        while pages < 4:
            url = f'{KALSHI}/markets?series_ticker={series}&status=open&limit=1000' + (f'&cursor={cursor}' if cursor else '')
            d, st, _ = http(url, 'kalshi', min_gap=0.25); nreq += 1; pages += 1
            if not d: break
            for m in d.get('markets', []):
                try: tip = parse_iso(m['occurrence_datetime']) - 3 * 3600
                except Exception: continue
                if not (t0 - 3600 <= tip <= t0 + 36 * 3600): continue
                if tip + TIP_GRACE < t0: continue
                bid, ask = dollars(m.get('yes_bid_dollars')), dollars(m.get('yes_ask_dollars'))
                mid = (bid + ask) / 2 if bid is not None and ask is not None and ask > 0 else None
                is_pr = m['ticker'] in priced
                sp = SERIES_SPORT[series]
                if kind == 'game': keep = True
                elif is_pr: keep = True
                elif mid is None or (bid or 0) <= 0: keep = False
                elif kind == 'prop': keep = 0.30 <= mid <= 0.97
                else: keep = 0.30 <= mid <= 0.85
                if keep: cands[(m['event_ticker'], series)].append((m, tip, mid, is_pr, kind, sp))
            cursor = d.get('cursor') or ''
            if not cursor: break
    # per event+series cap on non-priced spread/total lines: 5 strikes closest to 50%
    night_cnt = collections.Counter(v['night'] for v in tracked.values())
    flat = []
    for (ev, series), lst in cands.items():
        if SERIES_KIND[series] == 'line':
            keepers = [x for x in lst if x[3]]
            rest = sorted([x for x in lst if not x[3]], key=lambda x: abs((x[2] or .5) - .5))[:5]
            lst = keepers + rest
        flat += lst
    flat.sort(key=lambda x: (not x[3], x[4] != 'game', abs((x[2] if x[2] is not None else .5) - .5)))
    for m, tip, mid, is_pr, kind, sp in flat:
        tk = m['ticker']
        night = pt_date(tip)
        if tk in tracked:
            if is_pr and not tracked[tk]['priced']: tracked[tk]['priced'] = 1
            continue
        if not (FIRST_NIGHT <= night <= LAST_NIGHT): continue
        if night_cnt[night] >= MAX_TICKERS_PER_NIGHT and not is_pr: continue
        cur = conn.execute('select tid from meta_ticker where ticker=?', (tk,)).fetchone()
        if cur: tid = cur[0]
        else:
            conn.execute('insert into meta_ticker(ticker,series,sport,kind,event_ticker,tip_utc,tip_ts,night,priced,title,strike,first_seen) values(?,?,?,?,?,?,?,?,?,?,?,?)',
                         (tk, tk.split('-')[0], sp, kind, m['event_ticker'], iso(tip), int(tip), night, int(is_pr), (m.get('title') or '')[:120] + ' | ' + (m.get('yes_sub_title') or '')[:60], strike_of(m), iso(now())))
            tid = conn.execute('select tid from meta_ticker where ticker=?', (tk,)).fetchone()[0]
        tracked[tk] = dict(tid=tid, tip=int(tip), sport=sp, kind=kind, night=night, priced=int(is_pr), event=m['event_ticker'], title=(m.get('title') or '')[:120])
        night_cnt[night] += 1; added += 1
    conn.commit()
    conn.execute('insert into poll_log values(?,?,?,?,?,?,?)', (int(t0), 'discover', added, nreq, round(now() - t0, 2), 0, f'tracked={len(tracked)}')); conn.commit()
    return added

def kalshi_fetch(keys, tids):
    """GET markets?tickers= in batches of 100; returns (rows, nreq, errs). Rows match kalshi_quotes columns."""
    rows = []; nreq = 0; errs = 0
    for i in range(0, len(keys), 100):
        chunk = keys[i:i + 100]
        d, st, _ = http(f'{KALSHI}/markets?tickers={",".join(chunk)}&limit=1000', 'kalshi', min_gap=0.25); nreq += 1
        ts = int(now())
        if not d: errs += 1; continue
        for m in d.get('markets', []):
            tid = tids.get(m['ticker'])
            if tid is None: continue
            rows.append((ts, tid, dollars(m.get('yes_bid_dollars')), dollars(m.get('yes_ask_dollars')), dollars(m.get('no_bid_dollars')), dollars(m.get('no_ask_dollars')),
                         dollars(m.get('yes_bid_size_fp')), dollars(m.get('yes_ask_size_fp')), dollars(m.get('last_price_dollars')), dollars(m.get('volume_fp')),
                         dollars(m.get('volume_24h_fp')), dollars(m.get('open_interest_fp')), m.get('status')))
    return rows, nreq, errs

def kalshi_poll(conn, active, note=''):
    """active: list of (ticker, tid). Batches of 100 via markets?tickers=."""
    t0 = now()
    tids = dict(active)
    rows, nreq, errs = kalshi_fetch(list(tids), tids)
    if rows: conn.executemany('insert into kalshi_quotes values(?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
    conn.execute('insert into poll_log values(?,?,?,?,?,?,?)', (int(t0), 'kalshi', len(rows), nreq, round(now() - t0, 2), errs, note))
    conn.commit()
    return len(rows), errs

# ----- v2: window-start extension
def game_key(v): return v['sport'] + ':' + v['event'].split('-', 1)[-1]

def team_labels(tk, v):
    """Lower-case labels for a game-kind ticker: NBA/NHL nickname from the ticker suffix (analyzer v2 map) + Kalshi title team ('X wins')."""
    out = set(); code = tk.rsplit('-', 1)[-1]
    nk = NICK.get(v['sport'], {}).get(code)
    if nk: out.add(nk)
    ttl = norm((v.get('title') or '').split(' | ')[0].replace(' wins', '').replace(' Wins', ''))
    if len(ttl) >= 4: out.add(ttl)
    return out

def ext_games_for_windows(tracked, windows, t):
    """-> {game_key: (window, [(ticker, tid)...])} for windows active at t (first matching window per game)."""
    games = {}
    for tk, v in tracked.items():
        if v['tip'] + TIP_GRACE < t: continue
        g = games.setdefault(game_key(v), dict(sport=v['sport'], tip=v['tip'], labels=set(), tickers=[]))
        g['tickers'].append((tk, v['tid'])); g['tip'] = min(g['tip'], v['tip'])
        if v['kind'] == 'game': g['labels'] |= team_labels(tk, v)
    out = {}
    for w in sorted(windows, key=lambda w: w['start']):
        if not (w['start'] <= t <= w['end']): continue
        for gk, g in games.items():
            if gk in out or g['sport'] != w['sport'] or not (w['anchor'] - 3600 <= g['tip'] <= w['anchor'] + EXT_HORIZON): continue
            if w['tokens'] and not any(l in tok for l in g['labels'] for tok in w['tokens']): continue
            out[gk] = (w, g['tickers'], g['tip'])
    return out

def ext_link(conn, books, tracked, st, kbuf):
    """Mark newly window-linked games for live capture and dump their look-back buffer rows (ts >= window start)."""
    ext = st.setdefault('ext_games', {}); t = now(); added = 0
    for gk, (w, tickers, tip) in ext_games_for_windows(tracked, books.windows, t).items():
        if gk in ext: continue
        ext[gk] = int(w['start'])
        rows = [r for _, tid in tickers for r in kbuf.get(tid, ()) if r[0] >= w['start']]
        if rows: conn.executemany('insert into kalshi_quotes values(?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
        conn.execute('insert into kalshi_ext(ts,game_key,sport,window_id,ext_start,tip_ts,n_tickers,buffer_rows,note) values(?,?,?,?,?,?,?,?,?)',
                     (int(t), gk, w['sport'], w['id'], int(w['start']), int(tip), len(tickers), len(rows), 'tokens=' + json.dumps(w['tokens'])[:80]))
        log(f'EXT {gk} window={w["id"]} start={iso(w["start"])} tip={iso(tip)} tickers={len(tickers)} buffer_rows={len(rows)}')
        added += 1
    if added: conn.commit()
    # forget games past tip
    for gk in [k for k in ext if not any(game_key(v) == k and v['tip'] + TIP_GRACE >= t - 3600 for v in tracked.values())]: ext.pop(gk, None)
    return added

def ext_active(tracked, st, base_keys, t):
    ext = st.get('ext_games') or {}
    if not ext: return []
    return [(k, v['tid']) for k, v in tracked.items() if k not in base_keys and ext.get(game_key(v)) is not None and ext[game_key(v)] <= t <= v['tip'] + TIP_GRACE]

def kbuf_poll(conn, tracked, kbuf, sports, live_keys, t):
    """Memory-only look-back: game/line tickers of `sports` tipping within EXT_HORIZON that are not polled live."""
    cand = sorted(((k, v) for k, v in tracked.items() if v['sport'] in sports and v['kind'] in KBUF_KINDS and k not in live_keys and t < v['tip'] <= t + EXT_HORIZON),
                  key=lambda x: x[1]['tip'])[:MAX_BUF_REQ * 100]
    keep = {v['tid'] for _, v in cand}
    for tid in [x for x in kbuf if x not in keep]: kbuf.pop(tid, None)
    if not cand: return 0, 0
    t0 = now(); tids = {k: v['tid'] for k, v in cand}
    rows, nreq, errs = kalshi_fetch(list(tids), tids)
    for r in rows: kbuf[r[1]].append(r)
    for dq in kbuf.values():
        while dq and dq[0][0] < t - KBUF_SECS: dq.popleft()
    conn.execute('insert into poll_log values(?,?,?,?,?,?,?)', (int(t0), 'kalshi_buf', len(rows), nreq, round(now() - t0, 2), errs, f'memory only; tickers={len(cand)}'))
    return len(rows), nreq

# ---------------------------------------------------------------- books
def amer(dec):
    try:
        dec = float(dec)
        if dec <= 1: return None
        return round((dec - 1) * 100) if dec >= 2 else round(-100 / (dec - 1))
    except Exception: return None

class BookState:
    def __init__(self):
        self.last = {}                      # (book,sport,home,away,kind,mkey,side) -> (price,points,ts_written)
        self.buffer = collections.defaultdict(lambda: collections.deque())   # book -> deque[(ts,rows)] last 20 min
        self.fd_events = {}                 # sport -> {eventId: (home,away,start)}
        self.pin_match = {}; self.pin_match_ts = {}
        self.pin_next = collections.defaultdict(float)

def norm(s): return re.sub(r'[^a-z0-9 ]', '', (s or '').lower())

def fd_parse_league(d, sport):
    """-> (rows, events{eventId:(home,away,start)}) main lines only (ML, handicap, total)."""
    a = d.get('attachments', {}); mk = a.get('markets', {}); rows = []; events = {}
    for m in mk.values():
        mt = m.get('marketType', '')
        if mt == 'MONEY_LINE': kind, mname = 'game', 'ml'
        elif mt.startswith('MATCH_HANDICAP'): kind, mname = 'game', 'spread'
        elif mt in ('TOTAL_POINTS_(OVER/UNDER)',) or mt.startswith('TOTAL_GOALS'): kind, mname = 'game', 'total'
        else: continue
        if m.get('marketStatus') != 'OPEN' or m.get('inPlay'): continue
        rs = m.get('runners', [])
        if len(rs) != 2: continue
        home = next((r['runnerName'] for r in rs if r.get('result', {}).get('type') == 'HOME'), None)
        away = next((r['runnerName'] for r in rs if r.get('result', {}).get('type') == 'AWAY'), None)
        eid = m['eventId']
        if mname in ('ml', 'spread'):
            if home and away: events.setdefault(eid, [home, away, m.get('marketTime')])
        for r in rs:
            odds = r.get('winRunnerOdds', {}).get('americanDisplayOdds', {}).get('americanOddsInt')
            if odds is None: continue
            typ = r.get('result', {}).get('type', '')
            side = {'HOME': 'home', 'AWAY': 'away', 'OVER': 'over', 'UNDER': 'under'}.get(typ, norm(r.get('runnerName')))
            rows.append((eid, m.get('marketTime'), kind, mname, side, r.get('handicap') if mname != 'ml' else None, odds))
    return rows, events

def fd_parse_event(d):
    """event-page props: every OPEN market/runner -> generic rows."""
    mk = d.get('attachments', {}).get('markets', {}); rows = []
    for m in mk.values():
        if m.get('marketStatus') != 'OPEN' or m.get('inPlay'): continue
        for r in m.get('runners', []):
            odds = r.get('winRunnerOdds', {}).get('americanDisplayOdds', {}).get('americanOddsInt')
            if odds is None: continue
            rows.append(('prop', (m.get('marketType', '') + '|' + m.get('marketName', ''))[:90], str(r.get('runnerName'))[:60], r.get('handicap'), odds))
    return rows

def dk_parse(d):
    ev = {e['id']: e for e in d.get('events', [])}; mk = {m['id']: m for m in d.get('markets', [])}; rows = []; events = {}
    for e in ev.values():
        parts = e.get('participants', [])
        home = next((p['name'] for p in parts if p.get('venueRole') == 'Home'), None); away = next((p['name'] for p in parts if p.get('venueRole') == 'Away'), None)
        events[e['id']] = (home, away, e.get('startEventDate'))
    for s in d.get('selections', []):
        m = mk.get(s.get('marketId')); 
        if not m: continue
        nm = m.get('name', '')
        mname = 'ml' if nm == 'Moneyline' else 'spread' if nm in ('Spread', 'Puck Line') else 'total' if nm == 'Total' else None
        if not mname: continue
        e = events.get(m['eventId'])
        if not e: continue
        side = {'Home': 'home', 'Away': 'away', 'Over': 'over', 'Under': 'under'}.get(s.get('outcomeType'), None)
        if not side: continue
        price = amer(s.get('trueOdds'))
        if price is None: continue
        rows.append((m['eventId'], e[2], 'game', mname, side, s.get('points') if mname != 'ml' else None, price))
    return rows, events

class Books:
    def __init__(self, conn, st):
        self.c = conn; self.bs = BookState(); self.windows = []   # dicts
        self.fc_fail = collections.defaultdict(int); self.fc_next = collections.defaultdict(float); self.fc_last_call = collections.defaultdict(float)
        self.pin_meta = {}; self.pin_meta_ts = {}
        self.stats = collections.Counter()
        for w in conn.execute('select id,sport,tokens,anchor_ts,start_ts,end_ts from windows where end_ts>?', (int(now()),)):
            self.windows.append(dict(id=w[0], sport=w[1], tokens=json.loads(w[2]), anchor=w[3], start=w[4], end=w[5]))

    # ----- windows
    def active_windows(self, sport=None):
        t = now(); return [w for w in self.windows if w['start'] <= t <= w['end'] and (sport is None or w['sport'] == sport)]
    def game_in_window(self, sport, home, away, t=None):
        t = t or now()
        for w in self.windows:
            if w['sport'] != sport or not (w['start'] <= t <= w['end']): continue
            if not w['tokens']: return True
            h = norm(home) + ' ' + norm(away)
            if any(tok in h for tok in w['tokens']): return True
        return False
    def open_window(self, sport, tokens, publish_ts, detect_ts, source, news_id):
        anchor = publish_ts if publish_ts and abs(detect_ts - publish_ts) < 3600 else detect_ts
        start = anchor - WINDOW; end = max(anchor, detect_ts) + WINDOW
        tokens = sorted({norm(t) for t in tokens if t and len(norm(t)) >= 3})
        names = ' '.join(norm(x) for e in self.bs.fd_events.get(sport, {}).values() for x in e[:2])
        if tokens and names and not any(any(w in names for w in tok.split() if len(w) >= 4) or tok in names for tok in tokens): tokens = []   # unmatched team label -> all games of that sport
        cur = self.c.execute('insert into windows(sport,tokens,anchor_ts,start_ts,end_ts,source,news_id) values(?,?,?,?,?,?,?)', (sport, json.dumps(tokens), int(anchor), int(start), int(end), source, news_id))
        w = dict(id=cur.lastrowid, sport=sport, tokens=tokens, anchor=anchor, start=start, end=end); self.windows.append(w)
        self.c.execute('update news_events set window_id=? where id=?', (w['id'], news_id)); self.c.commit()
        n = self.dump_buffer(w)
        log(f'WINDOW {w["id"]} {sport} tokens={tokens} anchor={iso(anchor)} end={iso(end)} buffer_rows={n}')
        return w
    def dump_buffer(self, w):
        # rows: (src_age, sport, home, away, start, kind, mkey, side, points, price)
        ins = [(int(ts), r[0], book, r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], 'buffer')
               for book, dq in self.bs.buffer.items() for ts, rows in dq if ts >= w['start'] for r in rows
               if r[1] == w['sport'] and (not w['tokens'] or any(t in norm(r[2]) + ' ' + norm(r[3]) for t in w['tokens']))]
        self.c.executemany('insert into book_quotes values(?,?,?,?,?,?,?,?,?,?,?,?,?)', ins); self.c.commit()
        return len(ins)

    # ----- writing
    def emit(self, ts, age, book, sport, home, away, start, rows_in, in_window, buffer_book=None):
        """rows_in: iterable of (kind,mkey,side,points,price). Writes changed rows (+10-min heartbeat) or all rows in a window."""
        out = []; buf = []
        for kind, mkey, side, points, price in rows_in:
            rec = (age, sport, home, away, start, kind, mkey, side, points, price)
            if buffer_book is not None: buf.append(rec)
            k = (book, sport, home, away, kind, mkey, side); prev = self.bs.last.get(k)
            if in_window or prev is None or prev[0] != price or prev[1] != points or ts - prev[2] >= 600:
                out.append((int(ts), age, book, sport, home, away, start, kind, mkey, side, points, price, 'window' if in_window else 'poll'))
                self.bs.last[k] = (price, points, ts)
        if out: self.c.executemany('insert into book_quotes values(?,?,?,?,?,?,?,?,?,?,?,?,?)', out)
        if buffer_book is not None and buf:
            dq = self.bs.buffer[buffer_book]; dq.append((ts, buf))
        return len(out)
    def trim_buffer(self):
        cut = now() - 22 * 60
        for dq in self.bs.buffer.values():
            while dq and dq[0][0] < cut: dq.popleft()

    # ----- sources
    def poll_fd(self, sport, soon_games):
        d, st, h = http(f'https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId={FD_PAGE[sport]}&pbHorizontal=false&timezone=America/New_York&_ak={FD_AK}', 'fanduel', timeout=30, min_gap=1.0)
        ts = now(); age = int(h.get('age', 0) or 0) if h else None
        if d is None:
            self.stats['fd_fail'] += 1
            return self.firecrawl_fallback(sport)
        rows, events = fd_parse_league(d, sport); self.bs.fd_events[sport] = events
        by = collections.defaultdict(list)
        for eid, start, kind, mname, side, pts, price in rows: by[eid].append((kind, mname, side, pts, price))
        n = 0
        for eid, rr in by.items():
            e = events.get(eid)
            if not e or not e[2]: continue
            home, away, start = e
            try: stt = parse_iso(start)
            except Exception: continue
            if not (soon_games.get(sport, {}) and (stt - 3 * 3600 - 300 <= ts <= stt + 120) or self.game_in_window(sport, home, away)): continue
            n += self.emit(ts, age, 'fanduel', sport, home, away, start, rr, self.game_in_window(sport, home, away), buffer_book='fanduel')
        self.stats['fd_rows'] += n
        self.c.commit()
    def poll_fd_props(self, sport):
        """In-window only: FanDuel event pages (props tabs) for games touched by an active window. <=1 req/s, <=10 reqs/min."""
        events = self.bs.fd_events.get(sport, {}); ts = now(); reqs = 0
        for eid, (home, away, start) in events.items():
            if not self.game_in_window(sport, home, away): continue
            try:
                if parse_iso(start) < ts - 60: continue
            except Exception: continue
            tabs = self.fd_tabs(sport, eid)
            for tab in tabs[:5]:
                if reqs >= 10 or not BO.ok_to_call('fanduel'): return
                d, st, h = http(f'https://sbapi.nj.sportsbook.fanduel.com/api/event-page?eventId={eid}&tab={tab}&_ak={FD_AK}&timezone=America/New_York', 'fanduel', timeout=30, min_gap=1.0); reqs += 1
                if d is None: continue
                age = int(h.get('age', 0) or 0)
                n = self.emit(time.time(), age, 'fanduel', sport, home, away, start, fd_parse_event(d), True)
                self.stats['fd_prop_rows'] += n
            self.c.commit()
    def fd_tabs(self, sport, eid):
        ck = ('tabs', sport)
        if ck in self.pin_meta and now() - self.pin_meta_ts.get(ck, 0) < 6 * 3600: return self.pin_meta[ck]
        d, st, h = http(f'https://sbapi.nj.sportsbook.fanduel.com/api/event-page?eventId={eid}&_ak={FD_AK}&timezone=America/New_York', 'fanduel', timeout=30, min_gap=1.0)
        tabs = []
        if d:
            for t in d.get('layout', {}).get('tabs', {}).values():
                title = t.get('title', '')
                if re.search(r'player|goals|points|assists|shots|goalies|rebounds|threes', title, re.I) and not re.search(r'period|quarter|half|parlay|same game', title, re.I):
                    tabs.append(re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-'))
        if not tabs: tabs = {'nba': ['player-points', 'player-rebounds', 'player-assists', 'player-threes'], 'nhl': ['goals', 'points-assists', 'shots', 'goalies']}.get(sport, [])
        self.pin_meta[ck] = tabs; self.pin_meta_ts[ck] = now(); return tabs
    def poll_dk(self, sport, soon_games):
        lid = DK_LEAGUE.get(sport)
        if not lid: return
        d, st, h = http(f'https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/{lid}', 'draftkings', timeout=30, min_gap=1.0)
        if d is None: self.stats['dk_fail'] += 1; return
        ts = now(); rows, events = dk_parse(d); by = collections.defaultdict(list)
        for eid, start, kind, mname, side, pts, price in rows: by[eid].append((kind, mname, side, pts, price))
        n = 0
        for eid, rr in by.items():
            home, away, start = events[eid]
            try: stt = parse_iso(start)
            except Exception: continue
            if not (soon_games.get(sport, {}) and (stt - 3 * 3600 - 300 <= ts <= stt + 120) or self.game_in_window(sport, home, away)): continue
            n += self.emit(ts, 0, 'draftkings', sport, home, away, start, rr, self.game_in_window(sport, home, away), buffer_book='draftkings')
        self.stats['dk_rows'] += n; self.c.commit()
    def pin_load_meta(self, sport):
        lid = PIN_LEAGUE[sport]
        if sport in self.pin_meta_ts and now() - self.pin_meta_ts[sport] < 900 and sport in self.pin_meta: return self.pin_meta[sport]
        d, st, h = http(f'https://guest.api.arcadia.pinnacle.com/0.1/leagues/{lid}/matchups', 'pinnacle', timeout=40, min_gap=1.0)
        if d is None: return self.pin_meta.get(sport)
        meta = {}
        for m in d:
            par = m.get('parent'); 
            if m.get('type') == 'matchup' and not m.get('parentId'):
                p = m.get('participants', []); home = next((x['name'] for x in p if x.get('alignment') == 'home'), None); away = next((x['name'] for x in p if x.get('alignment') == 'away'), None)
                meta[m['id']] = dict(game=m['id'], home=home, away=away, start=m.get('startTime'), parts={x['id']: x.get('alignment') for x in p if 'id' in x}, desc=None)
            elif m.get('type') == 'special' and par:
                pp = par.get('participants', []); home = next((x['name'] for x in pp if x.get('alignment') == 'home'), None); away = next((x['name'] for x in pp if x.get('alignment') == 'away'), None)
                meta[m['id']] = dict(game=par['id'], home=home, away=away, start=par.get('startTime'), parts={x['id']: x.get('name') for x in m.get('participants', []) if 'id' in x}, desc=(m.get('special') or {}).get('description'))
        self.pin_meta[sport] = meta; self.pin_meta_ts[sport] = now(); return meta
    def poll_pin(self, sport, soon_games):
        """Pinnacle guest feed is CDN-cached (Age up to ~15 min, no key). Logged with src_age; 3-min cadence."""
        if now() < self.bs.pin_next[sport]: return
        self.bs.pin_next[sport] = now() + 170
        meta = self.pin_load_meta(sport)
        if not meta: return
        d, st, h = http(f'https://guest.api.arcadia.pinnacle.com/0.1/leagues/{PIN_LEAGUE[sport]}/markets/straight', 'pinnacle', timeout=40, min_gap=1.0)
        if d is None: self.stats['pin_fail'] += 1; return
        ts = now(); age = int(h.get('age', 0) or 0)
        by = collections.defaultdict(list)
        for mk in d:
            m = meta.get(mk['matchupId'])
            if not m or mk.get('period') != 0 or mk.get('status', 'open') not in ('open',): continue
            try: stt = parse_iso(m['start'])
            except Exception: continue
            key = mk.get('key', '')
            for pr in mk.get('prices', []):
                price = pr.get('price'); pts = pr.get('points')
                if price is None: continue
                if m['desc']:
                    by[m['game']].append(('prop', f"{m['desc']}", str(m['parts'].get(pr.get('participantId'))).lower(), pts, price, m))
                elif key.startswith('s;0;'):
                    side = pr.get('designation') or m['parts'].get(pr.get('participantId'))
                    typ = mk.get('type'); mname = {'moneyline': 'ml', 'spread': 'spread', 'total': 'total'}.get(typ)
                    if mname: by[m['game']].append(('game', mname, str(side), pts if mname != 'ml' else None, price, m))
        n = 0
        for g, rr in by.items():
            m = rr[0][5]
            try: stt = parse_iso(m['start'])
            except Exception: continue
            inw = self.game_in_window(sport, m['home'], m['away'])
            if not (soon_games.get(sport, {}) and (stt - 3 * 3600 - 300 <= ts <= stt + 120) or inw): continue
            n += self.emit(ts, age, 'pinnacle', sport, m['home'], m['away'], m['start'], [(k, mk_, s, p, pr) for k, mk_, s, p, pr, _ in rr], inw, buffer_book='pinnacle')
        self.stats['pin_rows'] += n; self.c.commit()

    # ----- firecrawl (fallback only, only inside windows, <=1 scrape/league/min, exponential backoff)
    def firecrawl_fallback(self, sport):
        if not self.active_windows(sport): return
        t = now()
        if t < self.fc_next[sport] or t - self.fc_last_call[sport] < 60: return
        self.fc_last_call[sport] = t
        try:
            key = os.environ.get('FIRECRAWL_API_KEY')
            if not key: key = json.load(open(os.path.expanduser('~/.config/firecrawl-cli/credentials.json')))['apiKey']
            url = f'https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId={FD_PAGE[sport]}&pbHorizontal=false&timezone=America/New_York&_ak={FD_AK}'
            req = urllib.request.Request('https://api.firecrawl.dev/v2/scrape', data=json.dumps({'url': url, 'formats': ['rawHtml'], 'onlyMainContent': False, 'maxAge': 0}).encode(),
                                         headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
            import importlib.util as _fcu
            _fcs = _fcu.spec_from_file_location('_fcl', os.path.abspath(os.path.join(os.path.dirname(__file__), '../../firecrawl_sources/fc_common.py')))
            _fcm = _fcu.module_from_spec(_fcs)
            _fcs.loader.exec_module(_fcm)
            fc = _fcm.direct_guard(__file__)
            def _fetch_fc():
                with urllib.request.urlopen(req, timeout=90) as response:
                    return json.load(response)
            r = fc.guarded_direct('line_shadow_logger', 1, _fetch_fc)
            ok = bool(r.get('success')); credits = 1
            md = (r.get('data') or {}).get('metadata') or {}
            if isinstance(md.get('creditsUsed'), (int, float)): credits = md['creditsUsed']
            raw = (r.get('data') or {}).get('rawHtml') or ''
            parsed = None
            if ok:
                i = raw.find('{'); j = raw.rfind('}')
                try: parsed = json.loads(raw[i:j + 1])
                except Exception: parsed = None
            self.c.execute('insert into fc_credits values(?,?,?,?,?)', (int(t), pt_date(t), f'fd_{sport}', credits, int(parsed is not None))); self.c.commit()
            with open(FC_LOG, 'a') as f: f.write(json.dumps(dict(ts_utc=iso(t), night=pt_date(t), tag=f'fd_{sport}', credits=credits, ok=parsed is not None)) + '\n')
            if parsed is None: raise RuntimeError('firecrawl returned no parseable json')
            self.fc_fail[sport] = 0
            rows, events = fd_parse_league(parsed, sport); self.bs.fd_events[sport] = events
            by = collections.defaultdict(list)
            for eid, start, kind, mname, side, pts, price in rows: by[eid].append((kind, mname, side, pts, price))
            for eid, rr in by.items():
                e = events.get(eid)
                if e and self.game_in_window(sport, e[0], e[1]): self.emit(t, None, 'fanduel_fc', sport, e[0], e[1], e[2], rr, True)
            self.c.commit(); log(f'firecrawl fallback ok sport={sport} credits={credits}')
        except Exception as e:
            self.fc_fail[sport] += 1
            wait = min(1800, 120 * 2 ** min(self.fc_fail[sport] - 1, 5)); self.fc_next[sport] = now() + wait
            log(f'firecrawl fallback fail sport={sport} err={str(e)[:80]} next_in={wait}s')

# ---------------------------------------------------------------- news / release detection
NBA_TEAMS = ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls', 'Cleveland Cavaliers', 'Dallas Mavericks', 'Denver Nuggets', 'Detroit Pistons', 'Golden State Warriors', 'Houston Rockets', 'Indiana Pacers', 'LA Clippers', 'Los Angeles Clippers', 'Los Angeles Lakers', 'Memphis Grizzlies', 'Miami Heat', 'Milwaukee Bucks', 'Minnesota Timberwolves', 'New Orleans Pelicans', 'New York Knicks', 'Oklahoma City Thunder', 'Orlando Magic', 'Philadelphia 76ers', 'Phoenix Suns', 'Portland Trail Blazers', 'Sacramento Kings', 'San Antonio Spurs', 'Toronto Raptors', 'Utah Jazz', 'Washington Wizards']
def parse_nba_pdf_text(txt):
    team = None; out = {}
    for ln in txt.splitlines():
        for t in NBA_TEAMS:
            if t in ln: team = t
        m = re.search(r'([A-Z][A-Za-z\.\'\-\s]*?, [A-Za-z\.\'\-\s]+?)\s{2,}(Out|Questionable|Probable|Doubtful|Available)\b', ln)
        if m and team: out[f'{team}|{m.group(1).strip()}'] = m.group(2)
    return out

class News:
    def __init__(self, conn, books, st):
        self.c = conn; self.b = books; self.st = st
        self.next = collections.defaultdict(float)
    def record(self, source, sport, team, player, kind, old, new, detail, publish_ts, quality, trigger=True, tokens=None):
        t = now()
        cur = self.c.execute('insert into news_events(detect_ts,publish_ts,publish_quality,source,sport,team,player,kind,old,new,detail) values(?,?,?,?,?,?,?,?,?,?,?)',
                             (int(t), int(publish_ts) if publish_ts else None, quality, source, sport, team, player, kind, old, new, (detail or '')[:300]))
        nid = cur.lastrowid; self.c.commit()
        if trigger: self.b.open_window(sport, tokens or ([team] if team else []), publish_ts, t, source, nid)
        return nid
    def due(self, name, every):
        if now() >= self.next[name]: self.next[name] = now() + every; return True
        return False

    def nba_pdf(self):
        if not self.due('nba_pdf', 150): return
        h, st, _ = http('https://official.nba.com/nba-injury-report-2026-27-season/', 'nba', timeout=30, raw=True, min_gap=1.0)
        if not h: return
        names = sorted(set(re.findall(r'Injury-Report_(\d{4}-\d{2}-\d{2}_\d{2}_\d{2}[AP]M)\.pdf', h.decode('utf8', 'ignore'))))
        if not names: return
        def key(n): return dt.datetime.strptime(n, '%Y-%m-%d_%I_%M%p')
        names.sort(key=key); seen = self.st.setdefault('nba_pdf_seen', [])
        new = [n for n in names if n not in seen and key(n).replace(tzinfo=ET).timestamp() > now() - 6 * 3600]
        if not seen:   # first run: baseline from latest
            seen.extend(names); latest = names[-1]
            self.st['nba_pdf_last'] = self.read_pdf(latest) or {}; return
        for n in new[-3:]:
            cur = self.read_pdf(n)
            if cur is None: continue
            pub = key(n).replace(tzinfo=ET).timestamp(); prev = self.st.get('nba_pdf_last', {})
            changes = {k: (prev.get(k), v) for k, v in cur.items() if prev.get(k) != v}
            for k in prev:
                if k not in cur: changes[k] = (prev[k], 'removed')
            teams = collections.defaultdict(list)
            for k, (o, nw) in changes.items(): teams[k.split('|')[0]].append((k.split('|')[1], o, nw))
            for team, lst in teams.items():
                self.record('nba_official_injury_pdf', 'nba', team, '; '.join(f'{p}:{o}->{nw}' for p, o, nw in lst)[:200], 'status_change', None, None, f'Injury-Report_{n}.pdf', pub, 'official_filename_ET(15min slot)', tokens=[team])
            self.st['nba_pdf_last'] = cur; seen.append(n)
        for n in names:
            if n not in seen: seen.append(n)
        self.st['nba_pdf_seen'] = seen[-400:]
    def read_pdf(self, n):
        b, st, _ = http(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{n}.pdf', 'nba', timeout=40, raw=True, min_gap=1.0)
        if not b: return None
        p = os.path.join(HERE, 'scratch_ir.pdf')
        try:
            open(p, 'wb').write(b)
            txt = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True, timeout=30).stdout
            return parse_nba_pdf_text(txt)
        except Exception as e: log(f'pdf parse fail {e}'); return None
        finally:
            try: os.remove(p)
            except Exception: pass

    def espn_injuries(self, sport):
        if not self.due('espn_inj_' + sport, 150): return
        path = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}.get(sport)
        d, st, _ = http(f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries', 'espn', timeout=30, min_gap=0.5)
        if not d: return
        prev = self.st.setdefault('espn_inj_' + sport, {}); cur = {}; first = not prev
        for tm in d.get('injuries', []):
            for i in tm.get('injuries', []):
                a = i.get('athlete', {}); pid = str(a.get('id') or a.get('displayName'))
                cur[pid] = [i.get('status'), i.get('date')]
                if prev.get(pid) != cur[pid]:
                    pub = None
                    try: pub = parse_iso(i['date']) if i.get('date') else None
                    except Exception: pass
                    fresh = pub is not None and pub > now() - 30 * 60
                    if first and not fresh: continue
                    self.record('espn_injuries', sport, tm.get('displayName'), a.get('displayName'), 'status_change', (prev.get(pid) or [None])[0], i.get('status'), i.get('shortComment') or '', pub, 'espn_item_date', tokens=[tm.get('displayName')])
        self.st['espn_inj_' + sport] = cur

    def espn_news(self, sport):
        """Article publish times (published field). Logged, does NOT open windows."""
        if not self.due('espn_news_' + sport, 300): return
        d, st, _ = http(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN_PATH[sport]}/news?limit=25', 'espn', timeout=30, min_gap=0.5)
        if not d: return
        seen = set(self.st.setdefault('espn_news_seen', []))
        for a in d.get('articles', []):
            aid = str(a.get('id') or a.get('dataSourceIdentifier') or a.get('headline'))
            if aid in seen: continue
            seen.add(aid)
            if not re.search(r'\b(out|ruled out|scratch|inactive|lineup|injur|questionable|doubtful|return|suspend|starting|starter|status|day-to-day)\b', (a.get('headline') or '') + ' ' + (a.get('description') or ''), re.I): continue
            pub = None
            try: pub = parse_iso(a['published'])
            except Exception: pass
            self.record('espn_news_article', sport, None, None, 'article', None, None, (a.get('headline') or '') + ' | ' + ((a.get('links') or {}).get('web', {}).get('href', '') or ''), pub, 'espn_published', trigger=False)
        self.st['espn_news_seen'] = list(seen)[-1500:]

    def nhl_scratches(self, soon):
        if not soon.get('nhl'): return
        if not self.due('nhl_sched', 900) and 'nhl_games' in self.st and self.st.get('nhl_games_day') == pt_date(now()):
            pass
        else:
            d, st, _ = http(f'https://api-web.nhle.com/v1/schedule/{pt_date(now())}', 'nhl', timeout=30, min_gap=0.5)
            if d:
                g = []
                for day in d.get('gameWeek', []):
                    if day['date'] == pt_date(now()):
                        for x in day['games']: g.append(dict(id=x['id'], start=x['startTimeUTC'], home=f"{x['homeTeam'].get('placeName', {}).get('default', '')} {x['homeTeam'].get('commonName', {}).get('default', '')}".strip(), away=f"{x['awayTeam'].get('placeName', {}).get('default', '')} {x['awayTeam'].get('commonName', {}).get('default', '')}".strip()))
                self.st['nhl_games'] = g; self.st['nhl_games_day'] = pt_date(now())
        if not self.due('nhl_scr', 170): return
        prev = self.st.setdefault('nhl_scr', {})
        for g in self.st.get('nhl_games', []):
            try: stt = parse_iso(g['start'])
            except Exception: continue
            if not (stt - 3 * 3600 <= now() <= stt): continue
            d, st, _ = http(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/landing", 'nhl', timeout=30, min_gap=0.5)
            if not d or d.get('gameState') not in ('FUT', 'PRE'): continue
            info = d.get('summary', {}).get('gameInfo', {}) or {}; sc = {}
            for side in ('home', 'away'):
                for s in (info.get(side + 'Team', {}) or {}).get('scratches', []) or []:
                    nm = ' '.join(x for x in [(s.get('firstName') or {}).get('default'), (s.get('lastName') or {}).get('default')] if x) or str(s.get('id'))
                    sc[nm] = side
            gk = str(g['id']); old = prev.get(gk)
            if old is None: prev[gk] = sorted(sc)
            if old is None and not sc: continue
            if old is not None and sorted(sc) == old: continue
            added = sorted(set(sc) - set(old or [])); removed = sorted(set(old or []) - set(sc))
            if not added and not removed: continue
            prev[gk] = sorted(sc)
            self.record('nhl_api_landing_scratches', 'nhl', f"{g['home']} / {g['away']}", ', '.join(added)[:150], 'scratch_list_change', json.dumps(removed)[:60], json.dumps(added)[:60], 'capture time only (no publish time in API)', None, 'detect_time_only', tokens=[g['home'], g['away']])

    def snapshots_news(self):
        """Read-only tail of snapshots.db news_event by PK (immutable URI not used; plain mode=ro)."""
        if not self.due('snapdb', 60): return
        last = self.st.get('snap_last_id')
        try:
            c = sqlite3.connect(f"file:{os.path.join(REPO, 'data', 'snapshots.db')}?mode=ro", uri=True, timeout=2); c.execute('pragma query_only=1')
            if last is None:
                last = c.execute('select max(id) from news_event').fetchone()[0] or 0; self.st['snap_last_id'] = last; c.close(); return
            rows = c.execute('select id,sport,event_id,team,player,kind,old_status,new_status,source,first_seen_at from news_event where id>? order by id limit 100', (last,)).fetchall(); c.close()
        except Exception as e:
            log(f'snapshots news read fail {str(e)[:80]}'); return
        for r in rows:
            sport = (r[1] or '').lower(); sport = {'basketball': 'nba', 'hockey': 'nhl', 'cbb': 'ncaab', 'ncaam': 'ncaab', 'mbb': 'ncaab'}.get(sport, sport); self.st['snap_last_id'] = r[0]
            if sport not in SERIES: continue
            self.record('snapshots_db_news_event:' + str(r[8]), sport, r[3], r[4], r[5] or 'news', r[6], r[7], f'event_id={r[2]}', None, 'detect_time_only(first_seen_at=' + str(r[9]) + ')', tokens=[r[3]] if r[3] else [])
        # no write to snapshots.db ever

# ---------------------------------------------------------------- status/housekeeping
def write_status(conn, books, tracked, extra=''):
    try:
        nq = conn.execute('select count(*) from kalshi_quotes').fetchone()[0]; nb = conn.execute('select count(*) from book_quotes').fetchone()[0]
        lk = conn.execute("select ts,n,secs from poll_log where what='kalshi' order by ts desc limit 1").fetchone()
        nw = conn.execute('select count(*) from windows').fetchone()[0]
        ne, nbr = conn.execute('select count(*), coalesce(sum(buffer_rows),0) from kalshi_ext').fetchone()
        fc = conn.execute('select night,sum(credits) from fc_credits group by night').fetchall()
        warn = ''.join(f'\nWARNING: Firecrawl night {n} used {c:.0f} credits (>2000).' for n, c in fc if c > 2000)
        last = f'last Kalshi poll {pt_str(lk[0])} ({lk[1]} rows, {lk[2]}s)' if lk else 'no Kalshi poll yet (idle until next slate)'
        txt = (f'1. DOING: multi-night shadow logger (Dec 8-21 PT): Kalshi 60s quotes T-3h->tip (plus from news-window start for linked games, v2 Dec 10) + book odds around lineup/scratch releases; tracking {len(tracked)} tickers; PID {os.getpid()}.\n'
               f'2. LAST RESULT ({pt_str(now())}): {last}; kalshi_quotes={nq} rows, book_quotes={nb} rows, release windows={nw}; window-start Kalshi extensions={ne} games ({nbr} look-back rows); Firecrawl credits by night={dict(fc)}.{warn}\n'
               f'3. BLOCKERS: {extra or "none"}. (Pinnacle guest feed is CDN-cached up to ~15 min; FanDuel/DraftKings are the 1-min book sources. See README.)\n')
        open(STATUS + '.tmp', 'w').write(txt); os.replace(STATUS + '.tmp', STATUS)
    except Exception as e: log(f'status write fail {e}')

def handle_sig(sig, frm):
    global STOP; STOP = True; log(f'signal {sig}: stopping after current tick')

def run():
    global STOP
    lock = open(LOCK, 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: print('already running (lock held)'); return 3
    open(PID, 'w').write(str(os.getpid()))
    signal.signal(signal.SIGTERM, handle_sig); signal.signal(signal.SIGINT, handle_sig)
    log(f'START pid={os.getpid()} nights {FIRST_NIGHT}..{LAST_NIGHT}')
    st = load_state(); conn = db(); books = Books(conn, st); news = News(conn, books, st)
    tracked = {}
    for r in conn.execute('select ticker,tid,tip_ts,sport,kind,night,priced,event_ticker,title from meta_ticker where tip_ts>?', (int(now()) - 3600,)):
        tracked[r[0]] = dict(tid=r[1], tip=r[2], sport=r[3], kind=r[4], night=r[5], priced=r[6], event=r[7], title=(r[8] or '').split(' | ')[0])
    kbuf = collections.defaultdict(collections.deque); ext_note = {'last': 0}
    next_disc = 0; next_tick = time.time(); errors_in_row = 0; ticks = 0
    try:
        while not STOP:
            t = now()
            try:
                if t > HARD_END: log('HARD_END reached; exiting'); break
                if free_bytes() < MIN_FREE_BYTES:
                    log(f'LOW DISK free={free_bytes()//1e6:.0f}MB; pausing 5 min'); write_status(conn, books, tracked, 'low disk, capture paused'); time.sleep(300); continue
                if t >= next_disc:
                    n = discover(conn, tracked, priced_tickers()); next_disc = t + 900
                    log(f'discover: +{n} tracked={len(tracked)}')
                active = [(k, v['tid']) for k, v in tracked.items() if v['tip'] - LEAD <= t <= v['tip'] + TIP_GRACE]
                ext_ok = free_bytes() >= EXT_MIN_FREE
                if not ext_ok and now() - ext_note['last'] > 3600:
                    ext_note['last'] = now(); log(f'LOW DISK for extension: free={free_bytes()//1e6:.0f}MB < {EXT_MIN_FREE//1e6:.0f}MB; window-start capture paused, T-3h capture continues'); write_status(conn, books, tracked, 'low disk: window-start extension paused')
                ext = ext_active(tracked, st, {k for k, _ in active}, t) if ext_ok else []
                active = active + ext
                soon = collections.defaultdict(dict)
                for k, v in tracked.items():
                    if v['tip'] - LEAD - 300 <= t <= v['tip'] + 120: soon[v['sport']][v['event']] = v['tip']
                if active:
                    n, e = kalshi_poll(conn, active, f'ext={len(ext)}' if ext else '')
                    if ticks % 10 == 0: log(f'kalshi poll: active={len(active)} rows={n} errs={e}')
                sports = set(soon) | {w['sport'] for w in books.active_windows()}
                if sports and ext_ok:
                    try: kbuf_poll(conn, tracked, kbuf, sports, {k for k, _ in active}, t)
                    except Exception as e: log(f'kbuf err {e!r}')
                for sp in sports:
                    try:
                        books.poll_fd(sp, soon); books.poll_dk(sp, soon); books.poll_pin(sp, soon)
                        if books.active_windows(sp): books.poll_fd_props(sp)
                    except Exception as e: log(f'books err {sp}: {e!r}'); log(traceback.format_exc()[-400:])
                    try:
                        if sp in ('nba', 'nhl'): news.espn_injuries(sp)
                        news.espn_news(sp)
                    except Exception as e: log(f'news err {sp}: {e!r}')
                if 'nba' in sports: 
                    try: news.nba_pdf()
                    except Exception as e: log(f'nba pdf err {e!r}')
                if 'nhl' in sports:
                    try: news.nhl_scratches(soon)
                    except Exception as e: log(f'nhl scr err {e!r}')
                if sports:
                    try: news.snapshots_news()
                    except Exception as e: log(f'snap news err {e!r}')
                if ext_ok:
                    try: ext_link(conn, books, tracked, st, kbuf)
                    except Exception as e: log(f'ext link err {e!r} {traceback.format_exc()[-300:]}')
                books.trim_buffer(); books.windows = [w for w in books.windows if w['end'] > t - 60]
                conn.commit(); save_state(st); ticks += 1
                if ticks % 5 == 0 or not active: write_status(conn, books, tracked)
                errors_in_row = 0
                # exit when all nights done
                if pt_date(t) > LAST_NIGHT and not active and not books.active_windows(): log('all 14 nights complete; exiting'); break
            except Exception as e:
                errors_in_row += 1; log(f'TICK ERROR {e!r} {traceback.format_exc()[-500:]}')
                time.sleep(min(300, 15 * errors_in_row))
                if errors_in_row >= 30: log('too many consecutive tick errors; exiting (watchdog may restart, start is rate-limited)'); break
            # sleep to next boundary; idle mode sleeps longer
            if not active and not books.active_windows() and not sports:
                nxt = min([v['tip'] - LEAD - 120 for v in tracked.values() if v['tip'] - LEAD - 120 > t] + [t + 300]); nap = max(30, min(300, nxt - now()))
                end = now() + nap
                while now() < end and not STOP: time.sleep(min(5, max(0, end - now())))
                next_tick = now() + 1; continue
            next_tick += TICK
            if next_tick < now(): next_tick = now() + 1
            while now() < next_tick and not STOP: time.sleep(min(1.0, max(0, next_tick - now())))
    finally:
        log('STOP (clean)'); write_status(conn, books, tracked, 'stopped'); 
        try: os.remove(PID)
        except Exception: pass
    return 0

# ---------------------------------------------------------------- cli
def pid_alive():
    try:
        p = int(open(PID).read().strip()); os.kill(p, 0)
        cmd = open(f'/proc/{p}/cmdline').read()
        return p if 'shadow_logger.py' in cmd else None
    except Exception: return None

def start():
    p = pid_alive()
    if p: print(f'already running pid={p}'); return 3
    # crash-loop guard: max 6 starts per 10 minutes
    h = load_state().get('starts', []); h = [x for x in h if x > now() - 600]
    if len(h) >= 6: print('refusing: >=6 starts in 10 min (crash-loop guard)'); return 4
    h.append(now()); s = load_state(); s['starts'] = h; save_state(s)
    subprocess.Popen([sys.executable, os.path.join(HERE, 'shadow_logger.py'), 'run'], stdout=open(os.path.join(HERE, 'shadow_logger.out'), 'a'), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, cwd=HERE)
    time.sleep(2.5); p = pid_alive(); print(f'started pid={p}' if p else 'start failed; see shadow_logger.out'); return 0 if p else 1

def stop():
    p = pid_alive()
    if not p: print('not running'); return 0
    os.kill(p, signal.SIGTERM)
    for _ in range(40):
        time.sleep(0.5)
        if not pid_alive(): print('stopped'); return 0
    print('still running after 20s; send SIGKILL manually if needed'); return 1

def status():
    p = pid_alive(); print(f'running pid={p}' if p else 'not running')
    try: print(open(STATUS).read())
    except Exception: pass
    return 0

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    sys.exit({'run': run, 'start': start, 'stop': stop, 'status': status}.get(cmd, status)())
