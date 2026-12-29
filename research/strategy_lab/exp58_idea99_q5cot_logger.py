#!/usr/bin/env python3
"""Exp 58 = Ideas Bot IDEA-99: ONE-SHOT mark-to-market / exit-book logger for Blaine's Dec 6-7 NFL 12-leg ticket Q5COT2EIU.
READ-ONLY: public unauthenticated Kalshi GETs (/markets/{ticker}, /markets/{ticker}/orderbook), paced, 429 backoff. No auth, no orders.
Legs from data/real_bets/blaine_nov30_nfl_spreads_12leg_Q5COT2EIU_20261130_legs.json; combo ticker from data/real_kalshi_combos.jsonl.
Appends one JSON line per run to research/strategy_lab/exp58_q5cot2eiu_marks.jsonl. NOT scheduled: running it daily is Blaine's / Grok Bot's call.
Logged per leg: yes_bid, yes_ask, last_price, volume, status. Combo: market quote + top of the orderbook (best yes bid = exit bid).
Derived: product of leg yes_asks (re-entry cost), product of leg yes_bids (crude leg-level exit value), vs the 0.002 fill price.
"""
import os, json, time, datetime as dt
import exp43_idea59_highask as E
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
LF = os.path.join(R, 'data/real_bets/blaine_nov30_nfl_spreads_12leg_Q5COT2EIU_20261130_legs.json')
COMBO = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if 'Q5COT2EIU' in l][0]
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def quote(t):
    m = E.get(f'{E.B}/markets/{t}').get('market', {}); time.sleep(0.4)
    return dict(ticker=t, status=m.get('status'), yes_bid=f(m.get('yes_bid_dollars')), yes_ask=f(m.get('yes_ask_dollars')), last=f(m.get('last_price_dollars')),
                volume=f(m.get('volume_fp', m.get('volume'))), result=m.get('result'))
legs = [quote(l['market_ticker']) for l in json.load(open(LF))]
ct = COMBO['market_ticker']; cq = quote(ct)
try:
    ob = E.get(f'{E.B}/markets/{ct}/orderbook').get('orderbook_fp') or E.get(f'{E.B}/markets/{ct}/orderbook').get('orderbook', {})
except Exception as e: ob = {'_err': str(e)}
def prod(k):
    v = [l[k] for l in legs]; return None if any(x is None for x in v) else float(__import__('math').prod(v))
rec = dict(ts_pt=dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).isoformat(timespec='seconds'), combo=ct, fill_yes_price=COMBO.get('yes_price'), contracts=COMBO.get('contracts'),
           combo_quote=cq, combo_orderbook=ob, prod_leg_yes_ask=prod('yes_ask'), prod_leg_yes_bid=prod('yes_bid'), legs=legs)
open(os.path.join(H, 'exp58_q5cot2eiu_marks.jsonl'), 'a').write(json.dumps(rec) + '\n'); print(json.dumps({k: v for k, v in rec.items() if k != 'legs'}, indent=1))
for l in legs: print(l)
