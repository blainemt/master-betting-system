#!/usr/bin/env python3
"""Exp 147 (structural large-parlay tests, Blaine 10:29 PM PT Dec 2 via Grok Bot) -- BUILD step.
PAPER / READ-ONLY / OFFLINE. No RFQ, no order, no network call: reads only caches already on disk.
Rebuilds Exp 130's per-ticket leg table (same book: exp67_idea104_tickets.json settled, non-barred, 703 tickets; same leg-ask rule:
last 1-min candle within 30 min before first buy fill; same caches) and ADDS each leg's own settlement
(result yes/no/scalar, settlement_value_dollars -> value of OUR side) and the combo's own settlement value.
Also builds the barred Nov 28-29 book separately (show-only).
Output: exp147_ticket_legs.json"""
import os, sys, json, math, collections, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
C = '/workspace/exp130_win_autopsy/cache'; S2 = '/workspace/scratch/market_scout_2026-12-01/sweep2_cache'
SW = '/workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json'
def J(p): return json.load(open(p))
def mk(t):
    for fp in (os.path.join(S2, 'combo_' + t + '.json'), os.path.join(S2, 'leg_' + t + '.json'), os.path.join(C, 'mkt_' + t + '.json')):
        if os.path.exists(fp):
            d = J(fp)
            if d and 'market' in d: return d['market']
    return None
def cdl(t, ts):
    for fp in (os.path.join(C, f'cdl_{t}_{ts}.json'), os.path.join(S2, f'cdl_{t}_{ts}.json')):
        if os.path.exists(fp): return J(fp)
    return None
def ask_bid_from(c, side):
    """returns (ask, bid) of OUR side from the last candle with values"""
    for cd in reversed((c or {}).get('candlesticks', []) or []):
        ya = cd.get('yes_ask') or {}; yb = cd.get('yes_bid') or {}
        yac = ya.get('close_dollars', ya.get('close')); ybc = yb.get('close_dollars', yb.get('close'))
        def f(v):
            if v is None: return None
            v = float(v); v = v / 100 if v > 1 else v
            return v if 0 < v < 1 else None
        yac, ybc = f(yac), f(ybc)
        if side == 'yes' and yac is not None: return yac, ybc
        if side == 'no' and ybc is not None: return 1 - ybc, (1 - yac if yac is not None else None)
    return None, None
import datetime as dt
def iso(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def side_value(lm, side):
    if not lm: return None, None
    res = lm.get('result'); sv = lm.get('settlement_value_dollars')
    if res in ('yes', 'no'):
        y = 1.0 if res == 'yes' else 0.0
    elif res == 'scalar' and sv is not None:
        y = float(sv)
    else:
        return None, res
    return (y if side == 'yes' else 1 - y), res
tk = J(os.path.join(R, 'research/strategy_lab/exp67_idea104_tickets.json'))
first = {}
for fn in ['research/risk/raw_historical/hist_fills.json', 'research/risk/raw_live/fills.json', 'research/risk/raw/fills.json']:
    for f in J(os.path.join(R, fn)):
        if f['action'] != 'buy': continue
        t = f.get('market_ticker') or f['ticker']; first[t] = min(first.get(t, 10**12), f['ts'])
sw = {x['combo']: x for x in J(SW)}
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
rows = [r for r in rows if r.get('row_type') != 'leg_grades']  # Bugs Dec 9: leg_grades rows (no 'event') are not orders
tkr = lambda c: c.get('ticker') or c.get('market_ticker') or c.get('market')
orders = collections.defaultdict(list)
for c in rows:
    if 'event' not in c: orders[tkr(c)].append(c)
out = []
for t in tk:
    if t['status'] != 'settled' or not t.get('combo'): continue
    T = t['ticker']; m = mk(T); f0 = first.get(T)
    if f0 is None:
        pa = [iso(str(o['placed_at'])).timestamp() for o in orders.get(T, []) if o.get('placed_at')]
        f0 = int(min(pa)) if pa else None
    sl = (m or {}).get('mve_selected_legs') or []
    swl = {L['leg']: L.get('ask') for L in sw[T]['legs']} if T in sw else None
    legs = []
    for L in sl:
        lt = L['market_ticker']; side = L.get('side', 'yes'); lm = mk(lt) or {}
        if swl is not None: a, b = swl.get(lt), None
        else: a, b = ask_bid_from(cdl(lt, f0), side) if f0 else (None, None)
        v, res = side_value(lm, side)
        legs.append(dict(leg=lt, event=L.get('event_ticker') or lm.get('event_ticker'), side=side, ask=a, bid=b, v=v, res=res,
                         exp=lm.get('expected_expiration_time'), occ=lm.get('occurrence_datetime'), exp_value=lm.get('expiration_value')))
    in_game = any(o.get('in_game_legs') or o.get('in_game') for o in orders.get(T, []))
    out.append(dict(ticker=T, night=t['night'], barred=t.get('barred'), tier=t.get('tier'), won=bool(t['won']), p_fill=t['p_fill'], stake=t['stake'],
                    max_payout=t['max_payout'], pnl=t['pnl'], first_fill_ts=f0, combo_result=(m or {}).get('result'),
                    combo_settle=(m or {}).get('settlement_value_dollars'), jsonl_in_game=bool(in_game), legs=legs))
json.dump(out, open(os.path.join(H, 'exp147_ticket_legs.json'), 'w'))
n = len(out); print('tickets', n, 'nonbarred', sum(1 for x in out if x['barred'] is False), 'barred', sum(1 for x in out if x['barred']))
print('with legs', sum(1 for x in out if x['legs']), 'all asks', sum(1 for x in out if x['legs'] and all(L['ask'] for L in x['legs'])),
      'all v', sum(1 for x in out if x['legs'] and all(L['v'] is not None for L in x['legs'])))
print(collections.Counter(L['res'] for x in out for L in x['legs']))
