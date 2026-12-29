#!/usr/bin/env python3
"""Append per-leg grade rows (row_type "leg_grades") to data/real_kalshi_combos.jsonl.

Results & Grading, 2026-12-08. READ-ONLY on Kalshi (public market GETs only).
The jsonl is APPEND-ONLY: this script only appends new lines, never edits old ones.

For every ticket that has a settlement row in the jsonl:
  1. legs  = market.mve_selected_legs from the public combo market endpoint
             (falls back to /historical/markets/<ticker> for archived combos).
             A single-market ticket (e.g. KXNFLRECYDS-...) is its own one leg,
             with the side taken from its jsonl rows.
  2. leg result from /markets?tickers=... (batches of 40; historical fallback):
             result == side -> hit, "scalar" -> void, empty -> unfinalized, else miss.
  3. model fields at placement joined from placed files
             (research/live_snipe/*/placed_*.json, data/real_bets/*.json) and
             placed jsonl rows, matched to the ticket by the combo ticker written
             in the source, a legs_file link in the jsonl, or leg-set overlap.
  4. one row per ticket, ref_id "<settlement ref_id>_leg_grades".
Idempotent: a ticket whose latest leg_grades row has the same per-leg outcomes is
skipped; if leg outcomes changed (e.g. unfinalized -> final) a new row is appended
with a _v2 / _v3 ... suffix.

Usage:
  python3 scripts/results_grading/append_leg_grades.py            # append
  python3 scripts/results_grading/append_leg_grades.py --dry-run  # report only
  python3 scripts/results_grading/append_leg_grades.py --summary research/results_grading/leg_grades_summary.json
"""
import argparse, collections, concurrent.futures, datetime, email.utils, glob, hashlib, json, os, sys, threading, time, urllib.error, urllib.request

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
JSONL = os.path.join(REPO, 'data', 'real_kalshi_combos.jsonl')
API = 'https://api.elections.kalshi.com'
SOURCE = 'results_grading_leg_grades_20261208'
TICK_KEYS = ('ticker', 'market_ticker', 'kalshi_ticker')
PLACEMENT_DIRS = ['research/live_snipe/*/placed*.json', 'data/real_bets/*legs*.json',
                  'data/real_bets/*receipt*.json']
# Candidate pools, RFQ logs, raw market dumps and shadow replays are NOT placement
# records and are deliberately not scanned.
GENERIC_TAGS = {'real:kalshi', 'real:kalshi_combo', 'real:kalshi_single'}
MODEL_KEYS = ('model_p', 'p', 'model', 'hit_prob', 'raw_p', 'p_adj', 'cal_use', 'p_cal', 'cal_p',
              'side_ask', 'ask', 'live_ask', 'price', 'market_ask', 'yes_ask', 'ask_at_place',
              'sport', 'league', 'p_source', 'model_source', 'probability_source', 'floor_rule')
TOP_KEYS = ('model_floor', 'floor_test', 'floor_rule', 'gate', 'target_multiple', 'tag', 'source')


# ---------------------------------------------------------------- http
def ticket_won(cnt):
    """Ticket win from leg outcomes (voids drop out). None until every leg is final or if no leg counted."""
    if cnt.get('unfinalized', 0):
        return None
    if cnt.get('miss', 0):
        return False
    return True if cnt.get('hit', 0) else None


# Bugs CoS-048 (Dec 23 2026): the old get_json made sequential urllib GETs with timeout=60 and
# tries=5 (up to ~5 min per dead request), so 100-150 leg backlogs timed out. Now: bounded
# concurrency (HTTP_WORKERS), a shared keep-alive requests.Session (urllib fallback), a 15 s
# per-request timeout, capped retries with backoff, 429 Retry-After handling, and a per-run
# wall-clock budget. Combo markets never change once settled, so successful combo-market
# responses are cached under CACHE_DIR and reused by the next run (partial progress survives a
# killed run). Leg results are never cached (they can move from unfinalized to final).
HTTP_TIMEOUT = float(os.environ.get('LEG_GRADES_HTTP_TIMEOUT', '15'))
HTTP_TRIES = int(os.environ.get('LEG_GRADES_HTTP_TRIES', '6'))
HTTP_WORKERS = max(1, int(os.environ.get('LEG_GRADES_WORKERS', '4')))
# Kalshi public API rate-limits bursts: 6 workers drew 225 HTTP 429s and 4 workers 100 in cold runs
# over 480 settled tickets (Dec 23 2026). All workers share one pacer: at most HTTP_RPS requests/s,
# and a 429 pauses every worker for Retry-After (or a growing cooldown).
HTTP_RPS = float(os.environ.get('LEG_GRADES_RPS', '5'))
RUN_BUDGET_S = float(os.environ.get('LEG_GRADES_BUDGET_S', '900'))
MAX_BACKOFF_S = 30.0
CACHE_DIR = os.environ.get('LEG_GRADES_CACHE_DIR') or os.path.join(REPO, 'research', 'results_grading', 'leg_grades_market_cache')
CACHE_ENABLED = os.environ.get('LEG_GRADES_NO_CACHE', '') != '1'

_stats = collections.Counter()
_stats_lock = threading.Lock()
_deadline = [None]  # monotonic deadline for this run, or None
_session = [None]
_session_lock = threading.Lock()
_pace_lock = threading.Lock()
_pace = {'next': 0.0, 'pause_until': 0.0, '429_streak': 0}


def _pace_wait():
    '''Block until this thread may issue the next request (shared across workers).'''
    interval = 1.0 / HTTP_RPS if HTTP_RPS > 0 else 0.0
    while True:
        with _pace_lock:
            now = time.monotonic()
            start = max(now, _pace['next'], _pace['pause_until'])
            if _deadline[0] is not None and start >= _deadline[0]:
                return
            _pace['next'] = start + interval
        delay = start - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        return  # slot reserved once; looping would reserve again and push _pace['next'] out forever


def _pace_429(wait):
    with _pace_lock:
        _pace['429_streak'] += 1
        cool = max(wait, min(MAX_BACKOFF_S, 1.0 * (2 ** min(_pace['429_streak'], 5))))
        _pace['pause_until'] = max(_pace['pause_until'], time.monotonic() + cool)


def _pace_ok():
    with _pace_lock:
        _pace['429_streak'] = 0


def _bump(k, n=1):
    with _stats_lock:
        _stats[k] += n


def _budget_exhausted():
    return _deadline[0] is not None and time.monotonic() >= _deadline[0]


def _get_session():
    try:
        import requests
    except Exception:
        return None
    with _session_lock:
        if _session[0] is None:
            s = requests.Session()
            ad = requests.adapters.HTTPAdapter(pool_connections=HTTP_WORKERS, pool_maxsize=HTTP_WORKERS, max_retries=0)
            s.mount('https://', ad)
            s.mount('http://', ad)
            s.headers.update({'Accept': 'application/json', 'User-Agent': 'master-betting-leg-grades/1'})
            _session[0] = s
        return _session[0]


def _http_get(url):
    """One GET. Returns (status_code, body_bytes, headers dict). Raises on network errors/timeouts."""
    s = _get_session()
    if s is not None:
        r = s.get(url, timeout=HTTP_TIMEOUT)
        return r.status_code, r.content, dict(r.headers)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': 'application/json'}),
                                    timeout=HTTP_TIMEOUT) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, b'', dict(e.headers or {})


def _retry_after(headers, fallback):
    v = None
    for k, hv in (headers or {}).items():
        if k.lower() == 'retry-after':
            v = hv
    try:
        if v is not None:
            return max(0.0, min(MAX_BACKOFF_S, float(v)))
    except (TypeError, ValueError):
        try:
            dt = email.utils.parsedate_to_datetime(v)
            return max(0.0, min(MAX_BACKOFF_S, (dt - datetime.datetime.now(dt.tzinfo)).total_seconds()))
        except Exception:
            pass
    return fallback


def get_json(path, tries=None):
    tries = HTTP_TRIES if tries is None else tries
    for a in range(tries):
        if _budget_exhausted():
            _bump('budget_skipped')
            return 'budget', None
        wait = min(MAX_BACKOFF_S, 1.0 * (2 ** a))
        try:
            _pace_wait()
            if _budget_exhausted():
                _bump('budget_skipped')
                return 'budget', None
            _bump('requests')
            code, body, hdrs = _http_get(API + path)
            if code == 200:
                _pace_ok()
                return 200, json.loads(body)
            if code == 404:
                return 404, None
            if code == 429:
                _bump('http_429')
                wait = _retry_after(hdrs, max(wait, 2.0 * (a + 1)))
                _pace_429(wait)
                continue  # the shared pause replaces this thread's own sleep
            else:
                _bump('http_%s' % code)
        except Exception:
            _bump('net_errors')
        if a < tries - 1:
            if _deadline[0] is not None and time.monotonic() + wait >= _deadline[0]:
                break
            time.sleep(wait)
    return 'err', None


def _pmap(fn, items):
    """Map fn over items with bounded concurrency, preserving input order."""
    items = list(items)
    if len(items) <= 1 or HTTP_WORKERS <= 1:
        return [fn(x) for x in items]
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(HTTP_WORKERS, len(items))) as ex:
        return list(ex.map(fn, items))


def _cache_path(ticker):
    return os.path.join(CACHE_DIR, hashlib.sha1(ticker.encode()).hexdigest() + '.json')


def _cache_get(ticker):
    if not CACHE_ENABLED:
        return None
    try:
        with open(_cache_path(ticker)) as f:
            d = json.load(f)
        if d.get('ticker') == ticker and isinstance(d.get('market'), dict) and d.get('src') in ('live', 'historical'):
            return d['market'], d['src']
    except Exception:
        pass
    return None


def _cache_put(ticker, market, src):
    if not CACHE_ENABLED:
        return
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        p = _cache_path(ticker)
        tmp = '%s.tmp.%d.%d' % (p, os.getpid(), threading.get_ident())
        with open(tmp, 'w') as f:
            json.dump({'ticker': ticker, 'src': src, 'market': market,
                       'cached_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}, f)
        os.replace(tmp, p)
    except Exception:
        pass


def get_market(ticker):
    """Return (market dict, 'live'|'historical'), (None, None) if not found, or (None, 'fetch_failed')
    when a request failed or the run budget ran out (CoS-048: never mistaken for 'no legs')."""
    failed = False
    s, d = get_json('/trade-api/v2/markets/' + ticker)
    if s == 200 and d and d.get('market'):
        return d['market'], 'live'
    failed |= s not in (200, 404)
    s, d = get_json('/trade-api/v2/historical/markets/' + ticker)
    if s == 200 and d and d.get('market'):
        return d['market'], 'historical'
    failed |= s not in (200, 404)
    return (None, 'fetch_failed') if failed else (None, None)


def get_market_cached(ticker):
    hit = _cache_get(ticker)
    if hit is not None:
        _bump('cache_hits')
        return hit
    m, src = get_market(ticker)
    if m is not None:
        _cache_put(ticker, m, src)
    return m, src


def _leg_results_batch(b):
    """Returns (results dict, set of tickers whose lookup failed after retries / budget)."""
    out, failed = {}, set()
    s, d = get_json('/trade-api/v2/markets?limit=200&tickers=' + ','.join(b))
    live_failed = s not in (200, 404)
    if live_failed:
        failed |= set(b)  # whole live batch unknown (old code silently marked these unfinalized)
    for m in (d or {}).get('markets', []) or []:
        out[m['ticker']] = {'result': m.get('result'), 'status': m.get('status'),
                            'expiration_value': m.get('expiration_value')}
    miss = [t for t in b if t not in out]
    if miss:
        s, d = get_json('/trade-api/v2/historical/markets?limit=200&tickers=' + ','.join(miss))
        if s not in (200, 404):
            failed |= set(miss)
        for m in (d or {}).get('markets', []) or []:
            out[m['ticker']] = {'result': m.get('result'), 'status': m.get('status'),
                                'expiration_value': m.get('expiration_value')}
    return out, failed - set(out)


def get_leg_results(tickers, failed_out=None):
    """Batched (40) leg-result lookups, batches fetched concurrently. Tickers whose lookup failed
    (HTTP error after retries, or budget exhausted) are added to failed_out when given."""
    out = {}
    tickers = sorted(set(tickers))
    batches = [tickers[i:i + 40] for i in range(0, len(tickers), 40)]
    for res, failed in _pmap(_leg_results_batch, batches):
        out.update(res)
        if failed_out is not None:
            failed_out |= failed
    return out


# ---------------------------------------------------------------- jsonl
def load_jsonl():
    rows = []
    with open(JSONL) as f:
        for i, line in enumerate(f):
            if line.strip():
                rows.append((i, json.loads(line)))
    return rows


def row_ticker(r):
    return r.get('ticker') or r.get('market_ticker')


def norm_side(s):
    return s.lower() if isinstance(s, str) else s


SERIES_SPORT = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cwbb'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'),
                ('KXWNBA', 'wnba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXMLB', 'mlb')]


def series_of(ticker):
    return ticker.split('-')[0]


def sport_from_series(ticker):
    ser = series_of(ticker)
    for pre, sp in SERIES_SPORT:
        if ser.startswith(pre):
            return sp
    return None


# ---------------------------------------------------------------- placement sources
def leg_ticker(l):
    for k in TICK_KEYS:
        v = l.get(k)
        if isinstance(v, str) and v.startswith('KX') and not v.startswith('KXMVE'):
            return v
    return None


def is_leglist(o):
    return (isinstance(o, list) and len(o) > 0 and all(isinstance(x, dict) for x in o)
            and sum(1 for x in o if leg_ticker(x)) >= max(1, len(o) // 2))


def find_leglists(o, depth=0, out=None, ancestors=None, with_ancestors=False):
    """Yield (ancestors list from outer to inner, legs list)."""
    if out is None:
        out = []
    if ancestors is None:
        ancestors = []
    if depth > 8:
        return out
    if is_leglist(o):
        out.append((list(ancestors), o))
        return out
    if isinstance(o, dict):
        for k, v in o.items():
            if k == 'legs' or isinstance(v, (dict, list)):
                find_leglists(v, depth + 1, out, ancestors + [o])
    elif isinstance(o, list):
        for v in o:
            if isinstance(v, (dict, list)):
                find_leglists(v, depth + 1, out, ancestors)
    return out


def combos_in(o, settled, depth=0, out=None):
    if out is None:
        out = set()
    if depth > 6:
        return out
    if isinstance(o, dict):
        vals = o.values()
    elif isinstance(o, list):
        vals = o
    else:
        return out
    for v in vals:
        if isinstance(v, str):
            if v in settled:
                out.add(v)
        elif isinstance(v, (dict, list)):
            combos_in(v, settled, depth + 1, out)
    return out


def iter_placement_sources(rows):
    for i, r in rows:
        if r.get('event') in ('settlement', 'missed_legs_final_regrade'):
            continue
        yield 'data/real_kalshi_combos.jsonl#%d' % i, r
    files = set()
    for pat in PLACEMENT_DIRS:
        files |= set(glob.glob(os.path.join(REPO, pat)))
    for f in sorted(files):
        rel = os.path.relpath(f, REPO)
        try:
            if f.endswith('.jsonl'):
                with open(f) as fh:
                    for j, line in enumerate(fh):
                        if line.strip():
                            try:
                                yield '%s#%d' % (rel, j), json.loads(line)
                            except Exception:
                                pass
            else:
                with open(f) as fh:
                    yield rel, json.load(fh)
        except Exception:
            continue


def source_priority(name):
    base = name.split('#')[0]
    fn = base.rsplit('/', 1)[-1]
    if base.startswith('research/live_snipe/') and fn.startswith('placed_'):
        return 0
    if base == 'data/real_kalshi_combos.jsonl':
        return 1
    if base.startswith('data/real_bets/'):
        return 2
    return 3


def build_placement_index(rows, combo):
    """combo ticker -> list of dicts {name, prio, method, overlap, top, legs:{(lt,side):leg}}"""
    settled = set(combo)
    apiset = {t: set(l['market_ticker'] for l in v['legs']) for t, v in combo.items()}
    idx = collections.defaultdict(set)
    for t, v in combo.items():
        for l in v['legs']:
            idx[l['market_ticker']].add(t)
    legs_files = collections.defaultdict(set)
    for i, r in rows:
        lf = r.get('legs_file')
        t = row_ticker(r)
        if lf and t in settled:
            legs_files[t].add(lf.replace(REPO + '/', ''))
    assign = collections.defaultdict(list)
    for name, o in iter_placement_sources(rows):
        lls = find_leglists(o, with_ancestors=True)
        base = name.split('#')[0]
        explicit_file = combos_in(o, settled)
        fname = base.rsplit('/', 1)[-1]
        fname_hits = set(t for t in settled if len(t.rsplit('-', 1)[-1]) >= 9 and t.rsplit('-', 1)[-1] in fname)
        lf_hits = set(t for t, fs in legs_files.items() if base in fs)
        for ancestors, legs in lls:
            ls = set(leg_ticker(l) for l in legs if leg_ticker(l))
            if not ls:
                continue
            # nearest ancestor container that names exactly one settled combo ticker
            explicit = set()
            for anc in reversed(ancestors):
                c = combos_in(anc, settled)
                if len(c) == 1:
                    explicit = c
                    break
                if len(c) > 1:
                    break  # ambiguous container (several combos); fall through
            if not explicit and len(explicit_file) == 1:
                explicit = set(explicit_file)
            cand = set(t for t in explicit if apiset[t] & ls)
            method = None
            if cand:
                method = 'combo_ticker_in_source'
            else:
                cand = set(t for t in (fname_hits | lf_hits) if len(apiset[t] & ls) / len(apiset[t]) >= 0.8)
                if cand:
                    method = 'legs_file_link' if cand & lf_hits else 'filename_suffix'
            if not cand:
                c2 = set()
                for x in ls:
                    c2 |= idx.get(x, set())
                best = sorted(((len(apiset[t] & ls) / len(apiset[t]), t) for t in c2), reverse=True)
                if best and best[0][0] >= 0.8:
                    top = [b for b in best if b[0] == best[0][0]]
                    if len(top) == 1:
                        cand = {top[0][1]}
                        method = 'leg_overlap'
            if not cand:
                continue
            legmap = {}
            for l in legs:
                lt = leg_ticker(l)
                if lt:
                    legmap[(lt, norm_side(l.get('side')))] = l
            top_fields = {}
            for src in reversed([a for a in ancestors if isinstance(a, dict)]):
                for k in TOP_KEYS:
                    if k in src and src[k] is not None and k not in top_fields:
                        top_fields[k] = src[k]
            for t in cand:
                assign[t].append({'name': name, 'prio': source_priority(name), 'method': method,
                                  'overlap': round(len(apiset[t] & ls) / len(apiset[t]), 4),
                                  'top': top_fields, 'legs': legmap})
    for t in assign:
        seen = set()
        dedup = []
        for s in assign[t]:
            key = (s['name'], tuple(sorted('%s|%s' % k for k in s['legs'])))
            if key in seen:
                continue
            seen.add(key)
            dedup.append(s)
        dedup.sort(key=lambda s: (s['prio'], -s['overlap'], s['name']))
        assign[t] = dedup
    return assign


def lookup_leg(src, lt, side):
    legs = src['legs']
    if (lt, side) in legs:
        return legs[(lt, side)]
    # source leg without a recorded side: use it only if the ticker appears once in the
    # source AND the placed side is yes (older legs files omitted the side for YES legs;
    # a side-less record is never attached to a NO leg).
    same = [k for k in legs if k[0] == lt]
    if len(same) == 1 and same[0][1] is None and side == 'yes':
        return legs[same[0]]
    return None


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def p_cal_is_ask(l):
    # Bugs BUG-041 Dec 11: cal_prob's missing-model fallback stamps cal_p == side_ask; that is the market price, not a calibrated p
    a, c = num(l.get('side_ask')), num(l.get('p_cal'))
    return a is not None and c is not None and abs(a - c) < 1e-9


def has_model_fields(l):
    return any(l.get(k) is not None for k in ('model_p', 'p_adj', 'cal_use')) or (l.get('p_cal') is not None and not p_cal_is_ask(l))


def join_model(sources, lt, side):
    """Pick each model field from the best-priority source that has it."""
    out = {k: None for k in ('model_p', 'p_adj', 'cal_use', 'p_cal', 'side_ask', 'sport',
                             'model_source', 'leg_floor_rule')}
    prov = {}
    alts = {}
    for src in sources:
        l = lookup_leg(src, lt, side)
        if l is None:
            continue
        def take(field, keys, transform=None):
            if out.get(field) is not None:
                return
            for k in keys:
                v = l.get(k)
                if v is None:
                    continue
                if transform:
                    v = transform(k, v)
                    if v is None:
                        continue
                out[field] = v
                prov[field] = '%s:%s' % (src['name'], k)
                return
        take('model_p', ('model_p',))
        take('p_adj', ('p_adj',))
        take('cal_use', ('cal_use',))
        take('p_cal', ('p_cal', 'cal_p'))
        def price(k, v):
            v = num(v)
            if v is None:
                return None
            if k == 'yes_ask' and v > 1:
                v = v / 100.0  # stored in cents
            if side == 'no' and k == 'yes_ask':
                return None  # yes-side price is not the NO side's ask
            return v
        take('side_ask', ('side_ask', 'ask', 'live_ask', 'price', 'market_ask', 'yes_ask'), price)
        take('sport', ('sport', 'league'))
        take('model_source', ('p_source', 'model_source', 'probability_source'))
        take('leg_floor_rule', ('floor_rule',))
        for k in ('p', 'model', 'hit_prob', 'raw_p'):
            if k in l and l[k] is not None and k not in alts:
                alts[k] = l[k]
    return out, prov, alts


# ---------------------------------------------------------------- main
def now_pt():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def leg_outcome(result, side):
    if result == 'scalar':
        return 'void'
    if result in ('', None):
        return 'unfinalized'
    if result == side:
        return 'hit'
    return 'miss'


def signature(legs):
    return sorted((l['market_ticker'], l.get('side') or '', l['outcome']) for l in legs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--out', default=None, help='write the rows that would be appended to this file instead of the jsonl (testing)')
    ap.add_argument('--summary', default=None, help='write a JSON summary of the current leg_grades state')
    args = ap.parse_args()

    rows = load_jsonl()
    by_ticker = collections.OrderedDict()
    for i, r in rows:
        t = row_ticker(r)
        if t:
            by_ticker.setdefault(t, []).append(r)

    # settled tickets and canonical settlement ref
    settled = collections.OrderedDict()
    for t, v in by_ticker.items():
        sts = [r for r in v if r.get('event') == 'settlement']
        if sts:
            settled[t] = sts
    ref_users = collections.defaultdict(set)
    for t, sts in settled.items():
        for r in sts:
            ref_users[r['ref_id']].add(t)

    existing = collections.defaultdict(list)  # ticker -> leg_grades rows in file order
    for i, r in rows:
        if r.get('row_type') == 'leg_grades':
            existing[r.get('ticker')].append(r)

    # combo legs (CoS-048: fetched concurrently, settled combo markets cached across runs)
    combo = {}
    no_legs = []
    deferred = []  # tickets whose market or leg-result fetch failed this run: not graded, retried next run
    _deadline[0] = time.monotonic() + RUN_BUDGET_S if RUN_BUDGET_S > 0 else None
    fetched = dict(zip(settled.keys(), _pmap(get_market_cached, list(settled.keys()))))
    for t, sts in settled.items():
        m, src = fetched[t]
        if src == 'fetch_failed':
            deferred.append(t)
            continue
        legs = []
        if m:
            legs = [{'market_ticker': l['market_ticker'], 'side': norm_side(l.get('side'))}
                    for l in (m.get('mve_selected_legs') or [])]
        if not legs and m and not t.startswith('KXMVE'):
            side = None
            for r in by_ticker[t]:
                if r.get('side'):
                    side = norm_side(r['side'])
            legs = [{'market_ticker': t, 'side': side}]
        if not legs:
            no_legs.append(t)
            continue
        combo[t] = {'legs': legs, 'src': src, 'result': m.get('result'),
                    'allowed_leg_misses': m.get('allowed_leg_misses')}

    failed_legs = set()
    legres = get_leg_results((l['market_ticker'] for v in combo.values() for l in v['legs']), failed_legs)
    for t in [t for t in combo if any(l['market_ticker'] in failed_legs for l in combo[t]['legs'])]:
        # CoS-048: a failed leg lookup used to be written as 'unfinalized'; defer the ticket instead
        deferred.append(t)
        del combo[t]
    placement = build_placement_index(rows, combo)

    # single-market tickets: the placed jsonl row itself carries model fields
    for t in combo:
        if not t.startswith('KXMVE'):
            for r in by_ticker[t]:
                if r.get('event') in ('settlement', 'missed_legs_final_regrade'):
                    continue
                leg = {'ticker': t, 'side': norm_side(r.get('side')), 'model_p': r.get('model_p'),
                       'price': r.get('price')}
                placement[t].append({'name': 'data/real_kalshi_combos.jsonl (placed row %s)' % r.get('id'),
                                     'prio': 1, 'method': 'single_market_placed_row', 'overlap': 1.0,
                                     'top': {}, 'legs': {(t, leg['side']): leg}})

    graded_at = now_pt()
    new_rows = []
    report = {'tickets_settled': len(settled), 'tickets_with_legs': len(combo),
              'tickets_without_legs': no_legs, 'appended': [], 'skipped_unchanged': [],
              'versioned': []}
    if deferred:
        report['deferred_fetch_failed'] = sorted(deferred)
    for t, sts in settled.items():
        if t not in combo:
            continue
        nonbf = [r for r in sts if not str(r.get('ref_id', '')).startswith('api_backfill')]
        srow = nonbf[0] if nonbf else sts[0]
        sref = srow['ref_id']
        base_ref = sref
        if len(ref_users[sref]) > 1:
            base_ref = '%s__%s' % (sref, t.split('-', 1)[1])
        tag = srow.get('tag')
        if not tag:
            tags = [r.get('tag') for r in by_ticker[t] if r.get('tag') and r.get('tag') not in GENERIC_TAGS]
            tag = tags[0] if tags else None
        order_id = srow.get('order_id')
        if not order_id:
            oids = [r.get('order_id') for r in by_ticker[t] if r.get('order_id')]
            order_id = oids[0] if oids else None
        srcs = placement.get(t, [])
        legs_out = []
        for l in combo[t]['legs']:
            lt, side = l['market_ticker'], l['side']
            lr = legres.get(lt)
            res = lr.get('result') if lr else None
            leg = {'market_ticker': lt, 'side': side, 'series': series_of(lt),
                   'sport_from_series': sport_from_series(lt), 'result': res if lr else None,
                   'outcome': leg_outcome(res, side) if lr else 'unfinalized',
                   'expiration_value': (lr or {}).get('expiration_value'),
                   'market_status': (lr or {}).get('status')}
            mf, prov, alts = join_model(srcs, lt, side)
            leg.update(mf)
            if p_cal_is_ask(leg):  # BUG-041: ask fallback is not a calibrated p; keep the value in its own field
                leg['p_cal_ask_fallback'] = leg['p_cal']
                leg['p_cal'] = None
            leg['model_fields_from'] = prov or None
            if alts:
                leg['placement_p_alt'] = alts
            legs_out.append(leg)
        cnt = collections.Counter(l['outcome'] for l in legs_out)
        top = {}
        for s in srcs:
            for k in ('model_floor', 'floor_test', 'floor_rule', 'gate', 'target_multiple'):
                if k in s['top'] and k not in top:
                    top[k] = s['top'][k]
        floor_tier = None
        if top.get('model_floor') is not None:
            floor_tier = top['model_floor']
        elif top.get('floor_test') is not None:
            try:
                floor_tier = float(top['floor_test']) / 100.0
            except Exception:
                floor_tier = top['floor_test']
        prev = existing.get(t, [])
        if prev:
            last = prev[-1]
            if signature(last.get('legs', [])) == signature(legs_out):
                report['skipped_unchanged'].append(t)
                continue
            ver = len(prev) + 1
            ref = '%s_leg_grades_v%d' % (base_ref, ver)
            report['versioned'].append(ref)
        else:
            ref = '%s_leg_grades' % base_ref
        n_model = sum(1 for l in legs_out if has_model_fields(l))
        n_model_p = sum(1 for l in legs_out if l.get('model_p') is not None and l.get('model_source') != 'market_fallback')
        row = {
            'row_type': 'leg_grades',
            'is_correction': False,
            'ref_id': ref,
            'corrects_ref_id': sref,
            'settlement_ref_id': sref,
            'tag': tag,
            'order_id': order_id,
            'ticker': t,
            'ticket_type': 'combo' if t.startswith('KXMVE') else 'single_market',
            'ticket_result': combo[t]['result'],  # Kalshi market result ('yes'/'no'), NOT win/loss: a NO single with result 'yes' lost
            'ticket_won': ticket_won(cnt),  # Bugs Dec 9: True/False from leg outcomes, None while any leg is unfinalized
            'n_legs': len(legs_out),
            'n_hit': cnt['hit'],
            'n_miss': cnt['miss'],
            'n_void': cnt['void'],
            'n_unfinalized': cnt['unfinalized'],
            'graded_complete': cnt['unfinalized'] == 0,
            'n_legs_with_model_fields': n_model,  # BUG-041: excludes p_cal equal to side_ask (ask fallback)
            'n_legs_with_model_p': n_model_p,
            'builder_model_floor': top.get('model_floor'),
            'builder_floor_test': top.get('floor_test'),
            'builder_floor_rule': top.get('floor_rule'),
            'builder_gate': top.get('gate'),
            'floor_tier': floor_tier,
            'placement_sources': [{'name': s['name'], 'method': s['method'], 'leg_overlap': s['overlap']} for s in srcs],
            'legs_from': 'kalshi_public_%s' % combo[t]['src'],
            'legs': legs_out,
            'stake': None,
            'pnl': None,
            'source': SOURCE,
            'graded_at': graded_at,
            'note': 'Per-leg grades for Strategy Lab / Model Researcher floor-tier hit rates. Not a settlement; stake and pnl are null on purpose. Do not sum.',
        }
        if prev:
            row['supersedes_ref_id'] = prev[-1].get('ref_id')
        new_rows.append(row)
        report['appended'].append(ref)

    if new_rows and args.out:
        with open(args.out, 'w') as f:
            for r in new_rows:
                f.write(json.dumps(r, separators=(', ', ': ')) + '\n')
    elif new_rows and not args.dry_run:
        with open(JSONL, 'a') as f:
            for r in new_rows:
                f.write(json.dumps(r, separators=(', ', ': ')) + '\n')

    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in report.items()}, indent=1))
    if no_legs:
        print('NO LEGS:', no_legs)
    _deadline[0] = None
    if deferred:
        print('DEFERRED (fetch failed or run budget exhausted; retried next run):', sorted(deferred),
              dict(_stats), file=sys.stderr)

    if args.summary:
        # summarize the latest leg_grades row per ticket (existing in jsonl + new rows,
        # including in --dry-run)
        latest = {}
        for i, r in load_jsonl():
            if r.get('row_type') == 'leg_grades':
                latest[r['ticker']] = r
        for r in new_rows:
            latest[r['ticker']] = r
        json.dump(summarize(latest, no_legs), open(args.summary, 'w'), indent=1)
        print('summary written', args.summary)


def band(v):
    if v is None:
        return 'no value'
    edges = [0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]
    lo = None
    for e in edges:
        if v >= e:
            lo = e
    if lo is None:
        return '<0.50'
    i = edges.index(lo)
    hi = edges[i + 1] if i + 1 < len(edges) else 1.0
    return '%.2f-%.2f' % (lo, hi)


def summarize(latest, no_legs):
    tot = collections.Counter()
    tickets_complete = 0
    legs_model = 0
    by = {k: collections.defaultdict(collections.Counter) for k in ('cal_use', 'p_adj', 'side_ask', 'floor_tier')}
    by_sport = collections.defaultdict(collections.Counter)
    distinct = collections.defaultdict(collections.Counter)  # (leg, side) -> outcome counts across tickets
    n_tickets_no_source = 0
    for t, r in latest.items():
        if r.get('graded_complete'):
            tickets_complete += 1
        if not r.get('placement_sources'):
            n_tickets_no_source += 1
        for l in r['legs']:
            o = l['outcome']
            tot[o] += 1
            tot['legs'] += 1
            if has_model_fields(l):
                legs_model += 1
            for k in ('cal_use', 'p_adj', 'side_ask'):
                by[k][band(l.get(k))][o] += 1
            ft = r.get('floor_tier')
            by['floor_tier'][('%.2f' % ft) if isinstance(ft, (int, float)) else 'no floor recorded'][o] += 1
            by_sport[l.get('sport') or l.get('sport_from_series') or 'unknown'][o] += 1
            distinct[(l['market_ticker'], l.get('side'))][o] += 1
    def fmt(d):
        out = {}
        for b in sorted(d):
            c = d[b]
            dec = c['hit'] + c['miss']
            out[b] = {'hit': c['hit'], 'miss': c['miss'], 'void': c['void'], 'unfinalized': c['unfinalized'],
                      'hit_rate_decided': round(c['hit'] / dec, 4) if dec else None}
        return out
    return {
        'tickets_with_leg_grades': len(latest),
        'tickets_graded_complete': tickets_complete,
        'tickets_without_legs': no_legs,
        'tickets_without_placement_source': n_tickets_no_source,
        'legs': tot['legs'],
        'hit': tot['hit'], 'miss': tot['miss'], 'void': tot['void'], 'unfinalized': tot['unfinalized'],
        'legs_with_model_fields': legs_model,
        'distinct_leg_sides': len(distinct),
        'by_cal_use_band': fmt(by['cal_use']),
        'by_p_adj_band': fmt(by['p_adj']),
        'by_side_ask_band': fmt(by['side_ask']),
        'by_builder_floor_tier': fmt(by['floor_tier']),
        'by_sport': fmt(by_sport),
    }


if __name__ == '__main__':
    main()
