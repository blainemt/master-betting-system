#!/usr/bin/env python3
"""Live hit-probability tracker for open Kalshi parlays and today's Dabble slips.

Usage:  cd /workspace/master-betting && python3 research/live_tracker/compute.py [--date 2026-12-08]
Output: research/live_tracker/latest.json  (also printed to stdout as one summary line per slip)

Read-only: Kalshi GET endpoints (via kq.py: /tmp/kq.py if present, else research/live_snipe/kq.py), ESPN public JSON, local slip/log files.
Never writes to any database. New file output only (latest.json + history/ snapshots).

latest.json keys:
  generated_at, date, rows[], summary{}, page_slot{}  (page_slot is the compact value for SetPageData slot "tracker")
Probabilities: product of open legs' current probabilities (independence assumed);
0 if any leg lost; 100 if all won. Unknown-priced legs are left out of the product and the row is "partial".
"""
import argparse, datetime as dt, json, os, re, sys, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
HERE = os.path.dirname(os.path.abspath(__file__))
PT = ZoneInfo('America/Los_Angeles')
OUT = os.environ.get('LT_OUT') or HERE   # tests set LT_OUT so they never touch latest.json
sys.path.insert(0, '/tmp')
sys.path.append(os.path.join(ROOT, 'research', 'live_snipe'))  # committed copy of kq.py (used when /tmp/kq.py is gone)
import kq  # noqa: E402  (read-only GET use only)

DANGER_P = 0.70
SLOT_LIMIT = 60000  # bytes; SetPageData cap is 65536


def now_pt():
    return dt.datetime.now(PT)


def jget(url, tries=2):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(0.6)
    return None


def kget(path, tries=3):
    for i in range(tries):
        try:
            s, r = kq.req('GET', path)
            if s == 200:
                return r
        except Exception:   # transient network error: retry, then give up with None
            pass
        time.sleep(0.5 * (i + 1))
    return None


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', '', s.replace('-', ' ')).strip()


# ----------------------------------------------------------------- ESPN
ESPN = {
    'nba': 'basketball/nba', 'nhl': 'hockey/nhl',
    'cbb': 'basketball/mens-college-basketball',
}
ALIAS = {'SJS': 'SJ', 'TBL': 'TB', 'LAK': 'LA', 'NJD': 'NJ', 'WSH': 'WAS', 'UTAH': 'UTA', 'NYK': 'NY', 'GSW': 'GS', 'SAS': 'SA', 'NOP': 'NO', 'PHX': 'PHO'}


def ab(x):
    return ALIAS.get(x, x)


class Espn:
    def __init__(self, ymd):
        self.ymd = ymd
        self.board = {}   # sport -> {event_id: parsed}
        self.box = {}
        for sp, path in ESPN.items():
            extra = '&groups=50&limit=400' if sp == 'cbb' else ''
            d = jget(f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={ymd}{extra}')
            ev = {}
            for e in (d or {}).get('events', []):
                c = e['competitions'][0]
                st = e['status']
                teams = {t['homeAway']: t for t in c['competitors']}
                ev[e['id']] = {
                    'id': e['id'], 'state': st['type']['state'], 'name': st['type']['name'],
                    'detail': st['type'].get('shortDetail', ''), 'period': st.get('period'), 'clock': st.get('displayClock'),
                    'home': ab(teams['home']['team'].get('abbreviation', '')), 'away': ab(teams['away']['team'].get('abbreviation', '')),
                    'home_name': teams['home']['team'].get('displayName', ''), 'away_name': teams['away']['team'].get('displayName', ''),
                    'home_score': int(teams['home'].get('score') or 0), 'away_score': int(teams['away'].get('score') or 0),
                }
            self.board[sp] = ev

    def find(self, sport, code=None, short=None, eid=None):
        ev = self.board.get(sport, {})
        if eid and eid in ev:
            return ev[eid]
        for e in ev.values():
            if short and short.replace(' ', '') == f"{e['away']}@{e['home']}":
                return e
            if code and code == e['away'] + e['home']:
                return e
            if code and ab(code[:len(e['away'])]) == e['away'] and ab(code[len(e['away']):]) == e['home']:
                return e
            # Kalshi codes are AWAY+HOME with 2-4 letter teams (NYKCHA, GSWLAL); try every split and map each side to ESPN's abbreviation
            if code:
                for i in range(2, len(code) - 1):
                    if ab(code[:i]) == e['away'] and ab(code[i:]) == e['home']:
                        return e
        return None

    def players(self, sport, eid):
        key = (sport, eid)
        if key in self.box:
            return self.box[key]
        d = jget(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/summary?event={eid}')
        out = {}
        for t in ((d or {}).get('boxscore') or {}).get('players', []):
            for grp in t.get('statistics', []):
                labels = grp.get('labels', [])
                for a in grp.get('athletes', []):
                    row = dict(zip(labels, a.get('stats', [])))
                    if not row:
                        continue
                    out[norm(a['athlete']['displayName'])] = row
        self.box[key] = out
        return out


def num(v):
    try:
        return float(str(v).split('-')[0])
    except Exception:
        return None


NBA_STATS = {'points': ['PTS'], 'rebounds': ['REB'], 'assists': ['AST'], 'threes': ['3PT'], 'steals': ['STL'], 'blocks': ['BLK'],
             'points_rebounds_assists': ['PTS', 'REB', 'AST'], 'points_rebounds': ['PTS', 'REB'], 'points_assists': ['PTS', 'AST'],
             'rebounds_assists': ['REB', 'AST'], 'blocks_steals': ['BLK', 'STL']}
NHL_STATS = {'points': ['G', 'A'], 'goals': ['G'], 'assists': ['A'], 'shots_on_goal': ['S'], 'blocks': ['BS']}
KMARKET = {'KXNBAREB': ('nba', 'rebounds'), 'KXNBAPTS': ('nba', 'points'), 'KXNBA3PT': ('nba', 'threes'),
           'KXNBAAST': ('nba', 'assists'), 'KXNHLPTS': ('nhl', 'points')}


def stat_value(sport, stat, row):
    spec = (NBA_STATS if sport == 'nba' else NHL_STATS).get(stat)
    if not spec:
        return None
    tot = 0.0
    for lab in spec:
        v = num(row.get(lab))
        if v is None:
            return None
        tot += v
    return tot


STAT_LABEL = {'shots_on_goal': 'SOG', 'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': '3PM', 'steals': 'stl', 'blocks': 'blk',
              'points_rebounds_assists': 'PRA', 'points_rebounds': 'P+R', 'points_assists': 'P+A', 'rebounds_assists': 'R+A', 'goals': 'goals'}


def game_tag(e):
    if not e:
        return 'game not found'
    if e['state'] == 'pre':
        return 'not started'
    if e['state'] == 'post':
        return 'final'
    return f"live {e['away']} {e['away_score']}-{e['home_score']} {e['home']}, {e['detail']}"


def prop_state(espn, sport, stat, player, thr, side_yes, e):
    """Evaluate a monotone 'player stat >= thr' event. side_yes True => leg wins when stat>=thr.
    Returns (state, detail) state in won/lost/open/None(unknown)."""
    if not e:
        return None, 'game not matched on ESPN, so priced from the Kalshi market only (no live stat)'
    if e['state'] == 'pre':
        return 'open', f'not started (needs {STAT_LABEL.get(stat, stat)} {"≥" if side_yes else "<"} {thr:g})'
    row = espn.players(sport, e['id']).get(norm(player))
    if row is None:
        if e['state'] == 'post':
            return None, 'final, player not in box score'
        return 'open', f'live, {player} not in box yet'
    v = stat_value(sport, stat, row)
    if v is None:
        return 'open', 'stat unavailable'
    lab = STAT_LABEL.get(stat, stat)
    need = f'{lab} {v:g} vs {thr:g}+ ' + ('(leg needs it)' if side_yes else '(leg needs to stay under)')
    if v >= thr:
        return ('won' if side_yes else 'lost'), need
    if e['state'] == 'post':
        return ('lost' if side_yes else 'won'), need
    return 'open', need + f' · {game_tag(e)}'


# ----------------------------------------------------------------- live player-prop legs (Dec 23 2026 fix)
PROP_SERIES = dict(KMARKET)
PROP_SERIES.update({'KXNBAPRA': ('nba', 'points_rebounds_assists'), 'KXNBAPR': ('nba', 'points_rebounds'),
                    'KXNBAPA': ('nba', 'points_assists'), 'KXNBARA': ('nba', 'rebounds_assists')})
PROT_WIDE = 0.15   # a *PROT book wider than this (or one-sided) is not trusted; the underlying market is used instead


def prop_series(series):
    """'KXNBAREBPROT' -> ('KXNBAREB', True); 'KXNBAPTS' -> ('KXNBAPTS', False)."""
    series = series or ''
    if series.endswith('PROT'):
        return series[:-4], True
    return series, False


def ticker_threshold(lt):
    parts = (lt or '').split('-')
    if len(parts) < 4:
        return None
    try:
        return float(parts[-1])
    except Exception:
        return None


def ticker_game(lt):
    """(ymd, team code) from 'KXNBAPTS-26DEC23DETATL-ATLCKISPERT24-20' -> ('20261223', 'DETATL')."""
    parts = (lt or '').split('-')
    if len(parts) < 3:
        return None, None
    try:
        ymd = dt.datetime.strptime(parts[1][:7], '%y%b%d').strftime('%Y%m%d')
    except Exception:
        return None, None
    return ymd, parts[1][7:]


def title_player_thr(m):
    """Player and 'X+' threshold from Kalshi's own market title ('Corey Kispert: 20+' / 'Corey Kispert: 20+ points')."""
    for tx in ((m or {}).get('yes_sub_title'), (m or {}).get('title')):
        mm = re.match(r'\s*(.+?):\s*(\d+(?:\.\d+)?)\s*\+', tx or '')
        if mm:
            return mm.group(1).strip(), float(mm.group(2))
    return None, None


def _loose(s):
    s = norm(s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return s.replace(' ', '')


def find_player_row(players, player):
    """Box-score row for player; tolerates Jr./III suffixes that Kalshi and ESPN write differently."""
    if not player:
        return None
    row = players.get(norm(player))
    if row is not None:
        return row
    want = _loose(player)
    hits = [v for k, v in players.items() if _loose(k) == want]
    return hits[0] if len(hits) == 1 else None


def prop_state2(espn, sport, stat, player, thr, side_yes, e, protected=False):
    """prop_state with Jr./III tolerant player lookup. A Protected Pick YES is never marked lost from the box score
    (Kalshi can settle it at the pregame fair price when the player sits the second half); it is marked won once reached."""
    if not e:
        return None, 'game not matched on ESPN, so priced from the Kalshi market only (no live stat)'
    lab = STAT_LABEL.get(stat, stat)
    if e['state'] == 'pre':
        return 'open', f'not started (needs {lab} {"≥" if side_yes else "<"} {thr:g})'
    row = find_player_row(espn.players(sport, e['id']), player)
    if row is None:
        if e['state'] == 'post':
            return None, f'final, {player} not in box score'
        return 'open', f'live, {player} not in box yet · {game_tag(e)}'
    v = stat_value(sport, stat, row)
    if v is None:
        return 'open', 'stat unavailable'
    need = f'{player} {lab} {v:g} vs {thr:g}+ ' + ('(leg needs it)' if side_yes else '(leg needs to stay under)')
    if v >= thr:
        return ('won' if side_yes else 'lost'), need
    if e['state'] == 'post':
        if protected and side_yes:
            return 'open', need + ' · final, below the line (Protected Pick: Kalshi settlement decides)'
        return ('lost' if side_yes else 'won'), need
    return 'open', need + f' · {game_tag(e)}'


def _f(m, k):
    try:
        return float((m or {}).get(k))
    except Exception:
        return None


def book_spread(m):
    """yes ask - yes bid, or None when the book is one-sided / empty (bid 0 or ask 1)."""
    yb, ya = _f(m, 'yes_bid_dollars'), _f(m, 'yes_ask_dollars')
    if yb is None or ya is None or yb <= 0 or ya >= 1 or ya <= 0:
        return None
    return ya - yb


def underlying_ticker(lt):
    parts = (lt or '').split('-')
    if not parts or not parts[0].endswith('PROT'):
        return None
    return '-'.join([parts[0][:-4]] + parts[1:])


# ----------------------------------------------------------------- Kalshi
def price_prob(m, side):
    """Return (prob, how) for the leg's side, from live yes bid/ask."""
    def f(k):
        try:
            return float(m.get(k))
        except Exception:
            return None
    yb, ya, last = f('yes_bid_dollars'), f('yes_ask_dollars'), f('last_price_dollars')
    ymid, how = None, None
    if yb is not None and ya is not None:
        if yb > 0 and ya > 0 and ya < 1:
            ymid, how = (yb + ya) / 2, 'mid'
        elif yb <= 0 and 0 < ya <= 0.20:
            # empty bid: the true chance is between 0 and the ask. Use the last trade only when it sits inside that range
            # (a stale last trade above the ask would overstate the chance), otherwise half the ask.
            if last and 0 < last <= ya:
                ymid, how = last, 'last (inside 0..ask)'
            else:
                ymid, how = ya / 2, 'ask/2'
        elif ya >= 1 and yb >= 0.95:
            ymid, how = (yb + 1) / 2, 'bid..1'
    if ymid is None and last and last > 0:
        ymid, how = last, 'last'
    if ymid is None:
        return None, None
    return (ymid if side == 'yes' else 1 - ymid), how


def pct(x):
    return None if x is None else round(100 * x, 4)


def load_logs(date):
    """Placed-ticket log rows for `date`, keyed by combo ticker (read-only; data/real_kalshi_combos.jsonl)."""
    logs, recon, settle_ev = {}, {}, {}
    with open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')) as fh:
        for ln in fh:
            if '"event": "settlement"' in ln:       # the ledger's own settlement record (any day), keyed by ticker
                try:
                    r = json.loads(ln)
                    if r.get('ticker'):
                        settle_ev[r['ticker']] = r
                except Exception:
                    pass
                continue
            if date not in ln:
                continue
            if '"event": "accept_fill_reconstructed"' in ln:   # fills rebuilt from receipts + the Kalshi fills API when the placer row is missing
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                if (r.get('slate_date') == date or str(r.get('ts_pt', '')).startswith(date)) and r.get('ticker'):
                    recon[r['ticker']] = r
                continue
            if '"placed": true' not in ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if r.get('placed') and r.get('order_id'):
                r['is_today'] = (r.get('slate_date') == date or str(r.get('ts_pt', '')).startswith(date))
                tk_ = r.get('ticker') or r.get('mve')
                prev_ = logs.get(tk_)
                if prev_ is not None and r.get('topup_of') and not prev_.get('topup_of'):
                    # Dec 16 2026: a later top-up buy on the same combo used to replace the original ticket's log row,
                    # so settled tickets were labelled "<TAG>_TOPUP". Keep the original ticket's name, order id and legs;
                    # money (stake, contracts, payout) comes from Kalshi fills/positions/settlements and already includes every buy.
                    r = dict(r, tag=prev_.get('tag') or r.get('tag'), order_id=prev_.get('order_id') or r.get('order_id'),
                             legs=prev_.get('legs') or r.get('legs'), topup_of=None, topped_up=True)
                    r['is_today'] = r['is_today'] or bool(prev_.get('is_today'))
                logs[tk_] = r
    # Receipts (data/real_bets/<yyyymmdd>_*_receipt.json) cover tickets whose ledger row has not been written yet.
    # A receipt only fills a ticker the ledger does not have; read-only, no ledger rows are written.
    pre = date.replace('-', '')[4:]
    mon = {'01': 'jan', '02': 'feb', '03': 'mar', '04': 'apr', '05': 'may', '06': 'jun', '07': 'jul', '08': 'aug', '09': 'sep', '10': 'oct', '11': 'nov', '12': 'dec'}[date[5:7]] + str(int(date[8:10]))
    rdir = os.path.join(ROOT, 'data', 'real_bets')
    try:
        names = sorted(f for f in os.listdir(rdir) if f.startswith(mon + '_') and f.endswith('_receipt.json'))
    except Exception:
        names = []
    for fn in names:
        try:
            d = json.load(open(os.path.join(rdir, fn)))
        except Exception:
            continue
        tk = d.get('ticker') or d.get('mve')
        if not tk or tk in logs:
            continue
        legs = []
        for l in d.get('legs', []):
            t = l.get('ticker') or l.get('t')
            sub = l.get('leg') or l.get('sub') or ''
            nm, _, line = sub.partition(': ')
            bp = l.get('pre') if l.get('pre') is not None else l.get('p')
            if bp is None:
                bp = l.get('cal_p')   # Dec 23 2026: receipts (e.g. D23_*) log the calibrated pregame p as cal_p
            legs.append({'ticker': t, 'leg': nm or sub, 'line': line or None, 'market': l.get('market') or l.get('series') or t.split('-')[0],
                         'sport': l.get('sport') or l.get('lg'), 'game': l.get('game'), 'side': l.get('side'), 'ask': l.get('ask'),
                         'player': l.get('player'), 'blend_p': bp})
        logs[tk] = {'tag': d.get('tag'), 'order_id': d.get('order_id'), 'legs': legs, 'target_multiple': d.get('target_multiple') or d.get('fill_mult') or d.get('filled_allin_mult'),
                    'from_receipt': True, 'is_today': True,
                    'rc': {k: d.get(k) for k in ('contracts', 'cost', 'fee', 'allin', 'payout', 'fill_mult', 'n_orders') if d.get(k) is not None}}
    # reconstructed ledger rows add the money facts (contracts, all-in cost, payout, multiple); a ticket with no receipt still gets listed
    for tk, r in recon.items():
        lg = logs.setdefault(tk, {'tag': r.get('tag'), 'order_id': r.get('order_id'), 'legs': [], 'from_receipt': False, 'is_today': True})
        lg['recon'] = {k: r.get(k) for k in ('contracts', 'cost', 'fee', 'stake_allin', 'payout', 'filled_allin_mult', 'n_orders') if r.get(k) is not None}
        lg.setdefault('is_today', True)
    for tk, r in settle_ev.items():
        if tk in logs:
            logs[tk]['settle_ev'] = {k: r.get(k) for k in ('result', 'won', 'revenue', 'payout', 'pnl', 'settled_time') if r.get(k) is not None}
    return logs


_SETT = {}


def settlements_by_ticker():
    """Kalshi GET /portfolio/settlements for the last ~2 days (PT), keyed by ticker; fetched once per run."""
    if _SETT:
        return _SETT.get('x', {})
    out, cursor = {}, None
    cutoff = (now_pt() - dt.timedelta(days=2)).strftime('%Y-%m-%d')
    for _ in range(10):
        r = kget('/trade-api/v2/portfolio/settlements?limit=200' + (f'&cursor={cursor}' if cursor else '')) or {}
        batch = r.get('settlements', [])
        for x in batch:
            if x.get('ticker', '').startswith('KXMVE'):
                out[x['ticker']] = x
        cursor = r.get('cursor')
        if not batch or not cursor:
            break
        oldest = dt.datetime.fromisoformat(batch[-1]['settled_time'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if oldest < cutoff:
            break
    _SETT['x'] = out
    return out


def cashout_settlement(sx):
    """BUG-047: a YES position sold before settlement shows up in Kalshi's settlement record as equal (or partial) NO contracts,
    because the sale is booked as a NO buy. Each matched YES+NO pair paid $1 at settlement, but revenue_dollars is 0.
    Returns (offset_contracts, pnl) when the record has such an offset, else None.
    pnl = revenue + min(yes, no) - yes_cost - no_cost - fees.  proceeds = offset - no_cost - sell fees (sell fees are not
    separable from fee_cost, so proceeds are computed from the sell fills by the caller when available)."""
    y = float(sx.get('yes_count_fp') or 0)
    n = float(sx.get('no_count_fp') or 0)
    off = min(y, n)
    if off <= 0:
        return None
    rev = float(sx.get('revenue_dollars') or 0)
    pnl = rev + off - float(sx['yes_total_cost_dollars']) - float(sx['no_total_cost_dollars']) - float(sx.get('fee_cost') or 0)
    return off, pnl


def closed_row(t, lg, date):
    """A ticket placed today that has no open position any more: settled (won/lost), sold, or closed. Never gets a live chance."""
    c = (kget('/trade-api/v2/markets/' + t) or {}).get('market') or {}
    fl = (kget('/trade-api/v2/portfolio/fills?ticker=' + t + '&limit=200') or {}).get('fills', [])
    buy_n = sum(float(f['count_fp']) for f in fl if f.get('action') == 'buy' and f.get('side', 'yes') == 'yes')
    buy_cost = sum(float(f['count_fp']) * float(f.get('yes_price_dollars') or 0) for f in fl if f.get('action') == 'buy' and f.get('side', 'yes') == 'yes')
    buy_fee = sum(float(f.get('fee_cost') or 0) for f in fl if f.get('action') == 'buy')
    sell = [f for f in fl if f.get('action') == 'sell']
    sell_n = sum(float(f['count_fp']) for f in sell)
    sell_rev = sum(float(f['count_fp']) * float(f.get('yes_price_dollars') or 0) for f in sell)
    sell_fee = sum(float(f.get('fee_cost') or 0) for f in sell)
    rc = lg.get('rc') or {}
    rcn = lg.get('recon') or {}
    contracts = buy_n or float(rc.get('contracts') or rcn.get('contracts') or 0)
    cost = buy_cost + buy_fee if buy_n else float(rc.get('allin') or rcn.get('stake_allin') or 0)
    copies = len({f.get('order_id') for f in fl if f.get('order_id') and f.get('action') == 'buy'}) or int(rc.get('n_orders') or rcn.get('n_orders') or 1)
    sx = settlements_by_ticker().get(t)
    res = c.get('result') or ''
    kind, rev, when = None, 0.0, None
    buy_allin = cost   # BUG-047: what the buys cost incl. buy fees, before the settlement record overwrites cost
    co = cashout_settlement(sx) if sx else None
    if co:
        # BUG-047: sold before settlement. Realized result is the cash-out, not a loss and not the later market result.
        off, pnl_co = co
        res = sx.get('market_result') or res
        when = dt.datetime.fromisoformat(sx['settled_time'].replace('Z', '+00:00')).astimezone(PT)
        contracts = buy_n or float(sx['yes_count_fp']) or contracts
        cost = buy_allin
        rev = sell_rev - sell_fee if sell_n > 0 else pnl_co + cost
        kind = 'sold'
    elif sx:
        res = sx.get('market_result') or res
        rev = float(sx.get('revenue_dollars') or 0)
        cost = float(sx['yes_total_cost_dollars']) + float(sx['no_total_cost_dollars']) + float(sx.get('fee_cost') or 0)
        contracts = float(sx['yes_count_fp']) + float(sx['no_count_fp']) or contracts
        when = dt.datetime.fromisoformat(sx['settled_time'].replace('Z', '+00:00')).astimezone(PT)
        kind = 'won' if rev > 0 and res == 'yes' else 'lost'
    elif sell_n > 0 and res in ('yes', 'no'):
        kind, rev = 'sold', sell_rev - sell_fee   # BUG-047: sold early; market decided but settlement record not posted yet
    elif res in ('yes', 'no'):
        kind = 'won' if res == 'yes' else 'lost'   # market decided, Kalshi settlement record not posted yet
        rev = contracts if kind == 'won' else 0.0
    elif sell_n > 0:
        kind, rev = 'sold', sell_rev - sell_fee
    else:
        kind = 'closed'   # no open position, no settlement, no sale on record: shown as closed, never as a live chance
    pnl = round(pnl_co, 2) if co else (round(rev - cost, 2) if kind != 'closed' else 0.0)   # BUG-047: cash-out P&L from the settlement record
    tag = lg.get('tag') or t[-6:]
    detail = {'won': 'settled: won', 'lost': 'settled: lost (one leg missed)', 'sold': f'sold {sell_n:g} of {buy_n:g} contracts early', 'closed': 'no open position and no settlement or sale on record yet'}[kind]
    if kind == 'sold' and res in ('yes', 'no'):
        detail += f'; market later settled {res.upper()}'
    mult = round(contracts / cost, 2) if cost > 0 and contracts > 0 else None
    return {'name': f"{tag} · {str(lg.get('order_id') or '')[:8]}", 'platform': 'Kalshi', 'stake': round(cost, 4), 'payout': round(contracts, 2) if contracts else None,
            'payout_multiple': mult, 'n_legs': len(lg.get('legs') or []) or int(rc.get('n_legs') or rcn.get('n_legs') or 0) or (c.get('mve_selected_legs') and len(c['mve_selected_legs'])) or 0,
            'won': 0, 'lost': 0, 'open': 0, 'unknown': 0, 'partial': False,
            'hit_pct': 100.0 if kind == 'won' else 0.0 if kind == 'lost' else None, 'pregame_pct': None, 'pregame_partial': False,
            'status': kind, 'closed': True, 'closed_detail': detail, 'ev': round(rev, 4), 'revenue': round(rev, 2), 'pnl': pnl,
            'settled_pt': when.strftime('%-I:%M %p') if when else None, 'order_id': lg.get('order_id'), 'ticker': t, 'copies': copies,
            'contracts': contracts, 'from_receipt': bool(lg.get('from_receipt')), 'combo_status': c.get('status'), 'danger': [], 'unknown_legs': [],
            'sold_contracts': sell_n, 'filled_at': None}


def kalshi_rows(date, espn):
    logs = load_logs(date)
    pr = kget('/trade-api/v2/portfolio/positions?limit=200')
    if pr is None:
        raise RuntimeError('Kalshi positions endpoint failed; keeping the last good latest.json instead of writing an empty one')
    positions = [p for p in pr.get('market_positions', []) if float(p.get('position_fp', 0)) > 0]
    positions.sort(key=lambda p: p.get('last_updated_ts', ''))
    combos = {}
    for p in positions:
        c = kget('/trade-api/v2/markets/' + p['ticker'])
        combos[p['ticker']] = (c or {}).get('market')
    # collect every leg market once
    tickers = sorted({l['market_ticker'] for c in combos.values() if c for l in c.get('mve_selected_legs', [])})
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda t: (t, (kget('/trade-api/v2/markets/' + t) or {}).get('market')), tickers))
    mk = dict(res)
    # Dec 23 2026: underlying (non-PROT) markets for Protected Pick legs, used when the *PROT book is thin/wide.
    base_tk = sorted({underlying_ticker(t) for t in tickers if underlying_ticker(t)} - set(tickers))
    with ThreadPoolExecutor(6) as ex:
        mk.update(dict(ex.map(lambda t: (t, (kget('/trade-api/v2/markets/' + t) or {}).get('market')), base_tk)))
    other_day = {}   # ymd -> Espn board, for legs whose game date differs from the tracked day
    rows = []
    for p in positions:
        t = p['ticker']
        c = combos.get(t)
        lg = logs.get(t) or {}
        # Dec 17 2026: some placed rows (e.g. D17_NFLTD15) log legs with 'market_ticker' and 'name' instead of 'ticker'/'leg'.
        logleg = {}
        for l in lg.get('legs', []):
            k_ = l.get('ticker') or l.get('market_ticker')
            if not k_:
                continue
            if not l.get('leg') and l.get('name'):
                l = dict(l, leg=l.get('name'))
            logleg[k_] = l
        stake = float(p.get('total_traded_dollars') or p.get('market_exposure_dollars') or 0)
        fee = float(p.get('fees_paid_dollars') or 0)
        stake = round(stake, 4)
        fl_ = kget('/trade-api/v2/portfolio/fills?ticker=' + t + '&limit=200') or {}
        copies = len({f.get('order_id') for f in fl_.get('fills', []) if f.get('order_id') and f.get('action') == 'buy'}) or 1
        bought = sum(float(f['count_fp']) for f in fl_.get('fills', []) if f.get('action') == 'buy')
        sold_n = sum(float(f['count_fp']) for f in fl_.get('fills', []) if f.get('action') == 'sell')
        payout = float(p['position_fp'])
        # Dec 16 2026: Kalshi's positions endpoint sometimes lags its fills (D16_LIVE_40P showed 781.25 contracts / $2.42
        # at 8:13 and 8:19 PM PT although 3 top-up buys at 8:10 PM PT made it 2122.51 / $6.10). With no sells, the buy fills
        # are the contracts held and what they cost, so use them when they show more contracts than the position.
        if sold_n == 0 and bought > payout + 0.005 and fl_.get('fills'):
            fb = [f for f in fl_['fills'] if f.get('action') == 'buy']
            fcost = sum(float(f['count_fp']) * float((f.get('yes_price_dollars') if f.get('side', 'yes') == 'yes' else f.get('no_price_dollars')) or 0) for f in fb)
            ffee = sum(float(f.get('fee_cost') or 0) for f in fb)
            print('positions lag fills for', t, 'position', payout, 'bought', bought, file=sys.stderr)
            payout = bought
            stake, fee = round(fcost, 4), ffee
        stake_allin = round(stake + fee, 4)   # cost + fees = what the ticket really cost
        legs = []
        for sel in (c or {}).get('mve_selected_legs', []):
            lt, side = sel['market_ticker'], sel['side']
            m = mk.get(lt)
            ll = logleg.get(lt, {})
            leg = {'ticker': lt, 'side': side, 'name': None, 'state': 'unknown', 'p_now': None, 'p_pre': None, 'detail': ''}
            pre = ll.get('blend_p') if ll.get('blend_p') is not None else ll.get('cal_use')
            if pre is None:
                pre = ll.get('cal_p')
            leg['p_pre'] = pre
            # model_p only when the logged leg's side is the side this ticket holds (it is oriented to that side)
            leg['model_p'] = ll.get('model_p') if str(ll.get('side') or side).lower() == side else None
            leg['p_ask'] = ll.get('ask')
            series = lt.split('-')[0]
            base_series, protected = prop_series(series)
            mkt = ll.get('market') or series
            raw = ll.get('leg') or ''
            sport = ll.get('sport')
            line = ll.get('line')
            s_up = 'YES' if side == 'yes' else 'NO'
            t_player, t_thr = title_player_thr(m)
            if base_series in PROP_SERIES or (mkt in KMARKET):
                # player-prop leg: name it from the placement log when it has a name, else from Kalshi's market title
                pstat = PROP_SERIES.get(base_series, (None, None))[1]
                lab = STAT_LABEL.get(pstat, '')
                thr_n = ticker_threshold(lt) if ticker_threshold(lt) is not None else t_thr
                if raw:
                    leg['name'] = f"{raw}{'' if line is None else ' ' + str(line)} {lab} {s_up}".replace('  ', ' ')
                elif t_player:
                    leg['name'] = f"{t_player}: {thr_n:g}+ {lab}{' (YES PROTECTED)' if protected else ''} {s_up}" if thr_n is not None else f"{t_player} {s_up}"
                else:
                    leg['name'] = f"{lt} {s_up}"
            elif mkt == 'KXNCAAMBTOTAL':
                raw = raw or lt
                leg['name'] = f"{raw.split(' TOTAL')[0]} total {'over' if side == 'yes' else 'under'} {line}"
            elif mkt == 'KXNCAAMBSPREAD':
                raw = raw or lt
                mm = re.search(r'\((.+?) wins by over ([\d.]+) points\)', raw)
                leg['name'] = (f"{mm.group(1)} {'wins by over' if side == 'yes' else 'does NOT win by over'} {mm.group(2)}" if mm else raw) + ' · ' + raw.split(' SPREAD')[0]
            elif mkt == 'KXNCAAMBML':
                raw = raw or lt
                mm = re.search(r'\((.+?)\)\s*$', raw)
                leg['name'] = f"{mm.group(1) if mm else raw} moneyline {s_up} · {raw.split(' ML')[0]}"
            else:
                # no placement log for this ticket: use Kalshi's own market title so the leg is readable
                raw = raw or lt
                ttl = (m or {}).get('title') or (m or {}).get('yes_sub_title')
                leg['name'] = f'{ttl} {s_up}' if ttl and raw == lt else f'{raw} {s_up}'
            # --- result / price
            res_ = (m or {}).get('result') or ''
            decided_by_stat = None
            detail = ''
            # live stat detail from ESPN (Dec 23 2026: threshold, player and game now come from the leg ticker and
            # Kalshi's market title when the placement log / receipt has no line, no leg name or no log row at all.
            # Before, float(str(None)) raised ValueError and the leg was never checked against the box score.)
            try:
                if base_series in PROP_SERIES and len(lt.split('-')) >= 4:
                    sp, stat = PROP_SERIES[base_series]
                    thr = None
                    if line is not None:
                        try:
                            thr = float(str(line).replace('+', ''))
                        except Exception:
                            thr = None
                    if thr is None:
                        thr = ticker_threshold(lt)
                    if thr is None:
                        thr = t_thr
                    player = t_player or ll.get('player') or (raw.split(':')[0].strip() if ':' in raw else None)
                    ymd, code = ticker_game(lt)
                    e = None
                    if code:
                        src = espn
                        if ymd and ymd != espn.ymd:
                            if ymd not in other_day:
                                other_day[ymd] = Espn(ymd)
                            src = other_day[ymd]
                        e = src.find(sp, code=code)
                        if e is None and src is not espn:
                            e = espn.find(sp, code=code)
                    else:
                        src = espn
                    if thr is None or not player:
                        detail = 'live stat unavailable (threshold or player unknown)'
                    else:
                        st, detail = prop_state2(src, sp, stat, player, thr, side == 'yes', e, protected=protected)
                        decided_by_stat = st if st in ('won', 'lost') else None
                elif mkt == 'KXNCAAMBTOTAL':
                    e = espn.find('cbb', eid=ll.get('game'))
                    L = float(line)
                    if e:
                        tot = e['home_score'] + e['away_score']
                        if e['state'] == 'pre':
                            detail = 'not started'
                        else:
                            detail = f"total {tot} vs {L:g} · {game_tag(e)}"
                            if tot > L:
                                decided_by_stat = 'won' if side == 'yes' else 'lost'
                            elif e['state'] == 'post':
                                decided_by_stat = 'lost' if side == 'yes' else 'won'
                elif mkt == 'KXNCAAMBSPREAD':
                    e = espn.find('cbb', eid=ll.get('game'))
                    mm = re.search(r'\((.+?) wins by over ([\d.]+) points\)', raw)
                    if e and mm:
                        nm = norm(mm.group(1))
                        isaway = norm(e['away_name']).startswith(nm) or nm.startswith(norm(e['away_name']))
                        mar = (e['away_score'] - e['home_score']) if isaway else (e['home_score'] - e['away_score'])
                        L = float(mm.group(2))
                        detail = 'not started' if e['state'] == 'pre' else f"{mm.group(1)} margin {mar:+d} vs {L:g} · {game_tag(e)}"
                        if e['state'] == 'post':
                            wins = mar > L
                            decided_by_stat = 'won' if wins == (side == 'yes') else 'lost'
                elif mkt == 'KXNCAAMBML':
                    e = espn.find('cbb', eid=ll.get('game'))
                    mm = re.search(r'\((.+?)\)\s*$', raw)
                    if e and mm:
                        detail = 'not started' if e['state'] == 'pre' else f"{e['away']} {e['away_score']}-{e['home_score']} {e['home']} · {game_tag(e)}"
            except Exception as ex_:
                detail = f'live stat error: {type(ex_).__name__}'
            leg['detail'] = detail
            if res_ in ('yes', 'no'):
                leg['state'] = 'won' if res_ == side else 'lost'
                leg['p_now'] = 1.0 if leg['state'] == 'won' else 0.0
                leg['how'] = 'settled'
            elif decided_by_stat:
                leg['state'] = decided_by_stat
                leg['p_now'] = 1.0 if decided_by_stat == 'won' else 0.0
                leg['how'] = 'decided live by stat (Kalshi not yet settled)'
            else:
                pn, how = price_prob(m or {}, side)
                if protected and side == 'yes':
                    # Dec 23 2026: thin *PROT books (e.g. bid 0.22 / ask 0.99 -> mid 60%) dragged 90%+ locks down to ~60%.
                    # A Protected Pick YES pays at least what the plain market pays (it settles YES when the stat is reached,
                    # and otherwise can settle at the pregame fair price), so when the PROT book is wide / one-sided, price the
                    # leg from the underlying non-PROT market:
                    #   plain book two-sided and no wider than the PROT book -> plain mid, capped at the plain ask;
                    #   plain book also wide -> the plain bid (a conservative floor), if that is above the PROT mid;
                    #   no usable plain book -> keep the PROT price. Never above the plain market's ask.
                    sp_p = book_spread(m)
                    yb_p, ya_p = _f(m, 'yes_bid_dollars'), _f(m, 'yes_ask_dollars')
                    prot_wide = sp_p is None or sp_p > PROT_WIDE or (yb_p is not None and yb_p <= 0) or (ya_p is not None and ya_p >= 1)
                    if prot_wide:
                        bm = mk.get(underlying_ticker(lt)) or {}
                        if (bm.get('result') or '') not in ('yes', 'no'):
                            sp_b = book_spread(bm)
                            bp, bhow = price_prob(bm, 'yes')
                            b_bid, b_ask = _f(bm, 'yes_bid_dollars'), _f(bm, 'yes_ask_dollars')
                            newp, newhow = None, None
                            if bp is not None and sp_b is not None and (sp_p is None or sp_b <= sp_p):
                                newp, newhow = (min(bp, b_ask) if b_ask is not None else bp), f'underlying market {bhow} (Protected Pick book thin)'
                            elif b_bid is not None and b_bid > 0 and (pn is None or b_bid > pn):
                                newp, newhow = b_bid, 'underlying market bid (Protected Pick book thin, plain book wide)'
                            if newp is not None:
                                pn, how = newp, newhow
                                leg['detail'] = ((detail + ' · ') if detail else '') + 'priced from the plain market: Protected Pick book thin'
                leg['p_now'] = pn
                leg['how'] = how
                leg['state'] = 'open' if pn is not None else 'unknown'
            legs.append(leg)
        tag = lg.get('tag') or t[-6:]
        _kr = build_row(f"{tag} · {str(lg.get('order_id') or '')[:8]}", 'Kalshi', stake_allin, payout, legs,
                              extra={'order_id': lg.get('order_id'), 'ticker': t, 'fee': fee, 'copies': copies, 'contracts': payout,
                                     'payout_multiple': round(payout / stake_allin, 2) if stake_allin > 0 and payout > 0 else None,
                                     'bought_contracts': bought, 'sold_contracts': sold_n,
                                     'note': (f'{sold_n:g} of {bought:g} contracts were sold early; payout and cost shown are for what is still held (cost may include the sold part)' if sold_n > 0 else None), 'from_receipt': bool(lg.get('from_receipt')), 'combo_status': (c or {}).get('status'),
                                     'target_x': lg.get('target_multiple'), 'filled_at': (p.get('last_updated_ts'))},
                              combo_result=(c or {}).get('result'))
        _kr['open_legs'] = open_legs_export(legs)
        _kr['_legs'] = legs
        rows.append(_kr)
    # tickets placed today that no longer hold a position (settled, sold, closed): listed from receipts/ledger, never as a live chance
    held = {p['ticker'] for p in positions}
    for t, lg in sorted(logs.items(), key=lambda kv: str(kv[1].get('tag'))):
        if t in held or not t.startswith('KXMVE') or not lg.get('is_today'):
            continue
        try:
            _cr = closed_row(t, lg, date)
            _cr['open_legs'] = []   # closed tickets hold no position; nothing left to cash out
            rows.append(_cr)
        except Exception as ex_:   # never let one odd ticket stop the refresh
            print('closed_row failed', t, type(ex_).__name__, ex_, file=sys.stderr)
    return rows



# ----------------------------------------------------------------- Kalshi settled today
SETTLED_CACHE = os.path.join(HERE, 'settled_cache.json')


def kalshi_settled(date):
    """Combo tickets that settled on `date` (PT), from Kalshi GET /portfolio/settlements (the account's own record).
    Cost and fees are what was paid; revenue is what settled back. Missed legs are looked up once and cached
    (settled results never change). Returns (tickets, totals)."""
    cache = {}
    if os.path.exists(SETTLED_CACHE):
        try:
            cache = json.load(open(SETTLED_CACHE))
        except Exception:
            cache = {}
    logs = load_logs(date)
    want, cursor = [], None
    for _ in range(10):
        path = '/trade-api/v2/portfolio/settlements?limit=200' + (f'&cursor={cursor}' if cursor else '')
        r = kget(path) or {}
        batch = r.get('settlements', [])
        for x in batch:
            t = dt.datetime.fromisoformat(x['settled_time'].replace('Z', '+00:00')).astimezone(PT)
            if t.strftime('%Y-%m-%d') == date and x['ticker'].startswith('KXMVE'):
                want.append((x, t))
        oldest = dt.datetime.fromisoformat(batch[-1]['settled_time'].replace('Z', '+00:00')).astimezone(PT) if batch else None
        cursor = r.get('cursor')
        if not batch or not cursor or oldest.strftime('%Y-%m-%d') < date:
            break
    need = [x['ticker'] for x, _ in want if x['ticker'] not in cache]
    for tk in need:
        c = (kget('/trade-api/v2/markets/' + tk) or {}).get('market') or {}
        sel = c.get('mve_selected_legs', [])
        with ThreadPoolExecutor(6) as ex:
            mk = dict(ex.map(lambda l: (l['market_ticker'], (kget('/trade-api/v2/markets/' + l['market_ticker']) or {}).get('market') or {}), sel))
        missed, undecided = [], 0
        for l in sel:
            m = mk.get(l['market_ticker'], {})
            res = m.get('result') or ''
            if res not in ('yes', 'no'):
                undecided += 1
            elif res != l['side']:
                nm = (m.get('title') or m.get('yes_sub_title') or l['market_ticker'])
                missed.append(nm + ('' if l['side'] == 'yes' else ' (NO side)'))
        if undecided == 0 or c.get('result') in ('yes', 'no'):
            cache[tk] = {'legs': len(sel), 'missed': missed, 'undecided': undecided}
    if need:
        with open(os.path.join(OUT, 'settled_cache.json'), 'w') as fh:   # new file only; never a database
            json.dump(cache, fh)
    tickets = []
    for x, t in sorted(want, key=lambda z: z[1]):
        tk = x['ticker']
        cost = float(x['yes_total_cost_dollars']) + float(x['no_total_cost_dollars'])
        fee = float(x.get('fee_cost') or 0)
        rev = float(x.get('revenue_dollars') or 0)
        contracts = float(x['yes_count_fp']) + float(x['no_count_fp'])
        lg = logs.get(tk) or {}
        info = cache.get(tk, {})
        co = cashout_settlement(x)   # BUG-047: sold before settlement -> the sale is booked as NO contracts, revenue 0
        if co:
            off, pnl_co = co
            fl_ = (kget('/trade-api/v2/portfolio/fills?ticker=' + tk + '&limit=200') or {}).get('fills', [])
            buys = [f for f in fl_ if f.get('action') == 'buy']
            sells = [f for f in fl_ if f.get('action') == 'sell']
            if buys:
                stake_allin = sum(float(f['count_fp']) * float(f.get('yes_price_dollars') or 0) + float(f.get('fee_cost') or 0) for f in buys)
            else:   # fills unavailable: ledger stake if logged, else the YES cost (fees unknown)
                rc_ = lg.get('recon') or {}
                stake_allin = float(rc_.get('stake_allin') or 0) or float(x['yes_total_cost_dollars'])
            proceeds = (sum(float(f['count_fp']) * float(f.get('yes_price_dollars') or 0) - float(f.get('fee_cost') or 0) for f in sells)
                        if sells else stake_allin + pnl_co)
            tickets.append({'name': lg.get('tag') or tk[-6:], 'ticker': tk, 'settled_pt': t.strftime('%-I:%M %p'),
                            'cost': round(stake_allin, 4), 'fee': 0.0, 'revenue': round(proceeds, 2),
                            'pnl': round(pnl_co, 2), 'won': pnl_co > 0, 'payout_if_won': round(float(x['yes_count_fp']), 2),
                            'sold_early': True, 'market_result': x.get('market_result'),
                            'legs': info.get('legs', lg.get('n_legs') or 0), 'missed': info.get('missed', []),
                            'missed_n': len(info.get('missed', []))})
            continue
        tickets.append({'name': lg.get('tag') or tk[-6:], 'ticker': tk, 'settled_pt': t.strftime('%-I:%M %p'),
                        'cost': round(cost, 4), 'fee': round(fee, 4), 'revenue': round(rev, 2), 'pnl': round(rev - cost - fee, 2),
                        'won': rev > cost + fee, 'payout_if_won': round(contracts, 2),
                        'legs': info.get('legs', lg.get('n_legs') or 0), 'missed': info.get('missed', []),
                        'missed_n': len(info.get('missed', []))})
    tot = {'n': len(tickets), 'lost': sum(1 for z in tickets if not z['won']), 'won': sum(1 for z in tickets if z['won']),
           'cost': round(sum(z['cost'] + z['fee'] for z in tickets), 2), 'revenue': round(sum(z['revenue'] for z in tickets), 2),
           'pnl': round(sum(z['pnl'] for z in tickets), 2)}
    return tickets, tot

# ----------------------------------------------------------------- Dabble
HEDGE_URL = 'https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks'


def poisson_binomial(ps):
    """P(k misses) for independent legs with win probabilities ps."""
    dist = [1.0]
    for p in ps:
        q = 1.0 - p
        nd = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            nd[k] += v * p        # leg wins: no new miss
            nd[k + 1] += v * q    # leg misses
        dist = nd
    return dist


def hedge_table(n):
    t = json.load(open(os.path.join(ROOT, 'data', 'dabble_payouts.json')))
    return {int(k): v for k, v in t['hedge'][str(n)].items()}


def dabble_rows(date, espn):
    reg = json.load(open(os.path.join(HERE, 'dabble_entries.json')))
    # Each entry carries its own `date` (older entries without one use the top-level "date"), so entries from
    # several days can live in one file; only the tracked day's entries are shown.
    entries = [en for en in reg['entries'] if (en.get('date') or reg.get('date')) == date]
    if not entries:
        return []
    sd = os.path.join(ROOT, 'research', 'dabble_tracking', 'slips')
    cache = {}
    rows = []
    groups = {}
    for en in entries:
        groups.setdefault(en['group'], []).append(en['id'])
    for en in entries:
        legs, verified = [], None
        if en.get('slip'):
            if en['slip'] not in cache:
                cache[en['slip']] = json.load(open(os.path.join(sd, en['slip'] + '.json')))['legs']
            src = cache[en['slip']]
            for l in src:
                sport = l['league']
                side_yes = l['side'] == 'more'
                thr = l['line'] + 0.5 if float(l['line']) % 1 == 0.5 else l['line']
                e = espn.find(sport, short=l.get('short'), eid=l.get('event_id'))
                short = l.get('short') or (f"{e['away']} @ {e['home']}" if e else l['game'])
                st, detail = prop_state(espn, sport, l['stat'], l['player'], thr, side_yes, e)
                p = l.get('blend_p') if l.get('blend_p') is not None else l.get('p_est')
                leg = {'ticker': None, 'side': l['side'], 'p_pre': p, 'p_now': p,
                       'name': f"{l['player']} ({l['team']}) {l['stat_label']} {l['side'].title()} {l['line']:g} · {short}",
                       'detail': detail, 'how': l.get('basis', 'blend') + ' (logged)'}
                if st in ('won', 'lost'):
                    leg['state'] = st
                    leg['p_now'] = 1.0 if st == 'won' else 0.0
                    leg['how'] = 'graded from live box score'
                elif st == 'open' and p is not None:
                    leg['state'] = 'open'
                else:
                    leg['state'] = 'unknown'   # priced at its logged p (if any) in the distribution
                legs.append(leg)
            names = ' '.join(norm(l['player']) for l in src)
            hit = sum(1 for v in en.get('visible', []) if norm(v.split(' ')[0]) in names)
            verified = f"{hit}/{len(en.get('visible', []))} seen legs match"
        n = en['picks']
        stake, payout, mult = en.get('stake'), en.get('payout'), en.get('mult')
        grp = groups[en['group']]
        extra = {'entry_id': en['id'], 'entered': en['entered'], 'mode': en['mode'], 'group': en['group'], 'group_n': len(grp),
                 'payout_multiple': mult, 'note': en.get('note'), 'verified': verified, 'legs_known': len(legs)}
        if not legs:
            if en.get('visible'):
                extra['note'] = (en.get('note') or '') + ' Seen legs: ' + '; '.join(en['visible']) + '.'
            row = {'name': en['name'], 'platform': 'Dabble', 'stake': stake, 'payout': payout, 'n_legs': n, 'won': 0, 'lost': 0,
                   'open': 0, 'unknown': n, 'partial': True, 'hit_pct': None, 'pregame_pct': None, 'pregame_partial': True,
                   'status': 'live', 'danger': [], 'unknown_legs': [], 'full_pct': None, 'partial_pct': None, 'any_pct': None,
                   'ev': None, 'tiers': [], 'misses': 0, 'max_miss': (6 if en['mode'] == 'hedge' else 0), 'legs_unknown': True}
            row.update(extra)
            rows.append(row)
            continue
        row = build_row(en['name'], 'Dabble', stake, payout, legs, extra=extra)
        ps = []
        for l in legs:
            ps.append(l['p_now'] if l['p_now'] is not None else 0.0)
        dist = poisson_binomial(ps)
        tbl = hedge_table(n)
        max_miss = max(tbl)
        scale = (mult or 10000) / float(tbl[0])
        tiers, ev = [], 0.0
        for k in range(0, max_miss + 1):
            pk = dist[k] if k < len(dist) else 0.0
            x = tbl[k] * scale if k in tbl else 0.0
            usd = stake * x if stake is not None else None
            tiers.append({'k': k, 'x': round(x, 3), 'usd': None if usd is None else round(usd, 2), 'p': pct(pk)})
            ev += pk * (usd or 0.0)
        full = dist[0]
        anyp = sum(dist[:max_miss + 1])
        misses = row['lost']
        undecided = row['open'] + row['unknown']
        if misses > max_miss:
            status = 'lost'
        elif undecided == 0:
            status = 'won'
        else:
            status = 'live'
        # current payout level: tier for the misses so far (what is paid if no more legs miss)
        cur_x = tbl.get(misses, 0.0) * scale
        lock_usd = stake * cur_x if stake is not None else None
        # chance to get at least the stake back (tiers whose payout >= stake)
        back = 0.0
        for t in tiers:
            if t['usd'] is not None and stake is not None and t['usd'] >= stake - 1e-9:
                back += (t['p'] or 0.0)
        standard = abs((mult or 10000) - float(tbl[0])) < 1e-9
        model = ('standard %d-pick Hedge table' % n) if standard else ('estimate: standard %d-pick Hedge table x %s/%d (adjusted/shield picks; Dabble betslip is the real number)' % (n, mult, int(tbl[0])))
        # settled = payout can no longer change: all legs decided, or already past the paying tiers
        settled = (undecided == 0 and row['unknown'] == 0) or misses > max_miss
        row.update({'locked_x': round(cur_x, 3), 'locked_usd': None if lock_usd is None else round(lock_usd, 2),
                    'stakeback_pct': round(back, 4) if stake is not None else None,
                    'tier_model': model, 'tier_estimate': not standard, 'settled': settled})
        if settled:
            status = 'settled'
        row.update({'status': status, 'hit_pct': pct(full), 'full_pct': pct(full), 'any_pct': pct(anyp),
                    'partial_pct': pct(max(anyp - full, 0.0)), 'ev': round(ev, 2), 'tiers': tiers, 'misses': misses,
                    'max_miss': max_miss, 'scale_note': f'tier payouts = Hedge table x {mult}/{int(tbl[0])} (estimate; Dabble betslip is the real number)',
                    'legs_unknown': False})
        rows.append(row)
    return rows


LEDGER = os.path.join(ROOT, 'research', 'dabble_tracking', 'results_ledger.csv')
LEDGER_COLS = ['entry_id', 'date', 'stake', 'mult', 'picks', 'misses', 'tier_x', 'payout', 'profit', 'hedge_tier_model', 'mode', 'settled_at_pt', 'source']


def read_ledger():
    import csv
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER, newline='') as fh:
        return list(csv.DictReader(fh))


def record_settlements(rows, date):
    """Append one row per settled Dabble entry (never rewrites or duplicates). Returns the full ledger."""
    import csv
    led = read_ledger()
    have = {r['entry_id'] for r in led}
    new = []
    for r in rows:
        if r['platform'] != 'Dabble' or not r.get('settled') or r.get('legs_unknown'):
            continue
        if r.get('entry_id') in have or r.get('stake') is None:
            continue
        m = r.get('misses', 0)
        tier = next((t for t in r.get('tiers', []) if t['k'] == m), None)
        x = tier['x'] if tier else 0.0
        pay = round(r['stake'] * x, 2)
        new.append({'entry_id': r['entry_id'], 'date': date, 'stake': r['stake'], 'mult': r.get('payout_multiple'),
                    'picks': r['n_legs'], 'misses': m, 'tier_x': x, 'payout': pay, 'profit': round(pay - r['stake'], 2),
                    'hedge_tier_model': r.get('tier_model', ''), 'mode': r.get('mode', ''),
                    'settled_at_pt': now_pt().strftime('%Y-%m-%d %H:%M PT'),
                    'source': 'live_tracker/compute.py (ESPN box scores; legs from research/dabble_tracking/slips)'})
        have.add(r['entry_id'])
    if new:
        exists = os.path.exists(LEDGER)
        with open(LEDGER, 'a', newline='') as fh:   # append-only
            w = csv.DictWriter(fh, fieldnames=LEDGER_COLS)
            if not exists:
                w.writeheader()
            w.writerows(new)
        led += new
    return led


# ----------------------------------------------------------------- shared
def build_row(name, platform, stake, payout, legs, extra=None, combo_result=None):
    won = sum(1 for l in legs if l['state'] == 'won')
    lost = sum(1 for l in legs if l['state'] == 'lost')
    openl = [l for l in legs if l['state'] == 'open']
    unk = [l for l in legs if l['state'] == 'unknown']
    partial = len(unk) > 0
    prod = 1.0
    for l in openl:
        prod *= l['p_now']
    if lost or combo_result == 'no':
        hit = 0.0
    elif combo_result == 'yes' or (legs and won == len(legs)):
        hit = 1.0
    else:
        hit = prod
    pre = 1.0
    pre_unknown = 0
    for l in legs:
        if l.get('p_pre') is None:
            pre_unknown += 1
        else:
            pre *= l['p_pre']
    status = 'lost' if hit == 0.0 else 'won' if hit == 1.0 else 'live'
    row = {'name': name, 'platform': platform, 'stake': stake, 'payout': payout, 'n_legs': len(legs),
           'won': won, 'lost': lost, 'open': len(openl), 'unknown': len(unk), 'partial': partial,
           'hit_pct': pct(hit), 'pregame_pct': None if pre_unknown else pct(pre), 'pregame_partial': pre_unknown > 0, 'status': status}
    if payout is not None and hit is not None:
        row['ev'] = round(payout * hit, 4)
    if extra:
        row.update(extra)
    danger = []
    for l in legs:
        if l['state'] == 'lost' or (l['state'] == 'open' and l['p_now'] is not None and l['p_now'] < DANGER_P):
            danger.append({'leg': l['name'], 'state': l['state'], 'p_now': pct(l['p_now']), 'p_pre': pct(l.get('p_pre')), 'detail': l.get('detail', '')})
    danger.sort(key=lambda x: (0 if x['state'] == 'lost' else 1, x['p_now'] if x['p_now'] is not None else 0))
    row['danger'] = danger
    row['unknown_legs'] = [l['name'] for l in unk]
    return row


# ----------------------------------------------------------------- model win probability (Dec 28 2026)
# Real per-leg model_p only, oriented to the ticket's side. Sources, in order:
#   1. the ticket's own placement-log / receipt legs (data/real_kalshi_combos.jsonl, data/real_bets/*.json)
#   2. any other receipt in data/real_bets/ for the same (ticker, side)
#   3. research/model_continuous/quote_time_log/log/*.parquet rows for the same (ticker, side), model_status ok, pregame
# Nothing is invented: a leg with no model_p anywhere stays unmodeled and is live-priced instead (labeled).
_MODEL_IDX = None


def _mp_ok(v):
    try:
        v = float(v)
    except Exception:
        return None
    return v if 0.0 < v <= 1.0 else None


def _receipt_model_index():
    global _MODEL_IDX
    if _MODEL_IDX is not None:
        return _MODEL_IDX
    idx = {}
    rdir = os.path.join(ROOT, 'data', 'real_bets')
    try:
        names = sorted(os.listdir(rdir))
    except Exception:
        names = []
    for fn in names:
        if not fn.endswith('.json'):
            continue
        try:
            d = json.load(open(os.path.join(rdir, fn)))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        for l in d.get('legs') or []:
            if not isinstance(l, dict):
                continue
            t = l.get('ticker') or l.get('market_ticker')
            side = str(l.get('side') or '').lower()
            mp = _mp_ok(l.get('model_p'))
            if t and side in ('yes', 'no') and mp is not None:
                idx.setdefault((t, side), mp)
    _MODEL_IDX = idx
    return idx


def _quote_log_model(need, date):
    """Latest pregame quote-time-log model_p for each (ticker, side) in `need`. Read-only."""
    out = {}
    if not need:
        return out
    try:
        import glob
        import pandas as pd
    except Exception:
        return out
    logdir = os.path.join(ROOT, 'research', 'model_continuous', 'quote_time_log', 'log')
    files = sorted(glob.glob(os.path.join(logdir, 'snap_*.parquet')))
    try:   # snapshots from 3 days before the tracked date onward cover any open ticket
        lo = (dt.date.fromisoformat(date) - dt.timedelta(days=3)).strftime('%Y%m%d')
        files = [f for f in files if os.path.basename(f)[5:13] >= lo]
    except Exception:
        files = files[-200:]
    tick = sorted({t for t, _ in need})
    best = {}
    for f in files:
        try:
            df = pd.read_parquet(f, columns=['ticker', 'side', 'model_p', 'model_status', 'pregame', 'snapshot_ts_utc'],
                                 filters=[('ticker', 'in', tick)])
        except Exception:
            continue
        for row in df.itertuples(index=False):
            k = (row.ticker, str(row.side).lower())
            if k not in need or str(row.model_status) != 'ok' or not bool(row.pregame):
                continue
            mp = _mp_ok(row.model_p)
            if mp is None:
                continue
            ts = str(row.snapshot_ts_utc)
            if k not in best or ts >= best[k][0]:
                best[k] = (ts, mp)
    return {k: v[1] for k, v in best.items()}


def attach_model_p(rows, date):
    """Set side-oriented model_p on every open Kalshi row's legs, from the safe sources above."""
    import collections
    idx = None
    need = set()
    for r in rows:
        if r.get('platform') != 'Kalshi' or r.get('closed'):
            continue
        for l in r.get('_legs') or []:
            own = _mp_ok(l.get('model_p'))
            l['model_p'] = None
            if own is not None:
                l['model_p'] = own
                l['model_src'] = 'placement log'
                continue
            if idx is None:
                idx = _receipt_model_index()
            mp = idx.get((l.get('ticker'), l.get('side')))
            if mp is not None:
                l['model_p'] = mp
                l['model_src'] = 'receipt'
            else:
                need.add((l.get('ticker'), l.get('side')))
    q = _quote_log_model(need, date) if need else {}
    for r in rows:
        if r.get('platform') != 'Kalshi' or r.get('closed'):
            continue
        for l in r.get('_legs') or []:
            if l.get('model_p') is None:
                mp = q.get((l.get('ticker'), l.get('side')))
                if mp is not None:
                    l['model_p'] = mp
                    l['model_src'] = 'quote_time_log'
        model_win(r)
        r['model_sources'] = dict(collections.Counter(l.get('model_src') for l in (r.get('_legs') or [])
                                                     if l.get('model_p') is not None and l.get('state') in ('open', 'unknown')))


def model_win(r):
    """Model's chance the ticket wins: product over remaining legs (won legs = 1, any lost leg => 0).
    A remaining leg without a model_p uses its live price and is counted as a live-priced fallback."""
    legs = r.get('_legs') or []
    rem = [l for l in legs if l.get('state') in ('open', 'unknown')]
    lost = any(l.get('state') == 'lost' for l in legs) or r.get('status') == 'lost'
    modeled = sum(1 for l in rem if l.get('model_p') is not None)
    prod, fallback_unpriced = 1.0, 0
    live_adjusted = 0
    for l in rem:
        if l.get('model_p') is not None:
            mp_leg = l['model_p']
            # GB-198: a leg whose game is in progress must not keep its placement-time model_p.
            # If the placer stored a live model probability, use it only when it is current; otherwise,
            # when the live price disagrees with the stored model by >30pp, the stored placement-time
            # model is stale for the current game state: use the live price.
            pn = l.get('p_now')
            if pn is not None and l.get('state') == 'open' and abs(pn - mp_leg) > 0.30:
                mp_leg = pn
                live_adjusted += 1
            prod *= mp_leg
        elif l.get('p_now') is not None:
            prod *= l['p_now']
        else:
            fallback_unpriced += 1
    if lost:
        val, kind = 0.0, 'lost'
    elif legs and not rem:
        val, kind = 1.0, 'won'
    elif modeled == 0:
        val, kind = None, 'na'
    elif modeled == len(rem):
        val, kind = prod, 'pure'
    else:
        val, kind = prod, 'partial'
    r['model_pct'] = pct(val)
    r['model_modeled'] = modeled
    r['model_remaining'] = len(rem)
    r['model_kind'] = kind
    r['model_fallback_unpriced'] = fallback_unpriced
    r['model_live_adjusted_legs'] = live_adjusted

def open_legs_export(legs):
    """Dec 26 2026 (CoS-093C): open-leg metadata for the CoS-093B cash-out trigger.

    Only legs still open (live or not started; state 'open'). Keys are the ones CoS-093B's
    estimate_p_rem_eff reads: ticker / series / title (volatility tokens) and game (same-game
    correlation). live_p is the leg's current chance (fraction); CoS-093B uses the ticket hit_pct
    through p_rem_override, so live_p is informational. Written on latest.json rows only, never
    into page_slot (Canvas 65,536-byte limit).
    """
    out = []
    for l in legs or []:
        if l.get('state') != 'open':
            continue
        lt = l.get('ticker') or ''
        parts = lt.split('-')
        pn = l.get('p_now')
        out.append({'ticker': lt, 'series': parts[0] if lt else None,
                    'game': parts[1] if len(parts) >= 3 else None,
                    'side': l.get('side'), 'state': 'open',
                    'live_p': None if pn is None else round(float(pn), 6),
                    'title': l.get('name')})
    return out


def cleanup_stale_tmp(directory, max_age_s=600):
    """Remove orphaned latest.json.<pid>.tmp files older than max_age_s (left by killed runs)."""
    removed = 0
    try:
        now = time.time()
        for fn in os.listdir(directory):
            if fn.startswith('latest.json.') and fn.endswith('.tmp'):
                fp = os.path.join(directory, fn)
                try:
                    if os.path.isfile(fp) and now - os.path.getmtime(fp) > max_age_s:
                        os.remove(fp)
                        removed += 1
                except OSError:
                    pass
    except Exception:
        pass
    return removed


def slot_payload(rows, generated, date, settled_k=None):
    """Compact value for the Page's `tracker` routine slot."""
    def f1(x):
        return None if x is None else round(x, 1)
    out_rows = []
    seen_groups = set()
    closed_rows = [r for r in rows if r.get('closed')]     # Kalshi tickets with no open position: settled, sold or closed
    rows_all, rows = rows, [r for r in rows if not r.get('closed')]
    for r in rows:
        tickets_danger = r['danger']
        dab = r['platform'] == 'Dabble'
        cap_d = 5 if dab else 14
        o = {
            'name': r['name'], 'platform': r['platform'],
            'stake': r['stake'] if r['stake'] is not None else -1,
            'payout': r['payout'] if r['payout'] is not None else -1,
            'payout_x': r.get('payout_multiple') if r.get('payout_multiple') is not None else -1,
            'legs': r['n_legs'], 'won': r['won'], 'lost': r['lost'], 'open': r['open'], 'unknown': r['unknown'],
            'hit': r['hit_pct'] if r['hit_pct'] is not None else -1, 'pre': r['pregame_pct'] if r['pregame_pct'] is not None else -1,
            'status': r['status'], 'partial': bool(r['partial']),
            **({} if dab else {
                'model': r['model_pct'] if r.get('model_pct') is not None else -1,
                'model_kind': r.get('model_kind') or 'na',
                'model_n': r.get('model_modeled', 0), 'model_m': r.get('model_remaining', 0),
                'model_unpriced': r.get('model_fallback_unpriced', 0),
            }),
            'danger': [{'leg': d['leg'][:110], 'state': d['state'], 'p': d['p_now'] if d['p_now'] is not None else -1,
                        'detail': (d['detail'] or '')[:130]} for d in tickets_danger[:cap_d]],
            'danger_total': len(tickets_danger),
            'copies': r.get('copies', 1) or 1,
            'note': (r.get('note') or '') + (' · partial: ' + str(r['unknown']) + ' leg(s) unpriced, left out of product' if r['partial'] and not dab else ''),
        }
        if dab:
            n1 = lambda v: -1 if v is None else v
            o.update({
                'entry_id': r.get('entry_id'), 'entered': r.get('entered'), 'mode': r.get('mode'),
                'group': r.get('group'), 'group_n': r.get('group_n', 1),
                'full': n1(r.get('full_pct')), 'part': n1(r.get('partial_pct')), 'any': n1(r.get('any_pct')),
                'ev': n1(r.get('ev')), 'misses': r.get('misses', 0), 'max_miss': r.get('max_miss', 0),
                'tiers': [{'k': t['k'], 'x': t['x'], 'usd': n1(t['usd']), 'p': t['p']} for t in r.get('tiers', [])],
                'locked': n1(r.get('locked_usd')), 'locked_x': n1(r.get('locked_x')), 'back': n1(r.get('stakeback_pct')),
                'settled': bool(r.get('settled')), 'tier_est': bool(r.get('tier_estimate')),
                'legs_unknown': bool(r.get('legs_unknown')), 'legs_known': r.get('legs_known', 0),
                'verified': r.get('verified') or '', 'hedge_url': HEDGE_URL,
            })
            o['note'] = (r.get('note') or '')
        if dab and r.get('group') in seen_groups:   # duplicate entry on the same legs: the card reads legs/danger/tiers from the first one
            o['danger'], o['tiers'] = [], []
        if dab:
            seen_groups.add(r.get('group'))
        out_rows.append(o)
    k = [r for r in rows if r['platform'] == 'Kalshi']
    d = [r for r in rows if r['platform'] == 'Dabble']
    # settlement ledger (append-only): realized Dabble payouts incl. partial tiers
    led = record_settlements(rows, date)

    def fl(v):
        try:
            return float(v)
        except Exception:
            return 0.0
    pnl_total = round(sum(fl(x.get('profit')) for x in led), 2)
    pnl_today = round(sum(fl(x.get('profit')) for x in led if x.get('date') == date), 2)
    by_id = {x['entry_id']: x for x in led}
    for o in out_rows:
        if o['platform'] == 'Dabble' and o.get('entry_id') in by_id:
            x = by_id[o['entry_id']]
            o['settled'] = True
            o['status'] = 'settled'
            o['realized'] = fl(x.get('payout'))
            o['realized_profit'] = fl(x.get('profit'))
            o['realized_misses'] = int(fl(x.get('misses')))
    # ---- bucket + max still reachable, one rule for every slip
    #   alive   = can still return its stake (Kalshi: no lost leg; Dabble: stake-back chance above 0.05%)
    #   busted  = still open but can no longer reach its stake back (or a lost Kalshi leg)
    #   lost / won = settled (Dabble settled below its stake counts as lost)
    #   unknown = Dabble legs not on record, so no chance can be computed (never counted alive)
    for o in out_rows:
        if o['platform'] == 'Kalshi':
            o['bucket'] = 'won' if o['status'] == 'won' else 'busted' if o['status'] == 'lost' else 'alive'
            o['max_reach'] = o['payout'] if o['bucket'] != 'busted' else 0.0
            o['back'] = o['hit']
        else:
            if o.get('legs_unknown'):
                o['bucket'], o['max_reach'] = 'unknown', -1
            elif o.get('settled'):
                paid = o.get('realized', 0.0)
                st_ = o['stake'] if o['stake'] > 0 else 0
                o['bucket'] = 'won' if paid > st_ + 0.004 else 'even' if paid > 0 and abs(paid - st_) <= 0.004 else 'lost'
                o['max_reach'] = paid
                o['danger'], o['tiers'] = [], []   # settled: the card is a table row, keep the slot small
            else:
                back = o.get('back', -1)
                o['bucket'] = 'busted' if 0 <= back < 0.05 else 'alive'
                o['max_reach'] = o.get('locked', -1)
    dopen = [o for o in out_rows if o['platform'] == 'Dabble' and o['bucket'] in ('alive', 'busted')]
    dunk = [o for o in out_rows if o['platform'] == 'Dabble' and o['bucket'] == 'unknown']
    open_all = [o for o in out_rows if o['bucket'] in ('alive', 'busted')]
    alive = [o for o in out_rows if o['bucket'] == 'alive']
    ksettled, ktot = (settled_k if settled_k is not None else ([], {'n': 0, 'lost': 0, 'won': 0, 'cost': 0.0, 'revenue': 0.0, 'pnl': 0.0}))
    # today's tickets that settled outside today's settlement window still get listed; sold/closed ones get their own list
    seen_tk = {z.get('ticker') for z in ksettled}
    extra_settled = [z for z in closed_rows if z['status'] in ('won', 'lost') and z.get('ticker') not in seen_tk]
    sold_rows = [z for z in closed_rows if z['status'] in ('sold', 'closed')]
    # BUG-047: a cash-out whose market settled the same day is already in ksettled (with its cash-out P&L); count it once
    sold_pnl = round(sum(z['pnl'] for z in sold_rows if z['status'] == 'sold' and z.get('ticker') not in seen_tk), 2)
    dsettled = [o for o in out_rows if o['platform'] == 'Dabble' and o['bucket'] in ('lost', 'won', 'even')]
    best_full = max(alive, key=lambda o: o['hit'], default=None)
    best_back = max(alive, key=lambda o: o['back'], default=None)
    day_pnl = round(ktot['pnl'] + pnl_today + sold_pnl, 2)
    summary = {
        'kalshi_tickets': len(k),
        'kalshi_staked': round(sum(r['stake'] for r in k), 2),
        'kalshi_payout': round(sum(r['payout'] for r in k), 2),
        'kalshi_ev': round(sum(r['ev'] for r in k), 2),
        'kalshi_unpriced_legs': sum(r['unknown'] for r in k),
        'dabble_slips': len(d),
        'dabble_entries': len(d),
        'dabble_staked': round(sum(r['stake'] for r in d if r['stake'] is not None), 2),
        'dabble_payout': round(sum(r['payout'] for r in d if r['payout'] is not None), 2),
        'dabble_open_entries': len(dopen),
        'dabble_open_staked': round(sum(max(o['stake'], 0) for o in dopen), 2),
        'dabble_max_reach': round(sum(max(o['max_reach'], 0) for o in dopen), 2),
        'dabble_ev': round(sum(max(o['ev'], 0) for o in dopen), 2),
        'dabble_unknown_entries': len(dunk),
        'dabble_unknown_stake': round(sum(max(o['stake'], 0) for o in dunk), 2),
        'dabble_unknown_payout': round(sum(max(o['payout'], 0) for o in dunk), 2),
        'kalshi_settled_n': ktot['n'], 'kalshi_settled_lost': ktot['lost'], 'kalshi_settled_won': ktot['won'],
        'kalshi_settled_cost': ktot['cost'], 'kalshi_settled_revenue': ktot['revenue'], 'kalshi_pnl_today': ktot['pnl'],
        'dabble_pnl_today': pnl_today, 'dabble_pnl_total': pnl_total, 'dabble_settled_entries': len(led),
        'dabble_partial_wins': sum(1 for x in led if fl(x.get('payout')) > 0 and int(fl(x.get('misses'))) > 0),
        'dabble_paid_entries': sum(1 for x in led if fl(x.get('payout')) > 0),
        'day_pnl': day_pnl, 'kalshi_sold_n': sum(1 for z in sold_rows if z['status'] == 'sold'), 'kalshi_closed_n': sum(1 for z in sold_rows if z['status'] == 'closed'), 'kalshi_sold_pnl': sold_pnl,
        'n_alive': len(alive), 'n_busted': sum(1 for o in out_rows if o['bucket'] == 'busted'),
        'n_settled_lost': ktot['lost'] + sum(1 for o in dsettled if o['bucket'] == 'lost'),
        'n_settled_won': ktot['won'] + sum(1 for o in dsettled if o['bucket'] == 'won'),
        'n_settled_even': sum(1 for o in dsettled if o['bucket'] == 'even'),
        'dabble_pnl_estimated': any('estimate' in (x.get('hedge_tier_model') or '') for x in led if x.get('date') == date),
        'n_unknown': len(dunk),
        'best_full': {'name': best_full['name'].strip(' ·'), 'pct': best_full['hit'], 'partial': best_full['partial']} if best_full else {'name': '', 'pct': -1, 'partial': False},
        'best_back': {'name': best_back['name'].strip(' ·'), 'pct': best_back['back']} if best_back else {'name': '', 'pct': -1},
    }
    payload = {'updated': generated, 'date': date, 'hedge_url': HEDGE_URL, 'rows': out_rows,
               'settled_kalshi': [{'name': z['name'], 'settled_pt': z['settled_pt'], 'cost': round(z['cost'] + z['fee'], 2), 'pnl': z['pnl'],
                                   'legs': z['legs'], 'missed_n': z['missed_n'], 'missed': [m[:80] for m in z['missed'][:3]],
                                   'payout_if_won': z['payout_if_won']} for z in ksettled if not z.get('sold_early')]   # BUG-047: cash-outs are listed under sold, not as settled won/lost
                                  + [{'name': z['name'], 'settled_pt': z.get('settled_pt') or '', 'cost': round(z['stake'], 2), 'pnl': z['pnl'], 'legs': z['n_legs'], 'missed_n': 1 if z['status'] == 'lost' else 0,
                                      'missed': [], 'payout_if_won': z['payout'] or 0} for z in extra_settled],
               'sold_kalshi': [{'name': z['name'], 'status': z['status'], 'cost': round(z['stake'], 2), 'back': round(z['revenue'], 2) if z['status'] == 'sold' else -1, 'pnl': z['pnl'], 'payout_x': z.get('payout_multiple') if z.get('payout_multiple') is not None else -1,
                                'detail': z['closed_detail']} for z in sold_rows]
                        # BUG-047: a cash-out settled today whose ticket is not among today's closed rows still shows once, as sold
                        + [{'name': z['name'], 'status': 'sold', 'cost': round(z['cost'] + z['fee'], 2), 'back': round(z['revenue'], 2), 'pnl': z['pnl'],
                            'payout_x': round(z['payout_if_won'] / z['cost'], 2) if z.get('cost') else -1,
                            'detail': 'sold early' + (f"; market later settled {str(z.get('market_result')).upper()}" if z.get('market_result') in ('yes', 'no') else '')}
                           for z in ksettled if z.get('sold_early') and z.get('ticker') not in {q.get('ticker') for q in sold_rows}]}
    payload.update({kk: summary[kk] for kk in summary if kk not in ('kalshi_tickets', 'dabble_slips')})
    # trim danger lists if the payload is too large
    cap = 14
    while len(json.dumps(payload, ensure_ascii=False).encode()) > SLOT_LIMIT and cap > 2:
        cap -= 2
        for r in payload['rows']:
            r['danger'] = r['danger'][:cap]
            if cap <= 6 and r['platform'] == 'Dabble':
                r['tiers'] = [t for t in r.get('tiers', []) if t['k'] <= 3]
    return payload, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=now_pt().strftime('%Y-%m-%d'))
    a = ap.parse_args()
    import fcntl   # one run at a time (the Page routine, the web app's refresh and cron can overlap); a later run waits, then reads fresh data
    os.makedirs(OUT, exist_ok=True)
    lockf = open(os.path.join(OUT, '.compute.lock'), 'w')
    fcntl.flock(lockf, fcntl.LOCK_EX)
    espn = Espn(a.date.replace('-', ''))
    rows = kalshi_rows(a.date, espn) + dabble_rows(a.date, espn)
    generated = now_pt().strftime('%b %-d, %-I:%M %p PT')
    settled_k = kalshi_settled(a.date)
    try:
        attach_model_p(rows, a.date)
    except Exception as ex_:   # never let the model line break the tracker
        print('model_p attach failed', type(ex_).__name__, ex_, file=sys.stderr)
    for r in rows:
        r.pop('_legs', None)
    payload, summary = slot_payload(rows, generated, a.date, settled_k)
    out = {'generated_at': now_pt().isoformat(), 'date': a.date, 'rows': rows, 'summary': summary, 'kalshi_settled': settled_k[0], 'page_slot': payload}
    p = os.path.join(OUT, 'latest.json')
    prev_rows = 0
    try:
        pv = json.load(open(p))
        prev_rows = len(pv.get('rows', [])) if pv.get('date') == a.date else 0
    except Exception:
        pass
    if not rows and prev_rows:   # a failed fetch must never blank out a day that already had rows
        print('no rows this run but the last good run had', prev_rows, '; keeping latest.json and writing no empty history snapshot', file=sys.stderr)
        sys.exit(3)
    tmp = p + f'.{os.getpid()}.tmp'
    with open(tmp, 'w') as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, p)   # atomic: a reader never sees a half-written file
    cleanup_stale_tmp(OUT)   # Dec 26 2026: drop latest.json.*.tmp left by runs killed mid-write (>10 min old)
    os.makedirs(os.path.join(OUT, 'history'), exist_ok=True)
    with open(os.path.join(OUT, 'history', now_pt().strftime('%Y%m%d_%H%M') + '.json'), 'w') as fh:
        json.dump({'generated_at': out['generated_at'], 'rows': [{k: r[k] for k in ('name', 'platform', 'hit_pct', 'won', 'lost', 'open', 'status')} for r in rows]}, fh)
    for r in rows:
        print(f"{r['name']:<22} {r['platform']:<6} stake={r['stake']} payout={r['payout']} W/L/O/U={r['won']}/{r['lost']}/{r['open']}/{r['unknown']} hit={r['hit_pct']}% pre={r['pregame_pct']}% full={r.get('full_pct')} any={r.get('any_pct')} ev={r.get('ev')} {r['status']}{' PARTIAL' if r['partial'] else ''}")
    print(json.dumps(summary), 'slot_bytes=', len(json.dumps(payload, ensure_ascii=False).encode()), '->', p)


if __name__ == '__main__':
    main()
