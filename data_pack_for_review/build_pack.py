#!/usr/bin/env python3
"""Build the review data pack. Read-only on every source.

Usage: python3 build_pack.py [--root /workspace/master-betting] [--no-fetch]
Requires pandas, numpy, pyarrow, duckdb, matplotlib.
Sources: see README.md. SQLite is opened only with mode=ro and PRAGMA query_only=ON.
The only network use is public, unauthenticated GETs to Kalshi for missing market results;
those results are appended to fetched_settlements.csv so a rerun reuses them.
"""
import argparse, csv, glob, json, math, os, re, sqlite3, sys, time, urllib.request, urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
HERE = os.path.dirname(os.path.abspath(__file__))
ap.add_argument('--root', default=os.path.dirname(HERE))
ap.add_argument('--no-fetch', action='store_true')
A = ap.parse_args()
ROOT, OUT = A.root, HERE
CUTOFF = '2026-12-26'  # games from 2026-12-27 on are held out of research
PT, ET = ZoneInfo('America/Los_Angeles'), ZoneInfo('America/New_York')
META = {'built_at_pt': datetime.now(PT).isoformat(timespec='seconds'), 'research_cutoff': CUTOFF}

def R(p): return os.path.join(ROOT, p)
def O(p): return os.path.join(OUT, p)

def ro(p):
    c = sqlite3.connect('file:' + R(p) + '?mode=ro', uri=True, timeout=60, isolation_level=None)
    c.execute('PRAGMA query_only=ON')
    return c

def jl(p):
    if not os.path.exists(R(p)): return
    with open(R(p)) as f:
        for i, l in enumerate(f):
            try: yield i, json.loads(l)
            except Exception: pass

def num(x):
    if isinstance(x, bool) or x is None: return None
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception: return None

def prob(x):
    v = num(x); return v if v is not None and 0 < v <= 1 else None

def pos(x):
    v = num(x); return v if v is not None and v > 0 else None

def first(d, keys, fn=num):
    for k in keys:
        v = fn(d.get(k))
        if v is not None: return v, k
    return None, None

def sstr(x): return x.strip() if isinstance(x, str) and x.strip() else None

def ts(x):
    if not isinstance(x, str) or len(x) < 16: return None
    t = re.sub(r'\s+P[SD]?T$', '', x.strip()).replace('Z', '+00:00')
    try: d = datetime.fromisoformat(t)
    except Exception: return None
    return d if d.tzinfo else d.replace(tzinfo=PT)

def fpt(d): return d.astimezone(PT).isoformat(timespec='seconds') if d else ''

MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def tdate(t):
    m = re.match(r'^[^-]+-(\d\d)([A-Z]{3})(\d\d)', t or '')
    return f'20{m[1]}-{MON[m[2]]:02d}-{m[3]}' if m and m[2] in MON else None

def sport_of(t):
    for pre, s in [('KXNCAAMB', 'NCAAB'), ('KXNCAAWB', 'NCAAWB'), ('KXNCAAF', 'NCAAF'), ('KXNBA', 'NBA'),
                   ('KXWNBA', 'WNBA'), ('KXNHL', 'NHL'), ('KXNFL', 'NFL'), ('KXMLB', 'MLB')]:
        if t.startswith(pre): return s
    return 'OTHER'

def gcode(t):
    p = t.split('-'); return p[1] if len(p) > 1 else ''

# ------------------------------------------------------------------ settlements (Kalshi public results)
SETTLE_FILES = ['research/strategy_lab/chalk_capture/data/settled.jsonl', 'research/market_scout/sweep17_settlements.jsonl',
                'research/forward_tracker/results.jsonl', 'research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl']
FETCHED = O('fetched_settlements.csv')

def fetch_settlements(tickers, res):
    need = sorted(t for t in set(tickers) if t not in res)
    if A.no_fetch or not need: return
    new = []
    for i in range(0, len(need), 50):
        q = urllib.parse.urlencode({'tickers': ','.join(need[i:i + 50]), 'limit': 100})
        for a in range(4):
            try:
                req = urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets?' + q, headers={'User-Agent': 'research-readonly'})
                d = json.load(urllib.request.urlopen(req, timeout=30)); break
            except Exception:
                d = {}; time.sleep(2 + 3 * a)
        for m in d.get('markets', []):
            if m.get('result') in ('yes', 'no', 'scalar') and m.get('status') in ('finalized', 'settled'):
                res[m['ticker']] = m['result']
                new.append((m['ticker'], m['result'], datetime.now(timezone.utc).isoformat(timespec='seconds')))
        time.sleep(0.2)
    if new:
        exists = os.path.exists(FETCHED)
        with open(FETCHED, 'a', newline='') as f:
            w = csv.writer(f)
            if not exists: w.writerow(['ticker', 'result', 'fetched_at_utc'])
            w.writerows(new)

def load_settlements():
    res = {}
    for p in SETTLE_FILES:
        for _, r in jl(p):
            if r.get('ticker') and r.get('result') in ('yes', 'no', 'scalar'): res[r['ticker']] = r['result']
    if os.path.exists(FETCHED):
        for r in csv.DictReader(open(FETCHED)): res[r['ticker']] = r['result']
    return res

RES = load_settlements()

# ------------------------------------------------------------------ real bets
PLACE_EV = (None, 'accept_fill', 'accept_fill_reconstructed', 'combo_fill', 'combo_placed')
rows = [r for _, r in jl('data/real_kalshi_combos.jsonl')]
META['ledger_rows'] = len(rows)
def tk(r): return r.get('ticker') or r.get('market_ticker') or r.get('mve') or r.get('market')
P, S, CL, G, CORR, RECON = defaultdict(list), defaultdict(list), defaultdict(list), {}, defaultdict(list), {}
for i, r in enumerate(rows):
    t, ev = tk(r), r.get('event')
    r['_i'] = i
    if r.get('row_type') == 'leg_grades': G[t] = r
    elif ev in PLACE_EV: P[t].append(r)
    elif ev == 'settlement': S[t].append(r)
    elif ev == 'close': CL[t].append(r)
    elif ev in ('ev_correction', 'correction'): CORR[t].append(r)
    elif ev == 'fill_reconciliation': RECON[t] = r
ALL = [t for t in dict.fromkeys(list(P) + list(S) + list(CL)) if t]

BF = {r['jsonl_line'] - 1: r for _, r in jl('data/real_kalshi_combos_backfill.jsonl') if r.get('jsonl_line')}
AUD = {}
for f in sorted(glob.glob(R('research/execution_audit/2026-??-??.json'))):
    for a in json.load(open(f)).get('fills', []): AUD.setdefault(a.get('ticker'), a)
LIVE = json.load(open(R('research/live_tracker/latest.json'))) if os.path.exists(R('research/live_tracker/latest.json')) else {'rows': []}
LV = {r.get('ticker'): r for r in LIVE.get('rows', [])}
META['live_tracker_generated_at'] = LIVE.get('generated_at')

def legt(l):
    for k in ('ticker', 'market_ticker', 'kalshi_ticker'):
        v = l.get(k)
        if isinstance(v, str) and v.startswith('KX') and not v.startswith('KXMVE'): return v

def find_legs(o, d=0):
    if d > 5: return []
    if isinstance(o, list):
        if o and all(isinstance(x, dict) for x in o) and sum(1 for x in o if legt(x)) >= max(1, len(o) // 2): return o
        for x in o:
            z = find_legs(x, d + 1)
            if z: return z
    elif isinstance(o, dict):
        for k in ['legs'] + [k for k in o if k != 'legs']:
            if isinstance(o.get(k), (list, dict)):
                z = find_legs(o[k], d + 1)
                if z: return z
    return []

FCACHE = {}
def jfile(p):
    p = p.replace('/workspace/master-betting/', '')
    if p not in FCACHE:
        try:
            FCACHE[p] = None if os.path.basename(p) in ('game_model.py', 'picks.py') else json.load(open(R(p)))
        except Exception: FCACHE[p] = None
    return FCACHE[p]

RECEIPTS = {}
for f in sorted(glob.glob(R('data/real_bets/*.json'))):
    rel = os.path.relpath(f, ROOT); o = jfile(rel)
    if isinstance(o, dict):
        oid = o.get('order_id') or ((o.get('order_ids') or [None])[0] if isinstance(o.get('order_ids'), list) else None)
        t = o.get('market_ticker') or o.get('ticker') or o.get('mve')
        if isinstance(oid, str): RECEIPTS.setdefault(oid, (rel, o))
        if isinstance(t, str): RECEIPTS.setdefault(t, (rel, o))

def legmap(legs):
    m = {}
    for l in legs:
        t = legt(l)
        if t: m[(t, str(l['side']).lower() if l.get('side') else None)] = l
    return m

MKT_RE = re.compile(r'fallback|market.implied|market_price|side_ask|kalshi.mid|no_model|no_admitted|^market$', re.I)

def line_of(t, l):
    v, _ = first(l, ('floor_strike', 'line'))
    if v is not None: return v, 'logged'
    p = t.split('-')
    if len(p) >= 4 and p[-1].isdigit() and 'GAME' not in p[0]: return int(p[-1]) - 0.5, 'ticker_rung_minus_0.5'
    m = re.search(r'(\d+)$', p[-1]) if len(p) == 3 and p[0].endswith(('TOTAL', 'SPREAD')) else None
    if m: return int(m[1]) - 0.5, 'ticker_rung_minus_0.5'
    return None, ''

def label_of(l):
    v, _ = first(l, ('title', 'yes_sub_title', 'leg', 'label', 'sub', 'desc', 'name'), sstr)
    if v: return v[:140]
    parts = [str(l[k]) for k in ('who', 'player', 'strike', 'stat') if isinstance(l.get(k), (str, int, float)) and l.get(k) != '']
    return ' '.join(parts)[:140]

def src_ask(l, side):
    v, k = first(l, ('side_ask', 'ask', 'live_ask', 'price', 'market_ask'), prob)
    if v is None and side == 'yes':
        y = pos(l.get('yes_ask'))
        if y: v, k = prob(y / 100 if y > 1 else y), 'yes_ask'
    return v, k

def outcome(res, side):
    return 'void' if res == 'scalar' else ('hit' if res == side else 'miss') if res in ('yes', 'no') else 'unfinalized'

# gather source legs per ticket
SRC = {}
for g in G.values():
    for l in g['legs']:
        if l.get('result') in ('yes', 'no', 'scalar'): RES.setdefault(l['market_ticker'], l['result'])
for t in ALL:
    maps = []
    for ps in (G.get(t) or {}).get('placement_sources') or []:
        n = ps['name']
        if '.jsonl#' in n:
            i = int(n.rsplit('#', 1)[1]); o = rows[i] if i < len(rows) else None
        else: o = jfile(n)
        maps.append(legmap(find_legs(o)))
    for r in P[t]:
        if isinstance(r.get('legs'), list): maps.append(legmap(find_legs(r['legs'])))
        if isinstance(r.get('legs_file'), str): maps.append(legmap(find_legs(jfile(r['legs_file']))))
        rc = RECEIPTS.get(r.get('order_id')) or RECEIPTS.get(t)
        if rc: maps.append(legmap(find_legs(rc[1])))
    SRC[t] = [m for m in maps if m]
fetch_settlements([k[0] for t in ALL if t not in G and t in CL and SRC[t] for k in SRC[t][0]], RES)

TIME_K = ('placed_at', 'ts_pt', 'placed_pt', 'fill_ts_utc', 'fill_time_utc', 'executed_ts', 'created_time', 'filled_at', 'ts')
STAKE_K = ('actual_allin_cost', 'stake_allin', 'all_in', 'allin', 'total_cost', 'stake')
MOD_K = ('model_joint', 'model_joint_p', 'joint_model', 'raw_joint')  # bare ticket-level 'model_p' is a per-leg figure on multi-leg rows
CAL_K = ('cal_joint_corrected', 'cal_joint', 'cal_joint_p', 'cal_hit_prob', 'joint_calibrated', 'joint_shrunk')

def pick(rs, keys, fn=prob):
    for k in keys:
        for r in rs:
            v = fn(r.get(k))
            if v is not None: return v, k
    return None, ''

bets, legs_out, skipped = [], [], []
for t in ALL:
    pl = P[t]; place = []
    for r in pl:
        rc = RECEIPTS.get(r.get('order_id')) or (RECEIPTS.get(t) if len(pl) == 1 else None)
        place.append({**rc[1], **{k: v for k, v in r.items() if v is not None}} if rc else r)
    place.sort(key=lambda r: (r.get('event') == 'accept_fill_reconstructed' or 'extrafill' in str(r.get('ref_id')), 'posted_mult' not in r))
    ss, cc, g = S.get(t, []), CL.get(t, []), G.get(t)
    if not ss and not cc and pl and all(r.get('status') == 'resting' for r in pl):
        skipped.append(t); continue
    fin = None
    if cc: fin = cc[-1]
    elif ss: fin = next((r for r in reversed(ss) if num(r.get('pnl')) is not None), ss[-1])
    times = [d for r in pl + place for d in [next((ts(r.get(k)) for k in TIME_K if ts(r.get(k))), None)] if d]
    placed = min(times) if times else None
    # unique fills
    fills = {}
    for r in pl: fills[(r.get('order_id') or r['_i'])] = r
    if fin is not None:
        stake = num(fin.get('stake')); pnl = num(fin.get('pnl')); rev = num(fin.get('revenue'))
        contracts = first(fin, ('max_payout', 'payout_if_won', 'contracts'), pos)[0]
        if contracts is None and t in RECON: contracts = pos(RECON[t].get('api_contracts'))
        if contracts is None:
            cs = [first(r, ('contracts', 'max_payout'), pos)[0] for r in fills.values()]
            contracts = sum(cs) if cs and all(cs) else None
    else:
        stake = sum(first(r, STAKE_K, pos)[0] or 0 for r in fills.values()) or None
        cs = [first(r, ('contracts', 'max_payout'), pos)[0] for r in fills.values()]
        contracts = sum(cs) if cs and all(cs) else None
        pnl = rev = None
    done = ts(fin.get('closed_time') or fin.get('settled_time')) if fin else None
    if cc: status, result = 'closed_early', 'cashed_out'
    elif ss:
        status = 'settled'
        result = 'partial_payout_scalar' if fin.get('result') == 'scalar' else 'won' if fin.get('won') else 'lost'
    else:
        lv = LV.get(t, {})
        status = 'open'
        result = 'lost_pending_settlement' if lv.get('status') == 'lost' else ('won_pending_settlement' if lv.get('status') == 'won' else 'pending')

    # ---- legs
    def lookup(lt, side):
        for m in SRC[t]:
            l = m.get((lt, side)) or (m.get((lt, None)) if side == 'yes' else None)
            if l: return l
        return {}
    my = []
    if g:
        base = [(l['market_ticker'], l['side'], l['outcome'], l) for l in g['legs']]
    else:
        m = SRC[t][0] if SRC[t] else {}
        base = [(k[0], k[1] or 'yes', outcome(RES.get(k[0]) if status != 'open' else None, k[1] or 'yes'), None) for k in m]
    for lt, side, out, l in base:
        s = lookup(lt, side)
        if l is not None:
            ask = prob(l.get('side_ask'))
            askk = (l.get('model_fields_from') or {}).get('side_ask', '').rsplit(':', 1)[-1] if ask is not None else ''
            alt = l.get('placement_p_alt') or {}
            mp, mk = first({'model_p': l.get('model_p'), **alt}, ('model_p', 'model', 'p', 'hit_prob', 'raw_p'), prob)
            cp, ck = first(l, ('cal_use', 'p_cal', 'p_adj'), prob)
            msrc = sstr(l.get('model_source')) or first(s, ('model_source', 'p_source', 'probability_source', 'prob_source'), sstr)[0] or ''
            if l.get('p_cal_ask_fallback'): cp, ck = None, ''
        else:
            ask, askk = src_ask(s, side)
            mp, mk = first(s, ('model_p', 'model', 'p', 'hit_prob', 'raw_p'), prob)
            cp, ck = first(s, ('cal_use', 'p_cal', 'cal_p', 'p_adj'), prob)
            msrc = first(s, ('model_source', 'p_source', 'probability_source', 'prob_source'), sstr)[0] or ''
        fb = s.get('has_model') is False or s.get('market_fallback') is True or bool(MKT_RE.search(msrc))
        if cp is not None and ask is not None and abs(cp - ask) < 1e-9: cp, ck = None, ''
        if fb: cp, ck = None, ''
        ln, lsrc = line_of(lt, s)
        my.append(dict(ticket_id=t, sport=sport_of(lt), game_date_et=tdate(lt), event=gcode(lt), market=lt, series=lt.split('-')[0],
                       label=label_of(s), side=side, line=ln, line_source=lsrc, kalshi_price=ask, price_field=askk or '',
                       model_p=mp, model_p_field=mk or '', model_source=msrc[:100], market_fallback=int(fb and mp is not None),
                       cal_p=cp, cal_p_field=ck or '', result=out,
                       in_research_holdout=int((tdate(lt) or '') > CUTOFF)))
    legs_out += my

    sc = Counter(x['sport'] for x in my)
    nlegs = len(my) or int(pick(place + ss, ('n_legs', 'leg_count', 'size'), pos)[0] or 0) or None
    fm = contracts / stake if contracts and stake else None
    a = AUD.get(t)
    q, qb = None, ''
    if a and pos(a.get('posted_mult')): q, qb = a['posted_mult'], 'execution_audit'
    if q is None: q, qb = pick(CORR[t] + place + ss, ('posted_mult', 'fair_mult'), pos)
    if q is None:
        j, k = pick(place, ('ask_joint', 'prod_ask'), prob)
        if j: q, qb = 1 / j, '1/' + k
    if q is None:
        for r in pl:
            b = BF.get(r['_i'])
            if b and pos(b.get('posted_mult')) and (b.get('id') in (None, r.get('id'))): q, qb = b['posted_mult'], 'backfill'; break
    if q is None and len(my) > 1 and all(x['kalshi_price'] and x['kalshi_price'] < 1 for x in my):
        q, qb = 1 / math.prod(x['kalshi_price'] for x in my), 'product_of_leg_prices'
    ff = fm / q if fm and q else None
    credible = '' if ff is None else int(bool(a.get('credible', True)) if a else ff <= 1.5)
    mp, mk = pick(CORR[t] + place, MOD_K)
    if mp is None and nlegs == 1: mp, mk = pick(place, ('model_p',))
    lprod = math.prod(x['model_p'] for x in my) if my and all(x['model_p'] is not None and not x['market_fallback'] for x in my) else None
    cp, ck = pick(CORR[t] + place, CAL_K)
    srcn = pick(pl, ('source',), sstr)[0] or ''
    if not pl or 'backfill' in srcn or 'outside' in srcn or 'Results & Grading' in srcn or '/portfolio' in srcn or pl[0].get('event') == 'accept_fill_reconstructed' or pl[0].get('untracked_fill'):
        origin = 'reconstructed_or_manual'
    else: origin = 'logged_at_placement'
    tag = re.sub(r'(?i)blaine', 'owner', pick(place + ss + cc, ('ticket', 'ticket_id', 'tag'), lambda v: v if sstr(v) and not v.startswith('real:') else None)[0] or '')
    verdict = pick(place + ss + cc, ('prebet_audit_verdict',), sstr)[0] or ''
    ing = any(r.get('in_game') is True or r.get('kind') == 'in-game' or r.get('live_in_game') is True or r.get('live_ingame') is True for r in place)
    gd = sorted(x['game_date_et'] for x in my if x['game_date_et'])
    slate = pick(place + ss + cc, ('slate_date',), sstr)[0] or (fpt(placed)[:10] if placed else (gd[-1] if gd else fpt(done)[:10]))
    lc = Counter(x['result'] for x in my)
    bets.append(dict(placed_at_pt=fpt(placed), bet_date_pt=slate, ticket_id=t, tag=tag, venue='kalshi', origin=origin,
                     sports='|'.join(f'{k}:{v}' for k, v in sc.most_common()), n_legs=nlegs, n_fills=len(fills) or None,
                     stake_usd=stake, contracts=contracts, target_multiple=pick(CORR[t] + place, ('target_multiple',), pos)[0],
                     quoted_multiple=q, quoted_basis=qb, filled_multiple=fm,
                     quoted_payout_usd=q * stake if q and stake else None, filled_payout_usd=contracts,
                     model_prob=mp, model_prob_field=mk, leg_model_p_product=lprod, cal_prob=cp, cal_prob_field=ck,
                     fair_prob=1 / q if q else None, fill_fair=ff, fill_fair_credible=credible,
                     placed_in_game=int(ing), prebet_verdict=verdict,
                     status=status, result=result, closed_at_pt=fpt(done), received_usd=rev, pnl_usd=pnl,
                     legs_hit=lc['hit'] if my and status != 'open' else None, legs_miss=lc['miss'] if my and status != 'open' else None,
                     legs_void=lc['void'] if my and status != 'open' else None, legs_unfinalized=lc['unfinalized'] if my and status != 'open' else None,
                     final_market_result=(ss[-1].get('result') if ss else '')))

META['unfilled_resting_orders_excluded'] = len(skipped)
# Dabble: only entries with recorded dollars. Sequential ids; original entry ids are not exported.
dl = R('research/dabble_tracking/results_ledger.csv')
if os.path.exists(dl):
    for i, r in enumerate(sorted(csv.DictReader(open(dl)), key=lambda r: (r['date'], r['settled_at_pt'], r['entry_id'])), 1):
        st, pr, mu = num(r['stake']), num(r['profit']), num(r['mult'])
        bets.append(dict(placed_at_pt='', bet_date_pt=r['date'], ticket_id=f'DABBLE-{i:02d}', venue='dabble', origin='dabble_results_ledger',
                         n_legs=num(r['picks']), stake_usd=st, filled_multiple=mu, filled_payout_usd=st * mu, status='settled',
                         result='push' if pr == 0 else 'won' if pr > 0 else ('lost_partial_payout' if num(r['payout']) else 'lost'),
                         closed_at_pt=fpt(ts(r['settled_at_pt'])), received_usd=num(r['payout']), pnl_usd=pr, legs_miss=num(r['misses'])))

B = pd.DataFrame(bets).sort_values(['bet_date_pt', 'placed_at_pt', 'ticket_id']).reset_index(drop=True)
L = pd.DataFrame(legs_out)
money = ['stake_usd', 'received_usd', 'pnl_usd']
for c in money + ['contracts']: B[c] = B[c].astype(float).round(4)
for c in ['quoted_multiple', 'filled_multiple', 'quoted_payout_usd', 'filled_payout_usd']: B[c] = B[c].astype(float).round(2)
B['fill_fair'] = B['fill_fair'].astype(float).round(4)
for c in ['n_legs', 'n_fills', 'placed_in_game', 'legs_hit', 'legs_miss', 'legs_void', 'legs_unfinalized']: B[c] = B[c].astype('Int64')
k = B[(B.venue == 'kalshi') & B.pnl_usd.notna()]
assert ((k.received_usd - k.stake_usd - k.pnl_usd).abs() < 0.02).all(), 'pnl reconciliation failed'
assert B.ticket_id.is_unique
B.to_csv(O('bets.csv'), index=False, float_format='%.8g')
Lk = L.merge(B[['ticket_id', 'bet_date_pt', 'placed_at_pt', 'placed_in_game']], on='ticket_id')
Lk = Lk.sort_values(['bet_date_pt', 'placed_at_pt', 'ticket_id', 'market'], kind='stable')
dec = Lk.result.isin(['hit', 'miss'])
Lk['model_ok'] = Lk.model_p.notna() & (Lk.market_fallback == 0)
# one row per distinct (market, side, ticket-independent): earliest placement that recorded the field
Lk['y'] = (Lk.result == 'hit').astype(float)
def drop_dups(df): return df.drop_duplicates(['market', 'side'], keep='first')
for c in ('model_p', 'cal_p'): Lk[c] = Lk[c].round(6)
Lk.drop(columns=['model_ok', 'y', 'placed_at_pt', 'placed_in_game']).to_csv(O('bet_legs.csv'), index=False)

# ------------------------------------------------------------------ pnl
x = B[B.pnl_usd.notna()].copy()
x['win'] = x.result.eq('won'); x['loss'] = x.result.str.startswith('lost'); x['co'] = x.result.eq('cashed_out')
parts = []
for v, d in [('kalshi', x[x.venue == 'kalshi']), ('dabble', x[x.venue == 'dabble']), ('all', x)]:
    g = d.groupby('bet_date_pt').agg(tickets=('ticket_id', 'size'), won=('win', 'sum'), lost=('loss', 'sum'), cashed_out=('co', 'sum'),
                                      staked_usd=('stake_usd', 'sum'), received_usd=('received_usd', 'sum'), pnl_usd=('pnl_usd', 'sum')).reset_index()
    g['other'] = g.tickets - g.won - g.lost - g.cashed_out
    g.insert(0, 'venue', v)
    g['cum_staked_usd'] = g.staked_usd.cumsum(); g['cum_pnl_usd'] = g.pnl_usd.cumsum(); g['cum_roi'] = g.cum_pnl_usd / g.cum_staked_usd
    g['open_tickets_excluded'] = g.bet_date_pt.map(B[(B.status == 'open') & ((B.venue == v) | (v == 'all'))].groupby('bet_date_pt').size()).fillna(0).astype(int)
    g['roi'] = g.pnl_usd / g.staked_usd
    parts.append(g)
pd.concat(parts)[['venue', 'bet_date_pt', 'tickets', 'won', 'lost', 'cashed_out', 'other', 'staked_usd', 'received_usd', 'pnl_usd', 'roi',
                  'cum_staked_usd', 'cum_pnl_usd', 'cum_roi', 'open_tickets_excluded']].round(4).to_csv(O('pnl_summary.csv'), index=False)

# ------------------------------------------------------------------ stats helpers
def wilson(h, n, z=1.959964):
    if n == 0: return (np.nan, np.nan)
    p = h / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - w), min(1, c + w)

def cl_ci(num_, den, cl):
    """95% interval for sum(num)/sum(den) with cluster-robust SE (ratio estimator)."""
    inv = pd.factorize(np.asarray(cl))[0]
    a = np.bincount(inv, np.asarray(num_, float)); b = np.bincount(inv, np.asarray(den, float))
    G_ = len(a); tot = b.sum(); r = a.sum() / tot
    if G_ < 5: return np.nan, np.nan, np.nan
    se = math.sqrt(((a - r * b) ** 2).sum() * G_ / (G_ - 1)) / tot
    return r - 1.96 * se, r + 1.96 * se, (r / se if se > 0 else np.nan)

# Cluster SEs collapse when (nearly) every outcome is identical; suppressed when the rarer outcome has < 10 cases.
MIN_RARE = 10
def rare(y): y = np.asarray(y); return min(y.sum(), len(y) - y.sum()) >= MIN_RARE
def widest(num_, den, g, day, ok=True):
    if not ok: return np.nan, np.nan, np.nan
    a, b = cl_ci(num_, den, g), cl_ci(num_, den, day)
    c = [z for z in (a, b) if not math.isnan(z[0])]
    if not c: return np.nan, np.nan, np.nan
    return max(c, key=lambda z: z[1] - z[0])

CAL_EDGES = [0, .05, .1, .2, .3, .4, .5, .6, .7, .75, .8, .85, .9, .95, .97, .99, 1.0000001]
def edges_label(e, i): return f'{e[i]*100:g}-{min(e[i+1],1)*100:g}'

def calib(df, dataset, kind, pred, cluster='game'):
    """df: sport, game, date, p, y, [mkt]."""
    df = df[df.p.notna()].copy()
    df['b'] = np.clip(np.searchsorted(CAL_EDGES, df.p.round(6), side='right') - 1, 0, len(CAL_EDGES) - 2)
    out = []
    for sp, d in df.groupby('sport'):
        for b, z in [*d.groupby('b'), ('ALL', d)]:
            n, h = len(z), int(z.y.sum()); lo, hi = wilson(h, n)
            one = np.ones(n)
            clo, chi, _ = widest(z.y, one, z[cluster], z.date, rare(z.y))
            dlo, dhi, dt = widest(z.y - z.p, one, z[cluster], z.date, rare(z.y))
            o = dict(dataset=dataset, data_kind=kind, predictor=pred, sport=sp,
                     bucket='ALL' if b == 'ALL' else edges_label(CAL_EDGES, b), bucket_lo=np.nan if b == 'ALL' else CAL_EDGES[b],
                     n=n, hits=h, n_games=z[cluster].nunique(), n_days=z.date.nunique(), first_date=z.date.min(), last_date=z.date.max(),
                     mean_pred=z.p.mean(), hit_rate=h / n, wilson_lo=lo, wilson_hi=hi,
                     cluster_lo=max(0, clo) if clo == clo else np.nan, cluster_hi=min(1, chi) if chi == chi else np.nan,
                     diff=h / n - z.p.mean(), diff_cluster_lo=dlo, diff_cluster_hi=dhi, brier=((z.p - z.y) ** 2).mean())
            if 'mkt' in z:
                w = z[z.mkt.notna()]
                o.update(n_with_mkt=len(w), mkt_mean=w.mkt.mean() if len(w) else np.nan,
                         brier_model_same_rows=((w.p - w.y) ** 2).mean() if len(w) else np.nan,
                         brier_mkt_same_rows=((w.mkt - w.y) ** 2).mean() if len(w) else np.nan)
                if b == 'ALL' and len(w) > 20:
                    o['brier_gain_lo'], o['brier_gain_hi'], o['brier_gain_t'] = widest(((w.mkt - w.y) ** 2 - (w.p - w.y) ** 2), np.ones(len(w)), w[cluster], w.date)
            out.append(o)
    return out

cal = []
base = Lk[dec & (Lk.placed_in_game == 0)].copy()
base['game'] = base.sport + '|' + base.event; base['date'] = base.game_date_et; base['mkt'] = base.kalshi_price
META['real_legs'] = dict(total=len(L), by_result=L.result.value_counts().to_dict(), with_model_p=int(L.model_p.notna().sum()),
                         model_p_flagged_fallback=int(L.market_fallback.sum()), with_price=int(L.kalshi_price.notna().sum()),
                         model_p_equals_price=int(((L.model_p - L.kalshi_price).abs() < 1e-6).sum()),
                         distinct_decided_pregame=len(drop_dups(base)), in_game_or_undecided_excluded=int(len(Lk) - len(base)))
for col, mask, name in [('model_p', base.model_ok, 'model_p'), ('cal_p', base.cal_p.notna(), 'cal_p'), ('kalshi_price', base.kalshi_price.notna(), 'kalshi_price')]:
    d = drop_dups(base[mask]).assign(p=lambda z: z[col])
    if col == 'kalshi_price': d = d.drop(columns='mkt')
    cal += calib(d, 'real_bet_legs', 'REAL_MONEY', name)
    if col == 'model_p':
        cal += calib(d[d.date <= CUTOFF], 'real_bet_legs_le_' + CUTOFF, 'REAL_MONEY', name)

# ------------------------------------------------------------------ quotes: one pregame quote per Kalshi contract
import duckdb
files = [f for f in sorted(glob.glob(R('research/model_continuous/quote_time_log/log/snap_*.parquet')))
         if os.path.basename(f) < 'snap_20261227T0900Z']
con = duckdb.connect(); con.execute("SET memory_limit='1000MB'; SET threads=2; SET preserve_insertion_order=false")
con.execute(f"""CREATE TABLE q AS SELECT snapshot_ts_utc, sport, series, market_type, ticker, game_key, game_start_utc, start_source,
 minutes_to_tip, yes_bid, yes_ask, yes_ask_size, volume, model_p_raw, model_source
 FROM read_parquet({files!r}, union_by_name=true) WHERE side='yes' AND pregame AND NOT ticker LIKE '%PROT%'""")
Q = con.execute("""SELECT * FROM q WHERE minutes_to_tip BETWEEN 15 AND 180
 QUALIFY row_number() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) = 1""").df()
allq = pd.Series([t for (t,) in con.execute('SELECT DISTINCT ticker FROM q').fetchall()])
con.close()
n_all = int((allq.map(tdate) <= CUTOFF).sum())
Q['date'] = Q.ticker.map(tdate); Q = Q[Q.date <= CUTOFF].copy()
fetch_settlements(Q.ticker, RES)
Q['result'] = Q.ticker.map(RES).fillna('missing')
META['quotes'] = dict(files=len(files), contracts_logged=n_all, with_quote_in_window=len(Q), results=Q.result.value_counts().to_dict(),
                      missing_by_sport=Q[Q.result == 'missing'].sport.value_counts().to_dict())
Q['valid'] = (Q.yes_bid > 0) & (Q.yes_ask < 1) & (Q.yes_ask >= Q.yes_bid)
dec_q = Q.result.isin(['yes', 'no'])
META['quotes']['invalid_one_sided'] = int((dec_q & ~Q.valid).sum())
META['quotes']['wide_spread_gt_10c'] = int((dec_q & Q.valid & (Q.yes_ask - Q.yes_bid > 0.1001)).sum())
Q['y'] = np.where(dec_q, (Q.result == 'yes').astype(float), np.nan)

C = pd.read_parquet(R('research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
C = C[C.horizon == 'last'].drop_duplicates('ticker').copy()
C['date'] = C.ticker.map(tdate); C = C[C.date <= CUTOFF]
C['sport'] = C.ticker.map(sport_of); C['game_key'] = C.sport + '|' + C.game_id.astype(str)
C['market_type'] = np.where(C.series.str.endswith('GAME'), 'moneyline', np.where(C.series.str.endswith('SPREAD'), 'spread', 'total'))
C['snapshot_ts_utc'] = C.candle_end_utc; C['game_start_utc'] = C.scheduled_start_utc
C['minutes_to_tip'] = (pd.to_datetime(C.scheduled_start_utc, utc=True, format='ISO8601') - pd.to_datetime(C.candle_end_utc, utc=True, format='ISO8601')).dt.total_seconds() / 60
C['start_source'] = 'espn_schedule'
META['college'] = dict(contracts=len(C), results=C.result.fillna('missing').value_counts().to_dict())
C['valid'] = (C.yes_bid > 0) & (C.yes_ask < 1) & (C.yes_ask >= C.yes_bid)
dc = C.result.isin(['yes', 'no'])
META['college']['invalid_one_sided'] = int((dc & ~C.valid).sum())
META['college']['wide_spread_gt_10c'] = int((dc & C.valid & (C.yes_ask - C.yes_bid > 0.1001)).sum())
C['y'] = np.where(dc, (C.result == 'yes').astype(float), np.nan)
C['result'] = C.result.fillna('missing')
assert not set(C.ticker) & set(Q.ticker)

COLS = ['dataset', 'sport', 'market_type', 'ticker', 'game_key', 'date',
        'minutes_to_tip', 'yes_bid', 'yes_ask', 'yes_ask_size', 'result', 'in_sample']
K = pd.concat([Q.assign(dataset='live_quotes_dec2026'), C.assign(dataset='college_candles_hist')], ignore_index=True)
K['spread'] = (K.yes_ask - K.yes_bid).round(4)
K['in_sample'] = (K.y.notna() & K.valid & (K.spread <= 0.10)).astype(int)
for c in ('minutes_to_tip', 'model_p_raw'): K[c] = K[c].round(6 if c == 'model_p_raw' else 1)
K.sort_values(['dataset', 'sport', 'date', 'ticker'])[COLS + ['model_p_raw', 'model_source']].rename(
    columns={'date': 'game_date_et', 'snapshot_ts_utc': 'quote_ts_utc', 'model_p_raw': 'yes_model_p'}).to_csv(O('kalshi_contracts.csv'), index=False)

# ------------------------------------------------------------------ paper calibration
F = Q[Q.y.notna() & Q.model_p_raw.notna()].copy()
F['mkt'] = np.where(F.valid & (F.yes_ask - F.yes_bid <= 0.1001), (F.yes_bid + F.yes_ask) / 2, np.nan)
fa = F.model_p_raw >= 0.5  # one observation per contract: the side the model favours
F2 = pd.DataFrame(dict(sport=F.sport, game=F.game_key, date=F.date, p=np.where(fa, F.model_p_raw, 1 - F.model_p_raw),
                       y=np.where(fa, F.y, 1 - F.y), mkt=np.where(fa, F.mkt, 1 - F.mkt)))
cal += calib(F2, 'quote_time_log_favored_side', 'PAPER', 'model_p')

db = ro('data/master.db')
Fc = pd.read_sql_query("""SELECT id, model, league, event_id, player, market, line, prob, nv_prob, locked_at, start_utc, y
 FROM forecasts WHERE status='graded' AND y IN (0,1) AND start_utc < '2026-12-27T05:00:00'""", db)
db.close()
st_ = pd.to_datetime(Fc.start_utc, utc=True, format='ISO8601'); lk = pd.to_datetime(Fc.locked_at, utc=True, format='ISO8601')
Fc['date'] = st_.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
n0 = len(Fc); Fc = Fc[(lk <= st_) & (Fc.date <= CUTOFF)].copy()
META['forecasts'] = dict(after_tip_dropped=n0 - len(Fc), pregame_rows=len(Fc))
Fc['sport'] = Fc.league.str.upper(); Fc['game'] = Fc.sport + '|' + Fc.event_id.astype(str)
Fc.rename(columns={'prob': 'model_p_over', 'nv_prob': 'market_novig_p_over', 'y': 'over_hit', 'date': 'game_date_et'}).drop(columns=['league', 'game']) \
    .to_csv(O('paper_forecasts.csv'), index=False, float_format='%.6g')
# one forecast per (event, player, market, line): the most recently locked model
Fd = Fc.sort_values(['locked_at', 'id']).drop_duplicates(['league', 'event_id', 'player', 'market', 'line'], keep='last')
Fd = Fd[(Fd.prob >= 0) & (Fd.prob <= 1)]
cal += calib(Fd.assign(p=Fd.prob, y=Fd.y.astype(float), mkt=Fd.nv_prob.where((Fd.nv_prob > 0) & (Fd.nv_prob < 1))),
             'master_forecasts_over', 'PAPER', 'model_p')

# forward tracker: latest pre-tip snapshot per leg (leg_prob_sidecar is a subset derived from this log)
ft = {}
for _, r in jl('research/forward_tracker/log.jsonl'):
    t = r.get('ticker'); d = tdate(t) if t else None
    if not d or d > CUTOFF: continue
    old = ft.get((t, r.get('side')))
    if old is None or r['logged_at'] > old[1]:
        a_, b_ = ts(r.get('logged_at')), ts(r.get('tip'))
        if a_ and b_ and a_ < b_: ft[(t, r['side'])] = (d, r['logged_at'], r.get('model_p'), r.get('cal_p'), r.get('ask'), r.get('bid'))
fetch_settlements([k[0] for k in ft], RES)
recs = []
for (t, side), (d, la, mp, cp, ask, bid) in ft.items():
    o = outcome(RES.get(t), side); sp = sport_of(t)
    mid = (ask + bid) / 2 if ask is not None and bid is not None and 0 < bid <= ask < 1 and ask - bid <= 0.1001 else np.nan
    recs.append((sp, t, side, sp + '|' + gcode(t), d, la, mp, cp, bid, ask, mid, o))
T = pd.DataFrame(recs, columns=['sport', 'ticker', 'side', 'game', 'date', 'logged_at_pt', 'model_p', 'cal_p', 'bid', 'ask', 'mkt', 'result'])
T.sort_values(['sport', 'date', 'ticker', 'side']).rename(columns={'date': 'game_date_et', 'game': 'game_key', 'mkt': 'mid'}).to_csv(O('paper_forward_tracker.csv'), index=False)
META['forward_tracker'] = T.result.value_counts().to_dict()
T = T[T.result.isin(['hit', 'miss'])].assign(y=lambda z: (z.result == 'hit').astype(float))
cal += calib(T.assign(p=T.model_p), 'forward_tracker', 'PAPER', 'model_p')
cal += calib(T.assign(p=T.cal_p), 'forward_tracker', 'PAPER', 'cal_p')

CAL = pd.DataFrame(cal)
CAL.round(5).to_csv(O('model_calibration.csv'), index=False)

# ------------------------------------------------------------------ Kalshi extremes
# Mirror-symmetric edges on the bid/ask midpoint, in cents.
XE = [0, 1, 3, 5, 10, 15, 30, 50, 70, 85, 90, 95, 97, 99, 100.01]
def xlab(i): return ('99+' if i == len(XE) - 2 else '0-1' if i == 0 else f'{XE[i]:g}-{XE[i+1]:g}')
def fee(p): return 0.07 * p * (1 - p)
def fee100(p): return np.ceil(np.round(0.07 * 100 * p * (1 - p) * 100, 6)) / 100 / 100  # 100-lot, rounded up to the cent

def xrow(z, **kw):
    n, h = len(z), int(z.y.sum()); lo, hi = wilson(h, n); one = np.ones(n)
    cost = z.ask + fee(z.ask); pnl = z.y - cost
    ok = rare(z.y)
    clo, chi, _ = widest(z.y, one, z.game_key, z.date, ok)
    dlo, dhi, dt_ = widest(z.y - z.mid, one, z.game_key, z.date, ok)
    rlo, rhi, rt = widest(pnl, cost, z.game_key, z.date, ok)
    rlo = max(-1, rlo) if rlo == rlo else rlo
    c2 = z.ask + fee100(z.ask)
    return dict(**kw, n=n, hits=h, n_games=z.game_key.nunique(), n_days=z.date.nunique(), first_date=z.date.min(), last_date=z.date.max(),
                mean_mid=z.mid.mean(), mean_ask=z.ask.mean(), mean_spread=(z.ask - z.bid).mean(), hit_rate=h / n, wilson_lo=lo, wilson_hi=hi,
                cluster_lo=max(0, clo) if clo == clo else np.nan, cluster_hi=min(1, chi) if chi == chi else np.nan,
                diff_vs_mid=h / n - z.mid.mean(), diff_cluster_lo=dlo, diff_cluster_hi=dhi, diff_t=dt_,
                gross_ret_at_mid=(z.y - z.mid).sum() / z.mid.sum(), ret_at_ask_no_fee=(z.y - z.ask).sum() / z.ask.sum(),
                net_ret=pnl.sum() / cost.sum(), net_ret_lo=rlo, net_ret_hi=rhi, net_ret_t=rt,
                net_pnl_per_contract=pnl.mean(), net_ret_cent_rounded_100lot=(z.y - c2).sum() / c2.sum(),
                median_minutes_to_tip=z.minutes_to_tip.median())

E = K[(K.in_sample == 1)].copy()
E['mid'] = ((E.yes_bid + E.yes_ask) / 2).round(4)
def yside(e): return e.assign(bid=e.yes_bid, ask=e.yes_ask)
def flip(e):
    return e.assign(bid=(1 - e.yes_ask).round(4), ask=(1 - e.yes_bid).round(4), y=1 - e.y, mid=(1 - e.mid).round(4))
def favored(e):
    # Keep one side per contract (the favourite). For moneylines both teams' contracts mirror each other; keep one per game.
    e = e[e.mid != 0.5]
    e = pd.concat([yside(e[e.mid > .5]), flip(e[e.mid < .5])]).sort_values('ticker')
    return pd.concat([e[e.market_type != 'moneyline'], e[e.market_type == 'moneyline'].drop_duplicates('game_key')])

xo = []
for view, D in [('yes_side', yside(E)), ('favorite_side', favored(E))]:
    D = D.assign(b=np.clip(np.searchsorted(XE, (D.mid * 100).round(2), side='right') - 1, 0, len(XE) - 2))
    for (ds, sp), d in D.groupby(['dataset', 'sport']):
        for b, z in d.groupby('b'):
            xo.append(xrow(z, dataset=ds, view=view, sport=sp, segment='all', bucket=xlab(b), bucket_lo=XE[b] / 100))
        for lab, m in [('HIGH_95+', D.mid.loc[d.index] >= .95), ('ASK_95+', d.ask >= .95), ('ASK_99', d.ask >= .99), ('HIGH_90+', D.mid.loc[d.index] >= .90), ('LOW_<5', D.mid.loc[d.index] < .05),
                       ('LOW_<10', D.mid.loc[d.index] < .10), ('ALL', D.mid.loc[d.index] > -1)]:
            z = d[m]
            if len(z): xo.append(xrow(z, dataset=ds, view=view, sport=sp, segment='all', bucket=lab))
        if view == 'favorite_side':
            hi = d[d.mid >= .95]
            for seg, z in hi.groupby(np.where(hi.market_type.str.startswith('prop'), 'props', 'game_lines')):
                xo.append(xrow(z, dataset=ds, view=view, sport=sp, segment=seg, bucket='HIGH_95+'))
            z = hi[(hi.ask - hi.bid) <= .0201]
            if len(z): xo.append(xrow(z, dataset=ds, view=view, sport=sp, segment='spread<=2c', bucket='HIGH_95+'))
            ds_ = sorted(d.date.unique()); cut = ds_[len(ds_) // 2]
            for seg, z in hi.groupby(np.where(hi.date < cut, 'first_half_of_dates', 'second_half_of_dates')):
                xo.append(xrow(z, dataset=ds, view=view, sport=sp, segment=seg, bucket='HIGH_95+'))
    if view == 'favorite_side':
        for ds, d in D.groupby('dataset'):
            for lab, m in [('HIGH_95+', d.mid >= .95), ('HIGH_90+', d.mid >= .90), ('ASK_95+', d.ask >= .95), ('ASK_99', d.ask >= .99)]:
                xo.append(xrow(d[m], dataset=ds, view=view, sport='POOLED', segment='all', bucket=lab))
    else:
        for ds, d in D.groupby('dataset'):
            for lab, m in [('HIGH_95+', d.mid >= .95), ('LOW_<5', d.mid < .05)]:
                xo.append(xrow(d[m], dataset=ds, view=view, sport='POOLED', segment='all', bucket=lab))
X = pd.DataFrame(xo)
# Benjamini-Hochberg q-values across non-overlapping favorite-side buckets (per sport)
fam = (X.view == 'favorite_side') & X.bucket_lo.notna() & X.diff_t.notna()
pv = np.array([math.erfc(abs(t) / math.sqrt(2)) for t in X.loc[fam, 'diff_t']])
o_ = np.argsort(pv); qv = np.empty_like(pv); m_ = len(pv)
qv[o_] = np.minimum.accumulate((pv[o_] * m_ / np.arange(1, m_ + 1))[::-1])[::-1]
X.loc[fam, 'diff_bh_q'] = np.minimum(qv, 1)
META['bh_family_size'] = m_
X.round(5).to_csv(O('kalshi_extremes_calibration.csv'), index=False)

# ------------------------------------------------------------------ charts
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
def pts(ax, d, xcol, color, label, marker='o', nmin=20):
    d = d[(d.n >= nmin) & d.bucket_lo.notna()]
    if not len(d): return
    err = np.vstack([(d.hit_rate - d.wilson_lo).clip(lower=0), (d.wilson_hi - d.hit_rate).clip(lower=0)])
    ax.errorbar(d[xcol], d.hit_rate, yerr=err, fmt=marker + '-', ms=4, lw=1, capsize=2, color=color, label=label, alpha=.9)
sports = ['NBA', 'NHL', 'NFL', 'NCAAB']
fig, axs = plt.subplots(2, 4, figsize=(17, 8.6))
series = [('real_bet_legs', 'model_p', '#d62728', 'REAL MONEY legs: model_p', 'o'),
          ('quote_time_log_favored_side', 'model_p', '#1f77b4', 'PAPER quote log (Dec 2026)', 's'),
          ('master_forecasts_over', 'model_p', '#2ca02c', 'PAPER locked over forecasts', '^')]
for j, sp in enumerate(sports):
    for i, lim in enumerate([(0, 1), (.78, 1.005)]):
        ax = axs[i, j]; ax.plot([0, 1], [0, 1], 'k--', lw=.8)
        for ds, pr, c, lab, mk in series:
            pts(ax, CAL[(CAL.dataset == ds) & (CAL.predictor == pr) & (CAL.sport == sp)], 'mean_pred', c, lab, mk)
        ax.set_xlim(*lim); ax.set_ylim(*lim); ax.grid(alpha=.25)
        ns = '; '.join(f"{CAL[(CAL.dataset == ds) & (CAL.predictor == pr) & (CAL.sport == sp) & (CAL.bucket == 'ALL')].n.sum():,}" for ds, pr, *_ in series)
        ax.set_title(f'{sp} (n red; blue; green = {ns})' if i == 0 else f'{sp}: zoom >= 80%', fontsize=9.5)
        ax.set_xlabel('mean predicted probability')
        if j == 0: ax.set_ylabel('actual hit rate')
h, l = [], []
for ax in axs.flat:
    for hh, ll in zip(*ax.get_legend_handles_labels()):
        if ll not in l: h.append(hh); l.append(ll)
fig.legend(h, l, loc='lower center', ncol=3, frameon=False)
fig.suptitle('Model calibration. Bars: Wilson 95% CI (assumes independence, so too narrow). Buckets with n < 20 hidden. Paper sets use games through 2026-12-26.', fontsize=11)
fig.tight_layout(rect=(0, .04, 1, .96)); fig.savefig(O('model_calibration.png'), dpi=110); plt.close(fig)

Fv = X[(X.view == 'favorite_side') & (X.segment == 'all') & X.bucket_lo.notna()]
keys = list(Fv.groupby(['dataset', 'sport'], sort=False).groups)
keys = sorted(keys, key=lambda z: (z[0] != 'live_quotes_dec2026', z[1]))
fig, axs = plt.subplots(2, len(keys), figsize=(3.6 * len(keys), 8.4), sharey='row')
for j, (ds, sp) in enumerate(keys):
    d = Fv[(Fv.dataset == ds) & (Fv.sport == sp) & (Fv.bucket_lo >= .85)].sort_values('bucket_lo')
    meta = X[(X.dataset == ds) & (X.sport == sp) & (X.view == 'favorite_side') & (X.bucket == 'ALL')].iloc[0]
    xx = np.arange(len(d)); ax = axs[0, j]
    lo, hi = d.diff_cluster_lo, d.diff_cluster_hi
    ax.bar(xx, d.diff_vs_mid * 100, color=np.where(d.diff_vs_mid > 0, '#2ca02c', '#d62728'), alpha=.75)
    ax.vlines(xx, lo * 100, hi * 100, color='k', lw=1); ax.axhline(0, color='k', lw=.8)
    ax.set_xticks(xx, [f'{b}\nn={n}' for b, n in zip(d.bucket, d.n)], fontsize=7.5)
    ax.set_title(f"{sp} {'live quotes' if ds.startswith('live') else 'hist. candles'}\n{meta.first_date} to {meta.last_date}", fontsize=9)
    ax = axs[1, j]
    ax.bar(xx, d.net_ret * 100, color='#4c72b0', alpha=.8); ax.axhline(0, color='k', lw=.8)
    ok = d.net_ret_lo.notna(); ax.vlines(xx[ok], d.net_ret_lo[ok] * 100, d.net_ret_hi[ok] * 100, color='k', lw=1)
    ax.set_xticks(xx, list(d.bucket), fontsize=8); ax.set_xlabel('mid price of favorite (c)')
axs[0, 0].set_ylabel('hit rate minus mid price (pp)\n>0: favorite underpriced')
axs[1, 0].set_ylabel('net return buying at ask + fee (%)')
for ax in axs[0]: ax.set_ylim(-8.5, 6)
for ax in axs[1]: ax.set_ylim(-9, 6.5)
fig.suptitle('Kalshi favorites before game start: one observation per contract. Bars: 95% CI, wider of game-/date-clustered (hidden when <10 rare outcomes). Games through 2026-12-26.', fontsize=11)
fig.tight_layout(rect=(0, 0, 1, .96)); fig.savefig(O('kalshi_extremes_calibration.png'), dpi=110); plt.close(fig)

json.dump(META, open(O('build_meta.json'), 'w'), indent=1, default=int)
print(json.dumps(META, indent=1, default=int))
