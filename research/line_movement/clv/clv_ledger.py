#!/usr/bin/env python3
"""CLV / line-movement ledger builder (Line Movement Watcher).  READ-ONLY on every DB and source file.

Writes ONLY inside research/line_movement/clv/ :
  clv_ledger.csv        one row per picked leg per ticket/slip (upserted; closed rows are frozen, pending rows re-evaluated)
  clv_by_leg_type.csv   aggregate (unique legs, closed rows only)
  CLV_SUMMARY.md        human summary
  cache/ladder.sqlite   compact private cache of Kalshi ladder quotes for OUR picked tickers (scanned incrementally by rowid)

Usage (from repo root):
  python3 research/line_movement/clv/clv_ledger.py update          # collect picks, scan new ladder rows, fill closes, rewrite outputs
  python3 research/line_movement/clv/clv_ledger.py fill-closes     # same as update (pending legs get closes once their tip has passed)
  python3 research/line_movement/clv/clv_ledger.py report          # only rebuild summary/aggregate from the existing ledger
Options: --no-scan (skip ladder scan), --no-books (skip sportsbook snapshot lookups), --since YYYY-MM-DD (ignore older picks)

Sources: data/real_kalshi_combos.jsonl (+ legs_file json), research/dabble_tracking/slips/*.json (+picks_log.jsonl),
         data/snapshots.db (mode=ro: kalshi_ladder_snapshot, line_snapshot, event_snapshot), data/leg_prob_sidecar.jsonl,
         research/forward_tracker/log.jsonl (tip lookup only), research/dabble_tracking/boxes (Dabble grading).
No network, no paid APIs, no writes to any DB.
"""
import argparse, csv, glob, hashlib, json, math, os, re, sqlite3, statistics, sys, time, unicodedata
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
OUT = os.path.join(ROOT, 'research', 'line_movement', 'clv')
LEDGER = os.path.join(OUT, 'clv_ledger.csv')
AGG = os.path.join(OUT, 'clv_by_leg_type.csv')
SUMMARY = os.path.join(OUT, 'CLV_SUMMARY.md')
CACHE = os.path.join(OUT, 'cache', 'ladder.sqlite')
SNAP = os.path.join(ROOT, 'data', 'snapshots.db')
PT = ZoneInfo('America/Los_Angeles')
UTC = timezone.utc
MAX_CLOSE_AGE_MIN = 60          # a "close" older than this before tip is flagged stale and excluded from headline stats
FIELDS = ['leg_id','platform','ticket_id','ticket_tag','slip_id','slip_cohort','ticket_placed','slate_date','pick_ts','pick_src',
 'sport','market_type','stat','leg_desc','event_key','line','side','tip_utc','pick_ask','pick_bid','pick_prob','pick_prob_src',
 'model_p','cal_p','price_band','status','unmatched_reason','close_ts','close_src','close_age_min','close_prob','close_line','line_moved',
 'clv_pts','clv_mid_pts','clv_price_pct','sharp_close_prob','sharp_clv_pts','beat_close','latest_ts','latest_move_pts',
 'max_adverse_pts','n_books_moved','steam_flag','adverse_flag','result','source_file','updated_at']

def now_pt(): return datetime.now(PT).isoformat(timespec='seconds')
def pdt(s):
    if not s: return None
    try:
        s = str(s).replace('Z', '+00:00')
        d = datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=UTC)
        return d.astimezone(UTC)
    except Exception: return None
def iso(d): return d.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ') if d else ''
def f(x):
    try:
        if x is None or x == '': return None
        v = float(x); return None if math.isnan(v) else v
    except Exception: return None
def r4(x): return '' if x is None else round(x, 4)
def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"[^a-z0-9 ]", ' ', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', ' ', s)
    return ' '.join(s.split())
def am2p(a):
    a = f(a)
    if a is None or a == 0: return None
    return 100/(a+100) if a > 0 else -a/(-a+100)
def ro(path, immut=False):
    c = sqlite3.connect(f"file:{path}?mode=ro{'&immutable=1' if immut else ''}", uri=True, timeout=60)
    c.execute('PRAGMA query_only=1'); return c

# ------------------------------------------------------------------ Kalshi ticker parsing
SER = {'PTS':'points','3PT':'threes','REB':'rebounds','AST':'assists','PRA':'pts+reb+ast','GOAL':'goals','REC':'receptions',
       'RECYDS':'rec_yards','RSHYDS':'rush_yards','PASSYDS':'pass_yards','SOG':'shots_on_goal','SAVES':'saves','STL':'steals','BLK':'blocks',
       'TD':'touchdowns','ANYTD':'anytime_td','PASSTDS':'pass_tds'}
def parse_ticker(t):
    series = (t or '').split('-')[0]
    m = re.match(r'KX(NBA|NHL|NFL|NCAAMB|NCAAF|MLB|NCAAWB|WNBA|NCAAB)(.*)', series)
    if not m: return 'other', 'other', series
    sp, rest = m.group(1), m.group(2)
    sport = {'NCAAMB':'ncaab','NCAAB':'ncaab'}.get(sp, sp.lower())
    if rest in ('GAME', ''): return sport, 'moneyline', ''
    if rest == 'SPREAD': return sport, 'spread', ''
    if rest == 'TOTAL': return sport, 'total', ''
    return sport, 'player_prop', SER.get(rest, rest.lower())
def tdate(t):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', t or '')
    if not m: return None
    try: return datetime.strptime(m.group(1)+m.group(2)+m.group(3), '%y%b%d').date()
    except Exception: return None

# ------------------------------------------------------------------ collect picks
def strip_prot_series(t):
    parts = (t or '').split('-')
    if parts and parts[0].endswith('PROT'):
        parts[0] = parts[0][:-4]
        return '-'.join(parts)
    return t

def game_tip_key(t):
    parts = (t or '').split('-')
    if len(parts) >= 2 and re.match(r'^\d{2}[A-Z]{3}\d{2}[A-Z0-9]+$', parts[1]):
        return f"__game__:{parse_ticker(t)[0]}:{parts[1]}"
    return None

def _add_tip(tm, tk, tip_dt):
    if not tk or not tip_dt: return
    if tk not in tm: tm[tk] = tip_dt
    sp = strip_prot_series(tk)
    if sp != tk and sp not in tm: tm[sp] = tip_dt
    gk = game_tip_key(tk)
    if gk and gk not in tm: tm[gk] = tip_dt

def load_tip_map():
    tm = {}
    p = os.path.join(ROOT, 'data', 'leg_prob_sidecar.jsonl')
    for l in open(p):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('ticker') and r.get('tip'): _add_tip(tm, r['ticker'], pdt(r['tip']))
    p = os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')
    if os.path.exists(p):
        for l in open(p):
            if '"tip"' not in l: continue
            try: r = json.loads(l)
            except Exception: continue
            if r.get('ticker') and r.get('tip'): _add_tip(tm, r['ticker'], pdt(r['tip']))
    return tm

def band(p):
    if p is None: return ''
    for lo, hi, n in ((0,.5,'<50'),(.5,.7,'50-70'),(.7,.8,'70-80'),(.8,.9,'80-90'),(.9,.95,'90-95'),(.95,1.01,'95+')):
        if lo <= p < hi: return n
    return ''

def collect_kalshi(tip_map, since):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl'))]
    # leg results from final regrade rows (latest per ticket) + graded_complete settlements
    res = {}
    ticket_sd = {}
    for r in rows:
        tid = r.get('mve') or r.get('market_ticker') or r.get('ticker')
        if tid and r.get('slate_date'):
            ticket_sd[tid] = r['slate_date']
        if r.get('graded_complete') and r.get('ticker'):
            t = r['ticker']
            if r.get('missed_legs_final') is not None:
                res[t] = (
                    {(m['ticker'], (m.get('side') or 'yes').lower()) for m in r['missed_legs_final'] if isinstance(m, dict) and m.get('ticker')},
                    {(m['ticker'], (m.get('side') or 'yes').lower()) for m in (r.get('voided_legs') or []) if isinstance(m, dict) and m.get('ticker')},
                )
            elif r.get('event') == 'settlement':
                mld = r.get('missed_legs_detail')
                if isinstance(mld, list) and len(mld) == r.get('n_missed', len(mld)):
                    res.setdefault(t, (
                        {(m['ticker'], (m.get('side') or 'yes').lower()) for m in mld if isinstance(m, dict) and m.get('ticker')},
                        {(m['ticker'], (m.get('side') or 'yes').lower()) for m in (r.get('voided_legs') or []) if isinstance(m, dict) and m.get('ticker')},
                    ))
                elif r.get('n_missed') == 0 and (r.get('n_void') or 0) == 0:
                    res.setdefault(t, (set(), set()))
    # propagate unambiguous market-level outcomes across tickets (drop any ticker with conflicts)
    mkt_outcome = {}
    mkt_conflict = set()
    for r in rows:
        tid = r.get('mve') or r.get('market_ticker') or r.get('ticker')
        if tid not in res: continue
        legs = r.get('legs')
        if not (isinstance(legs, list) and legs and isinstance(legs[0], dict)): continue
        miss, void = res[tid]
        for l in legs:
            if not isinstance(l, dict): continue
            tk = l.get('ticker') or l.get('market_ticker')
            sd = (l.get('side') or 'yes').lower()
            if not tk or sd not in ('yes', 'no'): continue
            out = 'void' if (tk, sd) in void else (('no' if sd == 'yes' else 'yes') if (tk, sd) in miss else sd)
            if tk in mkt_outcome and mkt_outcome[tk] != out:
                mkt_conflict.add(tk)
            else:
                mkt_outcome[tk] = out
    for tk in mkt_conflict:
        mkt_outcome.pop(tk, None)
    picks = []
    for r in rows:
        if 'test' in (r.get('tags') or []) or str(r.get('mve') or '').startswith('KXMVE-TEST'):
            continue
        mve = r.get('mve') or r.get('market_ticker') or r.get('ticker') or r.get('rfq') or r.get('id')
        legs = r.get('legs'); src = 'real_kalshi_combos.jsonl:legs'
        ts_pick = pdt(r.get('ts_pt')) or pdt(r.get('placed_at')) or pdt(r.get('ts_rfq'))
        if not (isinstance(legs, list) and legs and isinstance(legs[0], dict)):
            lf = r.get('legs_file')
            if lf and os.path.exists(os.path.join(ROOT, lf)):
                try: legs = json.load(open(os.path.join(ROOT, lf))); src = lf
                except Exception: legs = None
                if isinstance(legs, dict): legs = legs.get('legs')
            else: legs = None
        if not legs: continue
        placed = bool(r.get('order_id') or r.get('fills') or r.get('contracts') or r.get('order'))
        for l in legs:
            if not isinstance(l, dict): continue
            tk = l.get('ticker') or l.get('market_ticker'); side = (l.get('side') or 'yes').lower()
            if not tk: continue
            sport, mtype, stat = parse_ticker(tk)
            pt = pdt(l.get('ts_quote')) or ts_pick
            if since and pt and pt.date() < since: continue
            ask = f(l.get('side_ask')); ask = f(l.get('ask')) if ask is None else ask
            bid = f(l.get('side_bid')); bid = f(l.get('bid')) if bid is None else bid
            if ask is None:
                ya, yb = f(l.get('yes_ask_at_place')), f(l.get('yes_bid_at_place'))
                if side == 'no' and yb is not None: ask = 1 - yb
                elif side == 'yes' and ya is not None: ask = ya
            tip = pdt(l.get('tip')) or tip_map.get(tk) or tip_map.get(strip_prot_series(tk)) or tip_map.get(game_tip_key(tk))
            hit = ''
            if mve in res:
                miss, void = res[mve]
                hit = 'void' if (tk, side) in void else ('miss' if (tk, side) in miss else 'hit')
            elif tk in mkt_outcome:
                mo = mkt_outcome[tk]
                hit = 'void' if mo == 'void' else ('hit' if mo == side else 'miss')
            td_fallback = tdate(tk)
            sdate = (
                r.get('slate_date')
                or ticket_sd.get(mve, '')
                or (pt.astimezone(PT).date().isoformat() if pt else '')
                or (tip.astimezone(PT).date().isoformat() if tip else '')
                or (td_fallback.isoformat() if td_fallback else '')
            )
            ln = l.get('line')
            picks.append(dict(platform='kalshi', ticket_id=mve, ticket_tag=r.get('tag', ''), slip_id='', slip_cohort='',
                ticket_placed=int(placed), slate_date=sdate,
                pick_ts=pt, pick_src=('recorded_side_ask' if ask is not None and (l.get('side_ask') is not None or l.get('ask') is not None) else 'derived_from_yes_quote') if ask is not None else 'ladder_before_place',
                sport=sport if sport != 'other' else (l.get('sport') or 'other'), market_type=mtype, stat=stat, leg_desc=f"{l.get('leg') or tk}",
                event_key=tk, line=ln if ln is not None else '', side=side, tip=tip, pick_ask=ask, pick_bid=bid,
                pick_prob=ask, pick_prob_src='kalshi_side_ask', model_p=f(l.get('model_p')), cal_p=f(l.get('cal_p')),
                result=hit, source_file=src))
    return picks

def dabble_markets(l):
    m = l.get('market') or l.get('stat') or ''
    m = str(m).replace('PROP:', '')
    if not m: return ''
    return m if m.startswith('player_') else 'player_' + m

def collect_dabble(since):
    picks = []; seen_slips = set()
    for fp in sorted(glob.glob(os.path.join(ROOT, 'research', 'dabble_tracking', 'slips', '*.json'))):
        try: d = json.load(open(fp))
        except Exception: continue
        legs = d.get('legs') or []
        if not legs: continue
        seen_slips.add(d.get('slip_id'))
        pts = pdt(d.get('delivered_at')) or pdt(d.get('board_fetched_at')) or pdt(d.get('frozen_at'))
        bts = pdt(d.get('board_fetched_at')) or pts
        for i, l in enumerate(legs):
            if not isinstance(l, dict) or not l.get('player'): continue
            picks.append(_dabble_row(d.get('slip_id'), d.get('date'), d.get('cohort') or '', d.get('placed_status') or '', ({**l, 'league': l.get('league') or (d.get('sport') if d.get('sport') in ('nba','nhl','nfl') else None)}), bts or pts, os.path.relpath(fp, ROOT), i, since))
    pl = os.path.join(ROOT, 'research', 'dabble_tracking', 'picks_log.jsonl')
    for line in open(pl):
        try: r = json.loads(line)
        except Exception: continue
        if r.get('slip_id') in seen_slips: continue
        picks.append(_dabble_row(r['slip_id'], (r.get('frozen_at') or '')[:10], 'picks_log', '', r, pdt(r.get('frozen_at')), 'dabble_tracking/picks_log.jsonl', r.get('leg', 0), since))
    return [p for p in picks if p]

def _dabble_row(slip_id, date, cohort, placed, l, pts, src, i, since):
    if since and pts and pts.date() < since: return None
    side = l.get('side') or ''
    sel = l.get('selection') or ('over' if side == 'more' else 'under')
    p = None; psrc = ''
    for k in ('dabble_novig_p', 'book_novig_p', 'market_novig_p', 'market_p'):
        if f(l.get(k)) is not None: p = f(l[k]); psrc = k; break
    dec, opp = f(l.get('dabble_decimal_at_delivery')), f(l.get('dabble_opp_decimal_at_delivery'))
    if p is None and dec and opp: p = (1/dec)/((1/dec)+(1/opp)); psrc = 'dabble_decimals'
    ask = (1/dec) if dec else None
    lg = (l.get('league') or l.get('sport') or '').lower()
    mk = dabble_markets(l)
    return dict(platform='dabble', ticket_id=slip_id, ticket_tag=slip_id, slip_id=slip_id, slip_cohort=cohort, ticket_placed=int('NOT' not in placed.upper() and bool(placed)),
        slate_date=date or '', pick_ts=pts, pick_src='slip_delivery_board', sport=lg, market_type='player_prop', stat=mk.replace('player_', ''),
        leg_desc=f"{l.get('player')} {sel} {l.get('line')}", event_key=str(l.get('event_id') or ''), line=l.get('line'), side=sel, tip=pdt(l.get('start_utc')),
        pick_ask=ask, pick_bid=None, pick_prob=p, pick_prob_src=psrc, model_p=f(l.get('model_p')), cal_p=None,
        result='', source_file=src, _player=l.get('player'), _game=l.get('game'), _market=mk, _league=lg, _team=l.get('team'),
        _period=l.get('period') or 'full_game', _idx=i)


def tip_from_events(sc, tickers):
    ev = defaultdict(list)
    for lg, st, ha, aa in sc.execute("select league,start_utc,home_abbr,away_abbr from event_snapshot where source='ESPN event identity'"):
        AL = {'SA':'SAS','GS':'GSW','NY':'NYK','NO':'NOP','UTAH':'UTA','WSH':'WAS','TB':'TBL','NJ':'NJD','LA':'LAK','SJ':'SJS','PHX':'PHX','UTA':'UTAH'}
        for x in {(AL.get(aa, aa) or '') + (AL.get(ha, ha) or ''), (aa or '') + (ha or ''), (AL.get(aa, aa) or '') + (ha or ''), (aa or '') + (AL.get(ha, ha) or '')}:
            ev[lg].append((pdt(st), x))
    out = {}
    for t in tickers:
        sport, _, _ = parse_ticker(t); d = tdate(t); parts = t.split('-')
        if sport not in ev or d is None or len(parts) < 2 or len(parts[1]) < 8: continue
        code = parts[1][7:]
        lo = datetime.combine(d, datetime.min.time(), UTC) + timedelta(hours=8); hi = lo + timedelta(hours=30)
        c = sorted({st for st, ab in ev[sport] if st and lo <= st <= hi and ab == code})
        if len(c) == 1: out[t] = c[0]
        elif len(c) == 2: out[t] = c[0]  # doubleheader-style duplicates: earliest (rare)
    return out

def tracker_history():
    """ticker|side -> sorted [(ts, bid, ask)] from sidecar snapshots + forward_tracker log (fallback close for tickers the ladder does not carry, e.g. NCAAB)."""
    h = defaultdict(list)
    for l in open(os.path.join(ROOT, 'data', 'leg_prob_sidecar.jsonl')):
        if '"kind":"snapshot"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        ts = pdt(r.get('snapshot_id') or r.get('computed_at')); a = f(r.get('ask')); b = f(r.get('bid'))
        if ts and a is not None: h[(r['ticker'], r['side'])].append((ts, b, a))
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        ts = pdt(r.get('logged_at')); a = f(r.get('ask')); b = f(r.get('bid'))
        if ts and a is not None: h[(r['ticker'], r['side'])].append((ts, b, a))
    for k in h: h[k].sort(key=lambda x: x[0])
    return h

# ------------------------------------------------------------------ Kalshi ladder cache
def id_at(c, ts, lo=1, hi=None):
    hi = hi or c.execute('select max(id) from kalshi_ladder_snapshot').fetchone()[0]
    while lo < hi:
        mid = (lo+hi)//2
        r = c.execute('select fetched_at from kalshi_ladder_snapshot where id>=? order by id limit 1', (mid,)).fetchone()
        if r is None or pdt(r[0]) >= ts: hi = mid
        else: lo = mid+1
    return lo

def cache_db():
    c = sqlite3.connect(CACHE, timeout=60)
    c.executescript("""create table if not exists q(ticker text, ts text, yb real, ya real, nb real, na real, last real, primary key(ticker, ts));
    create table if not exists meta(k text primary key, v text);
    create table if not exists wanted(ticker text primary key, from_id integer);""")
    return c

def scan_ladder(picks, tip_map, log):
    cc = cache_db(); sc = ro(SNAP)
    maxid = sc.execute('select max(id) from kalshi_ladder_snapshot').fetchone()[0]
    wanted = {}
    for p in picks:
        if p['platform'] != 'kalshi': continue
        t = p['event_key']; d = (p['pick_ts'] or datetime.combine(tdate(t) or datetime.now(UTC).date(), datetime.min.time(), UTC)) - timedelta(minutes=45)
        if t not in wanted or d < wanted[t]: wanted[t] = d
    have = {r[0]: r[1] for r in cc.execute('select ticker, from_id from wanted')}
    cur = cc.execute("select v from meta where k='cursor'").fetchone(); cursor = int(cur[0]) if cur else 0
    new = [t for t in wanted if t not in have]
    tipcut = {t: (tip_map.get(t) or None) for t in wanted}
    def run(lo, hi, tickers, tag):
        ts = set(tickers); n = 0; keep = []
        t0 = time.time(); a = lo
        while a <= hi:
            b = min(a + 199999, hi)
            for i, tk, yb, ya, nb, na, la, fa in sc.execute('select id,ticker,yes_bid,yes_ask,no_bid,no_ask,last_price,fetched_at from kalshi_ladder_snapshot where id between ? and ?', (a, b)):
                if tk in ts:
                    tc = tipcut.get(tk)
                    if tc is not None:
                        d = pdt(fa)
                        if d and d > tc + timedelta(minutes=10): continue
                    keep.append((tk, fa, yb, ya, nb, na, la))
            cc.executemany('insert or ignore into q values(?,?,?,?,?,?,?)', keep); n += len(keep); keep = []
            cc.commit(); log(f'  [{tag}] ids {a}-{b} of {hi}  cached rows so far {n}  {time.time()-t0:.0f}s')
            a = b + 1
    if new:
        lo = id_at(sc, min(wanted[t] for t in new)); log(f'scanning {len(new)} new tickers from id {lo} to {cursor or maxid}')
        run(lo, cursor or maxid, new, 'new')
        cc.executemany('insert or replace into wanted values(?,?)', [(t, lo) for t in new]); cc.commit()
    old = [t for t in wanted if t in have]
    if cursor and maxid > cursor and wanted:
        log(f'scanning new ids {cursor+1}-{maxid} for {len(wanted)} tickers'); run(cursor+1, maxid, list(wanted), 'incr')
    cc.execute("insert or replace into meta values('cursor', ?)", (str(maxid),)); cc.commit()
    cc.close(); sc.close()

def kalshi_series(cc, tk):
    return [(pdt(ts), yb, ya, nb, na, la) for ts, yb, ya, nb, na, la in cc.execute('select ts,yb,ya,nb,na,last from q where ticker=? order by ts', (tk,))]
def side_quote(row, side):
    ts, yb, ya, nb, na, la = row
    if side == 'yes': b, a = yb, ya
    else:
        b = nb if nb is not None else (1-ya if ya is not None else None)
        a = na if na is not None else (1-yb if yb is not None else None)
    mid = (a+b)/2 if (a is not None and b is not None) else None
    return b, a, mid

def eval_kalshi(p, ser, now, hist=None):
    tip = p['tip']
    if tip is None: p['status'] = 'unmatched'; p['unmatched_reason'] = 'no_tip_time'; return
    p['close_src'] = 'ladder'
    if not ser and hist is not None:
        hh = hist.get((p['event_key'], p['side']), [])
        # convert to ladder-like rows in YES terms so side_quote works: store side quote directly via yes/no columns
        ser = [((ts, b, a, None, None, None) if p['side'] == 'yes' else (ts, None, None, b, a, None)) for ts, b, a in hh]
        p['close_src'] = 'tracker_log'
    if p['pick_ts'] is not None and p['pick_ts'] >= tip: p['status'] = 'unmatched'; p['unmatched_reason'] = 'picked_after_tip(in-game)'; return
    pre = [r for r in ser if r[0] <= tip]
    # pick-time reference
    pb, pa, pm = p['pick_bid'], p['pick_ask'], None
    if p['pick_ts'] is not None:
        before = [r for r in ser if r[0] <= p['pick_ts'] and (p['pick_ts']-r[0]) <= timedelta(minutes=30)]
        if before:
            b, a, m = side_quote(before[-1], p['side'])
            if pa is None: pa = a; p['pick_ask'] = a; p['pick_prob'] = a; p['pick_src'] = 'ladder_before_place'
            if pb is None: pb = b; p['pick_bid'] = b
            pm = m
    if pa is None: p['status'] = 'unmatched'; p['unmatched_reason'] = 'no_pick_price'; return
    if pb is not None: pm = (pa+pb)/2
    after = [r for r in pre if p['pick_ts'] is None or r[0] > p['pick_ts']]
    if pm is not None and after:
        mids = [side_quote(r, p['side'])[2] for r in after]; mids = [m for m in mids if m is not None]
        if mids: p['max_adverse_pts'] = min(m - pm for m in mids)
    lastrow = pre[-1] if pre else None
    if lastrow is not None:
        _, _, lm = side_quote(lastrow, p['side'])
        if lm is not None and pm is not None:
            p['latest_ts'] = lastrow[0]; p['latest_move_pts'] = lm - pm
    if now < tip:
        p['status'] = 'pending'; return
    if lastrow is None: p['status'] = 'no_close'; p['unmatched_reason'] = 'no_ladder_snapshot_before_tip'; return
    b, a, m = side_quote(lastrow, p['side'])
    if m is None: p['status'] = 'no_close'; p['unmatched_reason'] = 'close_quote_one_sided'; return
    age = (tip - lastrow[0]).total_seconds()/60
    p['close_ts'] = lastrow[0]; p['close_age_min'] = age; p['close_prob'] = m
    p['clv_pts'] = m - pa
    if pm is not None and p['pick_bid'] is not None: p['clv_mid_pts'] = m - pm
    p['clv_price_pct'] = (m/pa - 1) if pa > 0 else None
    p['beat_close'] = int(m - pa > 0)
    p['status'] = 'closed' if age <= MAX_CLOSE_AGE_MIN else 'closed_stale'
    if age > MAX_CLOSE_AGE_MIN: p['unmatched_reason'] = f'close_{age:.0f}min_before_tip'

# ------------------------------------------------------------------ Dabble / sportsbook snapshots
BOOKS = ('Dabble', 'Pinnacle', 'Bovada', 'Underdog')
def load_events(sc):
    ev = defaultdict(list)
    for lg, eid, st, h, a in sc.execute("select league,event_id,start_utc,home,away from event_snapshot where source='ESPN event identity'"):
        ev[lg].append((eid, pdt(st), norm(h), norm(a)))
    return ev
def find_event(ev, p):
    if p['event_key']: return p['event_key']
    g = p.get('_game') or ''; m = re.split(r'\s+@\s+', g)
    if len(m) != 2: return ''
    a, h = norm(m[0]), norm(m[1])
    for eid, st, eh, ea in ev.get(p['_league'], []):
        if {eh, ea} == {h, a} and (p['tip'] is None or st is None or abs((st - p['tip']).total_seconds()) < 8*3600): return eid
    return ''

def pair_probs(rows):
    """rows: list of (selection, line, price) for one book/player/market/snapshot -> {line: (p_over_novig, p_under_novig)}"""
    by = defaultdict(dict)
    for sel, ln, pr in rows:
        by[ln][sel] = am2p(pr)
    out = {}
    for ln, d in by.items():
        o, u = d.get('over'), d.get('under')
        if o and u: out[ln] = (o/(o+u), u/(o+u))
    return out

def fetch_book_rows(sc, lg, eid, players):
    q = "select source,market,player,selection,line,price,fetched_at from line_snapshot where league=? and event_id=? and source in ('Dabble','Pinnacle','Bovada','Underdog')"
    data = defaultdict(lambda: defaultdict(list))   # (norm player, market) -> {(book, ts): [(sel,line,price)]}
    for src, mk, pl, sel, ln, pr, fa in sc.execute(q, (lg, eid)):
        if not pl: continue
        n = norm(pl)
        if n in players: data[(n, (mk or '').replace('PROP:', ''))][(src, fa)].append((sel, f(ln), pr))
    return data

def eval_dabble(p, data, now):
    n = norm(p['_player']); key = (n, p['_market'])
    snaps = data.get(key)
    if p['pick_prob'] is None: p['status'] = 'unmatched'; p['unmatched_reason'] = 'no_pick_price'; return
    if not snaps: p['status'] = 'unmatched'; p['unmatched_reason'] = 'no_book_snapshots_for_player_market'; return
    tip = p['tip']; line = f(p['line']); sel = p['side']
    side_i = 0 if sel == 'over' else 1
    # per book: list of (ts, {line:(po,pu)})
    per = defaultdict(list)
    for (book, ts), rows in snaps.items(): per[book].append((pdt(ts), pair_probs(rows)))
    for b in per: per[b].sort(key=lambda x: x[0])
    def at_line(book, upto, lo=None):
        L = [x for x in per.get(book, []) if x[0] <= upto and line in x[1] and (lo is None or x[0] > lo)]
        return (L[-1][0], L[-1][1][line][side_i]) if L else None
    horizon = tip if (tip and now >= tip) else now
    if tip is None: p['status'] = 'unmatched'; p['unmatched_reason'] = 'no_tip_time'; return
    # movement per book between reference (last snapshot <= pick, else first after) and latest/close
    moves = {}
    for b in BOOKS:
        seq = [(ts, d[line][side_i]) for ts, d in per.get(b, []) if line in d and ts <= horizon]
        if len(seq) < 1: continue
        ref = [s for s in seq if p['pick_ts'] is None or s[0] <= p['pick_ts']]
        ref = ref[-1] if ref else seq[0]
        end = seq[-1]
        if end[0] > ref[0]: moves[b] = end[1] - ref[1]
    mv = [m for m in moves.values()]
    p['n_books_moved'] = sum(1 for m in mv if abs(m) >= 0.02)
    ups = sum(1 for m in mv if m >= 0.02); dns = sum(1 for m in mv if m <= -0.02)
    if ups >= 2 and not dns and statistics.mean([m for m in mv if m >= 0.02]) >= 0.025: p['steam_flag'] = 'steam_for'
    if dns >= 2 and not ups and statistics.mean([m for m in mv if m <= -0.02]) <= -0.025: p['steam_flag'] = 'steam_against'
    if mv:
        worst = min(mv); p['max_adverse_pts'] = worst
        pin = moves.get('Pinnacle')
        if worst <= -0.05 or (pin is not None and pin <= -0.03 and dns >= 2): p['adverse_flag'] = 'sharp_adverse'
        elif worst <= -0.03: p['adverse_flag'] = 'adverse'
    # latest line availability (line move)
    lastsnap = {b: [x for x in per.get(b, []) if x[0] <= horizon] for b in BOOKS}
    dl = lastsnap.get('Dabble')
    if dl:
        lasts = dl[-1]; p['latest_ts'] = lasts[0]
        if line not in lasts[1] and lasts[1]:
            p['close_line'] = min(lasts[1], key=lambda k: abs(lasts[1][k][0]-0.5)); p['line_moved'] = 1
        lm = [(ts, d[line][side_i]) for ts, d in dl if line in d]
        if lm: p['latest_move_pts'] = lm[-1][1] - p['pick_prob']
    if now < tip: p['status'] = 'pending'; return
    c = at_line('Dabble', tip)
    pc = at_line('Pinnacle', tip)
    if pc: p['sharp_close_prob'] = pc[1]; p['sharp_clv_pts'] = pc[1] - p['pick_prob']
    if not c:
        p['status'] = 'no_close'; p['unmatched_reason'] = 'dabble_line_not_in_last_pregame_snapshot_(line_moved)' if p.get('line_moved') else 'no_dabble_snapshot_at_pick_line_before_tip'; return
    age = (tip - c[0]).total_seconds()/60
    p['close_ts'] = c[0]; p['close_age_min'] = age; p['close_prob'] = c[1]; p['close_line'] = line
    p['clv_pts'] = c[1] - p['pick_prob']; p['clv_price_pct'] = (c[1]/p['pick_prob'] - 1)
    p['beat_close'] = int(p['clv_pts'] > 0)
    p['status'] = 'closed' if age <= MAX_CLOSE_AGE_MIN else 'closed_stale'
    if age > MAX_CLOSE_AGE_MIN: p['unmatched_reason'] = f'close_{age:.0f}min_before_tip'

def grade_dabble_rows(rows):
    """best effort via existing grader + locally stored ESPN boxes; unresolved otherwise (no network)."""
    try:
        sys.path.insert(0, ROOT)
        from research.dabble_tracking import grade_dabble as G
        from research.dabble_tracking.common import norm_market
    except Exception as e:
        return
    cache = {}
    for p in rows:
        if p.get('result') or p['platform'] != 'dabble' or p['status'] not in ('closed', 'closed_stale', 'no_close'): continue
        eid = p['event_key']; lg = p['_league']
        fp = os.path.join(ROOT, 'research', 'dabble_tracking', 'boxes', f'{lg}_{eid}.json')
        if not os.path.exists(fp): continue
        try:
            if fp not in cache: cache[fp] = json.load(open(fp))
            box = cache[fp]
            row = dict(league=lg, player=p['_player'], market=norm_market(p['_market'].replace('player_', '')) if callable(norm_market) else p['_market'],
                       line=f(p['line']), side='more' if p['side'] == 'over' else 'less', period=p['_period'], team=p['_team'], event_id=eid)
            g = G.grade_pick(row, box)
            p['result'] = {'win': 'hit', 'loss': 'miss', 'push': 'push', 'void': 'void'}.get(g.get('result'), '')
        except Exception:
            continue

# ------------------------------------------------------------------ ledger io
def lid(p):
    k = '|'.join(str(x) for x in (p['platform'], p['ticket_id'], p['event_key'] or p.get('_player'), p.get('_market',''), p['line'], p['side'], p.get('_idx','')))
    return hashlib.sha1(k.encode()).hexdigest()[:14]
def to_row(p):
    r = {k: '' for k in FIELDS}; r['leg_id'] = p.get('leg_id') or lid(p)
    for k in FIELDS:
        if k in p and p[k] is not None: r[k] = p[k]
    for k in ('pick_ts', 'close_ts', 'latest_ts'): r[k] = iso(p.get(k))
    r['tip_utc'] = iso(p.get('tip'))
    for k in ('pick_ask','pick_bid','pick_prob','model_p','cal_p','close_age_min','close_prob','clv_pts','clv_mid_pts','clv_price_pct','sharp_close_prob','sharp_clv_pts','latest_move_pts','max_adverse_pts'):
        r[k] = r4(f(p.get(k)))
    r['price_band'] = band(f(p.get('pick_ask')) if p['platform'] == 'kalshi' else f(p.get('pick_prob')))
    r['updated_at'] = now_pt()
    return r
def read_ledger():
    if not os.path.exists(LEDGER): return {}
    with open(LEDGER, newline='') as fh: return {r['leg_id']: r for r in csv.DictReader(fh)}
def write_ledger(rows):
    tmp = LEDGER + '.tmp'
    with open(tmp, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS); w.writeheader()
        for r in sorted(rows.values(), key=lambda r: (r['slate_date'], r['platform'], r['ticket_id'], r['leg_id'])): w.writerow(r)
    os.replace(tmp, LEDGER)

# ------------------------------------------------------------------ aggregation
def tci(xs):
    n = len(xs)
    if n < 2: return ('', '')
    m = statistics.mean(xs); s = statistics.stdev(xs); h = 1.96*s/math.sqrt(n)
    return (m-h, m+h)
def metric(r):
    """headline CLV: Kalshi = close_mid - pick_mid (spread-neutral); Dabble = close no-vig - pick no-vig."""
    v = r['clv_mid_pts'] if r['platform'] == 'kalshi' else r['clv_pts']
    return float(v) if v != '' else None
def lead_bucket(r):
    try:
        h = (pdt(r['tip_utc']) - pdt(r['pick_ts'])).total_seconds()/3600
    except Exception: return ''
    return '<3h' if h < 3 else ('3-12h' if h < 12 else ('12-30h' if h < 30 else '30h+'))
def aggregate(rows):
    good = [r for r in rows.values() if r['status'] == 'closed' and metric(r) is not None]
    uniq = {}
    for r in sorted(good, key=lambda r: r['pick_ts']):
        k = (r['platform'], r['event_key'] or r['leg_desc'], r['stat'], r['line'], r['side'])
        if r['platform'] == 'dabble': k += (r['slate_date'],)
        uniq.setdefault(k, r)
    U = list(uniq.values())
    for r in U:
        r['lead_bucket'] = lead_bucket(r); m = metric(r); r['clv_sign'] = 'beat' if m > 0.0005 else ('lost' if m < -0.0005 else 'flat')
    def grp(keys):
        d = defaultdict(list)
        for r in U: d[tuple(r[k] for k in keys)].append(r)
        return d
    out = []
    specs = [('platform',), ('platform','sport'), ('platform','market_type'), ('platform','sport','market_type'), ('platform','sport','market_type','side'),
             ('platform','sport','market_type','stat'), ('platform','market_type','side'), ('platform','price_band'), ('platform','lead_bucket'),
             ('platform','sport','price_band'), ('platform','pick_prob_src'), ('platform','clv_sign')]
    for keys in specs:
        for gk, L in sorted(grp(keys).items()):
            xs = [metric(r) for r in L]
            lo, hi = tci(xs)
            gr = [r for r in L if r['result'] in ('hit', 'miss')]
            paid = [float(r['clv_pts']) for r in L if r['clv_pts'] != '']
            out.append(dict(group_by='+'.join(keys), group=' | '.join(gk), n=len(L), mean_clv_pts=r4(statistics.mean(xs)), ci95_lo=r4(lo) if lo != '' else '', ci95_hi=r4(hi) if hi != '' else '',
                median_clv_pts=r4(statistics.median(xs)), pct_beat_close=round(100*sum(x > 0 for x in xs)/len(xs), 1),
                mean_clv_paid_ask_to_mid=r4(statistics.mean(paid)) if paid else '',
                mean_pick_prob=r4(statistics.mean(float(r['pick_prob']) for r in L if r['pick_prob'] != '')), n_graded=len(gr),
                hit_rate=round(sum(r['result'] == 'hit' for r in gr)/len(gr), 3) if gr else '', small_sample='YES' if len(L) < 30 else ''))
    with open(AGG, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()) if out else ['group_by']); w.writeheader(); [w.writerow(o) for o in out]
    return U, out

def write_summary(rows, U, agg, notes):
    L = []; w = L.append
    st = Counter((r['platform'], r['status']) for r in rows.values())
    w('# CLV / line-movement ledger summary'); w(f'\nGenerated {now_pt()} (America/Los_Angeles). Script: `research/line_movement/clv/clv_ledger.py`. Ledger: `clv_ledger.csv` (one row per leg per ticket/slip).')
    w('\nCLV sign convention: positive = the price we took was better than the close (we beat the close). Units: implied-probability points (0.01 = 1 pt).')
    w('* **Kalshi**: pick = side ask recorded when the ticket was built; close = mid of the side bid/ask in the last captured ladder snapshot before tip (`kalshi_ladder_snapshot`). `clv_pts = close_mid - pick_ask` (pays the spread); `clv_mid_pts = close_mid - pick_mid` when the pick-time bid is known.')
    w('* **Dabble**: pick = Dabble two-sided no-vig probability of the picked side at slip delivery (slip field `dabble_novig_p`); close = Dabble no-vig of the same side AT THE SAME LINE in the last pregame snapshot (`line_snapshot`, slots T-6h/T-2h/T-60m/T-15m/T-3m). If the line moved so the pick line is gone, the row is `no_close` with `line_moved=1` (no fabricated CLV). `sharp_clv_pts` = Pinnacle no-vig close at the same line minus the Dabble pick no-vig.')
    w('* Headline CLV metric: Kalshi `clv_mid_pts` (close mid - pick mid; spread-neutral) and Dabble `clv_pts`; the ask->mid (what we actually paid) version is shown in the paid column and is lower by roughly half the spread by construction.')
    w(f'* Headline stats use `status=closed` only (close within {MAX_CLOSE_AGE_MIN} min of tip) and de-duplicate identical legs across tickets/slips (earliest pick kept).')
    w('\n## Row status counts\n'); w('| platform | status | rows |'); w('|---|---|---:|')
    for (pl, s), n in sorted(st.items()): w(f'| {pl} | {s} | {n} |')
    w('\n## CLV by leg type (unique legs, closed)\n')
    w('| group | n | mean CLV (pts) | 95% CI | median | % beat close | mean paid CLV (ask->mid) | graded n | hit rate | note |'); w('|---|---:|---:|---|---:|---:|---:|---:|---:|---|')
    for o in agg:
        if o['group_by'] in ('platform', 'platform+sport', 'platform+market_type', 'platform+sport+market_type', 'platform+sport+market_type+side', 'platform+price_band', 'platform+lead_bucket', 'platform+sport+price_band', 'platform+clv_sign'):
            ci = f"[{o['ci95_lo']}, {o['ci95_hi']}]" if o['ci95_lo'] != '' else ''
            verdict = ''
            if o['n'] < 30: verdict = 'small n'
            elif o['ci95_lo'] != '' and o['ci95_lo'] > 0: verdict = 'BEATS close'
            elif o['ci95_hi'] != '' and o['ci95_hi'] < 0: verdict = 'LOSES to close'
            else: verdict = 'not distinguishable from 0'
            w(f"| {o['group_by']}: {o['group']} | {o['n']} | {o['mean_clv_pts']} | {ci} | {o['median_clv_pts']} | {o['pct_beat_close']} | {o['mean_clv_paid_ask_to_mid']} | {o['n_graded']} | {o['hit_rate']} | {verdict} |")
    w('\n(prop-level `platform+sport+market_type+stat` breakdown is in `clv_by_leg_type.csv`.)')
    w('\n## Pending legs (tip not yet passed): adverse / steam flags\n')
    pend = [r for r in rows.values() if r['status'] == 'pending' and (r['adverse_flag'] or r['steam_flag'] or (r['max_adverse_pts'] != '' and float(r['max_adverse_pts']) <= -0.05))]
    if not pend:
        w('None flagged (thresholds: Dabble adverse <= -3 pts, sharp <= -5 pts or Pinnacle -3 with 2 books; Kalshi worst mid move <= -5 pts). Ten largest adverse moves among pending legs:\n')
        w('| platform | slate | leg | side | pick | worst move (pts) | latest move (pts) |'); w('|---|---|---|---|---:|---:|---:|')
        pp = sorted([r for r in rows.values() if r['status'] == 'pending' and r['max_adverse_pts'] != ''], key=lambda r: float(r['max_adverse_pts']))
        seen = set()
        for r in pp:
            k = (r['platform'], r['leg_desc'], r['side'], r['line'])
            if k in seen: continue
            seen.add(k)
            w(f"| {r['platform']} | {r['slate_date']} | {r['leg_desc'][:70]} | {r['side']} | {r['pick_prob']} | {r['max_adverse_pts']} | {r['latest_move_pts']} |")
            if len(seen) >= 10: break
    else:
        w('| platform | slate | leg | side | pick | latest move (pts) | worst move (pts) | flag |'); w('|---|---|---|---|---:|---:|---:|---|')
        seen = set()
        for r in sorted(pend, key=lambda r: float(r['max_adverse_pts'] or 0)):
            k = (r['platform'], r['leg_desc'], r['side'], r['line'])
            if k in seen: continue
            seen.add(k)
            w(f"| {r['platform']} | {r['slate_date']} | {r['leg_desc']} | {r['side']} | {r['pick_prob']} | {r['latest_move_pts']} | {r['max_adverse_pts']} | {r['adverse_flag'] or r['steam_flag']} |")
    w('\n## Notes / data gaps\n')
    for n in notes: w(f'* {n}')
    open(SUMMARY, 'w').write('\n'.join(L) + '\n')

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['update', 'fill-closes', 'report'])
    ap.add_argument('--no-scan', action='store_true'); ap.add_argument('--no-books', action='store_true'); ap.add_argument('--since')
    a = ap.parse_args()
    log = lambda s: print(f'[{datetime.now(PT).strftime("%H:%M:%S")}] {s}', flush=True)
    old = read_ledger()
    notes = ['No public-bet-% / money-% data exists in any source we map, so reverse line movement (RLM) cannot be computed; `steam_flag` = >=2 two-sided books (Dabble/Pinnacle/Bovada/Underdog) moved the picked side >=2 pts the same way, mean >=2.5 pts, none opposed (Dabble legs only).',
             'Kalshi movement is Kalshi-only (single venue): `max_adverse_pts` = worst side-mid minus pick mid between pick and tip/latest; `adverse_flag` is only set for Dabble legs (needs sportsbook books).',
             'Book snapshots (line_snapshot) exist only at slots T-6h, T-2h, T-60m, T-15m, T-3m, so the Dabble "close" is usually 3-15 min before tip, and movement is coarse.',
             'snapshots.db is read with mode=ro (WAL included for fresh data); odds_hist.db (props to 2026-10-21 only) and game_lines.db are not used; no DB is written.']
    if a.cmd != 'report':
        since = datetime.fromisoformat(a.since).date() if a.since else None
        tip_map = load_tip_map(); log(f'tip map {len(tip_map)} tickers')
        picks = collect_kalshi(tip_map, since) + collect_dabble(since)
        log(f'collected {len(picks)} picks ({Counter(p["platform"] for p in picks)})')
        seen_ids = Counter()
        for p in picks:
            base = lid(p); seen_ids[base] += 1; p['leg_id'] = base if seen_ids[base] == 1 else f'{base}_{seen_ids[base]}'
        sc0 = ro(SNAP)
        miss = sorted({p['event_key'] for p in picks if p['platform'] == 'kalshi' and p['tip'] is None})
        tf = tip_from_events(sc0, miss); sc0.close(); log(f'tips recovered from event_snapshot for {len(tf)}/{len(miss)} tickers')
        for p in picks:
            if p['platform'] == 'kalshi' and p['tip'] is None: p['tip'] = tf.get(p['event_key'])
        now = datetime.now(UTC)
        # skip recompute of frozen closed rows
        todo = []
        keep = {}
        for p in picks:
            i = p['leg_id']; o = old.get(i)
            if o and o['status'] in ('closed', 'closed_stale', 'no_close') and o['tip_utc'] and pdt(o['tip_utc']) < now - timedelta(hours=6) and not (p['platform'] == 'dabble' and not o['result']):
                if p['platform'] == 'kalshi':
                    if not o.get('result') and p.get('result'):
                        o = dict(o); o['result'] = p['result']
                    if not o.get('slate_date'):
                        sd_fix = p.get('slate_date') or (pdt(o['tip_utc']).astimezone(PT).date().isoformat() if o.get('tip_utc') else '') or (tdate(o.get('event_key')).isoformat() if tdate(o.get('event_key')) else '')
                        if sd_fix:
                            o = dict(o); o['slate_date'] = sd_fix
                keep[i] = o
            else: todo.append(p)
        log(f'{len(keep)} frozen, {len(todo)} to evaluate')
        kp = [p for p in todo if p['platform'] == 'kalshi']
        if kp and not a.no_scan: scan_ladder(kp, tip_map, log)
        if kp:
            cc = cache_db(); cs = {}; hist = tracker_history()
            for p in kp:
                t = p['event_key']
                if t not in cs: cs[t] = kalshi_series(cc, t)
                eval_kalshi(p, cs[t], now, hist)
            cc.close()
        dp = [p for p in todo if p['platform'] == 'dabble']
        if dp and not a.no_books:
            sc = ro(SNAP); ev = load_events(sc)
            byev = defaultdict(list)
            for p in dp:
                eid = find_event(ev, p) if p['_league'] in ('nba', 'nhl', 'nfl') else ''
                if not eid: p['status'] = 'unmatched'; p['unmatched_reason'] = 'no_event_in_book_feed_(league_%s)' % p['_league'] if p['_league'] not in ('nba','nhl','nfl') else 'event_not_found'; continue
                p['event_key'] = eid; byev[(p['_league'], eid)].append(p)
            log(f'dabble: {len(byev)} events to query')
            for (lg, eid), L in byev.items():
                data = fetch_book_rows(sc, lg, eid, {norm(p['_player']) for p in L})
                for p in L:
                    if p['tip'] is None:
                        t = next((e[1] for e in ev[lg] if e[0] == eid), None); p['tip'] = t
                    eval_dabble(p, data, now)
            sc.close()
            grade_dabble_rows(dp)
        elif dp:
            for p in dp: p['status'] = 'unmatched'; p['unmatched_reason'] = 'books_skipped'
        rows = dict(keep)
        for p in todo: rows[p['leg_id']] = to_row({**p, 'status': p.get('status', 'unmatched')})
        # never drop previously recorded rows that vanished from sources
        for i, o in old.items(): rows.setdefault(i, o)
        write_ledger(rows); log(f'ledger rows {len(rows)} -> {LEDGER}')
    else:
        rows = old
    U, agg = aggregate(rows); write_summary(rows, U, agg, notes); log('summary written')

if __name__ == '__main__':
    main()
