#!/usr/bin/env python3
"""Artificial inputs only; no market information."""
import json
import random
from dataclasses import replace
from queue_certificate import Quote, Decision, Event, QueueBound, REQUIRED, certify

q = Quote('SYNTH', 1000, 10, yes=40, no=40, yes_size=10, no_size=10)
d = Decision('SYNTH', 'yes', 1000, 1360, 'mid')
a = dict.fromkeys(REQUIRED, True)
def ev(seq=11, t=1010, kind='trade', **kw):
    default = dict(ticker='SYNTH', epoch='E', seq=seq, t=t, kind=kind)
    if kind == 'trade': default.update(trade_id='a', side='yes', aggressor='sell', price=50, qty=1)
    default.update(kw)
    return Event(**default)
def run(events, bound=1, dec=d, quote=q, att=a, stress=0, epoch='E'):
    from queue_certificate import replay
    placement = replay(dec, [quote], stress)
    price = placement.get('price_cents', 50 + stress)
    qb = QueueBound(dec.ticker, dec.side, price, dec.t, stress, bound, f'fixture-{stress}')
    return certify(dec, quote, events, qb, epoch, att, stress)
def status(expected, events, **kw):
    res=run(events,**kw)
    assert res['status']==expected, (expected,res)
    return res

cases = []
def check(name, f):
    f(); cases.append(name)
check('queue equality is no fill',lambda: status('complete_unfilled',[ev(qty=3),ev(12,1120,'heartbeat'),ev(13,1240,'heartbeat'),ev(14,1300,'heartbeat')],bound=3))
check('queue plus one fills',lambda: status('conditional_fill',[ev(qty=4)],bound=3))
check('zero queue',lambda: status('conditional_fill',[ev(qty=1)],bound=0))
check('partial prints',lambda: status('conditional_fill',[ev(qty=2),ev(12,1020,trade_id='b',qty=2)],bound=3))
check('NO side',lambda: status('conditional_fill',[ev(side='no',qty=2)],dec=replace(d,side='no')))
check('wrong side',lambda: status('censored',[ev(side='no',qty=99)]))
check('wrong aggressor',lambda: status('censored',[ev(aggressor='buy',qty=99)]))
check('wrong price',lambda: status('censored',[ev(price=49,qty=99)]))
check('before arrival censored',lambda: status('censored',[ev(t=999,qty=99)]))
check('at arrival ambiguous',lambda: status('censored',[ev(t=1000,qty=99)]))
check('at expiry is not fill',lambda: status('complete_unfilled',[ev(11,1120,'heartbeat'),ev(12,1240,'heartbeat'),ev(13,1300,qty=99)]))
check('stale quote',lambda: status('ineligible',[],quote=replace(q,t=900)))
check('marketable stress',lambda: status('ineligible',[],dec=replace(d,rule='bid+1c'),quote=replace(q,yes=49,no=50),stress=1))
check('missing attestation',lambda: status('ineligible',[],att={}))
check('duplicate trade',lambda: status('censored',[ev(qty=1),ev(12,1020,qty=9)],bound=5))
check('sequence gap',lambda: status('censored',[ev(seq=12,qty=9)]))
check('epoch reset',lambda: status('censored',[ev(epoch='NEW',qty=9)]))
check('zero quantity',lambda: status('censored',[ev(qty=0)]))
check('bool quantity',lambda: status('censored',[ev(qty=True)]))
check('time tie',lambda: status('censored',[ev(qty=1),ev(12,1010,trade_id='b',qty=9)],bound=5))
check('coverage gap',lambda: status('censored',[ev(t=1121,qty=9)]))
check('halt',lambda: status('censored',[ev(kind='halt')]))
check('fill before gap',lambda: status('conditional_fill',[ev(qty=2),ev(12,1200,trade_id='b')]))
check('reprice uses new queue',lambda: status('censored',[ev(price=51,qty=2)],bound=3,stress=1))
check('stressed order rejects base queue',lambda: (lambda result: result['status']=='ineligible' or (_ for _ in ()).throw(AssertionError(result)))(certify(d,q,[],QueueBound('SYNTH','yes',50,1000,0,3,'base'), 'E',a,1)))
check('stress changes price',lambda: status('conditional_fill',[ev(price=51,qty=4)],bound=3,stress=1))
check('quote only is not a fill',lambda: status('censored',[ev(kind='quote')],bound=0))
check('negative bound',lambda: status('ineligible',[],bound=-1))
check('truncated path',lambda: status('censored',[]))

# Independent batch oracle: each stream is contiguous and fully covered. It uses a
# per-contract list for queue and hypothetical order, rather than cumulative code.
rng=random.Random(13237)
count=10000
for i in range(count):
    bound=rng.randrange(0,20)
    side=rng.choice(['yes','no'])
    dd=replace(d,side=side)
    events=[]; queue=['old']*bound+['ours']; expected='complete_unfilled'
    for j in range(4):
        t=1040+40*j
        target=rng.choice([True,False]); qty=rng.randrange(1,7)
        e=ev(11+j,t,side=side if target else ('no' if side=='yes' else 'yes'),qty=qty,trade_id=f'{i}-{j}')
        events.append(e)
        if target and expected!='conditional_fill':
            for _ in range(qty):
                if queue and queue.pop(0)=='ours': expected='conditional_fill'; break
    events.extend([ev(15,1280,'heartbeat'),ev(16,1300,'heartbeat')])
    got=run(events,bound=bound,dec=dd)['status']
    assert got==expected,(i,bound,expected,got)
print(json.dumps({'fixture_cases':len(cases),'fixture_passed':len(cases),'fixture_names':cases,
                  'random_seed':13237,'random_cases':count,'random_passed':count,
                  'economic_tests':0,'real_market_observations':0},indent=2))
