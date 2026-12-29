#!/usr/bin/env python3
"""Exp 298/299/300 shared loader. PAPER, read-only. leg_grades rows are NEVER read. Sides lower-cased.
Placed tickets+legs: exp258_noLG_loader.clean_latest(); placement time: earliest of placed_at / fill_time_utc / accept_ts_utc / fill_ts_utc / executed_ts / ts_pt / receipt ts_pt / hist_fills buy (ledgered_at excluded)."""
import os, sys, json, glob, re, datetime as dt, collections
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '../..'))
sys.path.insert(0, H); sys.path.insert(0, os.path.join(ROOT, 'research', 'bugs')); sys.dont_write_bytecode = True
PT = dt.timezone(dt.timedelta(hours=-8))
def ep(s):
    s = str(s).replace('Z', '+00:00'); d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None: d = d.replace(tzinfo=PT)
    return d.timestamp()
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
def tdate(t):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', t)
    if not m or m.group(2) not in MON: return None
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
def event_of(t): return t.split('-')[1] if t.count('-') >= 1 else t
def placement_times():
    T = collections.defaultdict(list)
    def add(k, v):
        if k and str(k).startswith('KXMVE') and v:
            try: T[k].append(ep(v))
            except Exception: pass
    for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')):
        if not l.strip(): continue
        r = json.loads(l)
        if r.get('row_type') == 'leg_grades': continue
        for k in (r.get('market_ticker'), r.get('ticker'), r.get('mve')):
            for f in ('placed_at', 'ts_pt', 'fill_time_utc', 'accept_ts_utc', 'fill_ts_utc', 'executed_ts'):
                if r.get(f): add(k, r[f])
    for f in glob.glob(os.path.join(ROOT, 'data', 'real_bets', '*.json')):
        try: d = json.load(open(f))
        except Exception: continue
        if isinstance(d, dict) and d.get('ts_pt'): add(d.get('ticker') or d.get('mve'), d['ts_pt'])
    for x in json.load(open(os.path.join(ROOT, 'research', 'risk', 'raw_historical', 'hist_fills.json'))):
        if x.get('action') == 'buy': add(x['market_ticker'], x['created_time'])
    return {k: min(v) for k, v in T.items() if v}
def placed_universe():
    import exp258_noLG_loader as L
    lat = L.clean_latest(); P = placement_times(); out = []
    for tk, v in lat.items():
        if tk not in P: continue
        for g in v['legs']:
            out.append(dict(ticket=tk, leg=g['market_ticker'], side=g['side'].lower(), series=g['series'], outcome=g['outcome'], receipt_ask=g['side_ask'], placed_ts=P[tk], src=v['src'], ticket_nlegs=len(v['legs'])))
    return out
def fee(a): return 0.07 * a * (1 - a)
