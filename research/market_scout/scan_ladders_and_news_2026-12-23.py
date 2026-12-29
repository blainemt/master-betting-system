#!/usr/bin/env python3
"""KMS-13 scan: Kalshi broken alt-line ladders + slow repricing after lineup/injury news.
Read-only. Kalshi: public GET only. DBs: sqlite URI mode=ro&immutable=1 only.
Usage:
  python3 scan_ladders_and_news_2026-12-23.py fetch OUT.json                 # live open markets (public GET)
  python3 scan_ladders_and_news_2026-12-23.py ladders SNAP.json OUT.json      # Part A
  python3 scan_ladders_and_news_2026-12-23.py news OUT.json [SETTLE.json]     # Part B (shadow_quotes.db, indexed)
  python3 scan_ladders_and_news_2026-12-23.py settle TICKERS.json OUT.json    # public GET settlements
Part B never touches book_quotes (12M rows, indexed only on (sport, ts)).
"""
import json, math, sqlite3, sys, time, urllib.request, re
from collections import defaultdict, Counter
from datetime import datetime, timezone

SERIES = ['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA',
 'KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNCAAMBTEAMTOTAL','KXNCAAMBGAME',
 'KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLGOAL','KXNHLPTS','KXNHLAST',
 'KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLTEAMTOTAL','KXNFLPASSYDS','KXNFLRSHYDS','KXNFLRECYDS','KXNFLREC','KXNFLPASSTDS','KXNFLTD']
NW = '/workspace/master-betting/data/edge_watch/news_watch.db'

def fee_cc(p):
    """Per-contract fee with centicent rounding: ceil_cc(P + 0.07 P (1-P)) - P."""
    if p is None or p <= 0 or p >= 1: return 0.0
    return math.ceil(round((p + 0.07*p*(1-p))*10000, 6))/10000 - p

def fee_1c(p):
    """1-contract order fee rounded up to the cent: ceil_cent(0.07 P (1-P))."""
    if p is None or p <= 0 or p >= 1: return 0.0
    return math.ceil(round(0.07*p*(1-p)*100, 6))/100

def f(x):
    try: return float(x)
    except Exception: return None

def fetch(out):
    B = 'https://api.elections.kalshi.com/trade-api/v2/markets'
    res = {}
    for s in SERIES:
        ms, cur = [], ''
        while True:
            u = f'{B}?series_ticker={s}&status=open&limit=1000' + (f'&cursor={cur}' if cur else '')
            d = None
            for a in range(5):
                try:
                    d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'research'}), timeout=30)); break
                except Exception as e:
                    print(s, e, file=sys.stderr); time.sleep(2 + 2*a)
            if not d: break
            ms += d.get('markets', []); cur = d.get('cursor')
            if not cur or not d.get('markets'): break
            time.sleep(0.15)
        res[s] = ms
        print(s, len(ms), file=sys.stderr)
    json.dump({'fetched_at': time.time(), 'fetched_utc': datetime.now(timezone.utc).isoformat(), 'series': res}, open(out, 'w'))

def entity(m):
    """Ladder entity: player id for props, team for spreads/team totals, '' for totals."""
    parts = m['ticker'].split('-')
    if len(parts) >= 4: return parts[2]          # prop: series-event-player-strike
    if len(parts) == 3:
        suf = parts[2]
        mm = re.match(r'([A-Z]+)', suf)
        if 'TOTAL' in parts[0] and 'TEAM' not in parts[0]: return ''
        return mm.group(1) if mm else suf
    return None

def ladders_from(markets):
    L = defaultdict(list)
    for m in markets:
        if m.get('strike_type') != 'greater' or m.get('floor_strike') is None: continue
        e = entity(m)
        if e is None: continue
        L[(m['event_ticker'], m['ticker'].split('-')[0], e)].append(m)
    for k in L: L[k].sort(key=lambda m: float(m['floor_strike']))
    return {k: v for k, v in L.items() if len(v) >= 2}

def q(m):
    return dict(t=m['ticker'], k=float(m['floor_strike']), ya=f(m.get('yes_ask_dollars')), yb=f(m.get('yes_bid_dollars')),
                na=f(m.get('no_ask_dollars')), nb=f(m.get('no_bid_dollars')),
                yas=f(m.get('yes_ask_size_fp')) or 0.0, ybs=f(m.get('yes_bid_size_fp')) or 0.0,
                vol=f(m.get('volume_fp')) or 0.0, oi=f(m.get('open_interest_fp')) or 0.0, sub=m.get('yes_sub_title'))

def real_yes_ask(r):  # a YES ask that is a real offer, not the 1.00 no-offer placeholder
    return r['ya'] is not None and 0 < r['ya'] < 1 and r['yas'] > 0
def real_yes_bid(r):
    return r['yb'] is not None and 0 < r['yb'] < 1 and r['ybs'] > 0


def scan_ladders(snap, out):
    d = json.load(open(snap))
    allm = [m for s in d['series'].values() for m in s]
    L = ladders_from(allm)
    res = dict(snapshot=snap, fetched_utc=d.get('fetched_utc'), n_markets=len(allm), n_ladders=len(L),
               ladder_rungs=sum(len(v) for v in L.values()), by_series=dict(Counter(k[1] for k in L)),
               locks=[], ask_inversions=[], bid_inversions=[], adjacent_cross_middle_risk=[], convexity=[], stale_adj=[],
               pair_checks=0, interior_checks=0, two_sided_rungs=0)
    zone = lambda p: p is not None and 0.40 <= p <= 0.65
    for key, ms in L.items():
        R = [q(m) for m in ms]
        res['two_sided_rungs'] += sum(1 for r in R if real_yes_ask(r) and real_yes_bid(r))
        n = len(R)
        for i in range(n):
            for j in range(i+1, n):
                a, b = R[i], R[j]   # a lower strike = easier YES; YES_b implies YES_a
                res['pair_checks'] += 1
                # LOCK: buy YES on easier a, buy NO on harder b. Pays >=1 always (2 if a hits and b misses).
                if real_yes_ask(a) and real_yes_bid(b) and a['ya'] < b['yb'] - 1e-9:
                    pno = 1 - b['yb']
                    cost = a['ya'] + pno
                    res['locks'].append(dict(ladder=key, low=a, high=b, cost=round(cost, 4),
                                             lock_cc=round(1 - cost - fee_cc(a['ya']) - fee_cc(pno), 4),
                                             lock_1c=round(1 - cost - fee_1c(a['ya']) - fee_1c(pno), 4),
                                             size=min(a['yas'], b['ybs'])))
                if j != i + 1: continue
                # buy YES harder b + NO easier a: loses both if result lands strictly between the strikes (not a lock)
                if real_yes_ask(b) and real_yes_bid(a) and b['ya'] < a['yb'] - 1e-9:
                    res['adjacent_cross_middle_risk'].append(dict(ladder=key, low=a, high=b, gap=round(a['yb'] - b['ya'], 4),
                                                                  size=min(b['yas'], a['ybs'])))
                if real_yes_ask(a) and real_yes_ask(b) and b['ya'] > a['ya'] + 1e-9:
                    res['ask_inversions'].append(dict(ladder=key, low=a, high=b, gap=round(b['ya'] - a['ya'], 4),
                                                      in_zone=zone(a['ya']) or zone(b['ya'])))
                if real_yes_bid(a) and real_yes_bid(b) and b['yb'] > a['yb'] + 1e-9:
                    res['bid_inversions'].append(dict(ladder=key, low=a, high=b, gap=round(b['yb'] - a['yb'], 4)))
                # stale vs adjacent: easier rung a YES ask well below harder rung b mid, without being a lock
                if real_yes_ask(a) and real_yes_bid(b) and real_yes_ask(b):
                    midb = (b['ya'] + b['yb']) / 2
                    if midb - a['ya'] >= 0.05 - 1e-9:
                        res['stale_adj'].append(dict(ladder=key, rung=a, neighbour=b, diff=round(midb - a['ya'], 4), in_zone=zone(a['ya'])))
                if real_yes_bid(a) and real_yes_ask(a) and b['na'] is not None and 0 < b['na'] < 1 and b['ybs'] > 0:
                    mida_no = 1 - (a['ya'] + a['yb']) / 2
                    if mida_no - b['na'] >= 0.05 - 1e-9:
                        res['stale_adj'].append(dict(ladder=key, side='NO', rung=b, neighbour=a, diff=round(mida_no - b['na'], 4), in_zone=zone(b['na'])))
        for i in range(1, n-1):
            p, c, nx = R[i-1], R[i], R[i+1]
            res['interior_checks'] += 1
            w = (c['k'] - p['k']) / (nx['k'] - p['k']) if nx['k'] != p['k'] else 0.5
            if real_yes_ask(p) and real_yes_ask(c) and real_yes_ask(nx):
                interp = p['ya'] + w * (nx['ya'] - p['ya'])
                if interp - c['ya'] >= 0.03 - 1e-9:
                    # executable reference: what neighbours would pay you (their YES bids)
                    ref = None
                    if real_yes_bid(p) and real_yes_bid(nx):
                        ref = p['yb'] + w * (nx['yb'] - p['yb'])
                    res['convexity'].append(dict(side='YES', ladder=key, prev=p, rung=c, next=nx, interp=round(interp, 4),
                                                 dip=round(interp - c['ya'], 4), bid_interp=None if ref is None else round(ref, 4),
                                                 dip_vs_bids=None if ref is None else round(ref - c['ya'], 4),
                                                 in_zone=zone(c['ya']), fee_cc=round(fee_cc(c['ya']), 4), fee_1c=round(fee_1c(c['ya']), 4)))
            if all(x['na'] is not None and 0 < x['na'] < 1 and x['ybs'] > 0 for x in (p, c, nx)):
                interp = p['na'] + w * (nx['na'] - p['na'])
                if interp - c['na'] >= 0.03 - 1e-9:
                    ref = None
                    if all(real_yes_ask(x) for x in (p, nx)):
                        ref = p['nb'] + w * (nx['nb'] - p['nb'])
                    res['convexity'].append(dict(side='NO', ladder=key, prev=p, rung=c, next=nx, interp=round(interp, 4),
                                                 dip=round(interp - c['na'], 4), bid_interp=None if ref is None else round(ref, 4),
                                                 dip_vs_bids=None if ref is None else round(ref - c['na'], 4),
                                                 in_zone=zone(c['na']), fee_cc=round(fee_cc(c['na']), 4), fee_1c=round(fee_1c(c['na']), 4)))
    json.dump(res, open(out, 'w'), indent=1, default=str)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in res.items()}, default=str))



# ---------------- Part B: slow repricing after pregame espn_injuries 'Out' news ----------------
# Data: shadow logger DB, opened read-only + immutable. Tables used: news_events, meta_ticker,
# kalshi_quotes (index ix_kq on (tid, ts)). book_quotes is NOT used.
import bisect, random, statistics as stats
from datetime import timedelta
SHADOW = '/workspace/master-betting/research/line_movement/shadow_logger/shadow_quotes.db'
TEAM = {'Atlanta Hawks': 'Atlanta', 'Boston Celtics': 'Boston', 'Brooklyn Nets': 'Brooklyn', 'Charlotte Hornets': 'Charlotte',
 'Chicago Bulls': 'Chicago', 'Cleveland Cavaliers': 'Cleveland', 'Dallas Mavericks': 'Dallas', 'Denver Nuggets': 'Denver',
 'Detroit Pistons': 'Detroit', 'Golden State Warriors': 'Golden State', 'Houston Rockets': 'Houston', 'Indiana Pacers': 'Indiana',
 'LA Clippers': 'Los Angeles C', 'Los Angeles Clippers': 'Los Angeles C', 'Los Angeles Lakers': 'Los Angeles L',
 'Memphis Grizzlies': 'Memphis', 'Miami Heat': 'Miami', 'Milwaukee Bucks': 'Milwaukee', 'Minnesota Timberwolves': 'Minnesota',
 'New Orleans Pelicans': 'New Orleans', 'New York Knicks': 'New York', 'Oklahoma City Thunder': 'Oklahoma City',
 'Orlando Magic': 'Orlando', 'Philadelphia 76ers': 'Philadelphia', 'Phoenix Suns': 'Phoenix', 'Portland Trail Blazers': 'Portland',
 'Sacramento Kings': 'Sacramento', 'San Antonio Spurs': 'San Antonio', 'Toronto Raptors': 'Toronto', 'Utah Jazz': 'Utah',
 'Washington Wizards': 'Washington',
 'Anaheim Ducks': 'Anaheim', 'Boston Bruins': 'Boston', 'Buffalo Sabres': 'Buffalo', 'Calgary Flames': 'Calgary',
 'Carolina Hurricanes': 'Carolina', 'Chicago Blackhawks': 'Chicago', 'Colorado Avalanche': 'Colorado', 'Columbus Blue Jackets': 'Columbus',
 'Dallas Stars': 'Dallas', 'Detroit Red Wings': 'Detroit', 'Edmonton Oilers': 'Edmonton', 'Florida Panthers': 'Florida',
 'Los Angeles Kings': 'Los Angeles', 'Minnesota Wild': 'Minnesota', 'Montreal Canadiens': 'Montreal', 'Nashville Predators': 'Nashville',
 'New Jersey Devils': 'New Jersey', 'New York Islanders': 'New York I', 'New York Rangers': 'New York R', 'Ottawa Senators': 'Ottawa',
 'Philadelphia Flyers': 'Philadelphia', 'Pittsburgh Penguins': 'Pittsburgh', 'San Jose Sharks': 'San Jose', 'Seattle Kraken': 'Seattle',
 'St. Louis Blues': 'St. Louis', 'St Louis Blues': 'St. Louis', 'Tampa Bay Lightning': 'Tampa Bay', 'Toronto Maple Leafs': 'Toronto',
 'Utah Mammoth': 'Utah', 'Utah Hockey Club': 'Utah', 'Vancouver Canucks': 'Vancouver', 'Vegas Golden Knights': 'Vegas',
 'Washington Capitals': 'Washington', 'Winnipeg Jets': 'Winnipeg'}
PT = timezone(timedelta(hours=-8))
NEG = re.compile(r'questionable|doubtful|probable|game-time|could be cleared|could return|increasing|took contact|timetable|upgraded', re.I)
POS = re.compile(r'\bout\b|won.t play|will not (play|be)|not play|miss|inactive|sidelined|surgery|ruled out|isn.t (expected to play|in the lineup)', re.I)

def norm(s):
    import unicodedata
    return ''.join(ch for ch in unicodedata.normalize('NFKD', s) if not unicodedata.combining(ch)).lower().replace('.', '').replace("'", '').replace('-', ' ').strip()

def validity(sport, detail):
    """ESPN 'new' status says Out, but the item text can say otherwise. Classify the text."""
    t = detail or ''
    if sport == 'nhl' and t.strip().lower() == 'out': return 'status_only'
    if NEG.search(t) and not POS.search(t): return 'text_not_out'
    if POS.search(t): return 'text_out'
    return 'unclear'

class Shadow:
    def __init__(self):
        self.c = sqlite3.connect(f'file:{SHADOW}?mode=ro&immutable=1', uri=True)
        meta = self.c.execute('select tid,ticker,series,sport,kind,event_ticker,tip_ts,title,night from meta_ticker').fetchall()
        self.meta = meta
        self.codes = defaultdict(set); self.lab2code = {}
        for m in meta:
            if m[2] in ('KXNBAGAME', 'KXNHLGAME'):
                cd = m[1].split('-')[-1]; self.codes[m[3]].add(cd); self.lab2code[(m[3], m[7].split(' wins')[0].strip())] = cd
        self.games = {}
        for m in meta:
            if m[3] not in ('nba', 'nhl'): continue
            k = (m[3], m[5].split('-')[1])
            if k not in self.games:
                a, h = self.split_game(*k); self.games[k] = dict(tip=m[6], away=a, home=h, mk=[])
            self.games[k]['tip'] = min(self.games[k]['tip'], m[6]); self.games[k]['mk'].append(m)
        self.qc = {}
    def split_game(self, sport, g):
        rest = g[7:]
        for i in range(2, len(rest) - 1):
            if rest[:i] in self.codes[sport] and rest[i:] in self.codes[sport]: return rest[:i], rest[i:]
        return None, None
    def quotes(self, tid):  # indexed by (tid, ts)
        if tid not in self.qc:
            self.qc[tid] = self.c.execute('select ts,yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,status from kalshi_quotes where tid=? order by ts', (tid,)).fetchall()
        return self.qc[tid]
    def prop_team(self, m):
        p = m[1].split('-')[2]
        cands = [cd for cd in self.codes[m[3]] if p.startswith(cd)]
        return max(cands, key=len) if cands else None
    def line_team(self, m):
        s = m[2]
        if s.endswith('GAME'): return m[1].split('-')[-1]
        if 'TEAMTOTAL' in s or 'SPREAD' in s:
            mm = re.match(r'([A-Z]+)', m[1].split('-')[-1]); return mm.group(1) if mm else None
        return None

def at(qs, t):
    ts = [q[0] for q in qs]; i = bisect.bisect_right(ts, t) - 1
    return qs[i] if i >= 0 else None

def side_vals(q, side):
    return (q[2], q[1], q[6]) if side == 'YES' else (q[4], q[3], q[5])

def mid_yes(q): return (q[1] + q[2]) / 2

def build_events(sh):
    ev = sh.c.execute("select id,detect_ts,publish_ts,sport,team,player,old,new,detail from news_events where source='espn_injuries' and new='Out' order by publish_ts,id").fetchall()
    excl = Counter(); cand = []
    for nid, det, pub, sport, team, player, old, new, detail in ev:
        lab = TEAM.get(team); cd = sh.lab2code.get((sport, lab)) if lab else None
        if not cd: excl['team_unmapped'] += 1; continue
        gs = [(g['tip'], k) for k, g in sh.games.items() if k[0] == sport and cd in (g['away'], g['home']) and g['tip'] and pub < g['tip'] <= pub + 30*3600]
        if not gs: excl['no_team_game_within_30h_after_publish'] += 1; continue
        tip, gk = min(gs)
        cand.append(dict(news_id=nid, player=player, team=team, code=cd, sport=sport, old=old, publish_ts=pub, detect_ts=det,
                         game=gk, tip_ts=tip, detail=detail or '', validity=validity(sport, detail), fresh=(old != 'Out')))
    seen = {}; events = []
    for e in cand:  # first 'Out' row per player-game (rows ordered by publish_ts, id)
        key = (norm(e['player']), e['game'])
        if key in seen: excl['later_out_row_same_player_game'] += 1; continue
        seen[key] = e; events.append(e)
    for e in events:
        best = None
        for m in sh.games[e['game']]['mk']:
            b = at(sh.quotes(m[0]), e['publish_ts'])
            if b is not None:
                age = e['publish_ts'] - b[0]; best = age if best is None else min(best, age)
        e['cov_pub_age_s'] = best
        e['covered'] = best is not None and best <= 900
    return len(ev), events, excl

def classify(sh, e, m):
    kind = m[4]; s = m[2]
    if kind == 'prop':
        pn = norm(m[7].split(':')[0]); tm = sh.prop_team(m)
        if pn == norm(e['player']): return 'own_prop'
        return 'teammate_prop' if tm == e['code'] else 'opponent_prop'
    lt = sh.line_team(m)
    if s.endswith('GAME'): return 'own_ml' if lt == e['code'] else 'opp_ml'
    if 'SPREAD' in s: return 'own_spread' if lt == e['code'] else 'opp_spread'
    if 'TEAMTOTAL' in s: return 'own_teamtotal' if lt == e['code'] else 'opp_teamtotal'
    return 'game_total'

def measure(sh, events, clock):
    rows = []
    for e in events:
        if not e['covered']: continue
        t0 = e['publish_ts'] if clock == 'publish' else max(e['publish_ts'], e['detect_ts'])
        tip = e['tip_ts']
        if t0 >= tip: continue
        ref_t = min(t0 + 3600, tip - 60)
        if ref_t <= t0 + 300: continue
        for m in sh.games[e['game']]['mk']:
            role = classify(sh, e, m)
            qs = sh.quotes(m[0])
            if not qs: continue
            base = at(qs, t0)
            if base is None or t0 - base[0] > 900 or base[7] != 'active': continue
            ref = at(qs, ref_t)
            if ref is None: continue
            last = at(qs, tip - 60)
            for side in ('YES', 'NO'):
                a0, b0, sz0 = side_vals(base, side)
                if a0 is None or b0 is None or not (0.40 - 1e-9 <= a0 <= 0.65 + 1e-9) or b0 <= 0 or a0 >= 1: continue
                sb = mid_yes(base) if side == 'YES' else 1 - mid_yes(base)
                sr = mid_yes(ref) if side == 'YES' else 1 - mid_yes(ref)
                sl = mid_yes(last) if side == 'YES' else 1 - mid_yes(last)
                move = sr - sb
                first1 = first2 = conv50 = None
                for qq in qs:
                    if qq[0] <= t0 or qq[0] > tip: continue
                    aa, bb, _ = side_vals(qq, side)
                    if first1 is None and (abs(aa - a0) >= 0.01 - 1e-9 or abs(bb - b0) >= 0.01 - 1e-9): first1 = qq[0]
                    if first2 is None and abs(aa - a0) >= 0.02 - 1e-9: first2 = qq[0]
                    if conv50 is None and abs(move) >= 0.03 - 1e-9:
                        sm = mid_yes(qq) if side == 'YES' else 1 - mid_yes(qq)
                        if (sm - sb) * (1 if move > 0 else -1) >= 0.5 * abs(move) - 1e-9: conv50 = qq[0]
                snap = {}
                for lab, tt in (('t0', t0), ('p1', t0 + 60), ('p5', t0 + 300), ('p15', t0 + 900), ('p60', t0 + 3600), ('tip', tip - 60)):
                    if tt > tip and lab != 'tip': snap[lab] = None; continue
                    qq = at(qs, tt)
                    if qq is None: snap[lab] = None; continue
                    aa, bb, _ = side_vals(qq, side)
                    snap[lab] = dict(ts=qq[0], ask=aa, bid=bb, spread=None if aa is None or bb is None else round(aa - bb, 4))
                rows.append(dict(clock=clock, news_id=e['news_id'], player=e['player'], team=e['team'], code=e['code'], sport=e['sport'],
                                 old=e['old'], validity=e['validity'], fresh=e['fresh'], clean=(e['fresh'] and e['validity'] in ('text_out', 'status_only')),
                                 publish_ts=e['publish_ts'], detect_ts=e['detect_ts'], t0=t0, tip_ts=tip, game=e['game'][1],
                                 ticker=m[1], series=m[2], role=role, side=side, ask0=a0, bid0=b0, spread0=round(a0 - b0, 4), ask_size0=sz0,
                                 base_age_s=t0 - base[0], ref_t=ref_t, move_ref=round(move, 4), move_tip=round(sl - sb, 4),
                                 first1_lag_s=None if first1 is None else first1 - t0,
                                 first2_lag_s=None if first2 is None else first2 - t0,
                                 conv50_lag_s=None if conv50 is None else conv50 - t0, snap=snap,
                                 fee_cc=round(fee_cc(a0), 4), fee_1c=round(fee_1c(a0), 4), detail=e['detail']))
    return rows

def payoff(settle, ticker, side):
    s = settle.get(ticker)
    if not s: return None
    if s['result'] == 'scalar': v = float(s['sv'])
    elif s['result'] == 'yes': v = 1.0
    elif s['result'] == 'no': v = 0.0
    else: return None
    return v if side == 'YES' else 1 - v

def fetch_settlements(tickers, out):
    res = {}
    B = 'https://api.elections.kalshi.com/trade-api/v2/markets?tickers='
    tickers = sorted(set(tickers))
    for i in range(0, len(tickers), 100):
        ch = tickers[i:i+100]; d = None
        for a in range(5):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(B + ','.join(ch), headers={'User-Agent': 'research'}), timeout=40)); break
            except Exception as ex:
                print('settle err', ex, file=sys.stderr); time.sleep(3 + 2*a)
        for m in (d or {}).get('markets', []):
            res[m['ticker']] = dict(status=m.get('status'), result=m.get('result'), sv=m.get('settlement_value_dollars'), exp=m.get('expiration_value'))
        time.sleep(0.25)
    json.dump(res, open(out, 'w'))
    return res

def cluster_ci(items, keyf, valf, costf, B=4000, seed=20261223):
    cl = defaultdict(lambda: [0.0, 0.0])
    for r in items:
        k = keyf(r); cl[k][0] += valf(r); cl[k][1] += costf(r)
    ks = list(cl)
    if len(ks) < 2: return None, len(ks)
    rng = random.Random(seed); out = []
    for _ in range(B):
        n = d = 0.0
        for k in rng.choices(ks, k=len(ks)): n += cl[k][0]; d += cl[k][1]
        out.append(n / d)
    out.sort()
    return (out[int(0.025*B)], out[int(0.975*B)]), len(ks)

def score_group(rows, settle):
    rr = [(r, payoff(settle, r['ticker'], r['side'])) for r in rows]
    rr = [(r, p) for r, p in rr if p is not None]
    if not rr: return None
    net = sum(p - r['ask0'] - fee_cc(r['ask0']) for r, p in rr)
    cost = sum(r['ask0'] + fee_cc(r['ask0']) for r, p in rr)
    net1 = sum(p - r['ask0'] - fee_1c(r['ask0']) for r, p in rr)
    cost1 = sum(r['ask0'] + fee_1c(r['ask0']) for r, p in rr)
    ci, nev = cluster_ci(rr, lambda x: (x[0]['player'], x[0]['game']), lambda x: x[1] - x[0]['ask0'] - fee_cc(x[0]['ask0']), lambda x: x[0]['ask0'] + fee_cc(x[0]['ask0']))
    return dict(n=len(rr), events=nev, avg_ask=round(stats.mean(r['ask0'] for r, p in rr), 4),
                net_per_contract_cc=round(net / len(rr), 4), roi_cc=round(net / cost, 4), roi_1c=round(net1 / cost1, 4),
                ci95_cc=None if ci is None else [round(ci[0], 4), round(ci[1], 4)],
                payoff_above_ask=sum(1 for r, p in rr if p > r['ask0']))

def lag_summary(rows):
    if not rows: return None
    f1 = [r['first1_lag_s'] / 60 for r in rows if r['first1_lag_s'] is not None]
    f2 = [r['first2_lag_s'] / 60 for r in rows if r['first2_lag_s'] is not None]
    big = [r for r in rows if abs(r['move_ref']) >= 0.03 - 1e-9]
    c50 = [r['conv50_lag_s'] / 60 for r in big if r['conv50_lag_s'] is not None]
    md = lambda x: None if not x else round(stats.median(x), 1)
    md3 = lambda x: None if not x else round(stats.median(x), 3)
    un = lambda lab: [sum(1 for r in rows if r['snap'].get(lab) and abs(r['snap'][lab]['ask'] - r['ask0']) < 1e-9), sum(1 for r in rows if r['snap'].get(lab))]
    sp15 = [r['snap']['p15']['spread'] for r in rows if r['snap'].get('p15') and r['snap']['p15']['spread'] is not None]
    return dict(n=len(rows), events=len(set(r['news_id'] for r in rows)),
                moved_1c=len(f1), median_first1c_lag_min=md(f1), moved_2c_ask=len(f2), median_first2c_ask_lag_min=md(f2),
                big_movers_3c=len(big), median_conv50_lag_min=md(c50),
                ask_unchanged_p5=un('p5'), ask_unchanged_p15=un('p15'),
                median_spread_t0=md3([r['spread0'] for r in rows]), median_spread_p15=md3(sp15),
                mean_move_ref=round(stats.mean(r['move_ref'] for r in rows), 4),
                mean_move_tip=round(stats.mean(r['move_tip'] for r in rows), 4))

def control(sh, events, settle):
    """Baseline for 40-65c asks.
    news_game anchors = publish time of each covered event (roles relative to that event's player/team).
    no_news_game anchors = tip-70min (median news time-to-tip) for NBA/NHL games with no Out event."""
    ev_by_game = defaultdict(list)
    for e in events: ev_by_game[e['game']].append(e)
    out = defaultdict(list)
    for gk, g in sh.games.items():
        if ev_by_game.get(gk):
            anchors = [('news_game', e['publish_ts'], e) for e in ev_by_game[gk] if e['covered']]
        else:
            anchors = [('no_news_game', g['tip'] - 70*60, None)]
        for kind, t0, e in anchors:
            if t0 >= g['tip'] - 60: continue
            for m in g['mk']:
                qs = sh.quotes(m[0])
                if not qs: continue
                base = at(qs, t0)
                if base is None or t0 - base[0] > 900 or base[7] != 'active': continue
                for side in ('YES', 'NO'):
                    a0, b0, _ = side_vals(base, side)
                    if a0 is None or b0 is None or not (0.40 - 1e-9 <= a0 <= 0.65 + 1e-9) or b0 <= 0 or a0 >= 1: continue
                    p = payoff(settle, m[1], side)
                    if p is None: continue
                    if kind == 'no_news_game':
                        grp = 'prop' if m[4] == 'prop' else 'ml' if m[2].endswith('GAME') else 'teamtotal' if 'TEAMTOTAL' in m[2] else 'spread' if 'SPREAD' in m[2] else 'total'
                        k = f'NONNEWS {grp} {side}'
                    else:
                        k = f'NEWSGAME {classify(sh, e, m)} {side}'
                    out[k].append(dict(gk=gk, ask0=a0, p=p))
    res = {}
    for k, rr in sorted(out.items()):
        net = sum(x['p'] - x['ask0'] - fee_cc(x['ask0']) for x in rr); cost = sum(x['ask0'] + fee_cc(x['ask0']) for x in rr)
        ci, ng = cluster_ci(rr, lambda x: x['gk'], lambda x: x['p'] - x['ask0'] - fee_cc(x['ask0']), lambda x: x['ask0'] + fee_cc(x['ask0']), B=3000, seed=7)
        res[k] = dict(n=len(rr), games=ng, roi_cc=round(net / cost, 4), ci95=None if ci is None else [round(ci[0], 4), round(ci[1], 4)])
    return res

def news_scan(out, settle_path=None):
    t_start = time.time()
    sh = Shadow()
    n_rows, events, excl = build_events(sh)
    rows = {cl: measure(sh, events, cl) for cl in ('publish', 'detect')}
    all_nba_nhl = [m[1] for m in sh.meta if m[3] in ('nba', 'nhl')]
    settle = json.load(open(settle_path)) if settle_path else fetch_settlements(all_nba_nhl, out + '.settlements.json')
    summary = dict(out_rows=n_rows, player_game_events=len(events), excluded=dict(excl),
                   covered_at_publish=sum(e['covered'] for e in events),
                   covered_by_sport=dict(Counter(e['sport'] for e in events if e['covered'])),
                   covered_validity=dict(Counter(f"{e['validity']}|fresh={e['fresh']}" for e in events if e['covered'])),
                   scores={}, lags={})
    for cl, R in rows.items():
        summary['scores'][cl] = {}; summary['lags'][cl] = {}
        for role in sorted(set(r['role'] for r in R)):
            summary['lags'][cl][role] = lag_summary([r for r in R if r['role'] == role])
            for side in ('YES', 'NO'):
                summary['scores'][cl][f'{role} {side} all'] = score_group([r for r in R if r['role'] == role and r['side'] == side], settle)
                summary['scores'][cl][f'{role} {side} clean'] = score_group([r for r in R if r['role'] == role and r['side'] == side and r['clean']], settle)
    diffs0 = []; difft = []
    for r in rows['publish']:
        if r['role'] != 'own_prop': continue
        p = payoff(settle, r['ticker'], r['side'])
        if p is None: continue
        diffs0.append(p - (r['bid0'] + r['ask0']) / 2)
        t = r['snap'].get('tip')
        if t: difft.append(p - (t['bid'] + t['ask']) / 2)
    summary['own_prop_payoff_minus_mid_t0'] = dict(n=len(diffs0), mean=round(stats.mean(diffs0), 4), median=round(stats.median(diffs0), 4))
    summary['own_prop_payoff_minus_mid_tip'] = dict(n=len(difft), mean=round(stats.mean(difft), 4), median=round(stats.median(difft), 4))
    summary['own_prop_scalar_share'] = [sum(1 for r in rows['publish'] if r['role'] == 'own_prop' and settle.get(r['ticker'], {}).get('result') == 'scalar'),
                                        sum(1 for r in rows['publish'] if r['role'] == 'own_prop')]
    summary['control'] = control(sh, events, settle)
    summary['runtime_s'] = round(time.time() - t_start, 1)
    json.dump(dict(summary=summary, events=events, rows=rows), open(out, 'w'), default=str, indent=0)
    print(json.dumps(summary, indent=1, default=str))

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'fetch': fetch(sys.argv[2])
    elif cmd == 'ladders': scan_ladders(sys.argv[2], sys.argv[3])
    elif cmd == 'news': news_scan(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif cmd == 'settle': fetch_settlements(json.load(open(sys.argv[2])), sys.argv[3])
