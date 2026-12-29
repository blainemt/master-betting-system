#!/usr/bin/env python3
"""Nov 27 Black Friday $1 alt parlays T250/T500/T800 (Blaine t1324u-t1326u). Stake all-in ~$1.00, max $1.10.
Usage: place_combo.py TAG legs.json [collect_s]
Refuse quotes below ACCEPT_FLOOR all-in (default 1.6x) rather than take a bad haircut.
Never cancel a fair open quote to chase a higher multiple. Do not retry without a fill check.
"""
import json, time, math, os, sys, urllib.request as _u
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

exec(open('/tmp/kq.py').read().split('import sys')[0])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec_helpers import key as _key, canon as _canon

PT = ZoneInfo('America/Los_Angeles')
D = os.path.dirname(os.path.abspath(__file__))
TAG, LEGS = sys.argv[1], sys.argv[2]
COLLECT = float(sys.argv[3]) if len(sys.argv) > 3 else 30
# Fairness: prefer 50-100x all-in; accept down to these floors rather than cancel.
MIN_RATIO = float(os.environ.get('MIN_RATIO', '0.35'))
FALLBACK_RATIO = float(os.environ.get('FALLBACK_RATIO', '0.30'))
ACCEPT_FLOOR = float(os.environ.get('ACCEPT_FLOOR', '180'))  # bankroll-builder: refuse horrible RFQ haircuts on a ~3x posted ticket
TARGET_MULT = float(os.environ.get('TARGET_MULT', '250'))
MIN_FALLBACK_MULT = float(os.environ.get('MIN_FALLBACK_MULT', '180'))
GUARD = D + '/placed.json'
LOG = D + '/place.jsonl'
uid = '<redacted>'
SELF = '<redacted>'
FEE_K = 0.07
COLL = 'KXMVECROSSCATEGORY-R'
# target_cost so cost+fees ~= $1.50: 1.50 / (1+0.07*(1-y)) ~ 1.405
STAKE_CC = int(os.environ.get('STAKE_CC', '10000'))  # Nov 23 lotto: $1.00 all-in  # Nov 22 fix: target_cost is all-in -> $1.50 incl fees
MAXSTAKE = float(os.environ.get('MAXSTAKE', '1.10'))
MINSTART = float(os.environ.get('MINSTART', '10'))
DATE = '2026-11-27'
# nov21_win copy: STRICT=1 refuses sub-FALLBACK_RATIO quotes (rebuild leg set instead)

def P(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def log(**k):
    open(LOG, 'a').write(json.dumps(dict(ts_pt=datetime.now(PT).isoformat(), **k), default=str) + '\n')

def guard():
    return json.load(open(GUARD)) if os.path.exists(GUARD) else {}

def sg(k, v):
    G = guard()
    G[k] = v
    json.dump(G, open(GUARD, 'w'), indent=1, default=str)

def allin(y):
    return 0 if not y else 1 / (y * (1 + FEE_K * (1 - y)))

def est_stake(y):
    # target_cost_centi_cents is the all-in stake (Kalshi subtracts the combo fee when sizing contracts).
    # Do not multiply by the fee factor again or quotes get rejected as over MAXSTAKE.
    return STAKE_CC / 1e4

def eff_status(i):
    st = (i.get('status') or '')
    c = (i.get('shortComment') or i.get('longComment') or '').lower()
    if st.lower() in {'day-to-day', 'day to day', 'gtd'}:
        for w, o in (('ruled out', 'out'), ('doubtful', 'doubtful'), ('questionable', 'questionable'),
                     ('probable', 'probable'), (' out ', 'out')):
            if w in c:
                return o
    return st

OKS = {'', 'not listed', 'active', 'probable'}

def _inj(sport):
    path = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl'}[sport]
    d = json.load(_u.urlopen(_u.Request(f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries',
                                        headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
    mp = {}
    for t in d.get('injuries') or []:
        for i in t.get('injuries') or []:
            n = (i.get('athlete') or {}).get('displayName') or ''
            if n:
                mp[_key(n)] = dict(name=n, team=t.get('displayName'), status=eff_status(i))
    return mp

def _old(sport):
    mp = {}
    path = D + f'/espn_injuries_{sport}_base.json'
    blob = json.load(open(path))
    data = blob.get('data') if isinstance(blob, dict) and 'data' in blob else blob
    for t in (data.get('injuries') if isinstance(data, dict) else None) or []:
        for i in t.get('injuries') or []:
            n = (i.get('athlete') or {}).get('displayName') or ''
            if n:
                mp[_key(n)] = eff_status(i)
    return mp

if __name__ == '__main__':
    if guard().get(TAG, {}).get('order_id'):
        P('already placed', TAG, guard()[TAG].get('order_id'))
        sys.exit(0)
    # do not start a new ticket if this tag already has a fill-pending record
    if guard().get(TAG + '_nofill'):
        P('previous accept without fill for', TAG, '- not retrying automatically')
        sys.exit(7)

    legs = json.load(open(LEGS))
    now = datetime.now(timezone.utc)
    Q = {}
    ts = [c['ticker'] for c in legs]
    for i in range(0, len(ts), 80):
        s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(ts[i:i+80]) + '&limit=100')
        for m in (j.get('markets') or []):
            Q[m['ticker']] = m
    bad = []
    for c in legs:
        m = Q.get(c['ticker'], {})
        st = datetime.fromisoformat(c['start_utc'].replace('Z', '+00:00'))
        c['mins_to_start'] = (st - now).total_seconds() / 60
        ya = float(m.get('yes_ask_dollars') or 0)
        yb = float(m.get('yes_bid_dollars') or 0)
        if c.get('side', 'yes') == 'no':
            a = round(1 - yb, 4) if yb > 0 else 0
            b = round(1 - ya, 4)
        else:
            a, b = ya, yb
        c['ask_now'], c['bid_now'] = a, b
        if m.get('status') != 'active':
            bad.append(('inactive', c['leg']))
        if c['mins_to_start'] < MINSTART:
            bad.append(('started/too close', c['leg'], round(c['mins_to_start'], 1)))
        if a <= 0 or a > c['price'] + 0.04:
            bad.append(('ask', c['leg'], c['price'], a))
        slack = (float(c.get('slack_cents') or 5)/100.0 if c.get('slack_cents') else 0.05) if c.get('slack_ok') else 0.0
        if a > c['p'] + slack:
            bad.append(('ask_above_model', c['leg'], a, c['p']))
    if bad:
        P('LIVE FAIL', bad)
        log(stage='live_fail', tag=TAG, bad=bad)
        sys.exit(3)

    NOWI = {s: _inj(s) for s in {c['sport'] for c in legs}}
    OLDI = {s: _old(s) for s in NOWI}
    injbad = []
    for c in legs:
        if c['kind'] == 'PROP':
            st = (NOWI[c['sport']].get(_key(c['player']), {}).get('status') or '').lower()
            if st not in OKS:
                injbad.append(('prop_player', c['player'], st, c['leg']))
    for s in NOWI:
        if s != 'nba':
            continue
        pred = json.load(open(f'/workspace/master-betting/data/predictions/{s}_{DATE}.json'))
        teams = {(c['sport'], t) for c in legs for t in c['game'].split(' @ ')}
        for p in pred['players'].values():
            if (s, p.get('team_name')) not in teams or (p.get('projected_minutes_adjusted') or 0) < 25:
                continue
            k = _key(p['display'])
            new = (NOWI[s].get(k, {}).get('status') or '').lower()
            old = (OLDI[s].get(k) or '').lower()
            if new != old and new not in OKS:
                injbad.append(('team_change', p['display'], p.get('team'), old, '->', new))
    P('injury recheck', 'OK' if not injbad else injbad)
    log(stage='injury_recheck', tag=TAG, bad=injbad)
    if injbad and os.environ.get('INJ_OVERRIDE') != '1':
        P('INJURY FAIL')
        sys.exit(8)

    pa = math.prod(c['ask_now'] for c in legs)
    mj = pa
    modj = math.prod(c['p'] for c in legs)
    P(f'{TAG} n={len(legs)} posted={1/pa:.1f}x mkt_joint={mj:.3%} model_joint={modj:.2%}')
    body = dict(selected_markets=[dict(market_ticker=c['ticker'], event_ticker=c['event'], side=c.get('side', 'yes')) for c in legs],
                with_market_payload=False)
    s, j = req('POST', f'/trade-api/v2/multivariate_event_collections/{COLL}', body)
    if s != 200:
        P('create fail', s, j)
        log(stage='create_fail', tag=TAG, status=s, resp=j)
        sys.exit(4)
    mt = j['market_ticker']
    P('market', mt)
    s, r = req('POST', '/trade-api/v2/communications/rfqs', dict(market_ticker=mt, target_cost_centi_cents=STAKE_CC, rest_remainder=False))
    if s not in (200, 201):
        P('rfq fail', s, r)
        log(stage='rfq_fail', tag=TAG, status=s, resp=r)
        sys.exit(5)
    rfq = r['id']
    P('rfq', rfq)
    log(stage='rfq', tag=TAG, rfq=rfq, market=mt, posted=1/pa, stake_cc=STAKE_CC)

    t0 = time.time()
    best = None  # (priority tuple, y, quote)
    seen = {}
    accepted_early = False
    while time.time() - t0 < COLLECT:
        s, q = req('GET', f'/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100')
        for x in q.get('quotes') or []:
            if x.get('rfq_id') != rfq or x.get('status') != 'open' or str(x.get('creator_id', '')).startswith(SELF) or x.get('no_bid_dollars') is None:
                continue
            y = 1 - float(x['no_bid_dollars'])
            if y <= 0 or y >= 1:
                continue
            ratio = pa / y
            ai = allin(y)
            est = est_stake(y)
            seen[x['id']] = dict(maker=str(x.get('creator_id'))[:8], mult=round(1/y, 1), allin=round(ai, 1),
                                 ratio=round(ratio, 3), est=round(est, 4))
            if est > MAXSTAKE:
                continue
            # rank: prefer in 50-100x band, then higher all-in, then higher ratio
            in_band = 1 if 0.9*TARGET_MULT <= ai <= float(os.environ.get('MAX_MULT','100000')) else 0
            fair = 1 if ratio >= MIN_RATIO else (0 if ratio >= FALLBACK_RATIO else -1)
            if fair < 0 or ai < ACCEPT_FLOOR:
                continue
            cand = ((in_band, fair, ai, ratio), y, x)
            if best is None or cand[0] > best[0]:
                best = cand
        top = sorted(seen.values(), key=lambda v: -v['allin'])[:4]
        P(f'{time.time()-t0:.0f}s quotes={len(seen)} best={None if not best else round(allin(best[1]),1)}x', top)
        if best:
            in_band, fair, ai, ratio = best[0]
            # accept early if we're already in the target band with a fair ratio
            if in_band and fair and (time.time() - t0) >= 10:
                accepted_early = True
                break
            # or a solid fallback (>=20x, ratio>=0.80) after 20s — don't sit on an expiring offer
            if (time.time() - t0) >= 20 and fair and ai >= MIN_FALLBACK_MULT and ratio >= 0.80:
                break
        time.sleep(4)

    log(stage='quotes', tag=TAG, rfq=rfq, quotes=seen)
    if not best:
        # Last chance: any open non-self quote under MAXSTAKE, even if ratio is weak.
        # Still do not cancel just to wait longer.
        weak = None
        for qid, info in seen.items():
            pass
        P('NO FAIR QUOTE after collect; leaving RFQ open is risky — will accept best remaining open if any, else exit')
        s, q = req('GET', f'/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rfq}&limit=100')
        for x in ([] if os.environ.get('STRICT') == '1' else (q.get('quotes') or [])):
            if x.get('rfq_id') != rfq or x.get('status') != 'open' or str(x.get('creator_id', '')).startswith(SELF) or x.get('no_bid_dollars') is None:
                continue
            y = 1 - float(x['no_bid_dollars'])
            if y <= 0 or y >= 1:
                continue
            est = est_stake(y)
            if est > MAXSTAKE:
                continue
            ai = allin(y)
            if ai < ACCEPT_FLOOR:
                continue
            if weak is None or ai > weak[0]:
                weak = (ai, y, x)
        if weak is None:
            P('NO USABLE QUOTE; not cancelling automatically would leave a live RFQ — cancelling only because nothing can be accepted')
            try:
                req('DELETE', f'/trade-api/v2/communications/rfqs/{rfq}')
            except Exception:
                pass
            sg(TAG + '_noquote', dict(rfq=rfq, market=mt, seen=seen))
            log(stage='noquote', tag=TAG, rfq=rfq, seen=seen)
            sys.exit(6)
        best = ((0, 0, weak[0], pa / weak[1]), weak[1], weak[2])

    y, x = best[1], best[2]
    P('ACCEPTING', dict(allin=round(allin(y), 2), ratio=round(pa/y, 3), est=round(est_stake(y), 4), quote=x['id'], early=accepted_early))
    r2 = req('PUT', f"/trade-api/v2/communications/rfqs/{rfq}/quotes/{x['id']}/accept", {'accepted_side': 'no'})
    P('accept', r2)
    log(stage='accept', tag=TAG, quote=x['id'], resp=r2, allin=allin(y), yes_price=y)

    F = []
    for i in range(8):
        time.sleep(5)
        s, f = req('GET', f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')
        F = [z for z in (f.get('fills') or []) if z.get('market_ticker') == mt]
        if F:
            break
    if not F:
        P('accepted, NO FILL seen; not retrying and not cancelling a possibly-filling order')
        sg(TAG + '_nofill', dict(rfq=rfq, market=mt, quote=x['id'], accept=r2))
        log(stage='nofill', tag=TAG, rfq=rfq, market=mt, quote=x['id'])
        sys.exit(7)

    cnt = sum(float(z['count_fp']) for z in F)
    yp = float(F[0]['yes_price_dollars'])
    fee = sum(float(z['fee_cost']) for z in F)
    stake = cnt * yp + fee
    bal = req('GET', '/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
    rec = dict(
        tag=TAG, market=mt, rfq=rfq, quote=x['id'], order_id=F[0]['order_id'],
        contracts=cnt, yes_price=yp, fees=fee, stake=round(stake, 4),
        payout_if_win=cnt, mult_all_in=round(cnt / stake, 2) if stake else None,
        posted_mult=round(1/pa, 2), fill_pct_of_posted=round(pa/yp, 3) if yp else None,
        market_joint=mj, model_joint=modj, payout_implied=stake/cnt if cnt else None,
        n_legs=len(legs),
        legs=[dict(leg=c['leg'], side=c.get('side', 'yes'), game=c['game'], tip_pt=c['tip_pt'],
                   ticker=c['ticker'], market_ask=c['ask_now'], model_p=round(c['p'], 4),
                   mins_to_start=round(c['mins_to_start'], 1)) for c in legs],
        placed_at=F[0]['created_time'], placed_at_pt=datetime.now(PT).isoformat(),
        balance_after=bal, quotes_seen=seen,
    )
    sg(TAG, rec)
    log(stage='filled', **{k: v for k, v in rec.items() if k != 'legs'})
    P('FILLED', json.dumps({k: v for k, v in rec.items() if k not in ('legs', 'quotes_seen')}))
