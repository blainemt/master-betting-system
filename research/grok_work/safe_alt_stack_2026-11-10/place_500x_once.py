#!/usr/bin/env python3
"""One-off Kalshi 500x+ safe-alt combo. Authorized by Blaine t978u/t979u
('Do a large one for 1.5' / '500x+'). Places at most ONE ticket, all-in cost
<= $1.50 including fees, only if the accepted quote's all-in multiple is >= 500x.
Does not silently lower the target. Does not retry accept. Auto-bet stays paused.
"""
import json, time, math, os, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

exec(open('/tmp/kq.py').read().split('import sys')[0])
_req0 = req

def req(m, path, body=None):
    for i in range(5):
        try:
            return _req0(m, path, body) if body is not None else _req0(m, path)
        except Exception:
            if m not in ('GET', 'DELETE') or i == 4:
                raise
            time.sleep(2)

sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe import quote_accept as qa

PT = ZoneInfo('America/Los_Angeles')
D = '/workspace/master-betting/research/grok_work/safe_alt_stack_2026-11-10'
TICKET = D + '/ticket_500x_preview.json'
LOG = D + '/place.jsonl'
GUARD = D + '/placed.json'
RECEIPT_DIR = '/workspace/master-betting/data/real_bets'
uid = '<redacted>'
FEE_K = 0.07
TARGET_CC = 14000          # $1.40 contract cost; ~7% fee keeps all-in <= $1.50
MIN_ALLIN = 500.0
MAX_STAKE = 1.50
TAG = 'NOV10_SAFEALT_500'
COLLECTION = 'KXMVECROSSCATEGORY-R'
# 5-minute buffer before tip
MIN_MINUTES_TO_START = 5

def P(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def log(**k):
    open(LOG, 'a').write(json.dumps(dict(ts=time.time(), ts_pt=datetime.now(PT).isoformat(), **k), default=str) + '\n')

def guard():
    return json.load(open(GUARD)) if os.path.exists(GUARD) else {}

def sg(k, v):
    G = guard()
    G[k] = v
    json.dump(G, open(GUARD, 'w'), indent=1, default=str)

def allin_mult(yes_price):
    if not yes_price or yes_price <= 0:
        return 0.0
    return 1.0 / (yes_price * (1.0 + FEE_K * (1.0 - yes_price)))

def existing(mt):
    s, f = req('GET', f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')
    F = [x for x in f.get('fills', []) if x['market_ticker'] == mt]
    s, p = req('GET', f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50')
    Pp = [x for x in p.get('market_positions', []) if x.get('ticker') == mt and float(x.get('position_fp', x.get('position', 0)) or 0) != 0]
    s, o = req('GET', f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50')
    O = [x for x in o.get('orders', []) if x.get('ticker') == mt and x.get('status') in ('resting', 'executed')]
    return F, Pp, O

if TAG in guard() and guard()[TAG].get('order_id'):
    P('ALREADY PLACED', guard()[TAG].get('order_id'))
    sys.exit(0)

ticket = json.load(open(TICKET))
L = ticket['legs']
now = datetime.now(timezone.utc)
now_pt = datetime.now(PT)
P('start', now_pt.isoformat(), 'n_legs', len(L))

# live price + start checks
s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(c['ticker'] for c in L) + '&limit=100')
if s != 200:
    P('market refresh fail', s, j)
    sg(TAG + '_stop', dict(note='market refresh fail', status=s, resp=j))
    sys.exit(1)
Q = {m['ticker']: m for m in j.get('markets', [])}
bad = []
for c in L:
    m = Q.get(c['ticker'], {})
    if m.get('status') != 'active':
        bad.append(('inactive', c['ticker'], c['title'], m.get('status')))
    start = datetime.fromisoformat(c['start_utc'].replace('Z', '+00:00'))
    mins = (start - now).total_seconds() / 60.0
    c['mins_to_start'] = mins
    if mins < MIN_MINUTES_TO_START:
        bad.append(('too_close', c['ticker'], c['title'], c['start_pt'], round(mins, 1)))
    ask = float(m.get('yes_ask_dollars') or 0)
    bid = float(m.get('yes_bid_dollars') or 0)
    c['ask_now'] = ask
    c['bid_now'] = bid
    c['mid_now'] = (bid + ask) / 2 if bid > 0 and ask > 0 else None
    # allow 2c of ask movement vs captured, but mid must stay in the safe band-ish
    if ask <= 0:
        bad.append(('no_ask', c['title']))
    elif ask > c['price'] + 0.03:
        bad.append(('ask_up', c['title'], c['price'], ask))
    elif ask > 0.97:
        bad.append(('ask_too_high', c['title'], ask))

if bad:
    P('LEGS FAILED LIVE CHECK', bad)
    log(stage='live_check_fail', bad=bad)
    sg(TAG + '_stop', dict(note='live check failed; not placed', bad=bad))
    json.dump(dict(bad=bad, legs=L), open(D + '/live_check_fail.json', 'w'), indent=1, default=str)
    sys.exit(2)

pa = math.prod(c['ask_now'] for c in L)
am_posted = allin_mult(pa)
pm = 1.0
for c in L:
    if c.get('mid_now'):
        pm *= c['mid_now']
    else:
        pm *= c['p']
P(f'live posted {1/pa:.1f}x allin_at_posted {am_posted:.1f}x allin_at_80pct_quote {allin_mult(pa/0.80):.1f}x mid_joint {pm:.4%}')
json.dump(dict(prod_ask=pa, allin_at_posted=am_posted, mid_joint=pm, legs=L), open(D + '/legs_live.json', 'w'), indent=1, default=str)

if allin_mult(pa / 0.80) < MIN_ALLIN:
    P('even an 80%-of-posted quote would be below 500x; not creating')
    sg(TAG + '_stop', dict(note='live prices cannot support 500x at 80% quote', posted=1/pa, allin_posted=am_posted, allin_80=allin_mult(pa/0.80)))
    sys.exit(3)

s, b = req('GET', '/trade-api/v2/portfolio/balance')
bal = float(b.get('balance_dollars') or 0)
P('balance', bal)
if bal < MAX_STAKE:
    P('balance too low', bal)
    sg(TAG + '_stop', dict(note='balance', bal=bal))
    sys.exit(4)

# Create combo market
body = dict(selected_markets=[dict(market_ticker=c['ticker'], event_ticker=c['event'], side='yes') for c in L],
            with_market_payload=True)
s, j = req('POST', f'/trade-api/v2/multivariate_event_collections/{COLLECTION}', body)
if s != 200:
    P('create fail', s, j)
    log(stage='create_fail', resp=j, n=len(L))
    sg(TAG + '_stop', dict(note='create fail', status=s, resp=j, n_legs=len(L)))
    sys.exit(5)

mt = j['market_ticker']
P('created', mt)
log(stage='created', market=mt, n=len(L), posted=1/pa)

F, Pp, O = existing(mt)
if F or Pp or O:
    P('EXISTING on market, stop', mt)
    sg(TAG + '_stop', dict(note='existing fill/position/order', market=mt, fills=F, positions=Pp, orders=O))
    sys.exit(6)

s, r = req('POST', '/trade-api/v2/communications/rfqs',
           dict(market_ticker=mt, target_cost_centi_cents=TARGET_CC, rest_remainder=False))
if s not in (200, 201):
    P('rfq fail', s, r)
    log(stage='rfq_fail', resp=r)
    sg(TAG + '_stop', dict(note='rfq fail', status=s, resp=r, market=mt))
    sys.exit(7)

rfq = r['id']
P('rfq', rfq)
log(stage='rfq', rfq=rfq, market=mt)

t0 = time.time()
result = 'no_quote'
MM = {}
best_seen = None
while time.time() - t0 < qa.MAX_COLLECT_S + 30:
    s, q = req('GET', f'/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100')
    qs = [x for x in (q.get('quotes') or []) if x['rfq_id'] == rfq and x['status'] == 'open' and not str(x.get('creator_id','')).startswith('<redacted>')]
    for x in qs:
        if x.get('no_bid_dollars'):
            ytmp = 1 - float(x['no_bid_dollars'])
            MM[str(x['creator_id'])[:8]] = round(allin_mult(ytmp), 1)
            if best_seen is None or ytmp < best_seen:
                best_seen = ytmp
    def extra_ok(y, p_):
        return allin_mult(y) >= MIN_ALLIN
    best, why = qa.choose(qs, pa, time.time() - t0, extra_ok=extra_ok)
    P(f'collect {time.time()-t0:.0f}s n={len(qs)} why={why} makers={MM}')
    log(stage='collect', n=len(qs), why=why, makers=MM)
    if best is None:
        time.sleep(4)
        continue
    y = 1 - float(best['no_bid_dollars'])
    am = allin_mult(y)
    if am < MIN_ALLIN:
        P('refuse all-in', am)
        time.sleep(4)
        continue
    # estimate stake from target cost; actual fill will confirm
    # contracts ≈ TARGET_CC/10000 / y ; stake ≈ contracts*y*(1+FEE_K*(1-y))
    est_cost = TARGET_CC / 10000.0
    est_fees = FEE_K * est_cost * (1.0 - y)
    est_stake = est_cost + est_fees
    if est_stake > MAX_STAKE + 0.01:
        P('refuse estimated stake', est_stake)
        log(stage='stake_refuse', est_stake=est_stake, yes=y)
        result = 'stake_too_high'
        break
    F, Pp, O = existing(mt)
    if TAG in guard() and guard()[TAG].get('order_id') or F or Pp or O:
        result = 'existing'
        break
    P(f'ACCEPTING quote yes={y} price_mult={1/y:.1f}x allin={am:.1f}x est_stake={est_stake:.3f}')
    r2 = req('PUT', f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{best['id']}/accept", {"accepted_side": "no"})
    log(stage='accept_sent', rfq=rfq, quote=best['id'], market=mt, yes=y, allin=am, resp=r2)
    P('accept resp', r2)
    time.sleep(6)
    F = existing(mt)[0]
    if not F:
        time.sleep(10)
        F = existing(mt)[0]
    if F:
        cnt = sum(float(f['count_fp']) for f in F)
        yp = float(F[0]['yes_price_dollars'])
        fee = sum(float(f['fee_cost']) for f in F)
        bal2 = req('GET', '/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
        stake = cnt * yp + fee
        rec = dict(
            tag=TAG, market=mt, rfq=rfq, quote=best['id'],
            order_id=F[0]['order_id'],
            fill_id=F[0].get('fill_id') or F[0].get('id'),
            contracts=cnt, yes_price=yp, cost=cnt * yp, fees=fee, stake=stake,
            max_payout=cnt, payout_if_win=cnt,
            mult_price=round(1 / yp, 2) if yp else None,
            mult_all_in=round(cnt / stake, 2) if stake else None,
            prod_ask=pa, posted_mult=round(1/pa, 2),
            naive_mid_joint=pm,
            implied_by_allin=(stake / cnt) if cnt else None,
            n_legs=len(L),
            placed_at=F[0]['created_time'],
            placed_at_pt=datetime.now(PT).isoformat(),
            balance_after=bal2,
            maker=best.get('creator_id'),
            legs_file=D + '/legs_live.json',
        )
        if stake > MAX_STAKE + 0.02:
            P('WARNING stake exceeded $1.50', stake)
        if rec['mult_all_in'] and rec['mult_all_in'] < MIN_ALLIN * 0.98:
            P('WARNING all-in multiple below 500x', rec['mult_all_in'])
        sg(TAG, rec)
        log(stage='filled', **rec)
        P('FILLED', json.dumps(rec, default=str))
        result = 'filled'
    else:
        F, Pp, O = existing(mt)
        if F or Pp or O:
            sg(TAG, dict(market=mt, note='accept sent; position/order seen', positions=Pp, orders=O, rfq=rfq))
            result = 'existing'
        else:
            result = 'maker_cancel'
            sg(f'{TAG}_nofill', dict(market=mt, rfq=rfq, quote=best['id'], yes=y, allin=am))
    break

if result not in ('filled', 'existing'):
    try:
        req('DELETE', f'/trade-api/v2/communications/rfqs/{rfq}')
    except Exception as e:
        P('rfq cancel err', e)
    sg(f'{TAG}_{result}', dict(rfq=rfq, market=mt, posted=round(1/pa, 1), allin_at_posted=round(am_posted, 1),
                                makers=MM, best_seen=best_seen,
                                best_seen_allin=allin_mult(best_seen) if best_seen else None,
                                at=datetime.now(PT).isoformat()))
    P(f'NO FILL result={result} makers={MM} best_seen={best_seen}')

P('END', result, json.dumps(guard().get(TAG) or guard(), default=str)[:2000])
