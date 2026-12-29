#!/usr/bin/env python3
"""Reusable 1-contract single-market NO limit buyer for Kalshi (V2 order endpoint).

DRY RUN by default: prints the exact order and every gate result, sends nothing.
Pass --live to actually POST. Never retries a POST; checks for existing orders/fills
on the ticker first (guard file + live portfolio) so it can never double-place.

Usage:
  place_no.py TICKER --player "Name" --teams CIN,WAS --espn-date 20261123 --model-p 0.31 \
      --source p5_mnf_20261123 [--count 1] [--max-no 0.60] [--min-no 0.15] \
      [--day-cap 1.30] [--floor 8.10] [--live]

V2 semantics (docs.kalshi.com create-order-v2): side 'ask' == long NO; price is
in YES-leg pricing, so buying NO at n is side=ask, price=1-n.
"""
import argparse, json, math, os, sys, time, uuid, urllib.request
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

exec(open('/tmp/kq.py').read().split('import sys')[0])  # provides req(method, path, body=None); never prints creds

PT = ZoneInfo('America/Los_Angeles')
ROOT = '/workspace/master-betting'
D = os.path.dirname(os.path.abspath(__file__))
GUARD = D + '/placed.json'
LOG = D + '/place.jsonl'
FEE_K = 0.07
BAD = {'out', 'doubtful', 'questionable', 'injured reserve', 'ir', 'suspended', 'day-to-day', 'day to day', 'pup'}

ap = argparse.ArgumentParser()
ap.add_argument('ticker'); ap.add_argument('--player', required=True)
ap.add_argument('--teams', required=True, help='comma list of ESPN team name fragments for the game, e.g. Bengals,Commanders')
ap.add_argument('--espn-date', required=True); ap.add_argument('--model-p', type=float, required=True)
ap.add_argument('--source', required=True); ap.add_argument('--count', type=int, default=1)
ap.add_argument('--min-no', type=float, default=0.15); ap.add_argument('--max-no', type=float, default=0.60)
ap.add_argument('--day-cap', type=float, default=1.30); ap.add_argument('--floor', type=float, default=8.10)
ap.add_argument('--min-lead-min', type=float, default=10); ap.add_argument('--max-gap', type=float, default=0.15)
ap.add_argument('--live', action='store_true')
a = ap.parse_args()

def P(*x): print(datetime.now(PT).strftime('%H:%M:%S'), *x, flush=True)
def log(**k): open(LOG, 'a').write(json.dumps(dict(ts_pt=datetime.now(PT).isoformat(), **k), default=str) + '\n')
def guard(): return json.load(open(GUARD)) if os.path.exists(GUARD) else {}
def pub(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
def fee(n, c=1): return math.ceil(FEE_K * c * n * (1 - n) * 100 - 1e-9) / 100
def die(msg): P('STOP:', msg); log(stage='stop', ticker=a.ticker, reason=msg, live=a.live); sys.exit(2)

# 0. guard: never double-place
if a.ticker in guard(): die('guard file already has this ticker: %s' % guard()[a.ticker].get('order_id'))
s, o = req('GET', f'/trade-api/v2/portfolio/orders?ticker={a.ticker}&limit=50')
if [x for x in o.get('orders', []) if x.get('status') in ('resting', 'executed')]: die('existing order on ticker')
s, p = req('GET', f'/trade-api/v2/portfolio/positions?ticker={a.ticker}&limit=50')
if [x for x in p.get('market_positions', []) if float(x.get('position_fp', x.get('position', 0)) or 0) != 0]: die('existing position on ticker')

# 1. balance floor + day cap (sum of today's guard entries)
s, b = req('GET', '/trade-api/v2/portfolio/balance'); bal = float(b.get('balance_dollars'))
P('balance', bal)
if bal < a.floor: die(f'balance {bal} < floor {a.floor} -> paper only')
today = datetime.now(PT).date().isoformat()
spent = sum(v.get('cost_incl_fee', 0) for v in guard().values() if str(v.get('placed_at', '')).startswith(today))

# 2. game pregame + kickoff lead
sb = pub(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={a.espn_date}')
teams = [t.strip().lower() for t in a.teams.split(',')]
ev = [e for e in sb['events'] if all(t in e['name'].lower() for t in teams)]
if len(ev) != 1: die('game not found uniquely on ESPN scoreboard')
ev = ev[0]; ko = datetime.fromisoformat(ev['date'].replace('Z', '+00:00'))
if ev['status']['type']['state'] != 'pre': die('game not pregame: ' + ev['status']['type']['state'])
lead = (ko - datetime.now(timezone.utc)).total_seconds() / 60
if lead < a.min_lead_min: die(f'kickoff in {lead:.1f} min')
P('game', ev['name'], 'kickoff PT', ko.astimezone(PT).strftime('%H:%M'), f'lead {lead:.0f} min')

# 3. player on a game team + not designated (ESPN injuries)
inj = pub('https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries')
status = 'not listed'; team_hit = None
for t in inj.get('injuries', []):
    if not any(x in t.get('displayName', '').lower() for x in teams): continue
    for i in t.get('injuries', []):
        if i['athlete']['displayName'].lower() == a.player.lower():
            status, team_hit = (i.get('status') or '').lower(), t['displayName']
if status in BAD: die(f'{a.player} injury status {status}')
# team membership via market + scoreboard abbreviations
abbrs = [c['team']['abbreviation'] for c in ev['competitions'][0]['competitors']]
mk = pub(f'https://api.elections.kalshi.com/trade-api/v2/markets/{a.ticker}')['market']
fx = mk['event_ticker'].split('-')[1][7:]            # e.g. CINWAS
tk_team = a.ticker.split('-')[2]                     # e.g. WASCOKONKWO85
splits = [(fx[:k], fx[k:]) for k in (2, 3, 4) if 2 <= len(fx) - k <= 4]
if not any(tk_team.startswith(h) or tk_team.startswith(w) for h, w in splits): die(f'ticker team {tk_team} not in fixture {fx}')
if not any(any(x[:2] in fx for x in abbrs) for _ in [0]): die(f'fixture {fx} does not match ESPN game {abbrs}')
if a.player.lower() not in mk['title'].lower(): die('player not in market title')
if mk['status'] != 'active': die('market not active')
P('player', a.player, 'ESPN status', status, team_hit or '', '| market', mk['title'])

# 4. fresh book
ob = pub(f'https://api.elections.kalshi.com/trade-api/v2/markets/{a.ticker}/orderbook?depth=5')['orderbook_fp']
yb = ob.get('yes_dollars') or []; nb = ob.get('no_dollars') or []
if not yb: die('no YES bids -> no NO ask')
no_ask = round(1 - float(yb[-1][0]), 4); no_bid = float(nb[-1][0]) if nb else 0.0
spread = round(no_ask - no_bid, 4)
px = no_ask if spread <= 0.011 else round(no_ask - 0.01, 2)
f_taker = fee(px, a.count); cost = round(px * a.count + f_taker, 4)
P(f'NO ask {no_ask} bid {no_bid} spread {spread} -> limit NO {px} x{a.count}; cost incl taker fee {cost}')
if not (a.min_no <= no_ask <= a.max_no): die(f'NO ask {no_ask} outside band')
if a.model_p < px + f_taker / a.count: die(f'model_p {a.model_p} < price+fee {px + f_taker/a.count:.3f}')
if abs(a.model_p - no_ask) > a.max_gap: die(f'model-market gap {abs(a.model_p-no_ask):.3f} > {a.max_gap}')
if spent + cost > a.day_cap: die(f'day cap: spent {spent} + {cost} > {a.day_cap}')

coid = f'{a.source}-{uuid.uuid4().hex[:12]}'
body = dict(ticker=a.ticker, client_order_id=coid, side='ask', count=f'{a.count}.00', price=f'{1 - px:.4f}',
            time_in_force='good_till_canceled', self_trade_prevention_type='taker_at_cross', post_only=False,
            cancel_order_on_pause=True, expiration_time=int(ko.timestamp()) - 60)
P('ORDER BODY (side=ask == buy NO; price is YES-leg):', json.dumps(body))
if not a.live:
    log(stage='dry_run', body=body, model_p=a.model_p, no_ask=no_ask); P('DRY RUN - nothing sent'); sys.exit(0)

# 5. place once, then read back
log(stage='post', body=body)
s, r = req('POST', '/trade-api/v2/portfolio/events/orders', body)
P('POST status', s, json.dumps(r)[:600]); log(stage='post_resp', status=s, resp=r)
oid = r.get('order_id')
G = guard(); G[a.ticker] = dict(order_id=oid, client_order_id=coid, placed_at=datetime.now(PT).isoformat(), cost_incl_fee=cost, resp=r); json.dump(G, open(GUARD, 'w'), indent=1)
if not oid: die('no order_id in response; NOT retrying')
time.sleep(3)
s, od = req('GET', f'/trade-api/v2/portfolio/orders/{oid}'); od = od.get('order', od)
s, fl = req('GET', f'/trade-api/v2/portfolio/fills?ticker={a.ticker}&limit=20')
fills = [x for x in fl.get('fills', []) if x.get('order_id') == oid]
filled = sum(float(x.get('count_fp', x.get('count', 0)) or 0) for x in fills)
fees_paid = sum(float(x.get('fee_cost', 0) or 0) for x in fills)
s, b2 = req('GET', '/trade-api/v2/portfolio/balance')
st = 'filled' if filled >= a.count else ('partial' if filled else (od.get('status') or 'unknown'))
now = datetime.now(PT)
rec = dict(id=f'kalshi_{a.source}_{a.ticker.split("-")[-1]}', owner='Blaine', tag='real:kalshi_single', source=a.source, venue='Kalshi',
           mode='single_limit', ticker=a.ticker, market_title=mk['title'], player=a.player, side='no', price=px, contracts=a.count,
           cost=round(px * a.count, 4), fees=fees_paid if fills else f_taker, fees_note='actual fill fees' if fills else 'est. taker fee (unfilled/resting)',
           stake=round(px * a.count + (fees_paid if fills else f_taker), 4), max_payout=float(a.count), model_p=a.model_p, no_ask_snapshot=no_ask,
           order_id=oid, client_order_id=coid, status=st, filled_count=filled, order=od, fills=fills, placed_at=now.isoformat(),
           kickoff_pt=ko.astimezone(PT).isoformat(), injury_status_at_place=status, balance_before=bal, balance_after=b2.get('balance_dollars'))
fn = f'{ROOT}/data/real_bets/kalshi_{a.source}_{"-".join(a.ticker.split("-")[2:])}_receipt_{now.date().isoformat()}.json'
json.dump(rec, open(fn, 'w'), indent=1, default=str)
line = {k: rec[k] for k in ('id', 'owner', 'tag', 'source', 'venue', 'ticker', 'side', 'price', 'contracts', 'cost', 'fees', 'stake', 'max_payout', 'model_p', 'order_id', 'status', 'placed_at', 'balance_after')}
open(f'{ROOT}/data/real_kalshi_combos.jsonl', 'a').write(json.dumps(line, default=str) + '\n')
log(stage='done', **line); P('DONE', json.dumps(line)); P('receipt', fn)
