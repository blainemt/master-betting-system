#!/usr/bin/env python3
"""One-off Kalshi safe-alt combo. Authorized by Blaine t980u
('work on it!! you can go a bit lower if need be') plus t978u/t979u.
Places at most ONE ticket, all-in cost <= $1.50 including fees, only if the
accepted quote's all-in multiple is >= 100x AND the quote is >= 70% of the
posted-price parlay. Among qualifying quotes, pick the highest naive mid joint.
Does not retry accept. Auto-bet stays paused.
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

PT = ZoneInfo('America/Los_Angeles')
D = '/workspace/master-betting/research/grok_work/safe_alt_stack_2026-11-10'
LOG = D + '/place100.jsonl'
GUARD = D + '/placed100.json'
TICKETS = [
    D + '/ticket_E_5x2.json',  # 30 legs, 163x posted, clears 100x at 70%
    D + '/ticket_H_4x2.json',  # 30 legs, 139x posted, fewer NBA same-game legs
    D + '/ticket_F_5x1.json',  # 28 legs, 115x posted, higher joint if quoted tight
]
uid = '<redacted>'
FEE_K = 0.07
TARGET_CC = 14000
MIN_ALLIN = 100.0
MAX_STAKE = 1.50
MIN_PAYOUT_RATIO = 0.70
MIN_COLLECT_S = 30.0
MAX_COLLECT_S = 75.0
MIN_QUOTES = 2
MIN_MINUTES_TO_START = 8
DEADLINE = datetime(2026, 11, 10, 17, 50, tzinfo=PT)
COLLECTION = 'KXMVECROSSCATEGORY-R'
# ignore self-quotes if any
SELF_PREFIX = '<redacted>'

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

def payout_ratio(yes_price, prod_ask):
    if not yes_price or yes_price <= 0 or not prod_ask or prod_ask <= 0:
        return 0.0
    return (1.0 / yes_price) / (1.0 / prod_ask)

def existing(mt):
    s, f = req('GET', f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')
    F = [x for x in f.get('fills', []) if x['market_ticker'] == mt]
    s, p = req('GET', f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50')
    Pp = [x for x in p.get('market_positions', []) if x.get('ticker') == mt and float(x.get('position_fp', x.get('position', 0)) or 0) != 0]
    s, o = req('GET', f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50')
    O = [x for x in o.get('orders', []) if x.get('ticker') == mt and x.get('status') in ('resting', 'executed')]
    return F, Pp, O

if guard().get('FILLED', {}).get('order_id'):
    P('ALREADY PLACED', guard()['FILLED'].get('order_id'))
    sys.exit(0)

now_pt = datetime.now(PT)
P('start', now_pt.isoformat())
if now_pt >= DEADLINE:
    P('past 5:50 PM PT deadline, not placing')
    sg('stop', dict(note='past deadline'))
    sys.exit(1)

s, b = req('GET', '/trade-api/v2/portfolio/balance')
bal = float(b.get('balance_dollars') or 0)
P('balance', bal)
if bal < MAX_STAKE:
    P('balance too low', bal)
    sg('stop', dict(note='balance', bal=bal))
    sys.exit(2)

# Load, live-refresh, and maybe drop tickets that fail checks
active = []
for path in TICKETS:
    ticket = json.load(open(path))
    tag = ticket['tag']
    L = ticket['legs']
    s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(c['ticker'] for c in L) + '&limit=100')
    Q = {m['ticker']: m for m in (j.get('markets') or [])} if s == 200 else {}
    bad = []
    now = datetime.now(timezone.utc)
    for c in L:
        m = Q.get(c['ticker'], {})
        if m.get('status') != 'active':
            bad.append(('inactive', c['title'], m.get('status')))
        start = datetime.fromisoformat(c['start_utc'].replace('Z', '+00:00'))
        mins = (start - now).total_seconds() / 60.0
        c['mins_to_start'] = mins
        if mins < MIN_MINUTES_TO_START:
            bad.append(('too_close', c['title'], c['start_pt'], round(mins, 1)))
        ask = float(m.get('yes_ask_dollars') or 0)
        bid = float(m.get('yes_bid_dollars') or 0)
        c['ask_now'] = ask
        c['bid_now'] = bid
        c['mid_now'] = (bid + ask) / 2 if bid > 0 and ask > 0 else c.get('mid')
        if ask <= 0:
            bad.append(('no_ask', c['title']))
        elif ask > c['price'] + 0.03:
            bad.append(('ask_up', c['title'], c['price'], ask))
        elif ask > 0.93:
            bad.append(('ask_too_high', c['title'], ask))
    if bad:
        P(tag, 'LIVE CHECK FAIL', bad[:8], 'n_bad', len(bad))
        log(stage='live_fail', tag=tag, bad=bad)
        continue
    pa = math.prod(c['ask_now'] for c in L)
    pm = math.prod((c['mid_now'] or c['p']) for c in L)
    am_posted = allin_mult(pa)
    # Keep if posted all-in could still reach 100x with a reasonably tight quote
    # (at least 100x at 95% of posted, otherwise hopeless)
    if allin_mult(pa / 0.95) < MIN_ALLIN and am_posted < MIN_ALLIN:
        P(tag, 'cannot reach 100x even near posted', 'posted', round(1/pa,1), 'allin', round(am_posted,1))
        continue
    rec = dict(tag=tag, path=path, legs=L, prod_ask=pa, mid_joint=pm,
               posted=1/pa, allin_posted=am_posted, n=len(L))
    json.dump(rec, open(D + f'/legs_live_{tag}.json', 'w'), indent=1, default=str)
    P(f"{tag} n={len(L)} posted={1/pa:.1f}x allin_posted={am_posted:.1f}x allin70={allin_mult(pa/0.70):.1f}x joint={pm:.4%}")
    active.append(rec)

if not active:
    P('no tickets survived live check')
    sg('stop', dict(note='no tickets survived live check'))
    sys.exit(3)

# Create + RFQ each surviving ticket
for rec in active:
    body = dict(selected_markets=[dict(market_ticker=c['ticker'], event_ticker=c['event'], side='yes') for c in rec['legs']],
                with_market_payload=True)
    s, j = req('POST', f'/trade-api/v2/multivariate_event_collections/{COLLECTION}', body)
    if s != 200:
        P(rec['tag'], 'create fail', s, j)
        log(stage='create_fail', tag=rec['tag'], resp=j)
        rec['failed'] = 'create'
        continue
    rec['market'] = j['market_ticker']
    P(rec['tag'], 'created', rec['market'])
    F, Pp, O = existing(rec['market'])
    if F or Pp or O:
        P(rec['tag'], 'EXISTING on market, skip', rec['market'])
        rec['failed'] = 'existing'
        continue
    s, r = req('POST', '/trade-api/v2/communications/rfqs',
               dict(market_ticker=rec['market'], target_cost_centi_cents=TARGET_CC, rest_remainder=False))
    if s not in (200, 201):
        P(rec['tag'], 'rfq fail', s, r)
        log(stage='rfq_fail', tag=rec['tag'], resp=r)
        rec['failed'] = 'rfq'
        continue
    rec['rfq'] = r['id']
    P(rec['tag'], 'rfq', rec['rfq'])
    log(stage='rfq', tag=rec['tag'], rfq=rec['rfq'], market=rec['market'], posted=rec['posted'])

rfqs = [rec for rec in active if rec.get('rfq')]
if not rfqs:
    P('no RFQs opened')
    sg('stop', dict(note='no RFQs opened', active=[{k:v for k,v in r.items() if k!='legs'} for r in active]))
    sys.exit(4)

# Collect quotes on all RFQs in one window
t0 = time.time()
best_qual = None  # (joint, allin, rec, quote, yes)
history = {rec['tag']: {'makers': {}, 'best_yes': None, 'n': 0} for rec in rfqs}

def snapshot():
    global best_qual
    cands = []
    for rec in rfqs:
        s, q = req('GET', f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rec['rfq']}&limit=100")
        qs = [x for x in (q.get('quotes') or []) if x.get('rfq_id') == rec['rfq'] and x.get('status') == 'open'
              and not str(x.get('creator_id','')).startswith(SELF_PREFIX) and x.get('no_bid_dollars') is not None]
        history[rec['tag']]['n'] = len(qs)
        for x in qs:
            y = 1 - float(x['no_bid_dollars'])
            am = allin_mult(y)
            pr = payout_ratio(y, rec['prod_ask'])
            history[rec['tag']]['makers'][str(x.get('creator_id',''))[:8]] = dict(allin=round(am,1), price_mult=round(1/y,1) if y else None, ratio=round(pr,3))
            if history[rec['tag']]['best_yes'] is None or y < history[rec['tag']]['best_yes']:
                history[rec['tag']]['best_yes'] = y
            # qualify?
            if am >= MIN_ALLIN and pr >= MIN_PAYOUT_RATIO - 1e-12:
                est_cost = TARGET_CC / 10000.0
                est_fees = FEE_K * est_cost * (1.0 - y)
                est_stake = est_cost + est_fees
                if est_stake <= MAX_STAKE + 0.01:
                    cands.append(dict(rec=rec, quote=x, yes=y, allin=am, ratio=pr, joint=rec['mid_joint'], est_stake=est_stake))
    # best joint-hit among qualifying; tie-break higher allin, then lower yes
    if cands:
        cands.sort(key=lambda d: (-d['joint'], -d['allin'], d['yes']))
        best_qual = cands[0]
    return cands

while time.time() - t0 < MAX_COLLECT_S + 15:
    if datetime.now(PT) >= DEADLINE:
        P('hit 5:50 PM PT during collect, stop')
        break
    elapsed = time.time() - t0
    cands = snapshot()
    parts = []
    for rec in rfqs:
        h = history[rec['tag']]
        by = h['best_yes']
        if by:
            parts.append(f"{rec['tag']}:n={h['n']} best={1/by:.1f}x allin={allin_mult(by):.1f}x ratio={payout_ratio(by,rec['prod_ask']):.0%} makers={ {k:v['allin'] for k,v in h['makers'].items()} }")
        else:
            parts.append(f"{rec['tag']}:n={h['n']} no quotes")
    P(f'collect {elapsed:.0f}s', ' | '.join(parts), 'qual', len(cands))
    log(stage='collect', elapsed=elapsed, history=history, n_qual=len(cands))
    ready = elapsed >= MIN_COLLECT_S and (all(history[r['tag']]['n'] >= MIN_QUOTES for r in rfqs) or elapsed >= MAX_COLLECT_S)
    if ready and best_qual is not None:
        break
    if elapsed >= MAX_COLLECT_S:
        break
    time.sleep(4)

# Choose and accept at most once
if best_qual is None:
    P('NO QUALIFYING QUOTE')
    for rec in rfqs:
        try:
            req('DELETE', f"/trade-api/v2/communications/rfqs/{rec['rfq']}")
        except Exception as e:
            P('cancel err', rec['tag'], e)
    sg('no_quote', dict(history=history, tickets=[{k:v for k,v in r.items() if k!='legs'} for r in rfqs],
                       at=datetime.now(PT).isoformat()))
    P('END no_quote', json.dumps(history, default=str)[:3000])
    sys.exit(0)

# Re-check still qualifying and no existing fill
winner, quote, y, am = best_qual['rec'], best_qual['quote'], best_qual['yes'], best_qual['allin']
P(f"WINNER {winner['tag']} yes={y} price={1/y:.1f}x allin={am:.1f}x ratio={best_qual['ratio']:.0%} joint={winner['mid_joint']:.4%} stake~{best_qual['est_stake']:.3f}")

# cancel the other RFQs first so we cannot accidentally accept two
for rec in rfqs:
    if rec is winner:
        continue
    try:
        req('DELETE', f"/trade-api/v2/communications/rfqs/{rec['rfq']}")
        P('cancelled other', rec['tag'], rec['rfq'])
    except Exception as e:
        P('cancel other err', rec['tag'], e)

if guard().get('FILLED', {}).get('order_id'):
    P('guard filled before accept, stop')
    try:
        req('DELETE', f"/trade-api/v2/communications/rfqs/{winner['rfq']}")
    except Exception:
        pass
    sys.exit(0)

F, Pp, O = existing(winner['market'])
if F or Pp or O:
    P('existing on winner market, stop')
    sg('stop', dict(note='existing', market=winner['market']))
    try:
        req('DELETE', f"/trade-api/v2/communications/rfqs/{winner['rfq']}")
    except Exception:
        pass
    sys.exit(6)

# final price refresh gate: still >=100x and >=70%
if am < MIN_ALLIN or best_qual['ratio'] < MIN_PAYOUT_RATIO - 1e-12:
    P('winner no longer qualifies', am, best_qual['ratio'])
    try:
        req('DELETE', f"/trade-api/v2/communications/rfqs/{winner['rfq']}")
    except Exception:
        pass
    sg('no_quote', dict(note='winner failed final gate', history=history))
    sys.exit(7)

r2 = req('PUT', f"/trade-api/v2/communications/rfqs/{winner['rfq']}/quotes/{quote['id']}/accept", {"accepted_side": "no"})
log(stage='accept_sent', tag=winner['tag'], rfq=winner['rfq'], quote=quote['id'], market=winner['market'], yes=y, allin=am, resp=r2)
P('accept resp', r2)
time.sleep(6)
F = existing(winner['market'])[0]
if not F:
    time.sleep(10)
    F = existing(winner['market'])[0]
if F:
    cnt = sum(float(f['count_fp']) for f in F)
    yp = float(F[0]['yes_price_dollars'])
    fee = sum(float(f['fee_cost']) for f in F)
    bal2 = req('GET', '/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
    stake = cnt * yp + fee
    recf = dict(
        tag=winner['tag'], market=winner['market'], rfq=winner['rfq'], quote=quote['id'],
        order_id=F[0]['order_id'],
        fill_id=F[0].get('fill_id') or F[0].get('id'),
        contracts=cnt, yes_price=yp, cost=cnt * yp, fees=fee, stake=stake,
        max_payout=cnt, payout_if_win=cnt,
        mult_price=round(1/yp, 2) if yp else None,
        mult_all_in=round(cnt/stake, 2) if stake else None,
        prod_ask=winner['prod_ask'], posted_mult=round(winner['posted'], 2),
        quote_pct_of_posted=round(payout_ratio(yp, winner['prod_ask']), 4),
        naive_mid_joint=winner['mid_joint'],
        implied_by_allin=(stake/cnt) if cnt else None,
        n_legs=winner['n'],
        placed_at=F[0]['created_time'],
        placed_at_pt=datetime.now(PT).isoformat(),
        balance_after=bal2,
        maker=quote.get('creator_id'),
        legs_file=D + f"/legs_live_{winner['tag']}.json",
        other_quotes=history,
    )
    if stake > MAX_STAKE + 0.02:
        P('WARNING stake exceeded $1.50', stake)
    if recf['mult_all_in'] and recf['mult_all_in'] < MIN_ALLIN * 0.98:
        P('WARNING all-in multiple below 100x', recf['mult_all_in'])
    sg('FILLED', recf)
    log(stage='filled', **recf)
    P('FILLED', json.dumps(recf, default=str))
else:
    F, Pp, O = existing(winner['market'])
    if F or Pp or O:
        sg('FILLED', dict(market=winner['market'], note='accept sent; position/order seen', positions=Pp, orders=O, rfq=winner['rfq']))
        P('accept sent, position/order seen but fill not parsed')
    else:
        P('accept sent but no fill; NOT retrying')
        sg('nofill', dict(market=winner['market'], rfq=winner['rfq'], quote=quote['id'], yes=y, allin=am, history=history))
        try:
            req('DELETE', f"/trade-api/v2/communications/rfqs/{winner['rfq']}")
        except Exception:
            pass

P('END', json.dumps({k:v for k,v in guard().items()}, default=str)[:3000])
