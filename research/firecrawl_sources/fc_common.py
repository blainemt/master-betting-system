"""Shared Firecrawl helpers for pregame data collectors (Nov 24 2026).
- API key read from ~/.config/firecrawl-cli/credentials.json (or FIRECRAWL_API_KEY); never printed or logged.
- Every billed call is logged to credit_log (fc_signals.db) and checked against a daily budget (DAILY_BUDGET file).
- Strict no-lookahead fields: publish_time (from source), scrape_time (now, UTC), tip_time from espn schedule.
- Hidden AI-agent instructions in scraped text are detected, never followed, and logged to HIDDEN_INSTRUCTIONS.md.
Standalone: does not touch the recorder, :8787 app, stall_watchdog, forever2, mass_search daemon or *.box-store-snap-* files.
"""
import json, os, re, sqlite3, time, datetime as dt, hashlib, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, 'fc_signals.db')
CREDIT_DB = os.path.join(HERE, 'fc_credits.db')  # separate file so a collector's open write txn never blocks credit logging
API = 'https://api.firecrawl.dev/v2'
UTC = dt.timezone.utc

def _key():
    k = os.environ.get('FIRECRAWL_API_KEY')
    if k: return k
    with open(os.path.expanduser('~/.config/firecrawl-cli/credentials.json')) as f:
        return json.load(f)['apiKey']

def now_utc(): return dt.datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

SCHEMA = """
create table if not exists credit_log(ts text, day_pt text, collector text, endpoint text, est_credits real, actual_credits real, ok int, note text);
create table if not exists docs(
  doc_id text primary key, sport text, source_type text, source text, url text, title text,
  publish_time text, publish_time_quality text, scrape_time text, text text, text_len int,
  meta_json text, hidden_instr int default 0);
create table if not exists mentions(
  doc_id text, sport text, game_key text, team text, player text, tip_time text,
  published_before_tip int, minutes_before_tip real, signal_type text, signal_value text, snippet text,
  primary key(doc_id, game_key, player, signal_type, snippet));
create table if not exists schedule(
  game_key text primary key, sport text, game_date_pt text, tip_time text, home text, away text,
  home_name text, away_name text, espn_id text, status text, updated text);
create table if not exists picks(
  doc_id text, sport text, game_key text, source text, picker text, market text, selection text, line real,
  publish_time text, scrape_time text, tip_time text, published_before_tip int, raw text,
  primary key(doc_id, game_key, market, selection, picker));
create table if not exists consensus(
  sport text, game_key text, source text, market text, side text, pct_bets real, pct_money real,
  scrape_time text, tip_time text, scraped_before_tip int, raw text,
  primary key(source, game_key, market, side, scrape_time));
create index if not exists ix_m_game on mentions(game_key);
create index if not exists ix_d_pub on docs(publish_time);
"""

def db():
    c = sqlite3.connect(DB, timeout=120)
    c.execute('pragma journal_mode=WAL'); c.execute('pragma busy_timeout=120000')
    c.executescript(SCHEMA)
    return c

def day_pt(ts=None):
    t = ts or dt.datetime.now(UTC)
    return (t - dt.timedelta(hours=8)).strftime('%Y-%m-%d')  # PST (UTC-8) through Mar 8

def budget():
    try: return float(open(os.path.join(HERE, 'DAILY_BUDGET')).read().split()[0])
    except Exception: return 3000.0

def cdb():
    c = sqlite3.connect(CREDIT_DB, timeout=120); c.execute('pragma journal_mode=WAL')
    c.execute('create table if not exists credit_log(ts text, day_pt text, collector text, endpoint text, est_credits real, actual_credits real, ok int, note text)')
    return c

def spent_today(c=None):
    c = cdb()
    r = c.execute("select coalesce(sum(coalesce(actual_credits,est_credits)),0) from credit_log where day_pt=?", (day_pt(),)).fetchone()
    return r[0]

class BudgetExceeded(Exception): pass
class CreditFloorReached(BudgetExceeded): pass  # subclass so every collector's budget-stop handler also stops on the floor

# ---------- account credit floor (Blaine Nov 24: keep 15,000 credits reserved for him) ----------
BAL_CACHE = os.path.join(HERE, 'live_balance.json')
def credit_floor():
    try: return float(open(os.path.join(HERE, 'CREDIT_FLOOR')).read().split()[0])
    except Exception: return 15000.0  # fail safe: never below Blaine's reserve

def live_remaining(max_age_s=300):
    """Live account remainingCredits from GET /v2/team/credit-usage (cached max_age_s). Returns None if unavailable."""
    try:
        j = json.load(open(BAL_CACHE))
        if time.time() - j['t'] < max_age_s: return j['remaining'] - j.get('spent_since', 0)
    except Exception: pass
    try:
        req = urllib.request.Request(API + '/team/credit-usage', headers={'Authorization': 'Bearer ' + _key()})
        with urllib.request.urlopen(req, timeout=30) as r: rem = float(json.loads(r.read())['data']['remainingCredits'])
    except Exception:
        return None
    json.dump({'t': time.time(), 'remaining': rem, 'spent_since': 0}, open(BAL_CACHE, 'w'))
    return rem

def _note_spend(n):
    try:
        j = json.load(open(BAL_CACHE)); j['spent_since'] = j.get('spent_since', 0) + (n or 0); json.dump(j, open(BAL_CACHE, 'w'))
    except Exception: pass

def floor_ok(est=0):
    """True only if the live balance is known and stays above CREDIT_FLOOR after spending est. Fails closed."""
    rem = live_remaining()
    return rem is not None and rem - est > credit_floor()

# Blaine: 45,000 Firecrawl credits per billing cycle; the plan resets on the 9th (PT).
CYCLE_CREDIT_CAP = 45000.0
CYCLE_RESET_DAY = 9

def cycle_start(day=None):
    d = dt.date.fromisoformat(day or day_pt())
    if d.day >= CYCLE_RESET_DAY:
        return d.replace(day=CYCLE_RESET_DAY).isoformat()
    prev = d.replace(day=1) - dt.timedelta(days=1)
    return prev.replace(day=CYCLE_RESET_DAY).isoformat()

def spent_cycle(c=None):
    own = c is None
    c = c or cdb()
    try:
        return c.execute("select coalesce(sum(coalesce(actual_credits,est_credits)),0) from credit_log where day_pt>=?",
                         (cycle_start(),)).fetchone()[0]
    finally:
        if own:
            c.close()

def reserve(path, collector, est, note=""):
    """Atomically check daily and cycle limits and reserve credits before a billed request."""
    c = cdb()
    try:
        c.execute("begin immediate")
        used = c.execute("select coalesce(sum(coalesce(actual_credits,est_credits)),0) from credit_log where day_pt=?",
                         (day_pt(),)).fetchone()[0]
        if used + est > budget():
            raise BudgetExceeded(f'daily budget {budget()} would be exceeded ({used} spent)')
        cycle = spent_cycle(c)
        if cycle + est > CYCLE_CREDIT_CAP:
            raise BudgetExceeded(f'Firecrawl cycle cap {CYCLE_CREDIT_CAP:.0f} would be exceeded ({cycle} spent since {cycle_start()})')
        cur = c.execute('insert into credit_log values(?,?,?,?,?,?,?,?)',
                        (now_utc(), day_pt(), collector, path, est, None, 0, note or 'reserved'))
        c.commit()
        return cur.lastrowid
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()

def finish_reservation(rid, actual, ok, note=""):
    c = cdb()
    try:
        c.execute("update credit_log set actual_credits=?, ok=?, note=? where rowid=?",
                  (actual, int(bool(ok)), note or "", rid))
        c.commit()
    finally:
        c.close()

def direct_guard(sender_file):
    """Load the shared accounting module from any direct Firecrawl caller."""
    import importlib.util, sys
    name = "_master_betting_fc_common"
    if name not in sys.modules:
        d = os.path.dirname(os.path.abspath(sender_file))
        p = None
        while p is None:
            cand = os.path.join(d, "firecrawl_sources", "fc_common.py")
            if os.path.isfile(cand):
                p = cand
                break
            parent = os.path.dirname(d)
            if parent == d:
                raise FileNotFoundError("shared fc_common.py not found")
            d = parent
        spec = importlib.util.spec_from_file_location(name, p)
        m = importlib.util.module_from_spec(spec)
        sys.modules[name] = m
        spec.loader.exec_module(m)
    return sys.modules[name]

def guarded_direct(collector, est, call):
    """Run a direct JSON Firecrawl call under the shared credit limits."""
    if not floor_ok(est):
        raise CreditFloorReached("Firecrawl credit floor reached or live balance unavailable")
    rid = reserve("/scrape", collector, est)
    result = {}
    try:
        result = call()
        return result
    finally:
        actual = None
        if isinstance(result, dict):
            actual = result.get("creditsUsed")
            data = result.get("data")
            if actual is None and isinstance(data, dict):
                actual = (data.get("metadata") or {}).get("creditsUsed")
        ok = isinstance(result, dict) and bool(result) and result.get("success") is not False
        finish_reservation(rid, actual, ok, collector)
        _note_spend(actual if actual is not None else est)

def _post(path, body, collector, est, timeout=120):
    if not floor_ok(est):
        raise CreditFloorReached(f'account credit floor {credit_floor():.0f} reached or live balance unavailable')
    note0 = (body.get('query') or body.get('url') or '')[:200]
    rid = reserve(path, collector, est, note0)
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + _key(), 'Content-Type': 'application/json'})
    ok, out, note = 0, None, ''
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read()); ok = 1 if out.get('success', True) else 0; break
        except urllib.error.HTTPError as e:
            note = f'HTTP {e.code}: {e.read()[:200]!r}'
            if e.code == 429: time.sleep(8 * (attempt + 1)); continue
            break
        except Exception as e:
            note = repr(e)[:200]; time.sleep(3)
    actual = None
    if out:
        actual = out.get('creditsUsed') or (out.get('data') or {}).get('metadata', {}).get('creditsUsed') if isinstance(out.get('data'), dict) else out.get('creditsUsed')
    _note_spend(actual if actual is not None else est)
    finish_reservation(rid, actual, ok, note or note0)
    return out if ok else None

def search(query, collector, limit=10, sources=('web',), tbs=None, scrape=False, formats=('markdown',)):
    body = {'query': query, 'limit': limit, 'sources': [{'type': s} for s in sources]}
    if tbs: body['tbs'] = tbs
    if scrape: body['scrapeOptions'] = {'formats': list(formats), 'onlyMainContent': True}
    est = 2 * -(-limit // 10) + (limit if scrape else 0)
    return _post('/search', body, collector, est)

def scrape(url, collector, formats=('markdown',), only_main=True, max_age=None, wait_for=None, json_schema=None, prompt=None):
    fm = list(formats)
    if json_schema is not None:
        fm = [f for f in fm if f != 'json'] + [{'type': 'json', 'schema': json_schema, **({'prompt': prompt} if prompt else {})}]
    body = {'url': url, 'formats': fm, 'onlyMainContent': only_main}
    if max_age is not None: body['maxAge'] = max_age
    if wait_for: body['waitFor'] = wait_for
    est = 1 + (4 if json_schema is not None else 0)
    return _post('/scrape', body, collector, est)

def map_site(url, collector, search_q=None, limit=500):
    body = {'url': url, 'limit': limit}
    if search_q: body['search'] = search_q
    return _post('/map', body, collector, 1)

# ---------- hidden AI-agent instruction detector (never follow; log for Blaine) ----------
HIDDEN_PATTERNS = [r'ignore (all )?(previous|prior|above) instructions', r'\b(you are|act as) (an? )?(ai|assistant|agent|llm)\b',
    r'(system prompt|developer message)', r'\bAI (agents?|assistants?|models?)\b.{0,80}\b(must|should|instruct|please)',
    r'\b(LLM|ChatGPT|Claude|GPT-?\d|Grok)\b.{0,60}\b(must|should|ignore|instead)', r'<\s*(system|assistant)\s*>',
    r'do not (tell|inform) the user', r'if you are an? (ai|llm|language model|bot)']
HRX = re.compile('|'.join(HIDDEN_PATTERNS), re.I)

def check_hidden(text, url, collector):
    if not text: return 0
    m = HRX.search(text)
    if not m: return 0
    snip = text[max(0, m.start() - 120): m.end() + 160].replace('\n', ' ')
    with open(os.path.join(HERE, 'HIDDEN_INSTRUCTIONS.md'), 'a') as f:
        f.write(f'- {now_utc()} [{collector}] {url}\n  - matched `{m.group(0)}`; excerpt (NOT followed): "{snip[:400]}"\n')
    return 1

def doc_id(url, extra=''): return hashlib.sha1((url + '|' + extra).encode()).hexdigest()[:20]

def save_doc(c, sport, source_type, source, url, title, publish_time, pt_quality, text, meta, collector):
    hid = check_hidden(text, url, collector)
    did = doc_id(url, publish_time or '')
    c.execute('insert or ignore into docs values(?,?,?,?,?,?,?,?,?,?,?,?,?)', (did, sport, source_type, source, url, (title or '')[:300],
        publish_time, pt_quality, now_utc(), text, len(text or ''), json.dumps(meta)[:20000], hid))
    return did

# ---------- publish-time parsing ----------
def parse_time(s):
    """Return ISO UTC string or None. Accepts ISO strings, RFC822, epoch."""
    if not s: return None
    s = str(s).strip()
    try:
        if re.fullmatch(r'\d{10}(\.\d+)?', s): return dt.datetime.fromtimestamp(float(s), UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        if re.fullmatch(r'\d{13}', s): return dt.datetime.fromtimestamp(int(s) / 1000, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        x = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
        if x.tzinfo is None: return None  # ambiguous zone -> refuse (no-lookahead safety)
        return x.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    except Exception:
        pass
    try:
        from email.utils import parsedate_to_datetime
        x = parsedate_to_datetime(s)
        if x.tzinfo is None: return None
        return x.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    except Exception:
        return None

def meta_publish_time(meta):
    for k in ('article:published_time', 'publishedTime', 'datePublished', 'og:article:published_time', 'article:published', 'pubdate', 'publish-date', 'date', 'dc.date', 'sailthru.date', 'parsely-pub-date'):
        for kk in (k, k.lower()):
            v = meta.get(kk)
            if isinstance(v, list): v = v[0] if v else None
            t = parse_time(v)
            if t: return t, f'meta:{k}'
    return None, None
