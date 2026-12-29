#!/usr/bin/env python3
"""BUG-022 helper (Bugs, Dec 9 2026): status-aware wrapper around Strategy Lab's exp221_forward.settle_public.

Problem: exp221_forward.settle_public(tickers, res, cp, max_get=400) stops after 400 successful public GETs per call and
returns only that GET count. It caches finalized yes/no only, so a ticker missing from `res` afterwards can be any of:
  - finalized scalar (Kalshi void; never cached, so re-fetched on every run),
  - not finalized yet,
  - fetch error,
  - never fetched because the 400 cap was hit.
Callers that treat `y is None` as "void/scalar/unfinalized" (exp237_backfill.py:120) therefore mislabel cap-skipped legs.

This module does NOT edit any frozen exp file. It calls the SAME public-GET function with a high cap, and classifies every
ticker that is still missing with one extra public GET each:
  settled_yes / settled_no   -> added to `res` (and appended to the shared yes/no cache, same format as settle_public)
  void_scalar                -> recorded in a NEW sidecar settle_status_cache.jsonl (never written into `res` or the shared cache,
                                because callers compute y = (res[tk] == side), which would score a scalar as a miss)
  unfinalized                -> recorded in the sidecar only after tip + UNFINALIZED_TTL_H; before that it is re-checked
  fetch_error                -> never cached
  not_checked_budget         -> the caller's own status_budget ran out (explicit, never silently a void)
Known scalars are skipped without a GET (sidecar + Forward Tracker results.jsonl status 'void').

CLI (public unauthenticated GETs only; appends only to pools/results_public_cache.jsonl and the new sidecar):
  python3 research/bugs/settle_status.py audit                 offline: replay default-cap callers' need lists from local caches
  python3 research/bugs/settle_status.py prewarm [--max-get N]  fetch + classify what the default-cap callers still need
  python3 research/bugs/settle_status.py check TICKER [...]     classify specific tickers
"""
import os, sys, json, datetime, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SL = os.path.join(ROOT, 'research', 'strategy_lab')
POOLS = os.path.join(SL, 'pools')
SHARED_CACHE = os.path.join(POOLS, 'results_public_cache.jsonl')
STATUS_CACHE = os.path.join(HERE, 'settle_status_cache.jsonl')   # new file (Bugs), append-only; kept out of Strategy Lab pools/
FT_RESULTS = os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')
PT = datetime.timezone(datetime.timedelta(hours=-8))
DEFAULT_CAP = 400
BIG_CAP = 10 ** 9
UNFINALIZED_TTL_H = 6.0
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'

SETTLED = ('settled_yes', 'settled_no')
VOID = 'void_scalar'
UNFINALIZED = 'unfinalized'
FETCH_ERROR = 'fetch_error'
NOT_CHECKED = 'not_checked_budget'


def now_pt():
    return datetime.datetime.now(PT)


# CoS-054 (Bugs, Dec 23 2026): malformed JSONL lines are skipped and counted here instead of crashing a caller.
JSONL_SKIPPED = {}   # path -> number of malformed / non-object lines skipped in this process


def _note_skip(path, lineno, why):
    JSONL_SKIPPED[path] = JSONL_SKIPPED.get(path, 0) + 1
    print(f'WARNING: {path}:{lineno}: skipped malformed JSONL line ({why})', file=sys.stderr, flush=True)


def _jl(path):
    """Yield dict records from a JSONL file; malformed or non-object lines are skipped, counted and warned (CoS-054)."""
    if not os.path.exists(path):
        return
    with open(path, 'rb') as fh:
        for i, raw in enumerate(fh, 1):
            if not raw.strip():
                continue
            try:
                rec = json.loads(raw)
            except Exception as e:
                _note_skip(path, i, type(e).__name__)
                continue
            if not isinstance(rec, dict):
                _note_skip(path, i, 'not a JSON object')
                continue
            yield rec


def jsonl_skip_warnings():
    return [f'{n} malformed JSONL line(s) skipped in {p}' for p, n in sorted(JSONL_SKIPPED.items())]


def _tolerant_log_rows(F, dmin):
    """Same selection as the frozen exp221_forward.log_rows(dmin) (tracker log src=live + pools/pool_*.jsonl +
    pools/nba_spread_*.jsonl, ticker date >= dmin, last pre-tip row per (ticker, side)), except a malformed line is skipped
    and counted instead of raising JSONDecodeError. exp221_forward.py:70 had no try/except (CoS-054 crash)."""
    import glob
    L = F.L
    last = {}

    def take(r):
        if 'ticker' not in r or 'side' not in r or 'logged_at' not in r:
            return
        d = L.tkdate(r['ticker'])
        if not d or d < dmin: return
        if r.get('tip') and r.get('logged_at') and r['logged_at'] >= r['tip']: return
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r

    logp = os.path.join(L.FT, 'log.jsonl')
    if os.path.exists(logp):
        with open(logp, 'rb') as fh:
            for i, raw in enumerate(fh, 1):
                if b'-26DEC' not in raw and b'-27' not in raw: continue
                try:
                    r = json.loads(raw)
                except Exception as e:
                    _note_skip(logp, i, type(e).__name__); continue
                if not isinstance(r, dict):
                    _note_skip(logp, i, 'not a JSON object'); continue
                if r.get('src') == 'live': take(r)
    for p in sorted(glob.glob(os.path.join(F.POOLS, 'pool_*.jsonl')) + glob.glob(os.path.join(F.POOLS, 'nba_spread_*.jsonl'))):
        for r in _jl(p):
            take(r)
    return last


def _tolerant_results(F):
    """Same content as the frozen exp221_forward.results(): finalized yes/no from Forward Tracker results.jsonl, then the
    shared public cache for tickers not already known. Malformed lines skipped and counted (the frozen cache loop,
    exp221_forward.py:86, had no try/except)."""
    res = {}
    for t in _jl(os.path.join(F.L.FT, 'results.jsonl')):
        if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no') and 'ticker' in t:
            res[t['ticker']] = t['result']
    cp = os.path.join(F.POOLS, 'results_public_cache.jsonl')
    for t in _jl(cp):
        if 'ticker' in t and 'result' in t:
            res.setdefault(t['ticker'], t['result'])
    return res, cp


def load_known(shared_cache=SHARED_CACHE, status_cache=STATUS_CACHE, ft_results=FT_RESULTS):
    """returns (res, voids): res = ticker -> 'yes'/'no' (same content as exp221 results()); voids = ticker -> record."""
    res, voids = {}, {}
    for t in _jl(ft_results):
        if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'):
            res[t['ticker']] = t['result']
        elif t.get('result') == 'scalar' or t.get('status') == 'void':
            voids[t['ticker']] = dict(ticker=t['ticker'], status=VOID, source='forward_tracker_results')
    for t in _jl(shared_cache):
        if t.get('result') in ('yes', 'no'):
            res.setdefault(t['ticker'], t['result'])
    for t in _jl(status_cache):
        if t.get('status') == VOID:
            voids[t['ticker']] = t
        elif t.get('status') == UNFINALIZED:
            voids.setdefault(t['ticker'], t)   # provisional; re-checked after TTL
    for k in list(voids):
        if k in res:
            del voids[k]
    return res, voids


def _provisional_fresh(rec, now):
    if rec.get('status') != UNFINALIZED:
        return False
    try:
        at = datetime.datetime.fromisoformat(rec['checked_at'])
    except Exception:
        return False
    return (now - at).total_seconds() < UNFINALIZED_TTL_H * 3600


def public_get(ticker):
    """one public unauthenticated GET /markets/{ticker}; returns market dict or raises."""
    import urllib.request
    req = urllib.request.Request(f'{KALSHI}/markets/{ticker}', headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    return json.load(urllib.request.urlopen(req, timeout=30))['market']


def classify_market(m):
    st, r = m.get('status'), m.get('result')
    if st in ('finalized', 'settled'):
        if r == 'yes':
            return 'settled_yes'
        if r == 'no':
            return 'settled_no'
        if r == 'scalar':
            return VOID
    return UNFINALIZED


def _append(path, rec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'a') as fh:
        fh.write(json.dumps(rec) + '\n')


def settle_status(tickers, res=None, voids=None, max_get=None, status_budget=BIG_CAP, fetch=None, bulk=None,
                  shared_cache=SHARED_CACHE, status_cache=STATUS_CACHE, write=True, label=''):
    """Settle + classify `tickers`.
    res: dict ticker->'yes'/'no' (mutated in place, only with yes/no). voids: dict ticker->record (read only here).
    bulk: optional first pass with the frozen exp221 settle_public (e.g. to reproduce a caller's cap). Default None = no bulk
          pass, so each unknown ticker costs exactly one public GET (a bulk pass would GET scalars/unfinalized twice).
    max_get: cap for that bulk pass (only used when bulk is given).
    status_budget: max classification GETs.
    Returns dict(status={ticker: status}, counts=Counter, bulk_gets, status_gets, cap_hit, warnings)."""
    fetch = fetch or public_get
    if res is None or voids is None:
        r0, v0 = load_known(shared_cache, status_cache)
        res = r0 if res is None else res
        voids = v0 if voids is None else voids
    now = now_pt()
    order = list(dict.fromkeys(t for t in tickers if t))
    status, warnings = {}, []
    todo = []
    for t in order:
        if t in res:
            status[t] = 'settled_' + res[t]
        elif t in voids and (voids[t].get('status') == VOID or _provisional_fresh(voids[t], now)):
            status[t] = voids[t]['status']
        else:
            todo.append(t)
    bulk_gets = bulk(todo, res, shared_cache, BIG_CAP if max_get is None else max_get) if (todo and bulk is not None) else 0
    status_gets = 0
    for t in todo:
        if t in res:
            status[t] = 'settled_' + res[t]
            continue
        if status_gets >= status_budget:
            status[t] = NOT_CHECKED
            continue
        status_gets += 1
        try:
            m = fetch(t)
        except Exception as e:
            status[t] = FETCH_ERROR
            warnings.append(f'fetch_error {t}: {type(e).__name__}')
            continue
        s = classify_market(m)
        if s in SETTLED:
            res[t] = s.split('_')[1]
            if write:
                _append(shared_cache, dict(ticker=t, result=res[t], fetched_at=now_pt().isoformat(timespec='seconds')))
        elif s == VOID and write:
            _append(status_cache, dict(ticker=t, status=VOID, kalshi_status=m.get('status'), checked_at=now_pt().isoformat(timespec='seconds')))
        elif s == UNFINALIZED and write and _past_tip_long_enough(t, now):
            _append(status_cache, dict(ticker=t, status=UNFINALIZED, kalshi_status=m.get('status'), checked_at=now_pt().isoformat(timespec='seconds')))
        status[t] = s
    counts = collections.Counter(status.values())
    unresolved_after_bulk = sum(1 for t in todo if status.get(t) not in SETTLED)
    cap_hit = bool(todo) and bulk is not None and max_get is not None and bulk_gets >= max_get
    if cap_hit:
        w = (f'SETTLE CAP HIT{" (" + label + ")" if label else ""}: bulk fetch stopped at max_get={max_get}; '
             f'{unresolved_after_bulk} requested tickers were not settled by it. They are NOT voids; see status counts {dict(counts)}.')
        warnings.append(w)
        print('WARNING: ' + w, file=sys.stderr, flush=True)
    if counts.get(NOT_CHECKED):
        w = f'{counts[NOT_CHECKED]} tickers not checked (status_budget={status_budget}); unknown, not void.'
        warnings.append(w)
        print('WARNING: ' + w, file=sys.stderr, flush=True)
    return dict(status=status, counts=dict(counts), bulk_gets=bulk_gets, status_gets=status_gets, cap_hit=cap_hit, warnings=warnings)


_MON = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}


def _past_tip_long_enough(ticker, now):
    """ticker date < today (PT) means the game day is over; used only to decide whether to cache an 'unfinalized' probe."""
    import re
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ticker)
    if not m or m.group(2) not in _MON:
        return False
    d = datetime.date(2000 + int(m.group(1)), _MON[m.group(2)], int(m.group(3)))
    return d < now.date()


# ---------------- default-cap callers: offline need-list replay ----------------
def _need_lists():
    """Rebuild the ticker list each default-cap caller passes to settle_public, without network. Returns {caller: [tickers]}."""
    sys.path.insert(0, SL); sys.dont_write_bytecode = True
    import exp221_forward as F
    out = {}
    # CoS-054: tolerant copies of the frozen readers; identical on clean files, skip malformed lines instead of rc=1.
    last = _tolerant_log_rows(F, F.D9); res, _ = _tolerant_results(F); now = F.now_pt(); d0 = F.to_df(last, res)
    out['exp221_forward idea290 (:119)'] = [t for t, tp in zip(d0.ticker, d0.tip) if tp and tp < now and t not in res]
    ds = d0[d0.fam == 'spread']
    out['exp221_forward idea292 (:169)'] = [t for t, tp in zip(ds.ticker, ds.tip) if tp and tp < now and t not in res]
    dc = ds[ds.sport == 'cbb']
    out['exp223_idea292b (:47)'] = [t for t, tp in zip(dc.ticker, dc.tip) if tp and tp < F.now_pt() and t not in res]
    fz = os.path.join(SL, 'exp223_twins_frozen.jsonl')
    ents = list(_jl(fz))
    need = sorted({l['ticker'] for e in ents for l in e['real_legs']} | {c[0] for e in ents for arm in ('A', 'B') for tw in e[arm] for c in tw if c})
    out['exp223_twins score (:174)'] = [t for t in need if t not in res]
    import exp224_tworegime as T
    ents = list(_jl(T.FROZEN))
    ents = list({(e['ticker'], e['side']): e for e in ents}.values())
    nw = datetime.datetime.now(F.PT).timestamp()
    own = sorted({e['ticker'] for e in ents if T.ep(e['tip']) < nw})
    need = own + sorted({c[0] for e in ents if e['kind'] == 'H' for c in e['R'] + e['R_we']} - set(own))
    out['exp224_tworegime score (:193)'] = [t for t in need if t not in res]
    v = os.path.join(SL, 'exp224_v293c_frozen.jsonl')
    out['exp224_v293c score (:79)'] = [] if not os.path.exists(v) else None
    import exp225_drift_dose as X
    fe = list(_jl(os.path.join(SL, 'exp225_forward', 'frozen.jsonl')))
    legs = [dict(ticker=e['ticker'], side=e['side']) for e in fe if e.get('late') and X.ep(e['tip']) < nw and e['legdate'] >= X.FWD_START]
    out['exp225_drift_dose forward score (:139)'] = sorted({g['ticker'] for g in legs} - set(res))
    return out


def audit():
    res, voids = load_known()
    rep = dict(run_at=now_pt().isoformat(timespec='seconds'), default_cap=DEFAULT_CAP, callers={})
    for name, need in _need_lists().items():
        if need is None:
            rep['callers'][name] = 'frozen file missing; skipped'
            continue
        u = list(dict.fromkeys(need))
        known_void = [t for t in u if t in voids and voids[t].get('status') == VOID]
        unknown = [t for t in u if t not in voids]
        rep['callers'][name] = dict(need=len(u), known_void_scalar=len(known_void), unknown_status=len(unknown),
                                    over_default_cap=max(0, len(u) - DEFAULT_CAP),
                                    note='unknown_status = not yes/no and not a known scalar: in-progress, unfinalized, fetch error, or skipped by the cap')
    return rep


def main(argv):
    cmd = argv[1] if len(argv) > 1 else 'audit'
    if cmd == 'audit':
        rep = audit()
        if JSONL_SKIPPED:
            rep['jsonl_skipped'] = dict(JSONL_SKIPPED)
        print(json.dumps(rep, indent=1, default=str))
    elif cmd == 'check':
        r = settle_status(argv[2:], write='--write' in argv)
        r['status'] = dict(sorted(r['status'].items()))
        print(json.dumps(r, indent=1))
    elif cmd == 'prewarm':
        cap = int(argv[argv.index('--max-get') + 1]) if '--max-get' in argv else BIG_CAP
        needs = _need_lists()
        allt = sorted({t for v in needs.values() if v for t in v})
        r = settle_status(allt, max_get=cap, label='prewarm default-cap callers')
        r.pop('status')
        if JSONL_SKIPPED:   # CoS-054: report skipped malformed lines instead of crashing
            r['warnings'] = list(r['warnings']) + jsonl_skip_warnings()
            r['jsonl_skipped'] = dict(JSONL_SKIPPED)
        print(json.dumps(r, indent=1))
    else:
        print(__doc__)


if __name__ == '__main__':
    main(sys.argv)
