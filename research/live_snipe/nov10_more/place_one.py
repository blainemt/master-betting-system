#!/usr/bin/env python3
"""One-off Kalshi combo placement for Blaine t967u / t968u.

Places a single ticket: at most $1.00 all-in including fees, accepted only if
the fill's all-in multiple (after the 0.07*C*P*(1-P) fee) is at least MIN_ALLIN.
Does not silently lower the target. Does not retry POST/PUT.
"""
import json, time, math, os, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

# Auth helper used by the 11 AM retry (same account).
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
from engine import leg_floor

PT = ZoneInfo('America/Los_Angeles')
D = '/workspace/master-betting/research/live_snipe/nov10_more'
ROOT = '/workspace/master-betting'
LOG = D + '/place.jsonl'
GUARD = D + '/placed.json'
uid = '<redacted>'
FEE_K = 0.07
# 9000 centi-cents = $0.90 target contract cost; fees ~7% keep all-in under $1.00.
TARGET_CC = int(os.environ.get('AB_CC', '9000'))
MIN_ALLIN = float(sys.argv[3])
TAG = sys.argv[2]
CH = sys.argv[1]
STOP = time.time() + int(os.environ.get("PLACE_MINUTES","12")) * 60
COLLECTION = 'KXMVECROSSCATEGORY-R'

def P(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def log(**k):
    open(LOG, 'a').write(json.dumps(dict(ts=time.time(), **k), default=str) + '\n')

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

def allin_stake(contracts, yes_price):
    cost = contracts * yes_price
    fees = FEE_K * contracts * yes_price * (1.0 - yes_price)
    return cost, fees, cost + fees

def existing(mt):
    s, f = req('GET', f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')
    F = [x for x in f.get('fills', []) if x['market_ticker'] == mt]
    s, p = req('GET', f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50')
    Pp = [x for x in p.get('market_positions', []) if x.get('ticker') == mt and float(x.get('position_fp', x.get('position', 0)) or 0) != 0]
    s, o = req('GET', f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50')
    O = [x for x in o.get('orders', []) if x.get('ticker') == mt and x.get('status') in ('resting', 'executed')]
    return F, Pp, O

def any_new_fill(since):
    s, f = req('GET', '/trade-api/v2/portfolio/fills?limit=10')
    known = set()
    for v in guard().values():
        if isinstance(v, dict):
            if v.get('order_id'):
                known.add(v['order_id'])
            if v.get('market'):
                known.add(v['market'])
    return [x for x in f.get('fills', []) if x['created_time'] >= since
            and x.get('order_id') not in known and x.get('market_ticker') not in known]

START_ISO = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(time.time() - 60))
att = 0
while time.time() < STOP:
    att += 1
    if TAG in guard():
        P('ALREADY PLACED')
        break
    nf = any_new_fill(START_ISO)
    if nf:
        P('unexpected new fill since start - stop')
        sg(TAG + '_stop', dict(note='new fill seen', fills=nf))
        break
    L = json.load(open(CH))['legs']
    now = datetime.now(timezone.utc)
    s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(c['ticker'] for c in L) + '&limit=100')
    Q = {m['ticker']: m for m in j.get('markets', [])}
    bad = []
    for c in L:
        if Q.get(c['ticker'], {}).get('status') != 'active':
            bad.append(('inactive', c['ticker']))
        start = datetime.fromisoformat(c['start_utc'].replace('Z', '+00:00'))
        if start <= now + timedelta(minutes=10):
            bad.append(('too_close', c['ticker'], c['start_utc']))
        m = Q.get(c['ticker'], {})
        c['ask_now'] = float(m.get('yes_ask_dollars') or 0)
        if c['ask_now'] <= 0 or c['ask_now'] > c['price'] + 0.02:
            bad.append(('price', c['player'], c['ask_now'], c['price']))
        if c['ask_now'] > c.get('p', 0):
            bad.append(('ask>p', c['player'], c['ask_now'], c.get('p')))
    if leg_floor.check_slip([dict(c, model_prob=c['p']) for c in L], 'kalshi'):
        bad.append('leg_floor')
    pa = math.prod(c['ask_now'] for c in L) if all(c['ask_now'] > 0 for c in L) else 1
    am_posted = allin_mult(pa)
    if bad or am_posted < MIN_ALLIN * 0.98:
        P('prices/legs no longer meet target', bad, 'posted', round(1 / pa, 1), 'allin_at_posted', round(am_posted, 1))
        sg(TAG + '_stop', dict(note='prices or legs failed target', bad=bad, posted=1 / pa, allin_at_posted=am_posted))
        break
    json.dump(dict(prod_ask=pa, allin_at_posted=am_posted, legs=L), open(D + f'/legs_{TAG}_attempt{att}.json', 'w'), indent=1)
    s, j = req('POST', f'/trade-api/v2/multivariate_event_collections/{COLLECTION}',
               dict(selected_markets=[dict(market_ticker=c['ticker'], event_ticker=c['event'], side='yes') for c in L],
                    with_market_payload=True))
    if s != 200:
        P('create fail', s, j)
        log(stage='create_fail', tag=TAG, resp=j)
        time.sleep(20)
        continue
    mt = j['market_ticker']
    F, Pp, O = existing(mt)
    if F or Pp or O:
        P('EXISTING on', mt)
        sg(TAG, dict(market=mt, note='existing fill/position/order', fills=F, positions=Pp, orders=O))
        break
    s, b = req('GET', '/trade-api/v2/portfolio/balance')
    bal = float(b.get('balance_dollars') or 0)
    if bal < 1.00:
        P('balance too low', bal)
        sg(TAG + '_stop', dict(note='balance', bal=bal))
        break
    P(f'attempt {att} {mt} n {len(L)} posted {1/pa:.1f}x allin_at_posted {am_posted:.1f}x min_allin {MIN_ALLIN:.1f}x bal {bal}')
    s, r = req('POST', '/trade-api/v2/communications/rfqs',
               dict(market_ticker=mt, target_cost_centi_cents=TARGET_CC, rest_remainder=False))
    if s not in (200, 201):
        P('rfq fail', s, r)
        time.sleep(20)
        continue
    rfq = r['id']
    t0 = time.time()
    result = 'no_quote'
    MM = {}
    while time.time() - t0 < qa.MAX_COLLECT_S + 30:
        s, q = req('GET', f'/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100')
        qs = [x for x in (q.get('quotes') or []) if x['rfq_id'] == rfq and x['status'] == 'open' and not x['creator_id'].startswith('<redacted>')]
        for x in qs:
            if x.get('no_bid_dollars'):
                ytmp = 1 - float(x['no_bid_dollars'])
                MM[x['creator_id'][:8]] = round(allin_mult(ytmp), 1)
        # Accept only if (a) quote-accept 80%-of-posted quality gate and (b) all-in multiple >= target.
        def extra_ok(y, p_):
            return allin_mult(y) >= MIN_ALLIN
        best, why = qa.choose(qs, pa, time.time() - t0, extra_ok=extra_ok)
        if best is None:
            time.sleep(4)
            continue
        y = 1 - float(best['no_bid_dollars'])
        if allin_mult(y) < MIN_ALLIN:
            why = f'refuse: all-in {allin_mult(y):.1f}x < {MIN_ALLIN:.0f}x'
            time.sleep(4)
            continue
        F, Pp, O = existing(mt)
        if TAG in guard() or F or Pp or O:
            result = 'existing'
            break
        r2 = req('PUT', f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{best['id']}/accept", {"accepted_side": "no"})
        log(stage='accept_sent', tag=TAG, rfq=rfq, quote=best['id'], market=mt, yes=y, allin=allin_mult(y), resp=r2, attempt=att)
        P('accept', round(1 / y, 1), 'x allin', round(allin_mult(y), 1), why, r2)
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
                tag=TAG, market=mt, rfq=rfq, quote=best['id'], order_id=F[0]['order_id'],
                fill_id=F[0].get('fill_id') or F[0].get('id'),
                contracts=cnt, yes_price=yp, cost=cnt * yp, fees=fee, stake=stake,
                max_payout=cnt, mult_price=round(1 / yp, 1),
                mult_all_in=round(cnt / stake, 2) if stake else None,
                prod_ask=pa, n_legs=len(L),
                placed_at=F[0]['created_time'], balance_after=bal2,
                maker=best.get('creator_id'),
                legs_file=D + f'/legs_{TAG}_attempt{att}.json',
            )
            if stake > 1.001:
                P('WARNING stake exceeded $1 all-in', stake)
            if rec['mult_all_in'] and rec['mult_all_in'] < MIN_ALLIN * 0.98:
                P('WARNING all-in multiple below target', rec['mult_all_in'])
            sg(TAG, rec)
            log(stage='filled', **rec)
            P('FILLED', rec)
            result = 'filled'
        else:
            F, Pp, O = existing(mt)
            if F or Pp or O:
                sg(TAG, dict(market=mt, note='accept sent; position/order seen', positions=Pp, orders=O))
                result = 'existing'
            else:
                result = 'maker_cancel'
                sg(f'{TAG}_att{att}_nofill', dict(market=mt, rfq=rfq, mult=round(1 / y, 1)))
        break
    if result not in ('filled', 'existing'):
        req('DELETE', f'/trade-api/v2/communications/rfqs/{rfq}')
        sg(f'{TAG}_att{att}_{result}', dict(rfq=rfq, posted=round(1 / pa, 1), allin_at_posted=round(am_posted, 1), makers=MM, at=time.strftime('%H:%M:%S')))
        P(f'attempt {att} {result} makers {MM}')
        time.sleep(5)
        continue
    break
P('END', json.dumps(guard().get(TAG), default=str))
