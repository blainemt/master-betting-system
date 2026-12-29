#!/usr/bin/env python3
"""Place remaining $1.50 + $1.00 tickets after T100a filled. Shorter stacks
(~12 and ~14 legs) so makers can quote fairly (>=60% of posted). One $1.50
fill only (best fair among 12/14-leg RFQs). One more $1.00. Every leg 75%+."""
import json, time, math, os, sys, re
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from collections import Counter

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

PT = ZoneInfo('America/Los_Angeles')
D = '/workspace/master-betting/research/grok_work/safe_alt_stack_2026-11-10'
LOG = D + '/place_remaining.jsonl'
GUARD = D + '/placed_three.json'
uid = '<redacted>'
FEE_K = 0.07
MIN_RATIO = 0.60
MIN_COLLECT_S = 25.0
MAX_COLLECT_S = 40.0
MIN_QUOTES = 2
MIN_MINUTES_TO_START = 5
DEADLINE = datetime(2026, 11, 10, 18, 55, tzinfo=PT)
COLLECTION = 'KXMVECROSSCATEGORY-R'
SELF_PREFIX = '<redacted>'

def P(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def log(**k):
    open(LOG, 'a').write(json.dumps(dict(ts=time.time(), ts_pt=datetime.now(PT).isoformat(), **k), default=str) + '\n')

def guard():
    return json.load(open(GUARD)) if os.path.exists(GUARD) else {}

def sg(k, v):
    G = guard(); G[k] = v
    json.dump(G, open(GUARD, 'w'), indent=1, default=str)

def allin_mult(y):
    if not y or y <= 0: return 0.0
    return 1.0 / (y * (1.0 + FEE_K * (1.0 - y)))

def payout_ratio(y, pa):
    if not y or y <= 0 or not pa or pa <= 0: return 0.0
    return (1.0 / y) / (1.0 / pa)

def fnum(x):
    try:
        return None if x is None or x == '' else float(x)
    except Exception:
        return None

def norm(n):
    n = (n or '').lower()
    n = re.sub(r'[^a-z ]', '', n)
    n = re.sub(r'\s+', ' ', n).strip()
    for s in [' jr', ' sr', ' iii', ' ii', ' iv']:
        if n.endswith(s): n = n[: -len(s)].strip()
    return n

def existing(mt):
    s, f = req('GET', f'/trade-api/v2/portfolio/fills?ticker={mt}&limit=50')
    F = [x for x in f.get('fills', []) if x['market_ticker'] == mt]
    s, p = req('GET', f'/trade-api/v2/portfolio/positions?ticker={mt}&limit=50')
    Pp = [x for x in p.get('market_positions', []) if x.get('ticker') == mt and float(x.get('position_fp', x.get('position', 0)) or 0) != 0]
    s, o = req('GET', f'/trade-api/v2/portfolio/orders?ticker={mt}&limit=50')
    O = [x for x in o.get('orders', []) if x.get('ticker') == mt and x.get('status') in ('resting', 'executed')]
    return F, Pp, O

def player_of(title):
    if not title or ':' not in title: return ''
    p = title.split(':', 1)[0].strip()
    if norm(p) in {'full game', '1st half', '2nd half', '1st quarter'}: return ''
    return p

now_pt = datetime.now(PT)
P('start remaining', now_pt.isoformat())
if now_pt >= DEADLINE:
    P('past deadline'); sg('stop_remaining', dict(note='deadline')); sys.exit(1)

G0 = guard()
if G0.get('T150', {}).get('order_id'):
    P('T150 already filled'); 
if G0.get('T100a', {}).get('order_id') and (G0.get('T100b', {}) or {}).get('order_id'):
    P('both $1 already filled'); 
    if G0.get('T150', {}).get('order_id'):
        sys.exit(0)

s, b = req('GET', '/trade-api/v2/portfolio/balance')
bal0 = float(b.get('balance_dollars') or 0)
P('balance', bal0)

# reuse live market files
mkts = json.load(open(D + '/markets_live_1842.json'))
if os.path.exists(D + '/markets_montsf.json'):
    mkts = mkts + json.load(open(D + '/markets_montsf.json'))
scored = json.load(open('/workspace/master-betting/research/live_snipe/nov10_more/scored.json'))
by_ticker = {r['ticker']: r for r in scored}
mve = json.load(open(D + '/mve_auth.json'))
eligible = set(mve.get('nov10_events') or [])

OUT_NAMES = set(norm(x) for x in [
    'josh hart','tyler herro','lauri markkanen','paolo banchero','jalen suggs','jonathan isaac',
    'maxime raynaud','giannis antetokounmpo','tristan da silva','ja morant','brandon ingram',
    'bradley beal','ben simmons','keyonte george','jusuf nurkic','domantas sabonis','keegan murray',
    'shaedon sharpe'])

STARTS = {
    'ORLSAC': '2026-11-10T19:00:00-08:00',
    'OKCPOR': '2026-11-10T20:00:00-08:00',
    'NSHLA': '2026-11-10T19:00:00-08:00',
    'MONTSF': '2026-11-10T19:00:00-08:00',
}

# already-used tickers on the filled $1 ticket
used_t100a = set()
if os.path.exists(D + '/legs_live_T100a.json'):
    tprev = json.load(open(D + '/legs_live_T100a.json'))
    used_t100a = {c['ticker'] for c in tprev.get('legs') or tprev.get('legs', [])}
    if not used_t100a and 'legs' not in tprev:
        used_t100a = {c['ticker'] for c in (tprev if isinstance(tprev, list) else [])}

rows = []
for m in mkts:
    if m.get('status') != 'active':
        continue
    et = m.get('event_ticker') or ''
    if et not in eligible or 'NOV11' in et:
        continue
    game = None
    for g in STARTS:
        if g in et:
            game = g; break
    if not game:
        continue
    ya = fnum(m.get('yes_ask_dollars')); yb = fnum(m.get('yes_bid_dollars'))
    if not ya or ya <= 0 or ya >= 1 or not yb or yb <= 0:
        continue
    if ya > 0.95 or (ya - yb) > 0.15:
        continue
    title = m.get('title') or ''
    player = player_of(title)
    if norm(player) in OUT_NAMES:
        continue
    mid = (yb + ya) / 2
    sc = by_ticker.get(m['ticker'])
    model_p = float(sc['p']) if sc and sc.get('p') is not None else None
    if model_p is not None:
        if model_p < 0.75 - 1e-12:
            continue
        hit_p, pkind = model_p, 'model'
        src = sc.get('probability_source') or 'production model + cal_blend_v1'
    else:
        if mid < 0.75 - 1e-12:
            continue
        hit_p, pkind = mid, 'novig_mid'
        src = 'Kalshi mid (bid+ask)/2; no model row for this ticker'
    start_pt = STARTS[game]
    start_utc = datetime.fromisoformat(start_pt).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows.append(dict(
        ticker=m['ticker'], event=et, side='yes', title=title, player=player,
        game=game, start_pt=start_pt, start_utc=start_utc, prefix=et.split('-')[0],
        ask=ya, bid=yb, mid=round(mid, 4), spread=round(ya - yb, 4),
        model_p=round(model_p, 4) if model_p is not None else None,
        hit_p=round(hit_p, 4), pkind=pkind, probability_source=src,
        p=round(hit_p, 4), price=ya, oi=fnum(m.get('open_interest_fp')) or 0,
        vol=fnum(m.get('volume_fp')) or 0, leg=title,
    ))

best = {}
for r in rows:
    k = r['event']
    key = (-r['ask'], r['hit_p'], r['oi'] + r['vol'])
    if k not in best or key > (-best[k]['ask'], best[k]['hit_p'], best[k]['oi'] + best[k]['vol']):
        best[k] = r
items = sorted(best.values(), key=lambda r: (r['ask'], -r['hit_p']))
P(f'pool 75%+ events={len(items)}')

def build(pool, n_legs, max_per_game=10, skip=None):
    skip = skip or set()
    picked, used_p, used_g = [], set(), Counter()
    pa = pj = 1.0
    for r in pool:
        if r['ticker'] in skip:
            continue
        pn = norm(r['player'])
        if pn and pn in used_p:
            continue
        if used_g[r['game']] >= max_per_game:
            continue
        if any(x['event'] == r['event'] for x in picked):
            continue
        picked.append(r); pa *= r['ask']; pj *= r['hit_p']
        if pn: used_p.add(pn)
        used_g[r['game']] += 1
        if len(picked) >= n_legs:
            break
    return picked, pa, pj

# $1.50 variants: 14-leg (~36x) and 12-leg (~25x). Accept only one.
t14, pa14, pj14 = build(items, 14, 10)
t12, pa12, pj12 = build(items, 12, 10)
P(f'T150_14 n={len(t14)} posted={1/pa14:.1f}x allin={allin_mult(pa14):.1f}x allin60={allin_mult(pa14/0.60):.1f}x joint={pj14:.4%}')
P(f'T150_12 n={len(t12)} posted={1/pa12:.1f}x allin={allin_mult(pa12):.1f}x allin60={allin_mult(pa12/0.60):.1f}x joint={pj12:.4%}')

# $1.00: leftover first, then fill from cheaper not-already-used, 14 legs ~25-35x
rest = [r for r in items if r['ticker'] not in used_t100a] + [r for r in items if r['ticker'] in used_t100a]
t1d, pa1d, pj1d = build(rest, 14, 10)
# if posted too high (>45x) makers may haircut; if too low (<18x) leave it
P(f'T100c n={len(t1d)} posted={1/pa1d:.1f}x allin={allin_mult(pa1d):.1f}x allin60={allin_mult(pa1d/0.60):.1f}x joint={pj1d:.4%} overlap_t100a={len({r["ticker"] for r in t1d}&used_t100a)} leftover={sum(1 for r in t1d if r["ticker"] not in used_t100a)}')

def rec_of(tag, picked, stake_cc, family):
    pa = math.prod(r['ask'] for r in picked)
    pj = math.prod(r['hit_p'] for r in picked)
    rec = dict(tag=tag, family=family, stake_cc=stake_cc, n=len(picked), legs=picked,
               prod_ask=pa, mid_joint=pj, posted=1/pa, allin_posted=allin_mult(pa))
    json.dump(rec, open(D + f'/ticket_{tag}.json', 'w'), indent=2, default=str)
    for r in picked:
        P(f"  {tag} {r['start_pt'][11:16]} {r['game']:6} {r['title'][:48]:48} {r['pkind']} {r['hit_p']:.1%} ask={r['ask']:.3f}")
    return rec

need_150 = not (G0.get('T150') or {}).get('order_id')
need_100 = not (G0.get('T100b') or {}).get('order_id')  # second $1 slot

candidates = []
if need_150:
    candidates.append(rec_of('T150_14', t14, 14000, 'T150'))
    candidates.append(rec_of('T150_12', t12, 14000, 'T150'))
if need_100:
    candidates.append(rec_of('T100c', t1d, 9000, 'T100b'))

# live refresh
now = datetime.now(timezone.utc)
active = []
for rec in candidates:
    L = rec['legs']
    s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(c['ticker'] for c in L) + '&limit=100')
    Q = {m['ticker']: m for m in (j.get('markets') or [])} if s == 200 else {}
    bad = []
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
        c['ask_now'] = ask; c['bid_now'] = bid
        if ask <= 0:
            bad.append(('no_ask', c['title']))
        elif ask > c['price'] + 0.05:
            bad.append(('ask_up', c['title'], c['price'], ask))
        elif ask > 0.96:
            bad.append(('ask_high', c['title'], ask))
    if bad:
        P(rec['tag'], 'LIVE FAIL', bad[:8]); rec['failed'] = 'live'; log(stage='live_fail', tag=rec['tag'], bad=bad)
        continue
    pa = math.prod(c['ask_now'] for c in L)
    rec['prod_ask'] = pa; rec['posted'] = 1/pa; rec['allin_posted'] = allin_mult(pa)
    rec['mid_joint'] = math.prod(c['hit_p'] for c in L)
    P(f"{rec['tag']} live posted={rec['posted']:.1f}x allin={rec['allin_posted']:.1f}x allin60={allin_mult(pa/0.60):.1f}x")
    json.dump(rec, open(D + f"/legs_live_{rec['tag']}.json", 'w'), indent=1, default=str)
    active.append(rec)

if not active:
    P('no tickets survived'); sg('stop_remaining', dict(note='live fail')); sys.exit(3)

for rec in active:
    body = dict(selected_markets=[dict(market_ticker=c['ticker'], event_ticker=c['event'], side='yes') for c in rec['legs']],
                with_market_payload=True)
    s, j = req('POST', f'/trade-api/v2/multivariate_event_collections/{COLLECTION}', body)
    if s != 200:
        P(rec['tag'], 'create fail', s, j); rec['failed'] = 'create'; continue
    rec['market'] = j['market_ticker']
    P(rec['tag'], 'created', rec['market'])
    F, Pp, O = existing(rec['market'])
    if F or Pp or O:
        P(rec['tag'], 'existing, skip'); rec['failed'] = 'existing'; continue
    s, r = req('POST', '/trade-api/v2/communications/rfqs',
               dict(market_ticker=rec['market'], target_cost_centi_cents=rec['stake_cc'], rest_remainder=False))
    if s not in (200, 201):
        P(rec['tag'], 'rfq fail', s, r); rec['failed'] = 'rfq'; continue
    rec['rfq'] = r['id']
    P(rec['tag'], 'rfq', rec['rfq'])
    log(stage='rfq', tag=rec['tag'], rfq=rec['rfq'], market=rec['market'], posted=rec['posted'])

rfqs = [r for r in active if r.get('rfq')]
if not rfqs:
    P('no RFQs'); sg('stop_remaining', dict(note='no RFQs')); sys.exit(4)

t0 = time.time()
hist = {r['tag']: {'makers': {}, 'best_yes': None, 'n': 0} for r in rfqs}
best_q = {r['tag']: None for r in rfqs}

def snap():
    for rec in rfqs:
        s, q = req('GET', f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rec['rfq']}&limit=100")
        qs = [x for x in (q.get('quotes') or []) if x.get('rfq_id') == rec['rfq'] and x.get('status') == 'open'
              and not str(x.get('creator_id', '')).startswith(SELF_PREFIX) and x.get('no_bid_dollars') is not None]
        hist[rec['tag']]['n'] = len(qs)
        cands = []
        for x in qs:
            y = 1 - float(x['no_bid_dollars'])
            am = allin_mult(y)
            pr = payout_ratio(y, rec['prod_ask'])
            hist[rec['tag']]['makers'][str(x.get('creator_id', ''))[:8]] = dict(allin=round(am, 1), price_mult=round(1/y, 1), ratio=round(pr, 3))
            if hist[rec['tag']]['best_yes'] is None or y < hist[rec['tag']]['best_yes']:
                hist[rec['tag']]['best_yes'] = y
            if am > 0 and pr >= MIN_RATIO - 1e-12:
                max_stake = 1.50 if rec['stake_cc'] >= 12000 else 1.00
                est_cost = rec['stake_cc'] / 10000.0
                est_stake = est_cost + FEE_K * est_cost * (1.0 - y)
                if est_stake <= max_stake + 0.02:
                    cands.append((am, pr, y, x, est_stake))
        if cands:
            cands.sort(key=lambda t: (-t[0], -t[1], t[2]))
            best_q[rec['tag']] = cands[0]

while time.time() - t0 < MAX_COLLECT_S + 5:
    if datetime.now(PT) >= DEADLINE:
        P('deadline during collect'); break
    elapsed = time.time() - t0
    snap()
    parts = []
    for rec in rfqs:
        h = hist[rec['tag']]; by = h['best_yes']; b = best_q[rec['tag']]
        if by:
            parts.append(f"{rec['tag']}:n={h['n']} best={1/by:.1f}x allin={allin_mult(by):.1f}x ratio={payout_ratio(by,rec['prod_ask']):.0%} fair={None if not b else round(b[0],1)}")
        else:
            parts.append(f"{rec['tag']}:n={h['n']} none")
    P(f'collect {elapsed:.0f}s', ' | '.join(parts))
    log(stage='collect', elapsed=elapsed, hist=hist)
    if elapsed >= MIN_COLLECT_S and all(hist[r['tag']]['n'] >= 1 for r in rfqs):
        # if we have at least one fair for T150 family and T100c (if needed), stop
        have_150 = any(best_q.get(r['tag']) and r['family'] == 'T150' for r in rfqs)
        needc = any(r['family'] == 'T100b' for r in rfqs)
        have_100 = (not needc) or any(best_q.get(r['tag']) and r['family'] == 'T100b' for r in rfqs)
        if have_150 and have_100:
            break
        if elapsed >= MAX_COLLECT_S:
            break
    if elapsed >= MAX_COLLECT_S:
        break
    time.sleep(3)

def accept_one(rec, quote_pack):
    if not quote_pack:
        return None
    am, pr, y, quote, est_stake = quote_pack
    fam = rec['family']
    # don't accept a second T150
    if fam == 'T150' and (guard().get('T150') or {}).get('order_id'):
        P(rec['tag'], 'T150 already filled, skip')
        return None
    if fam == 'T100b' and (guard().get('T100b') or {}).get('order_id'):
        P(rec['tag'], 'T100b already filled, skip')
        return None
    P(f"ACCEPT {rec['tag']} yes={y:.4f} price={1/y:.1f}x allin={am:.1f}x ratio={pr:.0%} stake~{est_stake:.3f} joint={rec['mid_joint']:.4%}")
    F, Pp, O = existing(rec['market'])
    if F or Pp or O:
        P('existing on market, skip'); return None
    r2 = req('PUT', f"/trade-api/v2/communications/rfqs/{rec['rfq']}/quotes/{quote['id']}/accept", {"accepted_side": "no"})
    log(stage='accept_sent', tag=rec['tag'], rfq=rec['rfq'], quote=quote['id'], market=rec['market'], yes=y, allin=am, resp=r2)
    P('accept resp', r2)
    time.sleep(6)
    F = existing(rec['market'])[0]
    if not F:
        time.sleep(8)
        F = existing(rec['market'])[0]
    if not F:
        P(rec['tag'], 'accept sent, no fill, NOT retrying')
        sg(rec['tag'] + '_nofill', dict(market=rec['market'], rfq=rec['rfq'], quote=quote['id'], yes=y, allin=am))
        return None
    cnt = sum(float(f['count_fp']) for f in F)
    yp = float(F[0]['yes_price_dollars'])
    fee = sum(float(f['fee_cost']) for f in F)
    bal2 = req('GET', '/trade-api/v2/portfolio/balance')[1].get('balance_dollars')
    stake = cnt * yp + fee
    recf = dict(
        tag=rec['tag'], family=fam, market=rec['market'], rfq=rec['rfq'], quote=quote['id'],
        order_id=F[0]['order_id'], fill_id=F[0].get('fill_id') or F[0].get('id'),
        contracts=cnt, yes_price=yp, cost=cnt * yp, fees=fee, stake=stake,
        max_payout=cnt, payout_if_win=cnt,
        mult_price=round(1/yp, 2) if yp else None,
        mult_all_in=round(cnt/stake, 2) if stake else None,
        prod_ask=rec['prod_ask'], posted_mult=round(rec['posted'], 2),
        quote_pct_of_posted=round(payout_ratio(yp, rec['prod_ask']), 4),
        naive_joint=rec['mid_joint'], implied_by_allin=(stake/cnt) if cnt else None,
        n_legs=rec['n'], placed_at=F[0]['created_time'],
        placed_at_pt=datetime.now(PT).isoformat(), balance_after=bal2,
        maker=quote.get('creator_id'),
        legs_file=D + f"/legs_live_{rec['tag']}.json",
    )
    sg(fam, recf)  # store under family so we don't double-place
    sg(rec['tag'], recf)
    log(stage='filled', **recf)
    P('FILLED', json.dumps({k: recf[k] for k in recf if k != 'maker'}, default=str))
    return recf

# Accept T150 first: pick the 12/14 variant with the highest fair all-in
t150s = [r for r in rfqs if r['family'] == 'T150']
fair_150 = [(best_q.get(r['tag']), r) for r in t150s if best_q.get(r['tag'])]
fair_150.sort(key=lambda t: -t[0][0])  # highest allin
chosen_150 = None
if fair_150:
    pack, rec = fair_150[0]
    chosen_150 = rec['tag']
    accept_one(rec, pack)
else:
    P('no fair T150 quote on 12 or 14 leg')

# then T100c
t100s = [r for r in rfqs if r['family'] == 'T100b']
for rec in t100s:
    if best_q.get(rec['tag']):
        accept_one(rec, best_q[rec['tag']])
    else:
        P(rec['tag'], 'no fair quote')

# cancel unused RFQs
for rec in rfqs:
    try:
        req('DELETE', f"/trade-api/v2/communications/rfqs/{rec['rfq']}")
        P('cancelled leftover', rec['tag'])
    except Exception as e:
        P('cancel err', rec['tag'], e)

s, b = req('GET', '/trade-api/v2/portfolio/balance')
P('END balance', b.get('balance_dollars'))
sg('summary_remaining', dict(at=datetime.now(PT).isoformat(), balance=b.get('balance_dollars'), hist=hist, chosen_150=chosen_150))
