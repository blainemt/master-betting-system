"""Live sharp-vs-soft gap scanner (paper:gap_scan). Spec: research/edge_lab/PREREG_GAP_SCAN.md.

For every Dabble/Underdog prop, Kalshi game market and Kalshi player-prop ladder strike on
games that have not started, derive the sharp fair probability at that exact strike
(Pinnacle power de-vig; nearest-Pinnacle-anchor distribution interpolation when the strike
isn't listed; FanDuel+Bovada exact-strike median when Pinnacle is absent), compare to the
venue break-even and overlay our latest frozen model probability. Read-only on the recorder
and app stores; no network; DraftKings never used.
"""
import json
import math
import os
import sqlite3
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

from models.harness import norm_name

TAG = 'paper:gap_scan'
VERSION = 'gap_scan_v1'
MIN_GAP = .05
SOFT = ('Dabble', 'Underdog')
REFS = ('Pinnacle', 'FanDuel', 'Bovada')
CAPTURE_WINDOW_S = 180
PREGAME_MIN_S = 180
POISSON_R = 1e6
DABBLE_2LEG = .5774  # Dabble US All-In 2-pick fixed-payout break-even (dabble_payouts.py), descriptive comparator
ROOT = Path(__file__).resolve().parent


def data_dir():
    return Path(os.environ.get('MB_DATA_DIR', ROOT / 'data'))


def snapshot_path():
    return Path(os.environ.get('MB_SNAPSHOT_DB', data_dir() / 'snapshots.db'))


def utc(v):
    d = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def implied(price):
    price = float(price)
    return 100 / (price + 100) if price > 0 else -price / (100 - price)


def power_devig(a, b):
    pa, pb = implied(a), implied(b)
    lo, hi = 1e-5, 100.
    for _ in range(60):
        k = (lo + hi) / 2
        if pa ** k + pb ** k > 1: lo = k
        else: hi = k
    k = (lo + hi) / 2; x, y = pa ** k, pb ** k
    return x / (x + y)


def kalshi_break_even(ask):
    return ask + .07 * ask * (1 - ask)


def gap_bucket(g):
    g *= 100
    return '[5,10)' if g < 10 else '[10,20)' if g < 20 else '[20,30)' if g < 30 else '30+'


def age_bucket(minutes):
    if minutes is None: return 'unknown'
    return '<15m' if minutes < 15 else '15-60m' if minutes < 60 else '1-3h' if minutes < 180 else '3h+'


OPP = {'over': 'under', 'under': 'over', 'home': 'away', 'away': 'home'}


def opp_line(market, line):
    return -line if market == 'SPREAD' and line is not None else line


# ---------------------------------------------------------------- loading
def _latest(rows):
    """Keep each source's latest capture per (book, event, market, player)."""
    newest = {}
    for r in rows:
        k = (r['book'], r['event_id'], r['market'], r['pnorm'])
        if k not in newest or r['fetched_at'] > newest[k]: newest[k] = r['fetched_at']
    out = []
    for r in rows:
        top = newest[(r['book'], r['event_id'], r['market'], r['pnorm'])]
        if (utc(top) - utc(r['fetched_at'])).total_seconds() <= CAPTURE_WINDOW_S: out.append(r)
    return out


def load(now=None, as_of=None, event_ids=None, master=None, snap=None):
    """Normalized quotes captured at or before as_of (default now) for pregame events."""
    now = utc(now or datetime.now(timezone.utc)); as_of = utc(as_of) if as_of else now
    master = master or str(data_dir() / 'master.db'); snap = snap or str(snapshot_path())
    lookback = (as_of - timedelta(hours=18)).isoformat(); cut = as_of.isoformat()
    m = sqlite3.connect('file:' + master + '?mode=ro', uri=True, timeout=10); m.row_factory = sqlite3.Row
    if event_ids is None:
        events = {r['event_id']: dict(r) for r in m.execute('SELECT * FROM events WHERE start_utc>?', ((now + timedelta(seconds=PREGAME_MIN_S)).isoformat(),))}
    else:
        events = {r['event_id']: dict(r) for r in m.execute('SELECT * FROM events WHERE event_id IN (%s)' % ','.join('?' * len(event_ids)), list(event_ids))}
    ids = list(events)
    rows = []
    if not ids:
        m.close(); return dict(events=events, quotes=[], news=[], now=now.isoformat(), as_of=cut)
    ph = ','.join('?' * len(ids))

    def add(r, book, origin, ask=None, ask_size=None, extra=None):
        rows.append(dict(book=book, league=r['league'], event_id=str(r['event_id']), market=r['market'], player=r['player'] or None,
                         pnorm=norm_name(r['player'] or ''), selection=r['selection'], line=r['line'], price=r['price'],
                         ask=ask, ask_size=ask_size, fetched_at=r['fetched_at'], origin=origin, quote_id=r['id'], **(extra or {})))
    books = SOFT + REFS
    for r in m.execute(f"SELECT * FROM quotes WHERE event_id IN ({ph}) AND fetched_at>? AND fetched_at<=? AND pregame=1 AND book IN ({','.join('?'*(len(books)+1))})", ids + [lookback, cut] + list(books) + ['Kalshi']):
        if r['book'] == 'Kalshi':
            if r['player'] or r['market'] not in ('ML', 'SPREAD', 'TOTAL'): continue
            add(r, 'Kalshi', 'master.quotes', ask=r['ask'])
        else: add(r, r['book'], 'master.quotes')
    m.close()
    news = []
    if Path(snap).exists():
        s = sqlite3.connect('file:' + snap + '?mode=ro', uri=True, timeout=10); s.row_factory = sqlite3.Row
        # line_event_time is (league, event_id, fetched_at); event_id alone full-scans ~25GB.
        src_ph = ','.join('?' * len(books))
        for ev in events.values():
            for r in s.execute(
                f"SELECT * FROM line_snapshot WHERE league=? AND event_id=? AND fetched_at>? AND fetched_at<=? AND source IN ({src_ph}) AND price IS NOT NULL",
                [ev.get('league'), ev['event_id'], lookback, cut] + list(books),
            ):
                add(r, r['source'], 'snapshots.line_snapshot')
        for r in s.execute(f"SELECT * FROM kalshi_ladder_snapshot WHERE event_id IN ({ph}) AND fetched_at>? AND fetched_at<=? AND market LIKE 'PROP:%'", ids + [lookback, cut]):
            base = dict(r); line = r['floor_strike'] if r['floor_strike'] is not None else r['line']
            for sel, ask, size in (('over', r['yes_ask'], r['yes_ask_size']), ('under', r['no_ask'], r['no_ask_size'])):
                add(dict(base, selection=sel, line=line, price=None), 'Kalshi', 'snapshots.kalshi_ladder_snapshot', ask=ask, ask_size=size, extra=dict(ticker=r['ticker']))
        news = [dict(r) for r in s.execute(f'SELECT * FROM news_event WHERE event_id IN ({ph}) AND first_seen_at<=?', ids + [cut])]
        s.close()
    rows = _clean_underdog(rows, snap)
    history = {}
    for r in rows:
        if r['book'] in REFS + SOFT and r.get('price') is not None:
            history.setdefault((r['book'], r['event_id'], r['market'], r['pnorm'], r['selection'], r['line']), {})[r['fetched_at']] = r['price']
    return dict(events=events, quotes=_latest(rows), news=news, now=now.isoformat(), as_of=cut, history=history)


def sharp_move(history, ref_quotes, market, venue_key, threshold=.03):
    """Minutes the venue price has stayed unchanged since the exact-strike reference fair last
    moved >= threshold; None when there is no such move or the venue repriced after it."""
    if len(ref_quotes) != 2 or venue_key not in history: return None
    a, b = ref_quotes
    ha = history.get((a['book'], a['event_id'], a['market'], a['pnorm'], a['selection'], a['line']), {})
    hb = history.get((b['book'], b['event_id'], b['market'], b['pnorm'], b['selection'], b['line']), {})
    stamps = sorted(set(ha) & set(hb))
    if len(stamps) < 2: return None
    fairs = [(t, power_devig(ha[t], hb[t])) for t in stamps]
    current = fairs[-1][1]; moved_at = None
    for (t0, f0), (t1, f1) in zip(fairs, fairs[1:]):
        if abs(f0 - current) >= threshold and abs(f1 - current) < threshold: moved_at = t1
    if moved_at is None: return None
    venue = history[venue_key]; vstamps = sorted(venue)
    before = [t for t in vstamps if t < moved_at]
    if not before: return None
    since = [venue[t] for t in vstamps if t >= before[-1]]
    if len(set(since)) != 1 or len(since) < 2: return None
    return (utc(vstamps[-1]) - utc(moved_at)).total_seconds() / 60


_UD_CACHE = {}
_UD_BLOB_SCANNED = False


def _underdog_keep_from_body(body):
    try:
        import zlib
        from feeds import parsers
        try: body = zlib.decompress(body)
        except zlib.error: pass
        d = json.loads(body); keep = set()
        for lg in ('nba', 'nfl', 'nhl'):
            for o in parsers.parse('Underdog', d, lg):
                keep.add((norm_name(o['player']), o['market'], o['selection'], float(o['line']), int(o['price'])))
        return keep
    except Exception:
        return None


def _fill_underdog_cache(s, stamps):
    """raw_blob has no fetched_at index, so one process-wide scan beats a scan per stamp."""
    global _UD_BLOB_SCANNED
    missing = [t for t in stamps if t not in _UD_CACHE]
    if not missing: return
    if s is None or _UD_BLOB_SCANNED:
        for t in missing: _UD_CACHE.setdefault(t, None)
        return
    for row in s.execute('SELECT fetched_at, source, body FROM raw_blob'):
        src = row['source'] or ''
        if 'nderdog' not in src.lower(): continue
        if row['fetched_at'] not in _UD_CACHE:
            _UD_CACHE[row['fetched_at']] = _underdog_keep_from_body(row['body'])
    _UD_BLOB_SCANNED = True
    for t in missing: _UD_CACHE.setdefault(t, None)


def _clean_underdog(rows, snap):
    """Underdog rows captured before the 2026-10-21 parser fix may be period/first-scorer
    contracts mislabelled as full-game. Re-parse the stored raw payload of that capture with
    the fixed parser and keep only contracts it still emits; without a raw payload, keep a
    player/market only if that capture shows a single line for it."""
    ud = [r for r in rows if r['book'] == 'Underdog']
    if not ud: return rows
    s = sqlite3.connect('file:' + str(snap) + '?mode=ro', uri=True, timeout=10) if Path(snap).exists() else None
    if s: s.row_factory = sqlite3.Row
    _fill_underdog_cache(s, {r['fetched_at'] for r in ud})
    allowed = {stamp: _UD_CACHE.get(stamp) for stamp in {r['fetched_at'] for r in ud}}
    if s: s.close()
    lines = {}
    for r in ud: lines.setdefault((r['fetched_at'], r['event_id'], r['market'], r['pnorm']), set()).add(r['line'])
    out = []
    for r in rows:
        if r['book'] == 'Underdog':
            keep = allowed.get(r['fetched_at'])
            if keep is not None:
                if (r['pnorm'], r['market'], r['selection'], float(r['line']), int(r['price'])) not in keep: continue
            elif len(lines[(r['fetched_at'], r['event_id'], r['market'], r['pnorm'])]) > 1: continue
        out.append(r)
    return out


# ---------------------------------------------------------------- fair probability
_ART = {}


def _params():
    if 'p' not in _ART:
        from models.lab.kalshi_alt import artifact
        try: _ART['p'] = artifact()['parameters']
        except Exception: _ART['p'] = {}
    return _ART['p']


def _dispersion(league, market, main):
    from models.lab.kalshi_alt import bucket
    params = _params()
    hit = params.get(f'{league}|{market}|{bucket(main)}')
    if hit: return hit['dispersion'], 'dist:artifact'
    stat = market.removeprefix('PROP:')
    if league == 'nba' and stat in ('player_points_rebounds', 'player_points_assists', 'player_rebounds_assists', 'player_points_rebounds_assists'):
        hit = params.get(f'nba|PROP:player_points|{bucket(main)}') or params.get('nba|PROP:player_points|30:40')
        return (hit['dispersion'], 'dist:fallback') if hit else (None, None)
    if (league == 'nba' and stat in ('player_steals', 'player_blocks', 'player_threes', 'player_assists', 'player_rebounds')) or \
       (league == 'nhl' and stat in ('player_goals', 'player_assists', 'player_points', 'player_saves', 'player_shots_on_goal', 'player_blocked_shots')) or \
       (league == 'nfl' and stat in ('player_receptions', 'player_pass_tds', 'player_anytime_td', 'player_reception_targets')):
        return POISSON_R, 'dist:fallback'
    return None, None


def index_refs(quotes):
    """{(event, market, pnorm): {book: {(selection, line): quote}}} for reference books (latest first)."""
    idx = {}
    for q in sorted(quotes, key=lambda q: q['fetched_at'], reverse=True):
        if q['book'] not in REFS: continue
        idx.setdefault((q['event_id'], q['market'], q['pnorm']), {}).setdefault(q['book'], {}).setdefault((q['selection'], q['line']), q)
    return idx


def _pair(book_rows, market, selection, line):
    q = book_rows.get((selection, line)); o = book_rows.get((OPP.get(selection), opp_line(market, line)))
    if not q or not o or not q.get('price') or not o.get('price'): return None
    return power_devig(q['price'], o['price']), q, o


def books_total(idx, event_id):
    pin = idx.get((event_id, 'TOTAL', ''), {}).get('Pinnacle', {})
    best = None
    for (sel, ln) in list(pin):
        if sel != 'over' or ln is None: continue
        got = _pair(pin, 'TOTAL', 'over', ln)
        if got and (best is None or abs(got[0] - .5) < abs(best[1] - .5)): best = (ln, got[0])
    return best


def total_mean(pin_total):
    if not pin_total: return None
    from scipy.optimize import brentq
    from scipy.stats import poisson
    main, p = pin_total
    try: return brentq(lambda mu: poisson.sf(math.floor(main), mu) - p, 1e-6, 30)
    except ValueError: return None


def sharp_fair(idx, league, event_id, market, pnorm, selection, line):
    """dict(fair, method, ref, anchor_line, anchor_p, sd, distance_sd, quotes, dist) or None."""
    from models.lab.kalshi_alt import fair_probability
    books = idx.get((event_id, market, pnorm), {})
    pin = books.get('Pinnacle', {})
    hit = _pair(pin, market, selection, None if market == 'ML' else line)
    if hit: return dict(fair=hit[0], method='exact', ref='Pinnacle', quotes=[hit[1], hit[2]])
    if pin and market != 'ML' and line is not None and not (league == 'nfl' and market.startswith('PROP:') and 'yds' in market):
        anchors = []
        base_sel = selection if market == 'SPREAD' else 'over'
        for (sel, ln) in list(pin):
            if ln is None or sel != base_sel: continue
            if market.startswith('PROP:') and float(ln) == int(ln): continue  # push semantics
            got = _pair(pin, market, sel, ln)
            if got: anchors.append((abs(float(ln) - float(line)), ln, got))
        if anchors:
            _, main, (p_main, q1, q2) = min(anchors, key=lambda a: (a[0], a[1]))
            try:
                if market.startswith('PROP:'):
                    r, dist = _dispersion(league, market, main)
                    if r is None: return None
                    p_over, sd = fair_probability(league, market, line, main, p_main, dispersion=r)
                    fair = p_over if selection == 'over' else 1 - p_over
                elif league == 'nhl' and market == 'SPREAD':
                    total = total_mean(books_total(idx, event_id))
                    if total is None: return None
                    fair, sd = fair_probability(league, market, line, main, p_main, total_mean=total); dist = 'dist:skellam'
                else:
                    p_over, sd = fair_probability(league, market, line, main, p_main)
                    fair = p_over if market == 'SPREAD' or selection == 'over' else 1 - p_over
                    dist = 'dist:poisson' if league == 'nhl' else 'dist:normal'
            except (ValueError, KeyError, ZeroDivisionError, RuntimeError):
                return None
            distance = abs(float(line) - float(main)) / sd if sd else math.inf
            if distance <= 2:
                return dict(fair=fair, method='interpolated', ref='Pinnacle', anchor_line=main, anchor_p=p_main, sd=sd, distance_sd=distance, quotes=[q1, q2], dist=dist)
    if not pin:
        pairs = [_pair(books.get(b, {}), market, selection, None if market == 'ML' else line) for b in ('FanDuel', 'Bovada')]
        if all(pairs):
            return dict(fair=statistics.median(p[0] for p in pairs), method='exact', ref='FD+BOV', quotes=[x for p in pairs for x in p[1:]])
    return None


# ---------------------------------------------------------------- scan
def _break_even(q):
    if q['book'] == 'Kalshi':
        a = q.get('ask')
        if a is None or not 0 < a < .99: return None
        if q.get('ask_size') is not None and q['ask_size'] < 1: return None
        return kalshi_break_even(a)
    return implied(q['price']) if q.get('price') else None


def model_overlay(master=None, since=None):
    master = master or str(data_dir() / 'master.db')
    m = sqlite3.connect('file:' + master + '?mode=ro', uri=True, timeout=10)
    out = {}
    for key, p in m.execute('SELECT leg_key,model_prob FROM pick_log WHERE model_prob IS NOT NULL AND shown_at>? ORDER BY id', (since or (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),)):
        out[key] = p
    m.close(); return out


def leg_key(league, event_id, player, market, selection, line):
    return ':'.join(str(v or '') for v in (league, event_id, player, market, selection, line))


def scan(now=None, data=None, overlay=None, min_gap=None):
    """All venue legs with a sharp fair; rows sorted biggest gap first."""
    now = utc(now or datetime.now(timezone.utc))
    data = data or load(now)
    overlay = model_overlay() if overlay is None else overlay
    idx = index_refs(data['quotes'])
    groups = {}
    for q in data['quotes']:
        if q['book'] in SOFT + ('Kalshi',):
            groups.setdefault((q['book'], q['event_id'], q['market'], q['pnorm'], q['selection'], q['line']), []).append(q)
    news_by_event = {}
    for n in data['news']: news_by_event.setdefault(str(n['event_id']), []).append(n)
    latest_status = {}
    for n in sorted(data['news'], key=lambda n: n['first_seen_at']): latest_status[norm_name(n['player'] or '')] = n['new_status']
    rows = []; dropped = dict(ambiguous=0, no_reference=0, no_break_even=0, started=0)
    for (book, eid, market, pnorm, sel, line), qs in groups.items():
        ev = data['events'].get(eid)
        if not ev or utc(ev['start_utc']) <= now + timedelta(seconds=PREGAME_MIN_S): dropped['started'] += 1; continue
        top = max(q['fetched_at'] for q in qs)
        cur = [q for q in qs if (utc(top) - utc(q['fetched_at'])).total_seconds() <= CAPTURE_WINDOW_S]
        if len({(q['price'], q.get('ask')) for q in cur if q['fetched_at'] == top}) > 1: dropped['ambiguous'] += 1; continue
        q = next(q for q in cur if q['fetched_at'] == top)
        be = _break_even(q)
        if be is None: dropped['no_break_even'] += 1; continue
        f = sharp_fair(idx, q['league'], eid, market, pnorm, sel, line)
        if not f: dropped['no_reference'] += 1; continue
        ref_at = max(x['fetched_at'] for x in f['quotes'])
        age = (now - utc(q['fetched_at'])).total_seconds() / 60
        ref_age = (now - utc(ref_at)).total_seconds() / 60
        skew = abs((utc(q['fetched_at']) - utc(ref_at)).total_seconds()) / 60
        gap = f['fair'] - be
        news = [n for n in news_by_event.get(eid, []) if q['fetched_at'] < n['first_seen_at'] <= ref_at]
        cause = 'stale-after-news' if news else 'ladder-interpolation' if f['method'] == 'interpolated' else 'venue-disagreement'
        artifacts = []
        if ref_age > 180: artifacts.append('artifact:ref-stale')
        if skew > 60: artifacts.append('artifact:skew')
        if not .03 <= f['fair'] <= .97: artifacts.append('artifact:extreme-fair')
        if pnorm and str(latest_status.get(pnorm, '')).lower() in ('out', 'doubtful'): artifacts.append('artifact:player-out')
        if f.get('distance_sd') is not None and f['distance_sd'] > 1.5: artifacts.append('artifact:far-strike')
        be_fixed = None
        if book == 'Dabble':
            be_fixed = DABBLE_2LEG
            opp = groups.get((book, eid, market, pnorm, OPP.get(sel), line))
            op = max(opp, key=lambda x: x['fetched_at'])['price'] if opp else None
            if not (q.get('price') and op and abs(implied(q['price']) - .5) <= .03 and abs(implied(op) - .5) <= .03):
                artifacts.append('artifact:dabble-adjusted-multiplier-unknown')
        unmoved = sharp_move(data.get('history', {}), f['quotes'], market, (book, eid, market, pnorm, sel, line)) if f['method'] == 'exact' else None
        key = leg_key(q['league'], eid, q['player'], market, sel, line)
        player = q['player']
        who = player or (ev['home'] if sel == 'home' else ev['away'] if sel == 'away' else f"{ev['away']} @ {ev['home']}")
        rows.append(dict(
            leg_key=key, league=q['league'], event_id=eid, start_utc=ev['start_utc'], game=f"{ev.get('away_abbr') or ev['away']} @ {ev.get('home_abbr') or ev['home']}",
            player=player, who=who, market=market, selection=sel, line=line, venue=book,
            venue_price=q.get('ask') if book == 'Kalshi' else q['price'], venue_break_even=be, be_dabble_2leg=be_fixed, gap_vs_dabble_2leg=(f['fair'] - be_fixed) if be_fixed else None, venue_fetched_at=q['fetched_at'],
            ticker=q.get('ticker'), fair=f['fair'], method=f['method'], ref=f['ref'], anchor_line=f.get('anchor_line'), anchor_p=f.get('anchor_p'),
            distance_sd=f.get('distance_sd'), dist=f.get('dist'), ref_fetched_at=ref_at, gap=gap, model_prob=overlay.get(key),
            cause=cause, news_ids=[n['id'] for n in news], news=[f"{n['player']}: {n['old_status']}→{n['new_status']} ({n['first_seen_at'][11:16]}Z)" for n in news][:4],
            age_min=age, ref_age_min=ref_age, skew_min=skew, artifacts=artifacts, venue_unmoved_min=unmoved,
            venue_quote=dict(book=book, price=q['price'], ask=q.get('ask'), ask_size=q.get('ask_size'), line=line, selection=sel, captured_at=q['fetched_at'], quote_id=q['quote_id'], origin=q['origin'], ticker=q.get('ticker')),
            ref_quotes=[dict(book=x['book'], price=x['price'], line=x['line'], selection=x['selection'], captured_at=x['fetched_at'], quote_id=x['quote_id'], origin=x['origin']) for x in f['quotes']]))
    rows.sort(key=lambda r: -r['gap'])
    cut = MIN_GAP if min_gap is None else min_gap
    return dict(at=now.isoformat(), compared=len(rows), dropped=dropped, gaps=[r for r in rows if r['gap'] >= cut], all=rows)


# ---------------------------------------------------------------- freeze
def flags_for(r):
    f = [TAG, 'gap_bucket:' + gap_bucket(r['gap']), 'cause:' + r['cause'], 'age:' + age_bucket(r['age_min']),
         'ref_age:' + age_bucket(r['ref_age_min']), 'skew_min:%d' % round(r['skew_min']), 'ref:' + r['ref'], 'fair_method:' + r['method']]
    if r.get('dist'): f.append(r['dist'])
    f += r['artifacts']
    f += ['news_event:%s' % i for i in r['news_ids']]
    if r.get('venue_unmoved_min') is not None: f.append('venue-unmoved-after-sharp-move:%dm' % round(r['venue_unmoved_min']))
    if r['venue'] == 'Dabble' and r['method'] == 'exact' and r['ref'] == 'Pinnacle' and r['skew_min'] <= 10 and r['fair'] >= .58: f.append('r3:pinnacle_vs_dabble')
    f.append('gap_pts:%.1f' % (r['gap'] * 100))
    if r.get('gap_vs_dabble_2leg') is not None: f.append('dabble_2pick_gap_pts:%.1f' % (r['gap_vs_dabble_2leg'] * 100))
    return f


def to_leg(r):
    return dict(league=r['league'], event_id=r['event_id'], player=r['player'], market=r['market'], selection=r['selection'], line=r['line'],
                leg_key=r['leg_key'], venue=r['venue'], venue_price=r['venue_price'], venue_implied=r['venue_break_even'],
                p=r['fair'], p_market=r['fair'], p_model=r['model_prob'], fair_prob=r['fair'], abs_edge=r['gap'], rel_edge=r['fair'] / r['venue_break_even'] - 1,
                n_books=len({q['book'] for q in r['ref_quotes']}), confidence='paper', start_utc=r['start_utc'], family=VERSION, source=VERSION,
                ranking_source='gap_scan', page='gap_scan', book_prices=[r['venue_quote']] + r['ref_quotes'], flags=flags_for(r),
                calibration={'shrink': 1.0, 'w': 0.0})


def frozen_keys(c):
    return {(r[0], r[1]) for r in c.execute("SELECT leg_key,venue FROM pick_log WHERE flags LIKE ?", ('%"' + TAG + '"%',))}


def freeze(a, result=None, now=None):
    """Freeze the first >= 5-pt sighting of each (leg, venue); returns count newly logged."""
    import edge_log
    result = result or scan(now)
    with a.db() as c: done = frozen_keys(c)
    seen = set(); uniq = []
    for r in result['gaps']:
        k = (r['leg_key'], r['venue'])
        if k in done or k in seen: continue
        seen.add(k); uniq.append(to_leg(r))
    return edge_log.log_legs(a, uniq) if uniq else 0


def latest_path(master=None):
    """Sits next to the app store it describes, so test stores never overwrite the live file."""
    return Path(master).parent / 'gap_scan_latest.json' if master else data_dir() / 'gap_scan_latest.json'


def distribution(gaps):
    out = {}
    for key, fn in (('bucket', lambda r: gap_bucket(r['gap'])), ('cause', lambda r: r['cause']), ('venue', lambda r: r['venue']), ('league', lambda r: r['league']),
                    ('age', lambda r: age_bucket(r['age_min'])), ('clean', lambda r: 'clean' if not r['artifacts'] else 'artifact-flagged')):
        d = {}
        for r in gaps: d[fn(r)] = d.get(fn(r), 0) + 1
        out[key] = dict(sorted(d.items()))
    return out


def write_latest(result, master=None):
    p = latest_path(master); tmp = p.with_suffix('.tmp')
    slim = {k: v for k, v in result.items() if k != 'all'}
    slim['all_n'] = len(result['all']); slim['distribution'] = distribution(result['gaps'])
    tmp.write_text(json.dumps(slim, default=str)); tmp.replace(p)


def read_latest(max_age_s=600, master=None):
    try:
        d = json.loads(latest_path(master).read_text())
        if (datetime.now(timezone.utc) - utc(d['at'])).total_seconds() <= max_age_s: return d
    except (OSError, ValueError, KeyError): pass
    return None


_LAST = {'t': 0.}


def tick(a, min_interval_s=300):
    """Called from app.tick: scan + freeze at most every 5 minutes. No network."""
    import time
    if time.time() - _LAST['t'] < min_interval_s: return None
    _LAST['t'] = time.time()
    master = str(getattr(a, 'DB', '') or data_dir() / 'master.db')  # scan the store the caller writes to
    result = scan(data=load(master=master), overlay=model_overlay(master=master))
    n = freeze(a, result)
    write_latest(result, master)
    return dict(compared=result['compared'], gaps=len(result['gaps']), frozen=n)


def top_gaps(league=None, n=50, clean_only=False, master=None):
    """Hook for the per-sport Top lists 'Biggest gap' view (coordination; no duplication)."""
    d = read_latest(max_age_s=1800, master=master) or dict(gaps=[])
    rows = [r for r in d['gaps'] if (league is None or r['league'] == league) and (not clean_only or not r['artifacts'])]
    return rows[:n]


# ---------------------------------------------------------------- settlement / CLV
def close_details(row, cache=None):
    """Sharp fair at the same strike from the last pregame capture, same method as entry."""
    cache = cache if cache is not None else {}
    eid = row['event_id']; start = row.get('start_utc') or row.get('event_start')
    if not start: return dict(gap_close_status='no start')
    if eid not in cache:
        try:
            # BUG-042: load() runs the Underdog raw_blob pass and Kalshi/news reads the close never uses;
            # read only reference-book rows through index-usable lookups (identical index_refs result).
            from gap_close import load_close_refs
            cache[eid] = load_close_refs(eid, start)
        except Exception as ex:
            return dict(gap_close_status='close load failed: ' + str(ex)[:80])
    f = sharp_fair(cache[eid], row['league'], eid, row['market'], norm_name(row.get('player') or ''), row['selection'], row['line'])
    if not f: return dict(gap_close_status='no close captured', close_status='no close captured')
    be = row.get('venue_implied'); entry = row.get('market_nv')
    return dict(gap_close_status='captured', close_status='captured', close_nv=f['fair'], close_method=f['method'],
                prob_clv=(f['fair'] - be) if be is not None else None, fair_drift=(f['fair'] - entry) if entry is not None else None, line_clv=None)


def profit(row):
    res = row.get('result'); be = row.get('venue_implied')
    if res in ('push', 'void'): return 0.
    if not be: return None
    return (1 / be - 1) if res == 'win' else -1. if res == 'loss' else None


def _fmt_market(m):
    return m[5:] if m.startswith('PROP:') else m


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('--freeze', action='store_true'); ap.add_argument('--top', type=int, default=25); ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    res = scan()
    if args.freeze:
        import app
        print('frozen', freeze(app, res))
    write_latest(res)
    if args.json: print(json.dumps(dict(compared=res['compared'], dropped=res['dropped'], distribution=distribution(res['gaps']), top=res['gaps'][:args.top]), indent=1, default=str))
    else:
        print('compared', res['compared'], 'gaps>=5', len(res['gaps']), res['dropped'], json.dumps(distribution(res['gaps'])))
        for r in res['gaps'][:args.top]:
            print(f"{r['gap']*100:5.1f} {r['league']} {r['venue']:8} {r['who'][:22]:22} {_fmt_market(r['market']):28} {r['selection']} {r['line']} px={r['venue_price']} be={r['venue_break_even']:.3f} fair={r['fair']:.3f} {r['method']}/{r['ref']} {r['cause']} age={r['age_min']:.0f}m skew={r['skew_min']:.0f}m {','.join(r['artifacts'])}")


# ---------------------------------------------------------------- preregistered review
def _wilson(k, n, z=1.95996398454):
    if not n: return None
    p = k / n; d = 1 + z * z / n; mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [mid - half, mid + half]


def review(rows):
    """Go/stop per gap bucket (PREREG_GAP_SCAN.md). Never promotes automatically."""
    def flags(r):
        try: return json.loads(r.get('flags') or '[]')
        except (TypeError, ValueError): return []
    first = {}
    for r in sorted(rows, key=lambda r: (r.get('shown_at') or '', r.get('id') or 0)):
        if TAG in flags(r): first.setdefault((r.get('leg_key'), r.get('venue')), r)
    out = {}
    for b in ('[5,10)', '[10,20)', '[20,30)', '30+', 'all'):
        rs = [r for r in first.values() if b == 'all' or 'gap_bucket:' + b in flags(r)]
        settled = [r for r in rs if r.get('result') in ('win', 'loss')]
        n = len(settled); k = sum(r['result'] == 'win' for r in settled)
        be = statistics.mean(r['venue_implied'] for r in settled if r.get('venue_implied')) if settled else None
        clv = [r['prob_clv'] for r in rs if r.get('prob_clv') is not None]
        cw = _wilson(sum(v > 0 for v in clv), len(clv)) if clv else None
        hit_ci = _wilson(k, n)
        go = bool(n >= 200 and hit_ci and be is not None and hit_ci[0] > be and clv and statistics.mean(clv) > 0 and cw and cw[0] > .5)
        stop = bool((n >= 100 and hit_ci and be is not None and hit_ci[1] < be) or (len(clv) >= 100 and cw and cw[1] < .5))
        out[b] = dict(frozen=len(rs), settled=n, hits=k, hit_rate=k / n if n else None, hit_ci95=hit_ci, mean_break_even=be,
                      mean_fair=statistics.mean(r['market_nv'] for r in rs if r.get('market_nv') is not None) if rs else None,
                      clv_n=len(clv), mean_clv=statistics.mean(clv) if clv else None, clv_win_ci95=cw, go=go,
                      status='GO criteria met; review before money' if go else 'stop' if stop else 'paper: collecting (need N>=200)')
    return out
