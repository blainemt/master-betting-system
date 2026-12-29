"""LOGGING-ONLY execution-audit fields for pp3.py / pp4.py (Bet Placer, Dec 9 2026).

Adds, to the receipt placed_<TAG>.json and the data/real_kalshi_combos.jsonl row, the fields that
research/execution_audit/execution_audit.py (Market Scout, 85d48d931) reads, plus the extra fields
requested alongside them:
  chosen_quote (full quote object, creator ids removed), fills[] (Kalshi fills for the order), order,
  quote_age_s (accept time - chosen quote created_ts), all_quotes[] with pct_of_posted_allin, quote_polls[],
  each poll's best pct_of_posted_allin, requote_round, n_requotes, fill_fair_target=0.85,
  requote_rule_active=True, and per leg espn_game_id + tip_time (plus tip only if absent, for the audit).

Every public function is wrapped in try/except and never raises. Nothing here touches quote selection,
the accept call, refusals or exits. ESPN lookups run only AFTER the fill and use short timeouts.
"""
import os, re, json, glob, time, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
_MON = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
_ESPN_SPORT = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'cbb': 'basketball/mens-college-basketball',
               'wnba': 'basketball/wnba', 'nfl': 'football/nfl', 'cfb': 'football/college-football'}
_CACHE = {}
# 0.85 requote rule cutover: TEAM_CHARTER 10.x "Grok Bot decisions on pass 2 (Dec 9 ~1:10 AM PT)": "Quote floor: no hard
# floor, per Blaine's Dec 3 instruction. Bet Placer requotes toward a fill/fair ratio of 0.85 or better and logs it."
# Same constant as research/execution_audit/execution_audit.py RULE_TS.
REQUOTE_RULE_CUTOVER = datetime.fromisoformat('2026-12-09T01:10:00-08:00')
REQUOTE_PATH_RAN = False  # pp3/pp4 open ONE RFQ per invocation and poll it; they never re-request quotes (no requote path)


def _pdt(s):
    if not s: return None
    s = str(s)
    m = re.match(r'^(.*?)(\.\d+)?(Z|[+-]\d\d:\d\d)?$', s)
    base, frac, tz = m.group(1), m.group(2) or '', m.group(3) or ''
    if tz == 'Z': tz = '+00:00'
    d = datetime.fromisoformat(base + (frac[:7] if frac else '') + tz)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ------------------------------------------------------------------ quote-poll bookkeeping (in memory only)
class ExecLog:
    def __init__(self):
        self.polls = []
        self.accept_utc = None
        self.rx_ts = {}  # quote id -> UTC time of the first poll that saw it (received time), logging only

    @staticmethod
    def requote_rule_active(fill_time, requote_path_ran):
        """True only if the fill is at/after the 0.85 requote-rule cutover AND the requote path actually ran."""
        try:
            ft = _pdt(fill_time)
            return bool(ft is not None and ft >= REQUOTE_RULE_CUTOVER and requote_path_ran)
        except Exception:
            return False

    def note_poll(self, Q, seen_quotes):
        """Record this quote poll's best pct_of_posted_allin and the per-quote all-in pct. Call right after Q=qlist().
        Takes copies of numbers only; never mutates Q/SEEN."""
        try:
            pcts = lambda c: (round(c['pct_allin'], 4) if c.get('pct_allin') is not None else None)
            cur = [pcts(c) for c in (Q or []) if pcts(c) is not None]
            cum = [pcts(c) for c in (seen_quotes or {}).values() if pcts(c) is not None]
            _now = datetime.now(timezone.utc).isoformat()
            for c in (Q or []):
                try: self.rx_ts.setdefault(c['x']['id'], _now)
                except Exception: pass
            self.polls.append(dict(poll=len(self.polls) + 1, ts_utc=_now,
                                   n_quotes_poll=len(Q or []), best_pct_of_posted_allin_poll=(max(cur) if cur else None),
                                   n_quotes_seen=len(seen_quotes or {}), best_pct_of_posted_allin_seen=(max(cum) if cum else None)))
        except Exception:
            pass

    def mark_accept(self):
        """Timestamp just before the accept PUT (quote_age_s is measured from this)."""
        try: self.accept_utc = datetime.now(timezone.utc)
        except Exception: self.accept_utc = None

    # -------------------------------------------------------------- ticket-level fields (after the fill)
    def ticket_fields(self, kq, P, chosen, seen_quotes, oid, F, o, posted, legs, sel=None, pool_file=None):
        out = {}
        try:
            x = (chosen or {}).get('x') if isinstance(chosen, dict) else None
            out['chosen_quote'] = {k: v for k, v in x.items() if 'creator' not in k} if isinstance(x, dict) else None
            if isinstance(out['chosen_quote'], dict):  # Issues Dec 9: received time + all-in multiple of the chosen quote
                out['chosen_quote'].setdefault('received_ts', self.rx_ts.get(out['chosen_quote'].get('id')))
                if isinstance(chosen, dict) and chosen.get('mult') is not None:
                    out['chosen_quote'].setdefault('allin_mult', round(chosen['mult'], 4))
        except Exception: out['chosen_quote'] = None
        try:
            fills, src = None, None
            try:
                s, f = kq.req('GET', P + f'/portfolio/fills?order_id={oid}&limit=100')
                fl = [z for z in (f.get('fills') or []) if z.get('order_id') == oid]
                if fl: fills, src = fl, 'GET /portfolio/fills?order_id'
            except Exception: fills = None
            if not fills:
                fills, src = [z for z in (F or []) if not z.get('order_id') or z.get('order_id') == oid], 'GET /portfolio/fills?ticker (already fetched by placer)'
            out['fills'] = fills; out['fills_source'] = src
            # Issues Dec 9: per-fill requote_rule_active = fill time >= cutover AND requote path ran
            for z in (fills or []):
                if isinstance(z, dict): z.setdefault('requote_rule_active', self.requote_rule_active(z.get('created_time'), REQUOTE_PATH_RAN))
        except Exception: out['fills'] = None; out['fills_source'] = None
        try:
            out['order'] = o.get('order') if isinstance(o, dict) and isinstance(o.get('order'), dict) else None
            if isinstance(out['order'], dict):  # Issues Dec 9: % filled = filled / requested contracts
                _ic = float(out['order'].get('initial_count_fp') or 0); _fc = float(out['order'].get('fill_count_fp') or 0)
                out['order'] = dict(out['order'])
                out['order'].setdefault('pct_filled', round(_fc / _ic, 4) if _ic else None)
        except Exception: out['order'] = None
        try:
            acc = self.accept_utc if isinstance(self.accept_utc, datetime) else datetime.now(timezone.utc)
            cq = _pdt((out.get('chosen_quote') or {}).get('created_ts'))
            out['accept_ts_utc'] = acc.isoformat()
            out['quote_age_s'] = round((acc - cq).total_seconds(), 3) if cq else None
        except Exception: out['quote_age_s'] = None
        try:
            cid = (out.get('chosen_quote') or {}).get('id')
            qs = []
            for qid, c in sorted((seen_quotes or {}).items(), key=lambda kv: -(kv[1].get('mult') or 0)):
                qx = c.get('x') or {}
                qs.append(dict(quote_id=qid, created_ts=qx.get('created_ts'), no_bid_dollars=qx.get('no_bid_dollars'),
                               no_contracts_fp=qx.get('no_contracts_fp'), allin=round(c['allin'], 4), allin_mult=round(c['mult'], 2),
                               pct_of_posted=round(c['pct'], 3),
                               pct_of_posted_allin=(round(c['pct_allin'], 4) if c.get('pct_allin') is not None else None),
                               chosen=(qid == cid)))
            out['all_quotes'] = qs
            vals = [q['pct_of_posted_allin'] for q in qs if q['pct_of_posted_allin'] is not None]
            out['best_pct_of_posted_allin'] = max(vals) if vals else None
        except Exception: out['all_quotes'] = None; out['best_pct_of_posted_allin'] = None
        try:
            out['quote_polls'] = list(self.polls)
            out['best_pct_of_posted_allin_by_poll'] = [p.get('best_pct_of_posted_allin_seen') for p in self.polls]
            # pp3/pp4 open ONE RFQ per invocation and poll quotes on it; they never re-request quotes (no requote rounds)
            out['requote_round'] = 1; out['n_requotes'] = 0
        except Exception: pass
        out['fill_fair_target'] = 0.85
        # Issues Dec 9: was hard-coded True. Now: ticket fill time (earliest fill created_time, else accept ts) >= cutover
        # AND the requote path ran. pp3/pp4 have no requote path (REQUOTE_PATH_RAN=False), so this is False.
        try:
            _fts = [_pdt(z.get('created_time')) for z in (out.get('fills') or []) if isinstance(z, dict) and z.get('created_time')]
            _ft = min([t for t in _fts if t], default=None) or (self.accept_utc if isinstance(self.accept_utc, datetime) else None)
        except Exception:
            _ft = None
        out['requote_rule_active'] = self.requote_rule_active(_ft, REQUOTE_PATH_RAN)
        out['requote_rule_cutover'] = REQUOTE_RULE_CUTOVER.isoformat()
        out['requote_path_ran'] = bool(REQUOTE_PATH_RAN)
        try:
            e = resolve_espn_legs(legs, sel, pool_file)
            out['espn_lookup_errors'] = e or None
        except Exception as ex:
            out['espn_lookup_errors'] = f'{type(ex).__name__}: {ex}'
        return out


def _pdt_ok(s):
    try: return _pdt(s) is not None
    except Exception: return False


# ------------------------------------------------------------------ ESPN id / tip resolution
def event_key(ticker_or_ev):
    """'KXNCAAMBGAME-26DEC08MERASU-ASU' -> ('26DEC08MERASU', '20261208')"""
    try:
        seg = str(ticker_or_ev).split('-')[1]
        m = re.match(r'^(\d{2}[A-Z]{3}\d{2})', seg)
        if not m: return seg, None
        d = m.group(1); mon = _MON.get(d[2:5])
        return seg, (f'20{d[:2]}{mon:02d}{d[5:]}' if mon else None)
    except Exception:
        return None, None


def _local_maps(pool_file=None):
    """(datecode -> (espn_id, tip)) from pool files in this dir (+ the ticket's pool file). Read-only."""
    ck = _CACHE.setdefault('local', {})
    if pool_file in ck: return ck[pool_file]
    files = [os.path.join(HERE, f) for f in ('cbbpool.json', 'pool.json', 'half_pool.json')]
    if pool_file: files.append(pool_file)
    M = {}
    def put(ev, gid, tip):
        k, _ = event_key(ev)
        if not k: return
        cur = M.setdefault(k, [None, None])
        if gid is not None and str(gid).isdigit() and cur[0] is None: cur[0] = str(gid)
        if tip and cur[1] is None and _pdt_ok(tip): cur[1] = tip
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        try:
            if isinstance(d, dict):
                for g in (d.get('games') or {}).values():
                    if isinstance(g, dict) and g.get('code'):
                        # games dict has no event key; attach the date from any leg with this game code
                        for l in d.get('legs') or []:
                            if l.get('game') == g.get('code'): put(l.get('ev'), g.get('eid'), g.get('tip')); break
                legs = d.get('legs') or []
            else:
                legs = d
            for l in legs:
                if isinstance(l, dict): put(l.get('ev') or l.get('t'), l.get('game'), l.get('tip'))
        except Exception:
            continue
    ck[pool_file] = M
    return M


def _espn_scoreboard(sport_path, ymd, timeout=2.0):
    key = ('sb', sport_path, ymd)
    if key in _CACHE: return _CACHE[key]
    ev = []
    try:
        extra = '&groups=50&limit=400' if 'college' in sport_path else ''
        u = f'https://site.api.espn.com/apis/site/v2/sports/{sport_path}/scoreboard?dates={ymd}{extra}'
        ev = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=timeout)).get('events') or []
    except Exception:
        ev = []
    _CACHE[key] = ev
    return ev


def _ev_teams(e):
    try:
        comp = e['competitions'][0]['competitors']
        a = [c for c in comp if c.get('homeAway') == 'away'][0]['team'].get('abbreviation')
        h = [c for c in comp if c.get('homeAway') == 'home'][0]['team'].get('abbreviation')
        return (a or '').upper(), (h or '').upper()
    except Exception:
        return '', ''


def _espn_fetch(sport_path, ymd, code, shortname=None, budget_s=3.0, t_start=None):
    """Unique ESPN event id + tip for a Kalshi game code on a date, else (None, None). Read-only GET."""
    t_start = t_start or time.time()
    for dd in (0, -1, 1):  # Kalshi dates are US/Eastern; late West-coast tips can fall on the next UTC day
        if time.time() - t_start > budget_s: break
        try:
            from datetime import timedelta
            d2 = (datetime.strptime(ymd, '%Y%m%d') + timedelta(days=dd)).strftime('%Y%m%d')
        except Exception:
            d2 = ymd
        evs = _espn_scoreboard(sport_path, d2)
        hits = {}
        for e in evs:
            a, h = _ev_teams(e)
            if shortname and e.get('shortName') == shortname:
                hits[str(e.get('id'))] = e.get('date')
            elif not shortname and code and (a + h == code or h + a == code):
                hits[str(e.get('id'))] = e.get('date')
        if len(hits) == 1:
            k = next(iter(hits)); return k, hits[k]
        if len(hits) > 1:
            return None, None  # ambiguous -> null, never guess
    return None, None


def resolve_espn_legs(legs, sel=None, pool_file=None, total_budget_s=4.0):
    """Add espn_game_id, tip_time (and tip if absent) to each receipt leg, in place. Returns list of errors (or [])."""
    errs = []
    t0 = time.time()
    selmap = {}
    try:
        for c in sel or []:
            if isinstance(c, dict) and c.get('t'): selmap[c['t']] = c
    except Exception: pass
    M = {}
    try: M = _local_maps(pool_file)
    except Exception as ex: errs.append(f'local maps: {type(ex).__name__}')
    for g in legs or []:
        if not isinstance(g, dict): continue
        eid = tip = None; src = None
        try:
            t = g.get('ticker') or g.get('t')
            k, ymd = event_key(g.get('ev') or t)
            c = selmap.get(t) or {}
            if str(g.get('game') or '').isdigit():
                eid = str(g['game']); src = 'leg.game'
            if k and k in M:
                eid = eid or M[k][0]; tip = M[k][1]; src = src or 'local pool map'
            if not eid and ymd and time.time() - t0 < total_budget_s:
                code = k[7:] if k else None
                sn = None; sp = None
                try:
                    if isinstance(c.get('espn'), (list, tuple)) and len(c['espn']) == 2: sp, sn = c['espn']
                except Exception: pass
                sp = sp or _ESPN_SPORT.get(str(g.get('sport') or c.get('lg') or '').lower())
                if sp:
                    eid, tip2 = _espn_fetch(sp, ymd, code, sn, budget_s=max(0.5, total_budget_s - (time.time() - t0)), t_start=t0)
                    if eid: src = 'ESPN scoreboard'
                    tip = tip or tip2
        except Exception as ex:
            errs.append(f"{g.get('ticker')}: {type(ex).__name__}")
        try:
            g['espn_game_id'] = eid
            g['tip_time'] = tip
            g.setdefault('source_game_id', g.get('game'))  # Issues Dec 9: keep the placer's own game id
            try:
                _t = _pdt(tip) if tip else None
                g.setdefault('tip_time_utc', _t.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z') if _t else None)
            except Exception:
                g.setdefault('tip_time_utc', None)
            g['espn_tip_source'] = src if (eid or tip) else None
            if 'tip' not in g and tip: g['tip'] = tip  # execution_audit reads leg 'tip'
        except Exception: pass
    return errs
