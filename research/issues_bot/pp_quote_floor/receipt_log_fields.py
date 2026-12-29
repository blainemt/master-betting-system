"""LOG-ONLY receipt fields for pp3.py / pp4.py (Issues Bot, Dec 9 2026).

Requested by the job relayed from Kalshi Market Scout's execution audit (85d48d931):
  1. chosen_quote {id, allin_mult, created_ts (quote created), received_ts (first poll that saw it)},
     fills[] (Kalshi fill objects already fetched by the placer), order {order_id, status,
     initial_count_fp (requested), fill_count_fp (filled), pct_filled} from the order GET the placer already does.
  2. per leg: source_game_id (the placer's own game id, unchanged), espn_game_id, tip_time_utc.
     Resolved read-only from local data: master.db `events` (NBA/NHL/NFL), data/cbb/games.parquet (CBB),
     and local pool files. No network. Unresolved -> espn_game_id null, reason recorded.
  4. per fill and ticket: requote_rule_active = (fill time >= REQUOTE_RULE_CUTOVER) AND the requote path ran.
     Cutover 2026-12-09T01:10:00-08:00 (TEAM_CHARTER 10.x "Grok Bot decisions on pass 2 (Dec 9 ~1:10 AM PT)":
     "Quote floor: no hard floor, per Blaine's Dec 3 instruction. Bet Placer requotes toward a fill/fair ratio of
     0.85 or better and logs it."). pp3/pp4 open one RFQ and poll it; they have no requote path, so
     requote_path_ran is False unless a caller passes True.

Every function swallows its own errors and returns partial data. Nothing here selects, accepts, refuses,
deletes or exits. Callers use rec.setdefault so existing receipt keys are never overwritten.
"""
import json, os, re, sqlite3
from datetime import datetime, timezone, timedelta

ROOT = '/workspace/master-betting'
REQUOTE_RULE_CUTOVER = datetime.fromisoformat('2026-12-09T01:10:00-08:00')
_MON = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
# Kalshi team code -> ESPN abbreviation (only where they differ)
_ALIAS = {'nba': {'GSW': 'GS', 'NYK': 'NY', 'NOP': 'NO', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'},
          'nhl': {}, 'nfl': {'JAC': 'JAX', 'WAS': 'WSH'}, 'cbb': {}}
_CACHE = {}


def _pdt(s):
    if not s: return None
    if isinstance(s, datetime): return s if s.tzinfo else s.replace(tzinfo=timezone.utc)
    s = str(s).strip()
    m = re.match(r'^(.*?)(\.\d+)?(Z|[+-]\d\d:\d\d)?$', s)
    base, frac, tz = m.group(1), m.group(2) or '', m.group(3) or ''
    if tz == 'Z': tz = '+00:00'
    base = base.replace(' ', 'T')
    d = datetime.fromisoformat(base + (frac[:7] if frac else '') + tz)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _utc(d):
    return d.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z') if d else None


def _f(x):
    try: return float(x)
    except (TypeError, ValueError): return None


# ------------------------------------------------------------------ 4. requote rule flag
def requote_rule_active(fill_time, requote_path_ran):
    try:
        ft = _pdt(fill_time)
        return bool(ft is not None and ft >= REQUOTE_RULE_CUTOVER and requote_path_ran)
    except Exception:
        return False


# ------------------------------------------------------------------ 2. ESPN id / tip
def event_key(ticker_or_ev):
    """'KXNCAAMBGAME-26DEC08MERASU-ASU' -> ('26DEC08MERASU', '2026-12-08', 'MERASU')."""
    try:
        seg = str(ticker_or_ev).split('-')[1]
        m = re.match(r'^(\d{2})([A-Z]{3})(\d{2})(?:\d{4})?(.*)$', seg)
        if not m: return seg, None, None
        mon = _MON.get(m.group(2))
        date = f'20{m.group(1)}-{mon:02d}-{int(m.group(3)):02d}' if mon else None
        return seg, date, (m.group(4) or None)
    except Exception:
        return None, None, None


def _league(leg):
    s = str(leg.get('sport') or leg.get('lg') or '').lower()
    t = str(leg.get('ticker') or leg.get('t') or '')
    if s in ('nba', 'nhl', 'nfl', 'cbb'): return s
    if t.startswith('KXNBA'): return 'nba'
    if t.startswith('KXNHL'): return 'nhl'
    if t.startswith('KXNFL'): return 'nfl'
    if t.startswith('KXNCAAMB'): return 'cbb'
    return s or None


def _events_rows(league, date):
    """master.db events (read-only) within +-1 day of the Kalshi date (Kalshi dates are US/Eastern)."""
    key = ('ev', league, date)
    if key in _CACHE: return _CACHE[key]
    rows = []
    try:
        c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=5)
        try:
            d0 = datetime.fromisoformat(date)
            lo = (d0 - timedelta(days=1)).strftime('%Y-%m-%d'); hi = (d0 + timedelta(days=2)).strftime('%Y-%m-%d')
            rows = c.execute("select event_id,start_utc,away_abbr,home_abbr from events where league=? and substr(start_utc,1,10) between ? and ?",
                             (league, lo, hi)).fetchall()
        finally:
            c.close()
    except Exception:
        rows = []
    _CACHE[key] = rows
    return rows


def _cbb_rows(date):
    key = ('cbb', date)
    if key in _CACHE: return _CACHE[key]
    rows = []
    try:
        import pandas as pd
        if 'cbb_df' not in _CACHE:
            _CACHE['cbb_df'] = pd.read_parquet(f'{ROOT}/data/cbb/games.parquet', columns=['game_id', 'start_utc', 'home_abbr', 'away_abbr'])
        d = _CACHE['cbb_df']
        st = pd.to_datetime(d['start_utc'], utc=True)
        d0 = pd.Timestamp(date, tz='UTC')
        x = d[(st >= d0 - pd.Timedelta(days=1)) & (st < d0 + pd.Timedelta(days=2))]
        rows = [(str(r.game_id), pd.Timestamp(r.start_utc).isoformat(), str(r.away_abbr).upper(), str(r.home_abbr).upper()) for r in x.itertuples()]
    except Exception:
        rows = []
    _CACHE[key] = rows
    return rows


def _pool_map():
    """datecode -> (espn_id, tip) from local pool files (numeric `game` + `tip`)."""
    if 'pool' in _CACHE: return _CACHE['pool']
    M = {}
    d = f'{ROOT}/research/live_snipe/dec08_hp'
    for f in ('cbbpool.json', 'pool.json', 'half_pool.json'):
        try:
            j = json.load(open(os.path.join(d, f)))
        except Exception:
            continue
        legs = j.get('legs') if isinstance(j, dict) else j
        for l in legs or []:
            if not isinstance(l, dict): continue
            k = event_key(l.get('ev') or l.get('t'))[0]
            if not k: continue
            cur = M.setdefault(k, [None, None])
            g = l.get('game')
            if g is not None and str(g).isdigit() and cur[0] is None: cur[0] = str(g)
            if l.get('tip') and cur[1] is None: cur[1] = l['tip']
    _CACHE['pool'] = M
    return M


def _split_match(code, rows, league):
    """rows: (espn_id, start, away_abbr, home_abbr). Match Kalshi away+home code allowing aliases; unique hit only."""
    al = _ALIAS.get(league, {})
    hits = {}
    for eid, start, a, h in rows:
        a = (a or '').upper(); h = (h or '').upper()
        for i in range(2, len(code or '')):
            x, y = code[:i], code[i:]
            xa, ya = al.get(x, x), al.get(y, y)
            if (xa == a and ya == h):
                hits[str(eid)] = start
    if len(hits) == 1:
        k = next(iter(hits)); return k, hits[k], None
    if len(hits) > 1:
        # same matchup on adjacent days: keep only if all hits share one id
        return None, None, 'ambiguous espn match'
    return None, None, 'no espn match'


def resolve_leg(leg):
    """-> dict(source_game_id, espn_game_id, tip_time_utc, espn_source, espn_reason). Never raises."""
    out = dict(source_game_id=leg.get('game'), espn_game_id=None, tip_time_utc=None, espn_source=None, espn_reason=None)
    try:
        k, date, code = event_key(leg.get('ev') or leg.get('ticker') or leg.get('t'))
        lg = _league(leg)
        if str(leg.get('game') or '').isdigit():
            out['espn_game_id'] = str(leg['game']); out['espn_source'] = 'leg.game'
        pm = _pool_map().get(k) if k else None
        if pm:
            if out['espn_game_id'] is None and pm[0]: out['espn_game_id'] = pm[0]; out['espn_source'] = 'local pool file'
            if pm[1]: out['tip_time_utc'] = _utc(_pdt(pm[1]))
        if (out['espn_game_id'] is None or out['tip_time_utc'] is None) and date and code:
            if lg in ('nba', 'nhl', 'nfl'):
                rows = _events_rows(lg, date)
            elif lg == 'cbb':
                rows = _cbb_rows(date)
            else:
                rows = []
            eid, start, why = _split_match(code, rows, lg)
            if eid:
                if out['espn_game_id'] is None:
                    out['espn_game_id'] = eid; out['espn_source'] = 'master.db events' if lg != 'cbb' else 'data/cbb/games.parquet'
                if out['tip_time_utc'] is None and start: out['tip_time_utc'] = _utc(_pdt(start))
            elif out['espn_game_id'] is None:
                out['espn_reason'] = why
        if out['espn_game_id'] is None and not out['espn_reason']:
            out['espn_reason'] = 'no event key/date in ticker' if not (date and code) else 'unresolved'
    except Exception as ex:
        out['espn_reason'] = f'error {type(ex).__name__}'
    return out


# ------------------------------------------------------------------ 1. chosen quote / fills / order
def chosen_quote_fields(chosen, received_ts=None, posted=None):
    try:
        x = (chosen or {}).get('x') or {}
        d = dict(id=x.get('id'), created_ts=x.get('created_ts'), received_ts=received_ts,
                 no_bid_dollars=x.get('no_bid_dollars'), no_contracts_fp=x.get('no_contracts_fp'),
                 allin_mult=(round(chosen['mult'], 4) if chosen and chosen.get('mult') is not None else None),
                 allin=(round(chosen['allin'], 4) if chosen and chosen.get('allin') is not None else None))
        if posted and chosen and chosen.get('mult') is not None:
            d['pct_of_posted_allin'] = round(chosen['mult'] / posted, 4)
        return d
    except Exception:
        return None


def order_fields(o, oid=None):
    try:
        od = o.get('order') if isinstance(o, dict) and isinstance(o.get('order'), dict) else None
        if od is None: return None
        ic = _f(od.get('initial_count_fp')); fc = _f(od.get('fill_count_fp'))
        return dict(od, pct_filled=(round(fc / ic, 4) if ic else None))
    except Exception:
        return None


def ticket_fields(chosen, chosen_received_ts, F, o, legs, fill_time=None, requote_path_ran=False, posted=None):
    """New receipt keys. Caller merges with setdefault. Never raises."""
    out = {}
    try: out['chosen_quote'] = chosen_quote_fields(chosen, chosen_received_ts, posted)
    except Exception: out['chosen_quote'] = None
    ft = fill_time
    try:
        fl = [dict(z) for z in (F or []) if isinstance(z, dict)]
        if ft is None:
            ts = [_pdt(z.get('created_time')) for z in fl if z.get('created_time')]
            ft = min(ts) if ts else None
        active = requote_rule_active(ft, requote_path_ran)
        for z in fl: z['requote_rule_active'] = active
        out['fills'] = fl
    except Exception:
        out['fills'] = None; active = False
    try: out['order'] = order_fields(o)
    except Exception: out['order'] = None
    out['requote_rule_active'] = active
    out['requote_rule_cutover'] = REQUOTE_RULE_CUTOVER.isoformat()
    out['requote_path_ran'] = bool(requote_path_ran)
    try:
        new_legs = []
        for g in legs or []:
            if isinstance(g, dict):
                r = resolve_leg(g)
                g2 = dict(g)
                for kk, vv in r.items(): g2.setdefault(kk, vv)
                new_legs.append(g2)
            else:
                new_legs.append(g)
        out['legs'] = new_legs
    except Exception:
        pass
    return out
